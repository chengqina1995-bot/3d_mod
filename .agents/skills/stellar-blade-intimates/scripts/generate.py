"""Build editable game-character intimates from original procedural cloth and editable panels."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def read_config(name):
    return json.loads((ROOT / "config" / name).read_text(encoding="utf-8"))


def main():
    cfg = read_config("styles.json")
    photos = read_config(cfg["reference_options"]["photo_catalog"])["images"]
    retail = read_config(cfg["reference_options"]["retail_library"])
    matrix = read_config(cfg["reference_options"]["design_matrix"])
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reference", choices=[p["id"] for p in photos])
    mode.add_argument("--preset", choices=sorted(cfg["presets"]))
    mode.add_argument(
        "--random", action="store_true", help="Choose a photo using the project style weights."
    )
    mode.add_argument("--list", action="store_true")
    mode.add_argument(
        "--list-cells", action="store_true", help="List the 25 cut and textile design notes."
    )
    parser.add_argument(
        "--design-cell",
        choices=sorted(matrix["cells"]),
        help="Attach a documented construction proposal to the recipe.",
    )
    mode.add_argument(
        "--retail-search",
        metavar="TEXT",
        help="List matching brand samples with their reference keys.",
    )
    parser.add_argument(
        "--retail",
        action="append",
        default=[],
        choices=sorted(retail["sources"]),
        help="Attach a construction reference to this job.",
    )
    parser.add_argument("--seed", type=int, default=23)
    parser.add_argument("--size", type=int, choices=[256, 512, 1024, 2048], default=1024)
    parser.add_argument(
        "--hip-mm", type=float, default=960, help="Nominal hip circumference for the generic form."
    )
    parser.add_argument(
        "--bust-mm",
        type=float,
        default=880,
        help="Nominal bust circumference for the generic form.",
    )
    parser.add_argument("--pieces", choices=["set", "brief", "bra"], default="set")
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.list:
        for ref in photos:
            print(ref["id"], ref["preset"], ref["title"], sep=" | ")
        return
    if args.retail_search is not None:
        term = args.retail_search.casefold()
        for key, r in retail["sources"].items():
            if term in " ".join([key, *r.values()]).casefold():
                print(key, r["brand"], r["title"], r["url"], sep=" | ")
        return
    if args.list_cells:
        for key, description in matrix["cells"].items():
            print(key, description, sep=" | ")
        return
    if (
        not args.out
        or not all(math.isfinite(m) and m > 0 for m in (args.hip_mm, args.bust_mm))
        or args.seed < 0
    ):
        parser.error("Supply --out, positive finite measurements and a nonnegative seed.")
    out = args.out.expanduser().resolve()
    if out.exists():
        parser.error(f"Output already exists: {out}. Choose a new output directory.")
    binary = shutil.which(args.blender)
    if not binary:
        parser.error("Blender executable unavailable. Supply its path with --blender.")
    if args.random:
        rng = random.Random(args.seed)
        weights = cfg["selection_weights"]
        category = rng.choices(list(weights), weights=list(weights.values()))[0]
        candidates = [p for p in photos if p["family"] == category]
        batch_weights = [cfg["batch_weights"].get(p["id"][:1], 1) for p in candidates]
        ref = rng.choices(candidates, weights=batch_weights)[0]
    elif args.reference:
        ref = next(p for p in photos if p["id"] == args.reference)
    else:
        ref = next(p for p in photos if p["preset"] == (args.preset or cfg["default"]))
    preset = cfg["presets"][ref["preset"]]
    job = {
        "style": ref["preset"],
        "design": preset,
        "photo": ref,
        "palette": cfg["palettes"][preset["palette"]],
        "seed": args.seed,
        "texture_px": args.size,
        "tile_mm": 64,
        "hip_mm": args.hip_mm,
        "bust_mm": args.bust_mm,
        "pieces": args.pieces,
        "preview": args.preview,
        "retail": {k: retail["sources"][k] for k in args.retail},
        "basis": "Generic parametric fitting form, unrigged. Photo features guide the design. The matching bra and unseen panels are design proposals.",
    }
    if args.design_cell:
        job["design_note"] = {
            "id": args.design_cell,
            "description": matrix["cells"][args.design_cell],
        }
    from textiles import save_maps

    out.parent.mkdir(parents=True, exist_ok=True)
    lock = out.with_name("." + out.name + ".lock")
    with lock.open("x") as f:
        f.write(str(os.getpid()))
    try:
        if out.exists():
            raise FileExistsError(out)
        with tempfile.TemporaryDirectory(prefix=".intimates-", dir=out.parent) as tmp:
            stage = Path(tmp) / "asset"
            stage.mkdir()
            (stage / "recipe.json").write_text(
                json.dumps(job, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            save_maps(stage / "textures", job["palette"], preset["motif"], args.size, args.seed)
            subprocess.run(
                [
                    binary,
                    "--background",
                    "--factory-startup",
                    "--disable-autoexec",
                    "-t",
                    "4",
                    "--python-exit-code",
                    "1",
                    "--python",
                    str(ROOT / "scripts" / "scene.py"),
                    "--",
                    str(stage),
                ],
                check=True,
            )
            expected = ["intimates.blend", "mesh-report.json", "recipe.json"]
            if args.preview:
                expected += ["front.png", "back.png", "detail.png"]
            if not all((stage / f).is_file() for f in expected):
                raise RuntimeError("Incomplete Blender outputs")
            files = sorted(p for p in stage.rglob("*") if p.is_file())
            checks = {
                p.relative_to(stage).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in files
            }
            (stage / "sha256.json").write_text(json.dumps(checks, indent=2) + "\n")
            stage.rename(out)
    finally:
        lock.unlink(missing_ok=True)
    print(out)


if __name__ == "__main__":
    main()
