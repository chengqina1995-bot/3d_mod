"""Prepare editable Blender knee correctives and pinned garment cloth presets.

Call on new templates after optional rest fitting. All cloth modifiers start
disabled. The shape-key coordinates are local to the metre-scale template.
"""
import json
from math import acos, exp, radians

from garment_templates import measure


def clamp(value, low=0.0, high=1.0):
    return min(high, max(low, value))


def smooth(value):
    value = clamp(value)
    return value * value * (3 - 2 * value)


def is_descendant(child, parent):
    return parent in child.parent_recursive


def leg_chain(rig, options, side):
    custom = options.get("knee_chains", {}).get(side)
    if custom is not None:
        if not isinstance(custom, list) or len(custom) != 3 or not all(isinstance(n, str) for n in custom):
            raise ValueError("Each knee_chains entry needs three names: thigh, shin, foot")
        candidates = [custom]
    else:
        long_side = "Left" if side == "L" else "Right"
        candidates = [
            [f"Bip001-{side}-{part}" for part in ("Thigh", "Calf", "Foot")],
            [f"DEF-{part}.{side}" for part in ("thigh", "shin", "foot")],
            [f"{part}.{side}" for part in ("thigh", "shin", "foot")],
            [f"{part}_{side.lower()}" for part in ("thigh", "calf", "foot")],
            [f"mixamorig:{long_side}{part}" for part in ("UpLeg", "Leg", "Foot")],
        ]
    for names in candidates:
        bones = [rig.data.bones.get(name) for name in names]
        if all(bones) and is_descendant(bones[1], bones[0]) and is_descendant(bones[2], bones[1]):
            return bones
    return None


def knee_driver(key, rig, bones):
    """Compute extra knee flexion from hip/knee/ankle heads in world space.

    Distances are independent of the rig's local Euler axes. Use simple
    expressions so a saved blend works with trusted Python drivers disabled.
    """
    heads = [rig.matrix_world @ bone.head_local for bone in bones]
    upper, lower = heads[1] - heads[0], heads[2] - heads[1]
    if min(upper.length, lower.length) < .0001:
        return False
    rest = acos(clamp(upper.normalized().dot(lower.normalized()), -1, 1))
    driver = key.driver_add("value").driver
    driver.type = 'SCRIPTED'
    for label, start, end in (("a", 0, 1), ("b", 1, 2), ("c", 0, 2)):
        var = driver.variables.new()
        var.name = label
        var.type = 'LOC_DIFF'
        for target, index in zip(var.targets, (start, end)):
            target.id = rig
            target.bone_target = bones[index].name
            target.transform_space = 'WORLD_SPACE'
    threshold = rest + radians(12)
    ramp = radians(65)
    driver.expression = (f"min(1,max(0,(acos(min(1,max(-1,(c*c-a*a-b*b)"
                         f"/max(0.00000001,2*a*b))))-{threshold:.7f})/{ramp:.7f}))")
    return True


def knee_correctives(obj, measures, options):
    mode = options.get("knee_folds", "auto")
    if mode == "off":
        return {"mode": "off"}
    if mode not in {"auto", "manual"}:
        raise ValueError("knee_folds supports auto, manual or off")
    if not isinstance(options.get("knee_chains", {}), dict):
        raise ValueError("knee_chains must map L or R to a bone chain")

    rig = obj.find_armature()
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
    result = {}
    inseam = measures["inseam"] / 1000
    knee_height = .55 * inseam
    centre = .102 * measures["hip"] / 1000
    # Two broad folds for elastic jersey. The mesh's knee rings can resolve
    # this scale. Use the normal to limit indentation and preserve the front.
    for side, sign in (("L", 1), ("R", -1)):
        name = "KneeFold." + side
        if obj.data.shape_keys.key_blocks.get(name):
            raise ValueError(f"{obj.name} already has a shape key named {name}")
        key = obj.shape_key_add(name=name, from_mix=False)
        max_delta = 0.0
        for v in obj.data.vertices:
            x, _, z = v.co
            if x * sign <= 0 or abs(z - knee_height) > .12 * inseam:
                continue
            posterior = smooth((v.normal.y + .04) / .85)
            phase = (z - knee_height - .19 * (abs(x) - centre)) / inseam
            outer = exp(-((phase + .030) / .019) ** 2) + .86 * exp(-((phase - .029) / .017) ** 2)
            groove = exp(-(phase / .021) ** 2)
            delta = posterior * (.0028 * outer - .00045 * groove)
            key.data[v.index].co = v.co + delta * v.normal
            max_delta = max(max_delta, abs(delta))
        key.value = 0
        bones = leg_chain(rig, options, side) if rig and mode == "auto" else None
        driven = bool(bones and knee_driver(key, rig, bones))
        result[side] = {"key": name, "control": "knee_angle" if driven else "manual",
                        "max_displacement_mm": round(max_delta * 1000, 3)}
        if driven:
            result[side]["bones"] = [bone.name for bone in bones]
    return result


