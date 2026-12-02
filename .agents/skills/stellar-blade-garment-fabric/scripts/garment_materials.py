"""Bake fabric regions to UV0 and replace only the addressed object's material slots."""

import hashlib
import json
import unicodedata
from pathlib import Path

import bpy
import numpy as np
from PIL import Image

from atlas_geometry import GarmentUV
from fabric_library import get_fabric, make_region_maps

PALETTE = np.array(
    [
        (235, 65, 97),
        (32, 185, 197),
        (255, 190, 54),
        (115, 125, 255),
        (101, 201, 81),
        (213, 107, 235),
        (194, 131, 70),
    ],
    np.uint8,
)


def select_faces(ob, spec, template_roles):
    mesh = ob.data
    slots = np.array([p.material_index for p in mesh.polygons])
    ids = np.full(len(slots), -1, np.int32)
    regions = spec["regions"]
    if not regions:
        raise ValueError(f"{ob.name}: no regions")
    fallback = None
    for rid, reg in enumerate(regions):
        sel = reg.get("select")
        if sel and "role" in sel:
            requested = sel["role"]
            sel = {"slot": template_roles.index(requested) if requested in template_roles else requested}
        elif not sel and reg["role"] in template_roles:
            sel = {"slot": template_roles.index(reg["role"])}
        if not sel:
            if fallback is not None:
                raise ValueError(f"{ob.name}: only one default region is allowed")
            fallback = rid
            continue
        if "attribute" in sel:
            attr = mesh.attributes.get(sel["attribute"])
            if attr is None or attr.domain != "FACE" or attr.data_type not in ("INT", "BOOLEAN"):
                raise ValueError(f"{ob.name}: missing integer/bool face attribute {sel['attribute']!r}")
            mask = np.isin([item.value for item in attr.data], sel["values"])
        elif "slot" in sel:
            slot = sel["slot"]
            if isinstance(slot, str):
                mask = np.isin(
                    slots,
                    [
                        i
                        for i, s in enumerate(ob.material_slots)
                        if s.name == slot
                        or (s.material and s.material.get("garment_source_slot") == slot)
                    ],
                )
            else:
                mask = slots == slot
        elif "faces" in sel:
            indices = np.asarray(sel["faces"], dtype=int)
            if indices.ndim != 1 or (indices < 0).any() or (indices >= len(slots)).any():
                raise ValueError(f"{ob.name}: out-of-range polygon index for {reg['role']}")
            mask = np.zeros(len(slots), dtype=bool)
            mask[indices] = True
        elif "vertex_group" in sel:
            group = ob.vertex_groups.get(sel["vertex_group"])
            if group is None:
                raise ValueError(f"{ob.name}: missing vertex group {sel['vertex_group']}")
            threshold = float(sel.get("min_weight", 0.5))
            eligible = {
                v.index
                for v in mesh.vertices
                if any(g.group == group.index and g.weight >= threshold for g in v.groups)
            }
            mask = np.array([all(v in eligible for v in p.vertices) for p in mesh.polygons], bool)
        else:
            raise ValueError(f"{ob.name}: unknown selector for {reg['role']}: {sel}")
        if not mask.any() and not reg.get("optional"):
            raise ValueError(f"{ob.name}: no faces match region {reg['role']}")
        if (ids[mask] >= 0).any():
            raise ValueError(f"{ob.name}: region {reg['role']} overlaps a previous region")
        ids[mask] = rid
    if fallback is not None:
        ids[ids < 0] = fallback
    return ids


