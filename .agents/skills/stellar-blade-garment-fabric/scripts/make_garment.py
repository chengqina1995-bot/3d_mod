"""Build an editable outfit or refabric an existing .blend from a JSON recipe."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = "stellar-blade-garment-fabric"
TEMPLATES = {"sport_top", "leggings", "knee_socks", "pleated_skirt", "shirt", "jacket"}


def sha256(path):
    with Path(path).open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def load_json(path):
    def unique_keys(items):
        obj = {}
        for key, value in items:
            if key in obj:
                raise ValueError(f"{path}: duplicate JSON field {key!r}")
            obj[key] = value
        return obj

    with Path(path).open(encoding="utf-8-sig") as stream:
        return json.load(stream, object_pairs_hook=unique_keys)


def write_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_recipe(path, mode):
    recipe = load_json(path)
    if not isinstance(recipe, dict) or recipe.get("version") != 1:
        raise ValueError(f"{path}: expected a version 1 recipe")
    garments = recipe.get("garments")
    if not isinstance(garments, list) or not garments:
        raise ValueError(f"{path}: garments must be a nonempty list")
    fabric_catalog = load_json(ROOT / "config/fabrics.json")["fabrics"]
    source_catalog = load_json(ROOT / "config/sources.json")["sources"]
    sources = recipe.get("sources", {})
    if not isinstance(sources, dict):
        raise ValueError(f"{path}: sources must map fabric IDs to downloadable material IDs")
    for fabric, source in sources.items():
        if fabric not in fabric_catalog or not isinstance(source, str) or source_catalog.get(source, {}).get("usage") != "download_material":
            raise ValueError(f"{path}: invalid material source mapping {fabric!r} -> {source!r}")
    for field in ("measurements_mm", "fit"):
        if field in recipe and not isinstance(recipe[field], dict):
            raise ValueError(f"{path}: {field} must be an object")
    names = set()
    for garment in garments:
        if not isinstance(garment, dict):
            raise ValueError(f"{path}: each garment must be an object")
        name = garment.get("name")
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError(f"{path}: missing or duplicate garment name {name!r}")
        names.add(name)
        if mode == "from-template" and garment.get("template") not in TEMPLATES:
            raise ValueError(f"{path}: {name}: unknown template {garment.get('template')!r}")
        regions = garment.get("regions")
        if not isinstance(regions, list) or not regions:
            raise ValueError(f"{path}: {name}: expected one or more regions")
        roles = set()
        for region in regions:
            if not isinstance(region, dict):
                raise ValueError(f"{path}: {name}: each fabric region must be an object")
            role = region.get("role")
            if not isinstance(role, str) or not role or role in roles:
                raise ValueError(f"{path}: {name}: missing or duplicate region role {role!r}")
            if not isinstance(region.get("fabric"), str) or region["fabric"] not in fabric_catalog:
                raise ValueError(f"{path}: {name}.{role}: unknown fabric {region.get('fabric')!r}")
            roles.add(role)
        if mode == "refabric" and all(r.get("template_only") for r in regions):
            raise ValueError(f"{path}: {name}: no regions apply in refabric mode")
    return recipe


def file_arg(raw):
    path = Path(raw).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError(f"Expected a file: {path}")
    return path


def references(recipe, recipe_path, extra):
    result = []
    entries = recipe.get("references", [])
    if not isinstance(entries, list):
        raise ValueError("references must be a list of objects with a path and optional view")
    for item in entries + [{"path": str(p)} for p in extra]:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise ValueError("Each reference needs a path")
        path = file_arg(recipe_path.parent / item["path"])
        result.append({"file": path.name, "view": item.get("view", ""), "sha256": sha256(path)})
    return result


@contextmanager
def output_lock(out):
    lock = out.parent / ("." + out.name + ".garment-lock")
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError(f"Another build owns {lock}. Check for a running build before clearing a stale lock.") from None
    try:
        yield
    finally:
        lock.rmdir()


def publish(package, out):
    backup = None
    if out.exists():
        if not out.is_dir():
            raise ValueError(f"Expected output directory: {out}")
        if any(out.iterdir()):
            marker = out / "manifest.json"
            if not marker.is_file() or load_json(marker).get("generator") != GENERATOR:
                raise ValueError(f"Output contains unrelated files: {out}. Choose a separate output directory.")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = out.with_name(f"{out.name}.previous-{stamp}-{uuid4().hex[:6]}")
        out.rename(backup)
    try:
        package.rename(out)
    except OSError:
        if backup is not None:
            backup.rename(out)
        raise
    if backup is not None and not any(backup.iterdir()):
        backup.rmdir()
    elif backup is not None:
        print(f"Previous build: {backup}")


def run(args):
    recipe_path = file_arg(args.recipe)
    recipe = read_recipe(recipe_path, args.mode)
    src = file_arg(args.input) if args.input else None
    body = file_arg(args.body) if args.body else None
    if (args.mode == "refabric") != bool(src):
        raise ValueError("--input is required for refabric and is only used in that mode")
    if src and (src.suffix.lower() != ".blend" or body):
        raise ValueError("refabric takes an existing .blend and preserves its binding; use --body with from-template")
    profile = args.profile or recipe.get("profile", "blender")
    if profile not in {"blender", "stellar-blade-ue426"}:
        raise ValueError(f"Unknown output profile {profile!r}")
    executable = shutil.which(args.blender)
    if not executable:
        raise ValueError(f"Blender executable was not found: {args.blender}")
    out = args.out.expanduser().resolve()
    if out == ROOT or out in ROOT.parents or any(out == p or out in p.parents for p in (recipe_path, src, body) if p):
        raise ValueError("Output must be separate from the skill and input files")
    reference_info = references(recipe, recipe_path, [file_arg(p) for p in args.reference])
    out.parent.mkdir(parents=True, exist_ok=True)
    with output_lock(out), TemporaryDirectory(dir=out.parent, prefix=".garment-build-") as tmp:
        staging = Path(tmp) / "package"
        staging.mkdir()
        job = {
            "recipe": recipe, "recipe_sha256": sha256(recipe_path), "references": reference_info,
            "input": str(src) if src else None, "body": str(body) if body else None, "mode": args.mode,
            "profile": profile, "out": str(staging), "size": args.size, "diagnostics": args.diagnostics,
            "preview": args.preview, "preview_size": args.preview_size, "preview_samples": args.preview_samples,
            "export_fbx": args.export_fbx or profile == "stellar-blade-ue426",
            "sources": args.sources, "cache": str(args.cache.expanduser().resolve())
        }
        job_path = Path(tmp) / "job.json"
        write_json(job_path, job)
        command = [executable, "--background", "--factory-startup", "--disable-autoexec", "--threads", str(min(4, os.cpu_count() or 1))]
        if src:
            command.append(str(src))
        command += ["--python-exit-code", "1", "--python", str(ROOT / "scripts/garment_job.py"), "--", str(job_path)]
        subprocess.run(command, check=True)
        if not (staging / "garment.blend").is_file() or not (staging / "manifest.json").is_file():
            raise ValueError("Blender returned without a completed garment package")
        publish(staging, out)
    print(f"Garment package: {out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe", type=Path, required=True)
    parser.add_argument("--mode", choices=("from-template", "refabric"), required=True)
    parser.add_argument("--input", type=Path, help="Existing Blender file for refabric")
    parser.add_argument("--body", type=Path, help="Target body/armature file for from-template")
    parser.add_argument("--reference", action="append", default=[], type=Path, help="Design reference to identify in the manifest; repeat for more views")
    parser.add_argument("--profile", choices=("blender", "stellar-blade-ue426"))
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--size", choices=(512, 1024, 2048), default=1024, type=int)
    parser.add_argument("--diagnostics", action="store_true", help="Write region colors and UV checks")
    parser.add_argument("--preview", action="store_true", help="Render fixed-view CPU lighting comparisons")
    parser.add_argument("--preview-size", type=int, choices=(256, 512, 768, 1024), default=512)
    parser.add_argument("--preview-samples", type=int, choices=range(1,65), metavar="1..64", default=48)
    parser.add_argument("--export-fbx", action="store_true")
    parser.add_argument("--sources", choices=("procedural", "cached", "download"), default="procedural")
    parser.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "garment-fabric")
    parser.add_argument("--blender", default="blender", help="Path to Blender or executable on PATH")
    try:
        run(parser.parse_args())
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