def cloth_preset(obj, template, options):
    mode = options.get("cloth", "prepared")
    if mode == "off":
        return {"mode": "off"}
    if mode != "prepared":
        raise ValueError("cloth supports prepared or off")
    regions = json.loads(obj["garment_regions"])
    tags = obj.data.attributes["surface"]
    is_skirt = template == "pleated_skirt"
    moving = {"body", "hem"} if is_skirt else {"body", "lining", "placket"}
    moving_indices = set()
    fixed_indices = set()
    for face in obj.data.polygons:
        role = regions[tags.data[face.index].value]
        target = moving_indices if role in moving else fixed_indices
        target.update(face.vertices)
    z_values = [obj.data.vertices[i].co.z for i in moving_indices]
    if not z_values or max(z_values) - min(z_values) < .001:
        raise ValueError("Cloth needs a nonempty vertically extended garment body")
    bottom, span = min(z_values), max(z_values) - min(z_values)
    group = obj.vertex_groups.new(name="ClothPin")
    # Pin sleeves, lapels and upper body on a jacket, leaving just the skirt
    # of the coat free. A pleated skirt has a longer, softer transition.
    free_to, locked_from = (.12, .89) if is_skirt else (.04, .50)
    pinned = free = 0
    for vert in obj.data.vertices:
        level = (vert.co.z - bottom) / span
        weight = 1.0 if vert.index in fixed_indices else smooth((level-free_to)/(locked_from-free_to))
        group.add([vert.index], weight, 'REPLACE')
        pinned += weight == 1
        free += weight == 0
    mod = obj.modifiers.new("Cloth | " + ("Pleats" if is_skirt else "Coat hem"), 'CLOTH')
    mod.show_viewport = False
    mod.show_render = False
    mod.settings.vertex_group_mass = group.name
    mod.settings.quality = 7
    mod.settings.mass = .20 if is_skirt else .32
    mod.settings.tension_stiffness = 22 if is_skirt else 32
    mod.settings.compression_stiffness = 22 if is_skirt else 32
    mod.settings.shear_stiffness = 8 if is_skirt else 14
    mod.settings.bending_stiffness = .9 if is_skirt else 2.3
    mod.collision_settings.distance_min = .003
    # Closely spaced folds and the coat lining need scene-dependent tuning.
    mod.collision_settings.use_self_collision = False
    return {"mode": "prepared", "modifier": mod.name, "pin_group": group.name,
            "fully_pinned_vertices": pinned, "free_vertices": free,
            "enabled_in_viewport": False, "enabled_in_render": False}


def prepare_dynamics(objects, recipe):
    """Add per-piece controls, returning a JSON-serializable manifest section."""
    measures = measure(recipe)
    output = {}
    for spec in recipe["garments"]:
        obj = objects[spec["name"]]
        template = spec["template"]
        opts = spec.get("dynamics", {})
        if not isinstance(opts, dict):
            raise ValueError("Each garment's dynamics must be an object")
        if template == "leggings":
            output[obj.name] = {"knee_folds": knee_correctives(obj, measures, opts)}
        elif template in {"pleated_skirt", "jacket"}:
            output[obj.name] = {"cloth": cloth_preset(obj, template, opts)}
    return output
