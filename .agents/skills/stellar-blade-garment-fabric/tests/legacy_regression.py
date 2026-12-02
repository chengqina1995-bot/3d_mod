"""Compare the public legacy fabric CLI against its original revision on this machine."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = "a5218e09d25d04eeefb42662b6d5e9d46bd3a2bf"
REPO_SCRIPT = ".agents/skills/stellar-blade-garment-fabric/scripts/make_fabric.py"
PREFIXES = {"ink-double": "Ink", "slate-check": "Slate",
            "wine-check": "Wine", "soft-white": "White"}


def run_and_digest(script, folder):
    for size in (512, 1024, 2048):
        # Omitting style and size at 1K also exercises both public defaults.
        options = [] if size == 1024 else ["--style", "all", "--size", str(size)]
        subprocess.run([sys.executable, str(script), "--out", str(folder), *options],
                       check=True)
    expected = set()
    digest = {}
    for size in (512, 1024, 2048):
        for style, prefix in PREFIXES.items():
            trims = ["", "Hem_"] if style == "ink-double" else [""]
            for trim in trims:
                for suffix in ("BC", "N_DX", "ORM"):
                    relative = f"{style}/{size}/T_{prefix}_{trim}{suffix}.png"
                    expected.add(relative)
                    with Image.open(folder / relative) as image:
                        dimensions = (size, size // 4 if trim else size)
                        if (image.format, image.mode, image.size) != ("PNG", "RGB", dimensions):
                            raise ValueError(f"Unexpected texture format or dimensions in {relative}")
                        digest[relative] = hashlib.sha256(image.tobytes()).hexdigest()
    actual = {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}
    if actual != expected:
        raise ValueError(f"Unexpected legacy output paths: {sorted(actual ^ expected)}")
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, help="Original make_fabric.py if Git history is unavailable")
    parser.add_argument("--baseline-out", type=Path, help="Save the original decoded pixel digests as JSON")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="garment-legacy-") as staging:
        temp = Path(staging)
        reference = args.reference
        if reference is None:
            try:
                original = subprocess.check_output(["git", "show", f"{ORIGINAL}:{REPO_SCRIPT}"], cwd=ROOT)
            except (OSError, subprocess.CalledProcessError):
                parser.error("Original revision unavailable; pass --reference /path/to/original/make_fabric.py")
            reference = temp / "original.py"
            reference.write_bytes(original)
        baseline = run_and_digest(reference.resolve(), temp / "original")
        if args.baseline_out:
            args.baseline_out.write_text(json.dumps(baseline, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        current = run_and_digest(ROOT / "scripts/make_fabric.py", temp / "current")
        differences = [name for name in baseline if current[name] != baseline[name]]
        if differences:
            raise SystemExit("Legacy pixels changed in " + ", ".join(differences))
        print(f"{len(current)} legacy PNGs match the original names, dimensions, modes and decoded pixels.")


if __name__ == "__main__":
    main()
