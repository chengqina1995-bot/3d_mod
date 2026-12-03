"""Measure garment surface crossings and hem travel on the current Blender timeline."""
import argparse
import json
import sys
from pathlib import Path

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


def hem_centres(graph, config, cloth, cm_per_unit):
    obj, world, triangles, _ = cloth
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
    cloth_vertices = {i for tri in triangles for i in tri}
    result = {}
    for label, group_name in config["groups"].items():
        group = obj.vertex_groups[group_name].index
        points = [world[i] for i in cloth_vertices
                  if any(g.group == group and g.weight > 0 for g in obj.data.vertices[i].groups)]
        if not points:
            raise ValueError(f"No garment vertices in hem group {group_name}")
        centre = sum(points, Vector((0, 0, 0))) / len(points) - origin
        result[label] = [centre.dot(axis) * cm_per_unit for axis in axes]
    return result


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
    travel = []
    for frame in range(start, end + 1):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        cloth = mesh_surface(graph, config["cloth"])
        obj, points, triangles, polygons = cloth
        tree = BVHTree.FromPolygons(points, triangles, all_triangles=True)
        for label, spec in targets.items():
            obstacle, coords, faces, origin_ids = mesh_surface(graph, spec)
            if obj == obstacle and not set(polygons).isdisjoint(origin_ids):
                raise ValueError(f"{label} includes polygons selected as cloth")
            other = BVHTree.FromPolygons(coords, faces, all_triangles=True)
            crossed = {i for i, _ in tree.overlap(other)}
            if crossed:
                result["contacts"][label].append({
                    "frame": frame, "cloth_triangles": len(crossed),
                    "example_polygons": sorted({polygons[i] for i in crossed})[:8]})
        if config.get("hem"):
            travel.append(hem_centres(graph, config["hem"], cloth, cm_per_unit))
    if travel:
        result["hem_axes"] = ["forward", "left", "up"]
        result["hem_centres_cm"] = travel
        result["hem_peak_to_peak_cm"] = {
            label: [round(max(axis) - min(axis), 3)
                    for axis in zip(*(sample[label] for sample in travel))]
            for label in travel[0]}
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
