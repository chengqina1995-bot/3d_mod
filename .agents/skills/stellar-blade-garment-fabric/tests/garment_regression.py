"""Build, refabric, move and reopen a small outfit using only the installed skill."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def verify_bundle(folder):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    assert not manifest["dependencies"]["missing"], manifest["dependencies"]
    assert not manifest["dependencies"]["external_dependencies"], manifest["dependencies"]
    for filename, digest in manifest["files_sha256"].items():
        assert hashlib.sha256((folder / filename).read_bytes()).hexdigest() == digest, filename
    for slot in manifest["garments"]["SportTop"]["slots"]:
        assert {"BC", "N_DX", "ORM", "Diagnostic"} <= slot["files"].keys()
    return manifest


def run(blender):
    with TemporaryDirectory(prefix="garment-regression-") as tmp:
        folder = Path(tmp)
        recipe = json.loads((ROOT / "recipes/studio-sportswear.json").read_text(encoding="utf8"))
        recipe["garments"] = recipe["garments"][:1]
        recipe_file = folder / "top.json"
        recipe_file.write_text(json.dumps(recipe), encoding="utf8")
        command = [sys.executable, str(ROOT / "scripts/make_garment.py"), "--recipe", str(recipe_file),
                   "--size", "512", "--blender", blender, "--diagnostics"]
        draft = folder / "draft"
        subprocess.run([*command, "--mode", "from-template", "--out", str(draft), "--export-fbx"], check=True)
        assert verify_bundle(draft)["exchange"]["file"] == "Garments.fbx"
        # Relocating both bundles catches absolute references to the build scratch directory.
        draft = draft.rename(folder / "relocated-draft")
        repaired = folder / "look"
        subprocess.run([*command, "--mode", "refabric", "--input", str(draft / "garment.blend"),
                        "--out", str(repaired), "--preview", "--preview-size", "256",
                        "--preview-samples", "2"], check=True)
        repaired = repaired.rename(folder / "relocated-look")
        result = verify_bundle(repaired)
        assert result["preserved_mesh_state"]["SportTop"]["slot_count"] == 4
        before = result["previews_before"]["images"]
        after = result["previews"]["images"]
        assert len(before) == len(after) == 5
        for old, new in zip(before, after):
            assert old["path"] == "before/" + new["path"]
            assert {k: v for k, v in old.items() if k != "path"} == {k: v for k, v in new.items() if k != "path"}
        image_check = (
            "import bpy; from pathlib import Path; "
            "textures = [i for i in bpy.data.images if i.filepath.startswith('//textures/')]; "
            "assert len(textures) >= 12; "
            "assert all(i.packed_file and Path(bpy.path.abspath(i.filepath)).is_file() for i in textures)"
        )
        for bundle in (draft, repaired):
            subprocess.run([blender, "--background", "--factory-startup", "--disable-autoexec", "--threads", "2",
                            str(bundle / "garment.blend"), "--python-exit-code", "1",
                            "--python-expr", image_check], check=True)
    print("Draft, FBX readback, refabric, matched previews, file checksums and moved bundles passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default="blender")
    run(parser.parse_args().blender)
