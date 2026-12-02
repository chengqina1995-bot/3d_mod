"""Fit a garment draft against a rest-pose surface and verify a garment-only FBX."""
from fnmatch import fnmatchcase
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def load_profile(profile):
    if isinstance(profile, dict):
        return profile
    path = Path(profile or "blender")
    if not path.is_file():
        path = Path(__file__).resolve().parents[1] / "profiles" / (path.name + ".json")
    return json.loads(path.read_text(encoding="utf-8"))


def meshes(objects):
    return list(objects.values() if isinstance(objects, dict) else objects)


def _load_body(path, options, before):
    requested = list((options.get("pose_checks") or {}).get("actions", {}))
    actions = {}
    if path.suffix.lower() == ".blend":
        with bpy.data.libraries.load(str(path), link=False) as (source, target):
            names = [options[k] for k in ("body_object", "armature_object") if options.get(k)]
            missing = set(names) - set(source.objects)
            if missing:
                raise ValueError(f"Body .blend lacks named object(s): {sorted(missing)}")
            target.objects = list(names) if options.get("body_object") else list(source.objects)
            action_names = [name for name in requested if name in source.actions]
            target.actions = list(action_names)
        actions = dict(zip(action_names, target.actions))
        by_name = dict(zip(names, target.objects)) if options.get("body_object") else {}
    elif path.suffix.lower() == ".fbx":
        existing_actions = set(bpy.data.actions)
        bpy.ops.import_scene.fbx(filepath=str(path), use_anim=bool(requested))
        actions = {a.name: a for a in set(bpy.data.actions) - existing_actions if a.name in requested}
        by_name = {}
    else:
        raise ValueError("Supply the extracted rest-pose .blend or .fbx file.")
    new = set(bpy.data.objects) - before
    candidates = [o for o in new if o.type == "MESH"]
    body = by_name.get(options.get("body_object"))
    if body is None and options.get("body_object"):
        body = next((o for o in candidates if o.name == options["body_object"]), None)
    if body is None and not options.get("body_object") and len(candidates) == 1:
        body = candidates[0]
    if body is None or body.type != "MESH":
        raise ValueError(f"Identify fit.body_object; source meshes: {sorted(o.name for o in candidates)}")
    rig = body.find_armature()
    named = options.get("armature_object")
    if named and (rig is None or rig != by_name.get(named, bpy.data.objects.get(named))):
        raise ValueError(f"fit.armature_object {named!r} must be the donor mesh's bound rig.")
    for ob in [body, rig]:
        if ob and ob.name not in bpy.context.scene.objects:
            bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    return body, rig, actions


def _weights(point, triangle, points, groups, limit):
    ia, ib, ic = triangle
    a = points[ia]
    ab, ac, ap = points[ib] - a, points[ic] - a, point - a
    aa, cc, cross = ab.length_squared, ac.length_squared, ab.dot(ac)
    det = aa * cc - cross * cross
    if det <= 1e-22:
        raise ValueError("Degenerate donor face")
    b = (cc * ap.dot(ab) - cross * ap.dot(ac)) / det
    c = (aa * ap.dot(ac) - cross * ap.dot(ab)) / det
    accum = {}
    for i, fraction in zip(triangle, (1 - b - c, b, c)):
        for name, w in groups[i]:
            accum[name] = accum.get(name, 0.0) + max(0.0, fraction) * w
    top = sorted(((n, w) for n, w in accum.items() if w > 1e-9),
                 key=lambda p: (-p[1], p[0]))[:limit]
    if not top:
        raise ValueError("Nearest donor triangle has no usable bone weights")
    total = sum(w for _, w in top)
    return [(n, w / total) for n, w in top]


def _blend_seams(ob, vertices, world, radius, limit):
    """Blend a compact rest-space patch to suppress abrupt weight steps at seams.
    The lookup uses original positions so opposing folds that meet only after
    projection do not suddenly share a donor bone."""
    coords = [world @ v.co for v in ob.data.vertices]
    patch = KDTree(len(coords))
    for i, pos in enumerate(coords):
        patch.insert(pos, i)
    patch.balance()
    weights = [dict(w) for _, w in vertices]
    for i, pos in enumerate(coords):
        merged = {}
        for _, j, d in patch.find_range(pos, radius):
            influence = (1.0 - (d/radius)**2)**2
            for name, weight in weights[j].items():
                merged[name] = merged.get(name, 0.0) + influence*weight
        top = sorted(merged.items(), key=lambda t: (-t[1],t[0]))[:limit]
        total = sum(weight for _, weight in top)
        vertices[i] = (vertices[i][0], [(name,w/total) for name,w in top])