def _mips(tile):
    levels = [tile]
    while min(tile.shape[:2]) > 1:
        dims = (max(1, tile.shape[1] // 2), max(1, tile.shape[0] // 2))
        tile = np.asarray(Image.fromarray(tile).resize(dims, Image.Resampling.BOX))
        levels.append(tile)
    return levels


def _bilinear(tile, xy):
    ysize, xsize = tile.shape[:2]
    # Center-based linear filtering, tiled in both physical directions.
    q = np.column_stack((xy[:, 0] * xsize - 0.5, -xy[:, 1] * ysize - 0.5))
    left = np.floor(q).astype(np.int64)
    w = (q - left).astype(np.float32)
    x, y = left.T
    u, v = w[:, 0, None], w[:, 1, None]
    return (1 - v) * (
        (1 - u) * tile[y % ysize, x % xsize] + u * tile[y % ysize, (x + 1) % xsize]
    ) + v * ((1 - u) * tile[(y + 1) % ysize, x % xsize] + u * tile[(y + 1) % ysize, (x + 1) % xsize])


def _sample(levels, xy, lod):
    lod = np.clip(lod, 0, len(levels) - 1)
    indices = lod.astype(int)
    out = np.empty((len(xy), 3), np.float32)
    for i in np.unique(indices):
        m = indices == i
        a = _bilinear(levels[i], xy[m])
        if i < len(levels) - 1:
            blend = (lod[m] - i)[:, None]
            a += blend * (_bilinear(levels[i + 1], xy[m]) - a)
        out[m] = a
    return out


def _gutter(images, inside, radius):
    """Dilate all channels using the same source pixels, without wrapping the tile."""
    if inside.all():
        return
    known = inside.copy()
    for _ in range(radius):
        old = known.copy()
        for axis in (0, 1):
            for shift in (-1, 1):
                dest = [slice(None)] * 2
                src = dest.copy()
                dest[axis] = slice(1, None) if shift > 0 else slice(None, -1)
                src[axis] = slice(None, -1) if shift > 0 else slice(1, None)
                dest, src = tuple(dest), tuple(src)
                take = ~known[dest] & old[src]
                known[dest][take] = True
                for image in images:
                    image[dest][take] = image[src][take]
        if np.array_equal(old, known):
            break


def _sheen(region, fabric):
    # The authored values describe the fibre lobe; they do not substitute for
    # a fabric's base surface roughness or occupy any of its packed ORM channels.
    result = []
    for key, fallback in (("sheen_weight", 0.16), ("sheen_roughness", 0.6)):
        value = float(region.get(key, fabric.get(key, fallback)))
        if not np.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f"{region['role']}.{key} must be in [0, 1]")
        result.append(value)
    return tuple(result)


def _paint(layout, slot, size, tiles, sheen_values, diagnostics):
    owners, mm, degenerate = layout.slot_atlas(slot, size)
    tri_roles = layout.roles[layout.faces]
    region = np.where(owners >= 0, tri_roles[np.maximum(owners, 0)], -1)
    inside = region >= 0
    if not inside.any():
        raise ValueError(f"slot {slot}: no matched UV texels at {size}px")
    images = {k: np.zeros((size, size, 3), np.uint8) for k in ("BC", "ORM", "N_DX")}
    images["N_DX"][:] = [128, 128, 255]
    images["ORM"][:] = [255, 192, 0]
    unique_regions = np.unique(region[inside])
    settings = {sheen_values[rid] for rid in unique_regions}
    sheen_image = np.zeros((size, size, 3), np.uint8) if len(settings) > 1 else None
    debug = np.zeros((size, size, 3), np.uint8) if diagnostics else None
    grooves, stitches = layout.seam_masks(slot, size)
    # Height differences at construction details are measured in millimetres.
    gy, gx = np.gradient(0.28 * stitches - 0.16 * grooves)
    for rid in unique_regions:
        reg = layout.regions[rid]
        pixel = region == rid
        tri = owners[pixel]
        levels, tile_mm = tiles[rid]
        texsize = np.array(levels["BC"][0].shape[1::-1])
        scale = texsize / tile_mm
        footprint = np.linalg.norm(layout.deriv * scale, axis=2).max(axis=1) / size
        lod = np.log2(np.maximum(1.0, footprint[tri]))
        uv = mm[pixel] / tile_mm
        cloth = {k: _sample(levels[k], uv, lod) for k in images}
        normal = cloth["N_DX"] / 127.5 - 1
        # Fabric normal axes are along the cut cloth. Transform them to the
        # actual UV0 tangent frame, including rotated and mirrored panels.
        axes = layout.rotation[tri]
        x = normal[:, 0] * axes[:, 0, 0] - normal[:, 1] * axes[:, 1, 0]
        y = -normal[:, 0] * axes[:, 0, 1] + normal[:, 1] * axes[:, 1, 1]
        if reg.get("stitch", True) is not False:
            mm_per_pixel = np.maximum(0.001, layout.mm_per_uv[layout.chart[layout.faces[tri]]] / size)
            x -= gx[pixel] / mm_per_pixel
            y -= gy[pixel] / mm_per_pixel
            cloth["ORM"][:, 0] *= 1 - 0.12 * grooves[pixel]
            cloth["ORM"][:, 1] += 3 * grooves[pixel] - 7 * stitches[pixel]
            cloth["BC"] *= 1 + (0.035 * stitches[pixel] - 0.027 * grooves[pixel])[:, None]
        normal[:, :2] = np.column_stack((x, y))
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-8)
        cloth["N_DX"] = (normal + 1) * 127.5
        for key, img in images.items():
            img[pixel] = np.clip(np.rint(cloth[key]), 0, 255).astype(np.uint8)
        if sheen_image is not None:
            weight, roughness = sheen_values[rid]
            sheen_image[pixel] = [round(weight * 255), round(roughness * 255), 0]
        if diagnostics:
            yi, xi = np.nonzero(pixel)
            period = max(4, size // 16)
            # Light/dark checks keep UV orientation and relative scale visible.
            checks = ((xi // period + yi // period) % 2)[:, None]
            grid = (xi % period == 0) | (yi % period == 0)
            color = PALETTE[rid % len(PALETTE)].astype(float)
            diagnostic = np.where(grid[:, None], 245, color * (0.58 + 0.42 * checks)).astype(np.uint8)
            # A small two-color cross at each *physical* tile origin supplements
            # the UV0 checker; it shows grain direction and physical repeats.
            phase = uv - np.floor(uv + 0.5)
            tolerance = np.clip(np.max(abs(layout.deriv[tri]), axis=1) / (size * tile_mm), 0.003, 0.035)
            diagnostic[(abs(phase[:, 0]) < tolerance[:, 0]) & (abs(phase[:, 1]) < 0.15)] = (62, 251, 204)
            diagnostic[(abs(phase[:, 1]) < tolerance[:, 1]) & (abs(phase[:, 0]) < 0.15)] = (
                253,
                103,
                224,
            )
            debug[pixel] = diagnostic
    if sheen_image is not None:
        images["Sheen"] = sheen_image
        sheen_settings = {"mode": "texture", "R": "sheen_weight", "G": "sheen_roughness", "B": "unused"}
    else:
        weight, roughness = next(iter(settings))
        sheen_settings = {"mode": "constant", "weight": weight, "roughness": roughness}
    if diagnostics:
        images["Diagnostic"] = debug
    _gutter(list(images.values()), inside, max(4, min(16, size // 80)))
    # A partial edit inside a slot uses the original shader on its remaining faces.
    if np.any((layout.slot == slot) & (layout.roles < 0)):
        coverage = inside.astype(np.uint8) * 255
        # Extend only into empty texels while respecting unselected polygons.
        _gutter([coverage], owners >= 0, max(4, min(16, size // 80)))
        images["Coverage"] = coverage
    return images, {
        "degenerate_uv_triangles": degenerate,
        "used_pixels": int(inside.sum()),
        "sheen": sheen_settings,
        "region_pixels": {
            r["role"]: int((region == i).sum())
            for i, r in enumerate(layout.regions)
            if np.any(region == i)
        },
    }


def _material(name, original, sources, uv_name, sheen):
    partial = "Coverage" in sources
    if partial and original:
        mat = original.copy()
        mat.name = name
    else:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    connect = mat.node_tree.links.new
    output = next((n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if output is None:
        output = nodes.new("ShaderNodeOutputMaterial")
    old_surface = (
        output.inputs["Surface"].links[0].from_socket if output.inputs["Surface"].links else None
    )
    if partial and original and not original.use_nodes and old_surface:
        old_bs = old_surface.node
        if old_bs.type == "BSDF_PRINCIPLED":
            old_bs.inputs["Base Color"].default_value = original.diffuse_color
            old_bs.inputs["Alpha"].default_value = original.diffuse_color[3]
            old_bs.inputs["Roughness"].default_value = original.roughness
            old_bs.inputs["Metallic"].default_value = original.metallic
    bs = nodes.new("ShaderNodeBsdfPrincipled") if partial else nodes.get("Principled BSDF")
    if bs is None:
        bs = nodes.new("ShaderNodeBsdfPrincipled")
    bs.label = "Garment fabric"
    bs.inputs["Specular IOR Level"].default_value = 0.28
    uv = nodes.new("ShaderNodeUVMap")
    uv.uv_map = uv_name
    uv.location = (-900, 80)
    maps = {}
    for j, (key, p) in enumerate(sources.items()):
        img = bpy.data.images.load(str(p.resolve()), check_existing=False)
        img.colorspace_settings.name = "sRGB" if key in ("BC", "Diagnostic") else "Non-Color"
        img.pack()
        n = nodes.new("ShaderNodeTexImage")
        n.image = img
        n.label = key
        n.location = (-690, 450 - j * 220)
        connect(uv.outputs["UV"], n.inputs["Vector"])
        maps[key] = n
    base = maps["BC"].outputs["Color"]
    if "Diagnostic" in maps:
        switch = nodes.new("ShaderNodeMixRGB")
        switch.label = "UV / region diagnostic (0 = fabric, 1 = test)"
        switch.location = (-300, 470)
        switch.inputs[0].default_value = 0
        connect(base, switch.inputs[1])
        connect(maps["Diagnostic"].outputs["Color"], switch.inputs[2])
        base = switch.outputs[0]
    connect(base, bs.inputs["Base Color"])
    orm = nodes.new("ShaderNodeSeparateColor")
    orm.location = (-410, 170)
    connect(maps["ORM"].outputs["Color"], orm.inputs[0])
    connect(orm.outputs["Green"], bs.inputs["Roughness"])
    connect(orm.outputs["Blue"], bs.inputs["Metallic"])
    weight_input = bs.inputs.get("Sheen Weight")
    rough_input = bs.inputs.get("Sheen Roughness")
    if "Sheen" in maps:
        channels = nodes.new("ShaderNodeSeparateColor")
        channels.label = "Fibre sheen: weight / roughness"
        channels.location = (-395, -470)
        connect(maps["Sheen"].outputs["Color"], channels.inputs[0])
        if weight_input is not None:
            connect(channels.outputs["Red"], weight_input)
        if rough_input is not None:
            connect(channels.outputs["Green"], rough_input)
    else:
        if weight_input is not None:
            weight_input.default_value = sheen["weight"]
        if rough_input is not None:
            rough_input.default_value = sheen["roughness"]
    separate = nodes.new("ShaderNodeSeparateColor")
    separate.location = (-400, -100)
    flip = nodes.new("ShaderNodeMath")
    flip.operation = "SUBTRACT"
    flip.inputs[0].default_value = 1
    flip.location = (-205, -280)
    merge = nodes.new("ShaderNodeCombineColor")
    merge.label = "DirectX → Blender"
    merge.location = (-20, -130)
    nm = nodes.new("ShaderNodeNormalMap")
    nm.uv_map = uv_name
    nm.location = (170, -130)
    connect(maps["N_DX"].outputs["Color"], separate.inputs[0])
    connect(separate.outputs["Green"], flip.inputs[1])
    for output_socket, input_socket in [
        (separate.outputs["Red"], merge.inputs["Red"]),
        (flip.outputs[0], merge.inputs["Green"]),
        (separate.outputs["Blue"], merge.inputs["Blue"]),
    ]:
        connect(output_socket, input_socket)
    connect(merge.outputs[0], nm.inputs["Color"])
    connect(nm.outputs[0], bs.inputs["Normal"])
    bs.location = (420, 190)
    shader = bs.outputs[0]
    if partial and old_surface:
        mix = nodes.new("ShaderNodeMixShader")
        mix.label = "Selected clothing panels"
        connect(maps["Coverage"].outputs["Color"], mix.inputs[0])
        connect(old_surface, mix.inputs[1])
        connect(shader, mix.inputs[2])
        shader = mix.outputs[0]
    connect(shader, output.inputs["Surface"])
    output.location = (760, 190)
    nodes.active = maps["BC"]
    return mat


def bake_garment(ob, spec, out_dir, size=1024, diagnostics=False, source_maps=None):
    """Produce per-slot packed UE4 textures on the existing UV; all reports are portable."""
    if size < 32:
        raise ValueError("Atlas resolution must be at least 32 pixels")
    out_dir = Path(out_dir).resolve()
    dest = out_dir / "textures"
    dest.mkdir(parents=True, exist_ok=True)
    if not ob.material_slots:
        raise ValueError(f"{ob.name}: create at least one clothing material slot before baking")
    uv_name = spec.get("uv_layer", spec.get("uv"))
    if not ob.data.uv_layers:
        raise ValueError(f"{ob.name}: missing UV0")
    uv = ob.data.uv_layers.get(uv_name) if uv_name else ob.data.uv_layers[0]
    if uv is None:
        raise ValueError(f"{ob.name}: missing UV {uv_name!r}")
    uv_name = uv.name
    raw = ob.get("garment_regions", [])
    template_roles = json.loads(raw) if isinstance(raw, str) else list(raw)
    regions = spec["regions"]
    roles = select_faces(ob, spec, template_roles)
    if not (roles >= 0).any():
        raise ValueError(f"{ob.name}: no matching garment faces")
    geom = GarmentUV(ob, roles, regions, uv)
    tiles = {}
    sheen_values = {}
    unique = {}
    for rid in np.unique(roles[roles >= 0]):
        r = regions[rid]
        fabric = r["fabric"]
        scan = (source_maps or {}).get(fabric)
        overrides = r.get("fabric_overrides") or {}
        fabric_config = get_fabric(fabric, overrides)
        sheen_values[rid] = _sheen(r, fabric_config)
        tile_mm = (
            overrides.get("tile_mm")
            or (scan or {}).get("_meta", {}).get("tile_mm")
            or fabric_config["tile_mm"]
        )
        color = r.get("color")
        token = (fabric, json.dumps(color), json.dumps(r.get("fabric_overrides", {})))
        if token not in unique:
            generated = make_region_maps(
                fabric,
                min(1024, max(512, size)),
                color=color,
                source_maps=scan,
                overrides=r.get("fabric_overrides"),
            )
            unique[token] = {k: _mips(v) for k, v in generated.items()}
        tiles[rid] = (unique[token], np.asarray(tile_mm, float))
    slots = sorted(set(geom.slot[roles >= 0]))
    name = bpy.path.clean_name(ob.name)
    if name != ob.name:
        name += "_" + hashlib.sha256(ob.name.encode()).hexdigest()[:8]

    # Single-slot "Coat_s00" and slot zero of multi-slot "Coat" share a stem.
    # Check all suffixes up front, including optional diagnostic and mask maps.
    def portable_name(filename):
        return unicodedata.normalize("NFC", filename).casefold()

    existing = {portable_name(path.name) for path in dest.iterdir()}
    stems = {slot: name if len(ob.material_slots) == 1 else f"{name}_s{slot:02}" for slot in slots}
    for stem in stems.values():
        for key in ("BC", "N_DX", "ORM", "Diagnostic", "Sheen", "Coverage"):
            filename = f"{stem}_{key}.png"
            if portable_name(filename) in existing:
                raise ValueError(
                    f"{ob.name}: texture path collision for {filename}; use distinct garment "
                    "names and an empty output directory"
                )
    result = {
        "uv": uv_name,
        "grain": geom.grain_source,
        "slots": [],
        "regions": {
            regions[rid]["role"]: {
                "fabric": regions[rid]["fabric"],
                "tile_mm": tile_mm.tolist(),
                "grain_deg": float(regions[rid].get("grain_deg", 0)),
                "sheen_weight": sheen_values[rid][0],
                "sheen_roughness": sheen_values[rid][1],
            }
            for rid, (_, tile_mm) in tiles.items()
        },
    }
    changes = []
    for slot in slots:
        images, stats = _paint(geom, slot, size, tiles, sheen_values, diagnostics)
        prefix = stems[slot]
        paths = {k: dest / f"{prefix}_{k}.png" for k in images}
        for key, img in images.items():
            Image.fromarray(img).save(paths[key])
        old = ob.material_slots[slot].material
        material = _material(prefix + "_fabric", old, paths, uv_name, stats["sheen"])
        base_name = old.get("garment_source_slot", old.name) if old else ""
        material["garment_source_slot"] = base_name
        changes.append((int(slot), material, old))
        result["slots"].append(
            {
                "index": int(slot),
                "original_material": old.name if old else None,
                "material": material.name,
                "files": {k: p.relative_to(out_dir).as_posix() for k, p in paths.items()},
                **stats,
            }
        )
    # DATA-linked slots on a shared mesh must not recolor other object instances.
    if ob.data.users > 1 and any(ob.material_slots[i].link == "DATA" for i, _, _ in changes):
        ob.data = ob.data.copy()
    for record, (slot, material, old) in zip(result["slots"], changes):
        ob.material_slots[slot].material = material
        if old and old.users == 0:
            # A dedicated material can retain its exact export name. Shared
            # original materials keep their names and bindings on other objects.
            previous = old.name
            old.name = previous + " (source)"
            material.name = previous
            record["material"] = material.name
    return result
