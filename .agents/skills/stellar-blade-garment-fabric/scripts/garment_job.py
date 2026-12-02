"""Blender worker for make_garment.py. Open the source scene with auto-execution off."""
from pathlib import Path
import hashlib
import json
import struct
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_garment import GENERATOR, ROOT, load_json, sha256, write_json


def array_hash(collection, attribute, length, dtype):
    array = np.empty(len(collection) * length, dtype=dtype)
    collection.foreach_get(attribute, array)
    return hashlib.sha256(array.tobytes()).hexdigest()


def mesh_state(obj):
    mesh = obj.data
    weights = hashlib.sha256()
    for vertex in mesh.vertices:
        for entry in vertex.groups:
            weights.update(struct.pack("<IIf", vertex.index, entry.group, entry.weight))
    return {
        "coordinates": array_hash(mesh.vertices, "co", 3, np.float32),
        "corners": array_hash(mesh.loops, "vertex_index", 1, np.int32),
        "polygon_starts": array_hash(mesh.polygons, "loop_start", 1, np.int32),
        "face_slots": array_hash(mesh.polygons, "material_index", 1, np.int32),
        "slot_count": len(obj.material_slots),
        "groups": [g.name for g in obj.vertex_groups], "weights": weights.hexdigest(),
        "uv": {layer.name: array_hash(layer.data, "uv", 2, np.float32) for layer in mesh.uv_layers},
        "rig": getattr(obj.find_armature(), "name", None)
    }


def collect_objects(job):
    recipe = job["recipe"]
    if job["mode"] == "refabric":
        objects = {}
        for spec in recipe["garments"]:
            name = spec.get("input_object", spec["name"])
            obj = bpy.context.scene.objects.get(name)
            if obj is None or obj.type != "MESH":
                raise ValueError(f"Could not find mesh {name!r} in input scene")
            if obj in objects.values():
                raise ValueError(f"Multiple garment entries target {name!r}")
            objects[spec["name"]] = obj
        return objects
    from garment_templates import build_templates
    from tailored_templates import build_tailored

    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts = recipe["garments"]
    objects = {}
    for tailored, build in ((False, build_templates), (True, build_tailored)):
        selected = [g for g in parts if (g["template"] in {"shirt","jacket"}) == tailored]
        if selected:
            objects.update(build({**recipe, "garments": selected}))
    if set(objects) != {g["name"] for g in parts}:
        raise ValueError("Template builder did not return the requested objects")
    return objects


def resolve_materials(job):
    from fabric_library import get_fabric
    from fabric_sources import resolve_source, FabricSourceError

    recipe = job["recipe"]
    fabrics = sorted({r["fabric"] for g in recipe["garments"] for r in g["regions"]})
    maps, records = {}, {}
    for fabric in fabrics:
        settings = get_fabric(fabric)
        record = {"fabric": fabric, "procedural_settings": settings, "used": "procedural"}
        source = recipe.get("sources", {}).get(fabric)
        if source and job["sources"] != "procedural":
            try:
                data = resolve_source(source, Path(job["cache"]), resolution="1k",
                                      allow_download=job["sources"] == "download")
            except FabricSourceError as exc:
                record["fallback_reason"] = str(exc)
                print(f"{fabric}: using procedural material ({exc})", flush=True)
            else:
                maps[fabric] = data
                record.update(used="external_maps", source=data["_meta"])
        records[fabric] = record
    return maps, records


def run(job):
    from garment_materials import bake_garment
    from garment_scene import save_scene

    package = Path(job["out"])
    recipe = job["recipe"]
    profile = load_json(ROOT / "profiles" / (job["profile"] + ".json"))
    objects = collect_objects(job)
    before = {k: mesh_state(obj) for k,obj in objects.items()} if job["mode"] == "refabric" else {}
    fit = None
    dynamics = {}

    def prepare_template_dynamics():
        from garment_dynamics import prepare_dynamics
        dynamics.update(prepare_dynamics(objects, recipe))

    rotation = 0.0
    if job["body"]:
        from garment_fit import fit_to_body
        fit = fit_to_body(objects, recipe, Path(job["body"]), profile, on_bound=prepare_template_dynamics)
        rotation = recipe.get("fit", {}).get("rotation_z_deg", profile["fit"].get("rotation_z_deg", 0.0))
    elif job["mode"] == "from-template":
        prepare_template_dynamics()
    previews, previews_before, exchange = {}, {}, {}
    if job["preview"]:
        from garment_preview import render_previews
        settings = {"resolution": job["preview_size"], "samples": job["preview_samples"],
                    "rotation_z_deg": rotation}
        if before:
            previews_before = render_previews(objects, package / "before", **settings)
            for frame in previews_before["images"]:
                frame["path"] = "before/" + frame["path"]
    maps, sources = resolve_materials(job)
    baked = {}
    for garment in recipe["garments"]:
        spec = dict(garment)
        if job["mode"] == "refabric":
            spec["regions"] = [r for r in spec["regions"] if not r.get("template_only")]
        key = spec["name"]
        baked[key] = bake_garment(objects[key], spec, package, size=job["size"],
                                  diagnostics=job["diagnostics"], source_maps=maps)
        if key in before and before[key] != mesh_state(objects[key]):
            raise ValueError(f"{key}: material replacement changed mesh, UVs, skinning or slot assignments")
    dependencies = save_scene(package)
    if job["preview"]:
        previews = render_previews(objects, package, **settings)
    if job["export_fbx"]:
        from garment_fit import export_garments
        rigs = {obj.find_armature().name for obj in objects.values() if obj.find_armature()}
        if len(rigs) > 1:
            raise ValueError("Selected garments use different armatures; export each character separately")
        exchange = export_garments(objects, package, profile, rig=next(iter(rigs), None))
    files = {p.relative_to(package).as_posix(): sha256(p) for p in sorted(package.rglob("*")) if p.is_file()}
    inputs = {k: {"file": Path(job[k]).name, "sha256": sha256(job[k])} for k in ("input", "body") if job[k]}
    if job["mode"] == "refabric":
        fit_basis = "existing mesh and original binding"
    else:
        fit_basis = "supplied donor surface" if fit else "template measurements"
    write_json(package / "manifest.json", {
        "generator": GENERATOR, "format_version": 1, "mode": job["mode"], "blender": bpy.app.version_string,
        "validation": {"environment": "Blender", "fit_basis": fit_basis, "engine_cook": False, "in_game": False},
        "recipe": recipe, "recipe_sha256": job["recipe_sha256"], "inputs": inputs, "references": job["references"],
        "profile": job["profile"], "profile_settings": profile, "resolution": job["size"], "source_policy": job["sources"],
        "generation": {"procedural_weave": "deterministic analytic pattern in millimetres",
                       "numpy": np.__version__},
        "fabrics": sources, "garments": baked, "preserved_mesh_state": before, "fit": fit, "dynamics": dynamics,
        "dependencies": dependencies, "previews": previews, "previews_before": previews_before, "exchange": exchange, "files_sha256": files
    })


if __name__ == "__main__":
    run(load_json(sys.argv[sys.argv.index("--") + 1]))