def _leg_alignment(recipe, landmarks, rig, matrix):
    """Align flat-foot draft ankle, knee and foot direction to each target
    rest leg before querying surface triangles. Keep the waist at draft height."""
    from garment_templates import leg_radii, measure
    m = measure(recipe)
    ankle = .095*m["inseam"]
    knee = .575*m["inseam"]
    fade = 1.09*m["inseam"]
    rest = {}
    for side, key in ((1, "left"), (-1, "right")):
        names = landmarks[key]
        if not rig or any(n not in rig.data.bones for n in names):
            raise ValueError(f"Cannot align leg; expected donor foot, toe and calf bones: {names}")
        target_ankle, target_toe, target_knee = [rig.matrix_world @ rig.data.bones[n].head_local for n in names]
        def centre(z):
            cx, _, _, cy = leg_radii(m, z)
            return matrix @ (Vector((side*cx,cy,z))*.001)
        start = centre(ankle)
        toe = matrix @ (Vector((side*leg_radii(m, ankle)[0], -.55*m["foot_length"], .10*m["foot_length"]))*.001)
        forward = toe-start
        target = target_toe-target_ankle
        rot = forward.rotation_difference(target)
        rest[side] = (start, target_ankle, (target_knee-centre(knee)), rot, target.length/forward.length)
    inv = matrix.inverted()
    def align(pos):
        local = inv@pos
        z = local.z*1000
        start, end, knee_shift, rot, scale = rest[1 if local.x>=0 else -1]
        if z >= fade:
            return pos
        root_shift = end-start
        t = max(0., min(1., (z-ankle)/(knee-ankle)))
        delta = root_shift.lerp(knee_shift, t)
        if z > knee:
            delta *= max(0., 1-(z-knee)/(fade-knee))
        foot = 1-max(0., min(1., (z-ankle*.75)/(ankle*.65)))
        if foot:
            posed = end + rot@(pos-start)*scale
            return (pos+delta).lerp(posed, foot)
        return pos + delta
    return align


def _measure(options, key, default, *, positive=False):
    v = float(options.get(key, default))
    if not math.isfinite(v) or v < 0 or (positive and v == 0):
        raise ValueError(f"Invalid fit.{key}: {v}")
    return v


