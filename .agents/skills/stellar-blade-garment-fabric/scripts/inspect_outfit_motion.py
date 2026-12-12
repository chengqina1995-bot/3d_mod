"""Measure surface crossings, local fit and hem motion on the Blender timeline."""
import argparse
import json
import sys
from pathlib import Path
from statistics import median

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def mesh_surface(graph, spec):
    obj = bpy.context.scene.objects[spec["object"]].evaluated_get(graph)
    if obj.type != "MESH":
        raise ValueError(f"{obj.name} must be a mesh")
    mesh = obj.data
    mesh.calc_loop_triangles()
    names = spec.get("materials")
    slots = {slot.name for slot in obj.material_slots}
    if names is not None and (not names or not set(names) <= slots):
        raise ValueError(f"Invalid material selection on {obj.name}: {names}")
    group_name = spec.get("vertex_group")
    group = obj.vertex_groups[group_name].index if group_name else None
    members = None
    if group is not None:
        members = {v.index for v in mesh.vertices
                   if any(g.group == group and g.weight > 0 for g in v.groups)}
    world = [obj.matrix_world @ v.co for v in mesh.vertices]
    triangles, polygons = [], []
    for tri in mesh.loop_triangles:
        if tri.area == 0:
            continue
        if names is not None and (tri.material_index >= len(obj.material_slots)
                                  or obj.material_slots[tri.material_index].name not in names):
            continue
        if members is not None and not members.issuperset(tri.vertices):
            continue
        triangles.append(tuple(tri.vertices))
        polygons.append(tri.polygon_index)
    if not triangles:
        raise ValueError(f"Empty surface on {obj.name}: {spec}")
    return obj, world, triangles, polygons


def cloth_group(obj, vertices, name):
    if not name or name not in obj.vertex_groups:
        raise ValueError(f"Unknown garment vertex group on {obj.name}: {name}")
    group = obj.vertex_groups[name].index
    members = [i for i in vertices
               if any(g.group == group and g.weight > 0 for g in obj.data.vertices[i].groups)]
    if not members:
        raise ValueError(f"No selected garment vertices in {name}")
    return members


def local_distance(frame, world, indices, surface, mm_per_unit):
    # These distances are unsigned. A separate intersection or section view establishes the side.
    distances = {}
    for index in indices:
        distance = surface.find_nearest(world[index])[3]
        if distance is None:
            raise ValueError(f"No nearest target face at frame {frame}, vertex {index}")
        distances[index] = distance * mm_per_unit
    farthest = max(distances, key=distances.get)
    return {"frame": frame, "vertices": len(indices), "median": median(distances.values()),
            "maximum": distances[farthest], "farthest_vertex": farthest}


def hem_centres(graph, config, cloth, vertices, cm_per_unit):
    obj, world, _, _ = cloth
    rig = bpy.context.scene.objects[config["rig"]].evaluated_get(graph)
    hip_l, hip_r = (rig.matrix_world @ rig.pose.bones[name].head
                    for name in config["hip_bones"])
    origin = (hip_l + hip_r) * 0.5
    left = hip_l - hip_r
    left.z = 0
    if left.length < 1e-8:
        raise ValueError("The left and right hip landmarks need horizontal separation")
    left.normalize()
    up = Vector((0, 0, 1))
    axes = (left.cross(up), left, up)
    groups = {label: cloth_group(obj, vertices, name) for label, name in config["groups"].items()}
    if "span" in config:
        span = config["span"]
        if not isinstance(span, list) or len(span) != 3 or any(label not in groups for label in span):
            raise ValueError("hem.span needs three hem group labels in side, centre, side order")
        landmarks = [i for label in span for i in groups[label]]
        if len(landmarks) != len(set(landmarks)):
            raise ValueError("The three hem.span groups must have disjoint vertices")
    result = {}
    for label, indices in groups.items():
        centre = sum((world[i] for i in indices), Vector((0, 0, 0))) / len(indices) - origin
        result[label] = [centre.dot(axis) * cm_per_unit for axis in axes]
    return result


def hem_span(travel, labels, start):
    samples = []
    for frame, centres in enumerate(travel, start):
        side_a, centre, side_b = (centres[label][2] for label in labels)
        samples.append({"frame": frame,
                        "above_mean": centre - (side_a + side_b) / 2,
                        "above_lower": centre - min(side_a, side_b)})
    peak = max(samples, key=lambda row: row["above_mean"])
    return {"groups": labels, "samples": samples, "peak_frame": peak["frame"]}


def inspect(scene, config):
    start, end = config["frames"]
    if not all(isinstance(i, int) for i in (start, end)) or start > end:
        raise ValueError("frames must contain the first and last integer frame, in order")
    targets = config["targets"]
    if not targets:
        raise ValueError("Select at least one body or clothing surface to check")
    cm_per_unit = 100 * scene.unit_settings.scale_length
    result = {"frames": [start, end], "sample_count": end - start + 1,
              "contacts": {label: [] for label in targets}}
    distances = {label: [] for label, spec in targets.items() if "measure_from" in spec}
    if distances:
        result["nearest_mm"] = distances
    travel = []
    for frame in range(start, end + 1):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        cloth = mesh_surface(graph, config["cloth"])
        obj, points, triangles, polygons = cloth
        if config.get("hem") or distances:
            vertices = {i for tri in triangles for i in tri}
        tree = BVHTree.FromPolygons(points, triangles, all_triangles=True)
        for label, spec in targets.items():
            obstacle, coords, faces, origin_ids = mesh_surface(graph, spec)
            if obj == obstacle and not set(polygons).isdisjoint(origin_ids):
                raise ValueError(f"{label} includes polygons selected as cloth")
            other = BVHTree.FromPolygons(coords, faces, all_triangles=True)
            if label in distances:
                indices = cloth_group(obj, vertices, spec["measure_from"])
                distances[label].append(local_distance(frame, points, indices, other, 10 * cm_per_unit))
            crossed = {i for i, _ in tree.overlap(other)}
            if crossed:
                result["contacts"][label].append({
                    "frame": frame, "cloth_triangles": len(crossed),
                    "example_polygons": sorted({polygons[i] for i in crossed})[:8]})
        if config.get("hem"):
            travel.append(hem_centres(graph, config["hem"], cloth, vertices, cm_per_unit))
    if travel:
        result["hem_axes"] = ["forward", "left", "up"]
        result["hem_centres_cm"] = travel
        result["hem_peak_to_peak_cm"] = {
            label: [round(max(axis) - min(axis), 3)
                    for axis in zip(*(sample[label] for sample in travel))]
            for label in travel[0]}
        if "span" in config["hem"]:
            result["hem_span_cm"] = hem_span(travel, config["hem"]["span"], start)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    config = json.loads(args.config.read_text(encoding="utf-8-sig"))
    scene = bpy.context.scene
    frame, subframe = scene.frame_current, scene.frame_subframe
    try:
        report = inspect(scene, config)
    finally:
        scene.frame_set(frame, subframe=subframe)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
