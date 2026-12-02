"""Blender worker. Called by generate.py in a fresh factory scene."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from panels import Brief, Mesh, bra, samples

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
job = json.loads((out / "recipe.json").read_text(encoding="utf-8"))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "Intimates | fitting study"
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1


def material(role):
    m = bpy.data.materials.new("Fabric | " + role)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    link = m.node_tree.links.new
    bs = nodes.get("Principled BSDF")
    bs.location = (260, 120)
    result = nodes.get("Material Output")
    result.location = (570, 180)
    bs.inputs["Metallic"].default_value = 0
    bs.inputs["Specular IOR Level"].default_value = 0.25
    bs.inputs["Sheen Weight"].default_value = 0.10 if role != "satin" else 0.06
    bs.inputs["Sheen Tint"].default_value = (0.43, 0.36, 0.39, 1)
    if role in ("satin", "ribbon", "bow"):
        anisotropy = bs.inputs.get("Anisotropic IOR Level") or bs.inputs["Anisotropic"]
        anisotropy.default_value = 0.42
        tangent = nodes.new("ShaderNodeTangent")
        tangent.direction_type = "UV_MAP"
        tangent.uv_map = "ClothUV"
        tangent.location = (20, -500)
        link(tangent.outputs["Tangent"], bs.inputs["Tangent"])
    if role == "bow":
        c = job["palette"][2].lstrip("#")

        def lin(v):
            return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

        bs.inputs["Base Color"].default_value = tuple(
            lin(int(c[i : i + 2], 16) / 255) for i in (0, 2, 4)
        ) + (1,)
        bs.inputs["Roughness"].default_value = 0.43
        return m
    uv = nodes.new("ShaderNodeUVMap")
    uv.uv_map = "ClothUV"
    uv.location = (-840, 120)
    entries = {}
    for i, key in enumerate(("BC", "Rough", "N_GL", "Coverage")):
        path = out / "textures" / f"{role}_{key}.png"
        tex = nodes.new("ShaderNodeTexImage")
        tex.label = key
        tex.location = (-590, 350 - 245 * i)
        img = bpy.data.images.load(str(path), check_existing=True)
        img.colorspace_settings.name = "sRGB" if key == "BC" else "Non-Color"
        img.pack()
        rel = "//textures/" + path.name
        img.filepath = rel
        for item in img.packed_files:
            item.filepath = rel
        tex.image = img
        link(uv.outputs["UV"], tex.inputs["Vector"])
        entries[key] = tex
    link(entries["BC"].outputs["Color"], bs.inputs["Base Color"])
    link(entries["Rough"].outputs["Color"], bs.inputs["Roughness"])
    normal = nodes.new("ShaderNodeNormalMap")
    normal.uv_map = "ClothUV"
    normal.location = (0, -120)
    link(entries["N_GL"].outputs["Color"], normal.inputs["Color"])
    link(normal.outputs["Normal"], bs.inputs["Normal"])
    if role in ("net", "lace"):
        link(entries["Coverage"].outputs["Color"], bs.inputs["Alpha"])
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "DITHERED"
    nodes.active = entries["BC"]
    return m


materials = {
    name: material(name) for name in ("lace", "net", "print", "satin", "ribbon", "solid", "bow")
}
holes = []
if job["pieces"] in ("brief", "set"):
    holes = Brief(job, materials).make()
if job["pieces"] in ("bra", "set"):
    bra(job, materials)
pieces = [o for o in scene.objects if o.type == "MESH"]
for o in pieces:
    if not o.data.polygons or o.data.validate(verbose=False):
        raise ValueError(f"Invalid clothing mesh {o.name}")
    o["pattern"] = job["style"]


def study_backing():
    """Removable neutral cloth cards keep the opposite panel out of transparency studies."""
    collection = bpy.data.collections.new("STUDIO | Neutral backing")
    scene.collection.children.link(collection)
    matte = bpy.data.materials.new("Studio | Biscuit display cloth")
    matte.use_nodes = True
    shader = matte.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (0.49, 0.39, 0.30, 1)
    shader.inputs["Roughness"].default_value = 0.92

    def move_to_studio(obj):
        for previous in list(obj.users_collection):
            previous.objects.unlink(obj)
        collection.objects.link(obj)

    if job["pieces"] in ("brief", "set"):
        form = Brief(job, materials)
        for back in (False, True):
            chart = Mesh()
            for j, v in enumerate(samples(0.008, 0.994, 28)):
                for i, u in enumerate(samples(-1, 1, 88)):
                    p = form.surface(back, u, v)
                    p.x *= 0.981
                    p.y *= 0.979
                    chart.point(p, (u, v))
                    if i and j:
                        k = j * 89 + i
                        chart.face([k - 90, k - 89, k, k - 1], "display", back)
            label = "Back" if back else "Front"
            move_to_studio(chart.finish("Display cloth." + label, {"display": matte}))
    for cup in (o for o in pieces if o.name.startswith("Bra.Cup.")):
        prop = cup.copy()
        prop.data = cup.data.copy()
        prop.name = "Display cloth." + cup.name
        prop.data.materials.clear()
        prop.data.materials.append(matte)
        prop.location.y += 0.0025
        collection.objects.link(prop)
    collection.hide_viewport = True
    collection.hide_render = True
    return collection


backing = study_backing() if job["preview"] else None


def empty_obj(name, data):
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    return ob


def point(ob, p):
    ob.rotation_euler = (Vector(p) - ob.location).to_track_quat("-Z", "Y").to_euler()


world = bpy.data.worlds.new("Neutral textile studio")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.78, 0.79, 0.81, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.34
scene.world = world
area_specs = [
    ("Window key", (-0.60, -0.77, 0.49), 45, (0.56, 0.74), (1, 0.95, 0.90)),
    ("Soft fill", (0.7, -0.70, 0.11), 12, (0.68, 0.62), (0.87, 0.93, 1)),
    ("Edge light", (0.38, 0.34, 0.46), 29, (0.24, 0.6), (1, 0.92, 0.84)),
]
lights = []
for name, vec, power, size, color in area_specs:
    data = bpy.data.lights.new(name, "AREA")
    data.shape = "RECTANGLE"
    data.energy = power
    data.size, data.size_y = size
    data.color = color
    lights.append(empty_obj(name, data))
camdata = bpy.data.cameras.new("Garment camera")
camdata.type = "ORTHO"
camdata.clip_start = 0.01
camera = empty_obj("Garment camera", camdata)
scene.camera = camera
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 44
scene.cycles.use_denoising = False
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.017
scene.cycles.max_bounces = 5
scene.cycles.transparent_max_bounces = 12
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.resolution_percentage = 100
scale = max(job["hip_mm"] / 960, job["bust_mm"] / 880)


def aim(view):
    side = 1 if view == "back" else -1
    what = job["pieces"]
    if view == "detail":
        side = (
            1
            if job["design"]["back"] in ("window", "cross-window", "tie", "narrow")
            and what != "bra"
            else -1
        )
        p = Vector((0.025 * scale, 0.12 * scale * side, 0.908 if what != "bra" else 1.233))
        width, height = 920, 640
        span = 0.235 * scale
    else:
        p = Vector((0, 0, {"set": 1.06, "brief": 0.862, "bra": 1.25}[what]))
        width, height = (716, 820) if what == "set" else (860, 630)
        span = max(0.81, 0.49 * scale) if what == "set" else max(0.435 * scale, 0.345)
    camera.location = p + Vector((0.14, side * 1.75, 0.068))
    point(camera, p)
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    camdata.ortho_scale = span
    for light, (_, offset, *_) in zip(lights, area_specs):
        x, y, z = offset
        light.location = p + Vector((x, -side * y, z))
        point(light, p)


aim("front")
scene.render.filepath = "//front.png"
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_perspective = "CAMERA"
        area.spaces.active.shading.color_type = "TEXTURE"
        area.spaces.active.overlay.show_overlays = False
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out / "intimates.blend"), relative_remap=False)
info = {
    "blender": bpy.app.version_string,
    "basis": job["basis"],
    "mesh_objects": len(pieces),
    "windows": holes,
    "geometry": [
        {
            "object": o.name,
            "vertices": len(o.data.vertices),
            "faces": len(o.data.polygons),
            "materials": [s.material.name for s in o.material_slots],
        }
        for o in pieces
    ],
    "units": "metres",
    "rigged": False,
    "cooked": False,
    "views": [],
}
if job["preview"]:
    backing.hide_render = False
    for view in ("front", "back", "detail"):
        aim(view)
        scene.render.filepath = str(out / (view + ".png"))
        bpy.ops.render.render(write_still=True)
        info["views"].append(view + ".png")
(out / "mesh-report.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