def fit_to_body(objects, recipe, body_file, profile=None, on_bound=None):
    """Fit unrigged drafts, preserving their topology and loose-panel silhouettes.

    Donor coordinates are in Blender metres; matrix scale/rotation/offset apply
    to the draft before fitting. The loaded donor mesh is removed from the scene.
    """
    objects = meshes(objects)
    if not objects or any(o.type != "MESH" for o in objects):
        raise ValueError("Fit expects at least one mesh")
    if any(o.data.shape_keys or o.find_armature() for o in objects):
        raise ValueError("Fit starts from unrigged templates. Use refabric on an already bound garment.")
    p = load_profile(profile or recipe.get("profile"))
    opts = {**p["fit"], **recipe.get("fit", {})}
    names = {o.name for o in objects}
    pieces = opts.get("pieces", {})
    templates = {g["name"]: g["template"] for g in recipe.get("garments", []) if "template" in g}
    if set(pieces) - names:
        raise ValueError(f"Unknown fit.pieces: {sorted(set(pieces) - names)}")
    scale = _measure(opts, "scale", 1, positive=True)
    rot = math.radians(float(opts.get("rotation_z_deg", 0)))
    offset = Vector(opts.get("offset_mm", (0, 0, 0))) * 0.001
    if not all(math.isfinite(v) for v in (rot, *offset)):
        raise ValueError("Expected finite rotation_z_deg and offset_mm")
    matrix = Matrix.Translation(offset) @ Matrix.Rotation(rot, 4, 'Z') @ Matrix.Scale(scale, 4)
    limit = opts.get("max_influences", 4)
    if not isinstance(limit, int) or not 1 <= limit <= 8:
        raise ValueError("fit.max_influences must be an integer from 1 to 8")
    before = set(bpy.data.objects)
    keep = None
    donor_objects = None
    try:
        donor, rig, actions = _load_body(Path(body_file).resolve(strict=True), opts, before)
        donor_objects = set(bpy.data.objects) - before
        me = donor.data
        me.calc_loop_triangles()
        points = [donor.matrix_world @ v.co for v in me.vertices]
        selected = opts.get("donor_materials")
        slot_names = [s.name for s in donor.material_slots]
        if selected and set(selected) - set(slot_names):
            raise ValueError(f"Unknown fit.donor_materials: {sorted(set(selected)-set(slot_names))}")
        allowed = {i for i, name in enumerate(slot_names) if name in (selected or slot_names)}
        groups = None
        if rig:
            deform = {b.name for b in rig.data.bones if b.use_deform}
            by_index = {g.index: g.name for g in donor.vertex_groups if g.name in deform}
            groups = [[(by_index[g.group], g.weight) for g in v.groups
                       if g.group in by_index and g.weight > 1e-8] for v in me.vertices]
        faces = [tuple(t.vertices) for t in me.loop_triangles
                 if t.area > 1e-14 and (not selected or t.material_index in allowed)
                 and (groups is None or all(groups[i] for i in t.vertices))]
        if not faces:
            raise ValueError("Donor has no usable triangles in the requested surface and bone groups")
        collision_tree = BVHTree.FromPolygons(points, faces, all_triangles=True)
        surface_sets = {}
        planned, reports = [], {}
        for ob in objects:
            template = opts.get("templates", {}).get(templates.get(ob.name), {})
            cfg = {**opts, **template, **pieces.get(ob.name, {})}
            excluded = tuple(cfg.get("exclude_bone_patterns", [])) if rig else ()
            if excluded not in surface_sets:
                if excluded:
                    blocked = {name for name in deform if any(fnmatchcase(name, pattern) for pattern in excluded)}
                    usable = [sum(w for name, w in v if name in blocked) < .25 for v in groups]
                    source_faces = [face for face in faces if all(usable[i] for i in face)]
                else:
                    source_faces = faces
                if not source_faces:
                    raise ValueError(f"Surface bone filters removed every face for {ob.name}")
                usable_groups = ([[(n, w) for n, w in row if n not in blocked] for row in groups]
                                 if excluded else groups)
                weight_tree = BVHTree.FromPolygons(points, source_faces, all_triangles=True) if excluded else collision_tree
                surface_sets[excluded] = (weight_tree, source_faces, usable_groups)
            weight_tree, source_faces, usable_groups = surface_sets[excluded]
            tree = collision_tree
            gap = _measure(cfg, "clearance_mm", 2.5) / 1000
            cap = _measure(cfg, "max_shift_mm", 38) / 1000
            radius = _measure(cfg, "max_reference_distance_mm", 350, positive=True) / 1000
            mode = cfg.get("mode", "clearance")
            if mode not in ("conform", "clearance"):
                raise ValueError("fit.mode must be clearance or conform")
            if not ob.data.vertices:
                raise ValueError(f"Garment {ob.name!r} is empty")
            world = matrix @ ob.matrix_world
            inverse = world.inverted()
            align_leg = _leg_alignment(recipe, cfg["leg_landmarks"], rig, matrix) if cfg.get("leg_landmarks") else None
            side_tokens = cfg.get("leg_side_tokens")
            side_trees = {}
            if side_tokens and rig:
                from garment_templates import measure
                inseam = measure(recipe)["inseam"] / 1000
                for sign, opposite in ((1, side_tokens["right"]), (-1, side_tokens["left"])):
                    allowed_side = [sum(w for name,w in row if opposite in name) < .20 for row in usable_groups]
                    parts = [f for f in source_faces if all(allowed_side[j] for j in f)]
                    if not parts:
                        raise ValueError(f"No ipsilateral donor faces for {ob.name}")
                    side_trees[sign] = (BVHTree.FromPolygons(points, parts, all_triangles=True), parts, opposite)
            vertices = []
            peak = 0
            clipped = 0
            for vert in ob.data.vertices:
                pos = world @ vert.co
                if align_leg:
                    pos = align_leg(pos)
                pt, normal, idx, distance = tree.find_nearest(pos)
                if distance > radius:
                    raise ValueError(f"{ob.name} vertex {vert.index} is {distance*1000:.1f} mm from donor; check scale, axes, pose and donor sections")
                # Around folds and seams the nearest face can change after a
                # displacement. Re-query the actual surface, bound the total
                # change, and retain the best candidate when two shells compete.
                current = pos.copy()
                best = (float('inf'), current.copy(), pt.copy(), idx)
                capped = False
                for attempt in range(6):
                    delta = gap - (current - pt).dot(normal)
                    if mode == "clearance":
                        delta = max(0.0, delta)
                    if abs(delta) < best[0]:
                        best = (abs(delta), current.copy(), pt.copy(), idx)
                    if abs(delta) < .00005 or attempt == 5:
                        break
                    move = current + normal * delta - pos
                    if move.length > cap:
                        capped = True
                        move = move.normalized() * cap
                    candidate = pos + move
                    if (candidate-current).length < 1e-7:
                        break
                    current = candidate
                    pt, normal, idx, _ = tree.find_nearest(current)
                _, final, anchor, face_index = best
                clipped += int(capped)
                peak = max(peak, (final-pos).length)
                if rig:
                    if weight_tree is not tree:
                        anchor, _, face_index, _ = weight_tree.find_nearest(final)
                    weights = _weights(anchor, source_faces[face_index], points, usable_groups, limit)
                    if side_trees:
                        native = ob.matrix_world @ vert.co
                        strength = max(0., min(1., (1.12-native.z/inseam)/.16))
                        if strength:
                            side_tree, side_faces, opposite = side_trees[1 if native.x >= 0 else -1]
                            side_pt, _, side_ix, _ = side_tree.find_nearest(final)
                            ipsilateral = _weights(side_pt, side_faces[side_ix], points, usable_groups, limit)
                            mix = {n:w*(1-strength) for n,w in weights}
                            for n,w in ipsilateral:
                                if opposite not in n:
                                    mix[n] = mix.get(n,0.)+strength*w
                            top = sorted(((n,w) for n,w in mix.items() if w>1e-8), key=lambda t:-t[1])[:limit]
                            total = sum(w for _,w in top)
                            if total: weights = [(n,w/total) for n,w in top]
                else:
                    weights = []
                vertices.append((inverse @ final, weights))
            radius_mm = _measure(cfg, "weight_blend_radius_mm", 0)
            if rig and radius_mm:
                _blend_seams(ob, vertices, world, radius_mm/1000, limit)
            planned.append((ob, world, vertices))
            reports[ob.name] = {"vertices": len(vertices), "mode": mode, "max_displacement_mm": round(peak*1000, 3),
                                "limited_vertices": clipped, "clearance_mm": 1000*gap}
        if rig:
            keep_matrix = rig.matrix_world.copy()
            rig.parent = None
            rig.matrix_world = keep_matrix
            rig.animation_data_clear()
            for bone in rig.pose.bones:
                bone.matrix_basis = Matrix.Identity(4)
            rig.data.pose_position = 'POSE'
            rig.hide_render = True
        for ob, world, vertices in planned:
            if ob.data.users > 1:
                ob.data = ob.data.copy()
            if rig:
                ob.parent = rig
            ob.matrix_world = world
            if rig:
                for group in list(ob.vertex_groups):
                    if group.name in deform:
                        ob.vertex_groups.remove(group)
            group_cache = {}
            for i, (co, weight_list) in enumerate(vertices):
                ob.data.vertices[i].co = co
                for name, w in weight_list:
                    if name not in group_cache:
                        group_cache[name] = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
                    group_cache[name].add([i], w, 'REPLACE')
            if rig:
                mod = ob.modifiers.new("Target skeleton", 'ARMATURE')
                mod.object = rig
            ob.data.update()
        bpy.context.view_layer.update()
        if on_bound is not None:
            on_bound()
        pose_checks = _sample_poses(objects, donor, rig, opts.get("pose_checks", {}), selected, actions)
        keep = rig
        return {"body": donor.name, "rig": rig.name if rig else None, "source": Path(body_file).name,
                "profile": p["id"], "donor_triangles": len(faces), "garments": reports, "pose_checks": pose_checks}
    finally:
        for ob in donor_objects if donor_objects is not None else (set(bpy.data.objects) - before):
            if ob != keep:
                bpy.data.objects.remove(ob, do_unlink=True)
        bpy.context.view_layer.update()


def _sample_poses(garments, donor, rig, config, material_filter, actions):
    """X/Y/Z axes in bone probes are donor-world axes, expressed at rest."""
    samples = int(config.get("samples_per_mesh", 300))
    if samples < 1:
        raise ValueError("pose_checks.samples_per_mesh must be positive")
    scene = bpy.context.scene
    view = bpy.context.view_layer
    frame, subframe = scene.frame_current, scene.frame_subframe
    ref_edges = {}
    results = {}

    def measure():
        view.update()
        graph = bpy.context.evaluated_depsgraph_get()
        target = donor.evaluated_get(graph)
        dm = target.data
        dm.calc_loop_triangles()
        slots = {i for i, slot in enumerate(target.material_slots)
                 if not material_filter or slot.name in material_filter}
        triangles = [t for t in dm.loop_triangles
                     if t.area > 1e-14 and (not material_filter or t.material_index in slots)]
        faces = [t.vertices[:] for t in triangles]
        positions = [target.matrix_world @ v.co for v in dm.vertices]
        tree = BVHTree.FromPolygons(positions, faces, all_triangles=True)
        output = {}
        for ob in garments:
            evaluated = ob.evaluated_get(graph)
            mesh = evaluated.data
            world = evaluated.matrix_world
            n = len(mesh.vertices)
            sample_count = min(n, samples)
            gaps = []
            deepest_index = None
            deepest_gap = float("inf")
            deepest_slot = None
            for j in range(sample_count):
                pos = world @ mesh.vertices[j*n//sample_count].co
                hit, normal, face, _ = tree.find_nearest(pos)
                signed_gap = 1000 * (pos-hit).dot(normal)
                gaps.append(signed_gap)
                if signed_gap < deepest_gap:
                    deepest_index, deepest_gap = j*n//sample_count, signed_gap
                    slot = triangles[face].material_index
                    deepest_slot = target.material_slots[slot].name if slot < len(target.material_slots) else None
            edges = mesh.edges
            lengths = []
            for j in range(min(len(edges), samples)):
                ia, ib = edges[j*len(edges)//min(len(edges), samples)].vertices
                lengths.append((world.to_3x3() @ (mesh.vertices[ia].co-mesh.vertices[ib].co)).length)
            reference = ref_edges.setdefault(ob.name, lengths)
            if len(reference) != len(lengths):
                raise ValueError(f"Pose changed sampled topology of {ob.name}")
            ratios = [l/r for l, r in zip(lengths, reference) if r>1e-8]
            output[ob.name] = {"vertices_sampled": sample_count, "min_signed_clearance_mm": round(min(gaps),3),
                               "samples_below_minus_2mm": sum(g < -2 for g in gaps),
                               "deepest_vertex": deepest_index, "nearest_donor_material": deepest_slot,
                               "p95_sampled_edge_ratio": round(sorted(ratios)[int(.95*(len(ratios)-1))],4) if ratios else 1.,
                               "max_sampled_edge_ratio": round(max(ratios, default=1.),4)}
        return output

    results["rest"] = measure()
    unavailable = []
    if not rig:
        return {"samples": results, "status": "static donor; no bound armature"}
    animation = rig.animation_data_create()
    try:
        for name, rotations in config.get("bone_poses", {}).items():
            if any(item["bone"] not in rig.pose.bones for item in rotations):
                unavailable.append(name)
                continue
            basis = {}
            try:
                for item in rotations:
                    bone = rig.pose.bones[item["bone"]]
                    basis[bone.name] = bone.matrix_basis.copy()
                    rest = rig.matrix_world @ bone.bone.matrix_local
                    axis = rest.to_3x3().inverted() @ Vector(item["axis"])
                    angle = math.radians(float(item["degrees"]))
                    if axis.length < 1e-8 or not math.isfinite(angle):
                        raise ValueError(f"Invalid pose rotation {name}")
                    bone.matrix_basis = basis[bone.name] @ Quaternion(axis.normalized(), angle).to_matrix().to_4x4()
                results[name] = measure()
            finally:
                for bname, mat in basis.items():
                    rig.pose.bones[bname].matrix_basis = mat
        for name, frames in config.get("actions", {}).items():
            if name not in actions:
                unavailable.append(name)
                continue
            animation.action = actions[name]
            for f in frames:
                scene.frame_set(int(f))
                results[f"{name}@{int(f)}"] = measure()
            animation.action = None
            for bone in rig.pose.bones:
                bone.matrix_basis = Matrix.Identity(4)
    finally:
        rig.animation_data_clear()
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
        scene.frame_set(frame, subframe=subframe)
        view.update()
    return {"samples": results, "unavailable": unavailable, "method": "rest/pose nearest-surface samples and edge strain"}

def _describe_mesh(ob):
    me = ob.data
    me.calc_loop_triangles()
    verts = [ob.matrix_world @ v.co for v in me.vertices]
    rig = ob.find_armature()
    bones = {b.name for b in rig.data.bones} if rig else set()
    indices = {g.index: g.name for g in ob.vertex_groups if g.name in bones}
    totals = {}
    unweighted = 0
    peak = 0
    sum_error = 0
    per_vertex = []
    for v in me.vertices:
        weights = [(indices[g.group], g.weight) for g in v.groups
                   if g.group in indices and g.weight > 1e-7]
        for n, w in weights:
            totals[n] = totals.get(n, 0.0) + w
        if weights:
            sum_error = max(sum_error, abs(sum(w for _, w in weights) - 1))
        if not weights:
            unweighted += 1
        peak = max(peak, len(weights))
        if rig:
            per_vertex.append(dict(weights))
    morphs = {}
    if me.shape_keys:
        for key in me.shape_keys.key_blocks:
            if key != me.shape_keys.reference_key:
                morphs[key.name] = [tuple(ob.matrix_world.to_3x3() @ (value.co-base.co))
                                    for value, base in zip(key.data, key.relative_key.data)]
    return {
        "morphs": morphs, "vertices": len(verts), "triangles": len(me.loop_triangles),
        "uv_layers": [u.name for u in me.uv_layers],
        "slots": [s.name for s in ob.material_slots],
        "armature": rig.name if rig else None,
        "bounds_m": [fn(p[i] for p in verts) for fn in (min, max) for i in range(3)],
        "max_influences": peak, "unweighted_vertices": unweighted if rig else None,
        "max_weight_sum_error": sum_error, "bone_weight_totals": totals,
        "vertex_weights": per_vertex
    }


def _describe(objects):
    return {"meshes": {o.name: _describe_mesh(o) for o in objects if o.type == 'MESH'},
            "skeletons": {o.name: {b.name: b.parent.name if b.parent else None
                                    for b in o.data.bones} for o in objects if o.type == 'ARMATURE'}}


def _check_roundtrip(expected, actual):
    if set(expected["meshes"]) != set(actual["meshes"]) or expected["skeletons"] != actual["skeletons"]:
        raise ValueError("FBX round-trip changed the exported mesh set or bone hierarchy")
    checks = {}
    for name, ref in expected["meshes"].items():
        got = actual["meshes"][name]
        for k in ("vertices", "triangles", "uv_layers", "slots", "armature", "unweighted_vertices", "max_influences"):
            if ref[k] != got[k]:
                raise ValueError(f"FBX round-trip {name}.{k}: expected {ref[k]}, got {got[k]}")
        bounds_delta = 1000 * max(abs(a-b) for a, b in zip(ref["bounds_m"], got["bounds_m"]))
        totals = got["bone_weight_totals"]
        src_totals = ref["bone_weight_totals"]
        if (bounds_delta > .2 or set(totals) != set(src_totals) or
                any(abs(totals[k] - src_totals[k]) > max(.001, src_totals[k]*1e-5) for k in totals)):
            raise ValueError(f"FBX round-trip changed {name} bounds or skinning weights")
        checks[name] = {k: got[k] for k in ("vertices", "triangles", "uv_layers", "slots", "armature",
                                             "unweighted_vertices", "max_influences", "max_weight_sum_error")}
        if ref["morphs"].keys() != got["morphs"].keys():
            raise ValueError(f"FBX round-trip changed {name} shape keys")
        morph_deltas = {}
        for key, values in ref["morphs"].items():
            after = got["morphs"][key]
            delta = 1000 * max((Vector(a)-Vector(b)).length for a,b in zip(values, after))
            if delta > .05:
                raise ValueError(f"FBX round-trip changed {name}.{key} by {delta:.3f} mm")
            morph_deltas[key] = round(delta, 6)
        checks[name]["morph_roundtrip_error_mm"] = morph_deltas
        checks[name]["max_bounds_delta_mm"] = round(bounds_delta, 6)
        weight_delta = 0.0
        for before, after in zip(ref["vertex_weights"], got["vertex_weights"]):
            for bone in before.keys() | after.keys():
                weight_delta = max(weight_delta, abs(before.get(bone, 0.0) - after.get(bone, 0.0)))
        if weight_delta > 1e-5:
            raise ValueError(f"FBX round-trip changed {name} vertex weights by {weight_delta:.6f}")
        checks[name]["max_vertex_weight_delta"] = weight_delta
    return checks


def export_garments(objects, outdir, profile=None, rig=None):
    """Export only requested garments and their actual armatures. Read the FBX
    back in a clean Blender process before publishing it into the output directory."""
    garments = meshes(objects)
    if not garments or any(o.type != 'MESH' or not o.data.vertices for o in garments):
        raise ValueError("FBX export needs non-empty garment meshes")
    cfg = load_profile(profile)
    rigs = {o.find_armature() for o in garments} - {None}
    if rig:
        selected_rig = bpy.data.objects.get(rig) if isinstance(rig, str) else rig
        if selected_rig not in rigs:
            raise ValueError(f"Requested skeleton {rig} is not bound to the exported garments")
    exported = garments + sorted(rigs, key=lambda ob: ob.name)
    outdir = Path(outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    origin_scene = bpy.context.scene
    temp_scene = bpy.data.scenes.new("Garment export")
    temp_scene.unit_settings.system = 'METRIC'
    temp_scene.unit_settings.scale_length = 1
    hidden = {o: o.hide_viewport for o in exported}
    pose = {r: r.data.pose_position for r in rigs}
    window = bpy.context.window
    try:
        for ob in exported:
            temp_scene.collection.objects.link(ob)
            ob.hide_viewport = False
        for armature in rigs:
            armature.data.pose_position = 'REST'
        window.scene = temp_scene
        bpy.context.view_layer.update()
        for ob in exported:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = garments[0]
        expected = _describe(exported)
        with TemporaryDirectory(dir=outdir) as tmp:
            path = Path(tmp, "Garments.fbx")
            done = bpy.ops.export_scene.fbx(
                filepath=str(path), use_selection=True, object_types={'MESH', 'ARMATURE'},
                axis_forward=cfg["axis_forward"], axis_up=cfg["axis_up"],
                apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS',
                use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False,
                use_armature_deform_only=False, path_mode='STRIP', embed_textures=False)
            if 'FINISHED' not in done or not path.is_file():
                raise RuntimeError("Blender could not export the garment selection")
            summary = Path(tmp, "roundtrip.json")
            cmd = [bpy.app.binary_path, "-b", "-t", "1", "--factory-startup", "--disable-autoexec",
                   "--python-exit-code", "1", "--python", str(Path(__file__).resolve()), "--",
                   str(path), str(summary)]
            child = subprocess.run(cmd, capture_output=True, text=True)
            if child.returncode or not summary.is_file():
                raise RuntimeError("FBX re-import failed: " + (child.stderr + child.stdout)[-2500:])
            checked = _check_roundtrip(expected, json.loads(summary.read_text(encoding="utf-8")))
            path.replace(outdir / path.name)
        return {"file": "Garments.fbx", "profile": cfg["id"], "meshes": checked,
                "skeleton_bones": {k: len(v) for k, v in expected["skeletons"].items()}}
    finally:
        window.scene = origin_scene
        for ob, value in hidden.items():
            ob.hide_viewport = value
        for armature, value in pose.items():
            armature.data.pose_position = value
        bpy.data.scenes.remove(temp_scene)
        bpy.context.view_layer.update()


if __name__ == "__main__":
    source, dest = sys.argv[sys.argv.index("--") + 1:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=source, use_anim=False)
    data = _describe(bpy.context.scene.objects)
    Path(dest).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
