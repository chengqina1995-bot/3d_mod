"""Generate tileable garment swatches in UE's BC, DirectX normal and ORM convention."""
import argparse
import json
import numbers
import re
import warnings
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from fabric_sources import ALLOWED_RESOLUTIONS, FabricSourceError, load_catalog, resolve_source


FABRICS = load_catalog("fabrics.json", "fabrics")
TAU = np.float32(2 * np.pi)
OVERRIDES = {"tile_mm", "stitch_mm", "relief_mm", "roughness", "roughness_variation",
             "sheen_weight", "sheen_roughness"}


def _pair(value):
    if len(value) != 2 or not all(isinstance(v, numbers.Real) and np.isfinite(v) and v > 0 for v in value):
        raise ValueError("Expected two positive physical dimensions [width_mm, height_mm]")
    return list(map(float, value))


def get_fabric(fabric_id, overrides=None):
    """Return an independent, validated fabric definition; the sheet footprint is [W,H] mm."""
    if fabric_id not in FABRICS:
        raise ValueError(f"Unknown fabric {fabric_id!r}. Available: {', '.join(FABRICS)}")
    spec = dict(FABRICS[fabric_id], id=fabric_id)
    if overrides:
        unknown = set(overrides) - OVERRIDES
        if unknown:
            raise ValueError(f"{fabric_id}: unknown fabric parameters {sorted(unknown)}")
        spec.update(overrides)
    spec["tile_mm"] = _pair(spec["tile_mm"])
    spec["stitch_mm"] = _pair(spec["stitch_mm"])
    for k, lo, hi in (("roughness", 0, 1), ("roughness_variation", 0, 1), ("relief_mm", 0, 5),
                      ("sheen_weight", 0, 1), ("sheen_roughness", 0, 1)):
        if not isinstance(spec[k], numbers.Real) or not lo <= spec[k] <= hi:
            raise ValueError(f"{fabric_id}.{k} must fall between {lo} and {hi}")
    spec["source_ids"] = list(spec["source_ids"])
    return spec


def _rgb(color):
    if isinstance(color, str):
        if not re.fullmatch("#?[a-fA-F0-9]{6}", color):
            raise ValueError("Color must be a six-digit sRGB hex value")
        color = tuple(bytes.fromhex(color.lstrip("#")))
    rgb = np.asarray(color, dtype=np.float32)
    if rgb.shape != (3,) or not np.all(np.isfinite(rgb) & (rgb >= 0) & (rgb <= 255)):
        raise ValueError("Color must contain three sRGB byte values")
    s = rgb / 255
    return np.where(s <= .04045, s / 12.92, ((s + .055) / 1.055) ** 2.4)


def _byte(x):
    return np.rint(np.clip(x, 0, 1) * 255).astype(np.uint8)


def _resize(array, dims):
    if array.shape[:2] == dims[::-1]:
        return np.ascontiguousarray(array)
    return np.array(Image.fromarray(array).resize(dims, Image.Resampling.LANCZOS))


def _normal(height, mm, dims):
    w, h = height.shape[1], height.shape[0]
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * (w / (2 * mm[0]))
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * (h / (2 * mm[1]))
    factor = .5 / np.sqrt(1 + dx * dx + dy * dy)
    norm = np.stack((.5 - dx * factor, .5 - dy * factor, .5 + factor), axis=-1)
    return _resize(_byte(norm), dims)


def _normalise_normals(norm, strength=1.0):
    vec = norm.astype(np.float32) / 127.5 - 1
    vec[..., :2] *= strength
    length = np.maximum(np.linalg.norm(vec, axis=-1, keepdims=True), 1e-6)
    return _byte(.5 + .5 * vec / length)


def _maps(spec, dims, color):
    tile = spec["tile_mm"]
    # Complete knitting and weaving repeats meet across both wrap boundaries.
    columns, rows = [max(4, 4 * round(mm / pitch / 4)) for mm, pitch in zip(tile, spec["stitch_mm"])]
    w, h = dims
    sw, sh = max(w, min(3 * columns, 1536)), max(h, min(3 * rows, 1536))
    u = ((np.arange(sw, dtype=np.float32) + .5) / sw)[None, :]
    v = ((np.arange(sh, dtype=np.float32) + .5) / sh)[:, None]
    gx = columns * u + .045 * np.sin(TAU * (3 * v + u))
    gy = rows * v + .045 * np.sin(TAU * (5 * u - v))
    warp = .5 + .5 * np.cos(TAU * gx)
    weft = .5 + .5 * np.cos(TAU * gy)
    kind = spec["structure"]
    if kind in {"jersey", "rib-2x2", "interlock"}:
        # Chevrons form courses; two raised wales alternate with two recessed wales on the cuff.
        chevron = 2 * np.abs((gx + .5) % 1 - .5)
        loop = (.5 + .5 * np.cos(TAU * (gy - .76 * chevron))) ** 2
        if kind == "rib-2x2":
            ridge = .5 + .5 * np.tanh(2 * np.cos(TAU * (gx - .5) / 4))
            yarn = .72 * ridge + .21 * loop + .07 * warp
        elif kind == "interlock":
            back = (.5 + .5 * np.cos(TAU * (gy + .58 * chevron + .5))) ** 2
            yarn = .47 * loop + .36 * back + .17 * warp
        else:
            yarn = .68 * loop + .32 * warp
    elif kind == "elastic":
        yarn = .72 * weft ** 1.8 + .28 * warp
    elif kind in {"plain-weave", "twill"}:
        if kind == "plain-weave":
            over = .5 + .5 * np.cos(.5 * TAU * gx) * np.cos(.5 * TAU * gy)
        else:
            over = .5 + .5 * np.sin(TAU * (gx - gy) / 4)
        yarn = over * warp + (1 - over) * weft
    else:
        raise ValueError(f"Unsupported fabric structure {kind!r}")
    grain = (.40 * np.sin(TAU * (5*u + 7*v)) * np.sin(TAU * (9*u - 4*v))
             + .23 * np.cos(TAU * (23*u + 11*v)) + .17 * np.cos(TAU * (17*v - 3*u)))
    relief = spec["relief_mm"] * (yarn + .09 * grain)
    variation = 1 + .14 * (yarn - .5) + .022 * grain
    linear = variation[..., None] * _rgb(color)
    srgb = np.where(linear <= .0031308, 12.92 * linear, 1.055 * linear ** (1/2.4) - .055)
    rough = spec["roughness"] + spec["roughness_variation"] * (grain - .70 * (yarn - .5))
    orm = np.zeros((h, w, 3), np.uint8)
    orm[..., 0] = 255
    orm[..., 1] = _resize(_byte(rough), dims)
    return {"BC": _resize(_byte(srgb), dims), "N_DX": _normalise_normals(_normal(relief, tile, dims)), "ORM": orm}


def _source_channel(value, mode):
    if isinstance(value, np.ndarray):
        if value.dtype != np.uint8:
            raise ValueError("Injected pixel arrays must be uint8")
        img = Image.fromarray(value)
        return np.array(img.convert(mode))
    with Image.open(value) as img:
        return np.array(img.convert(mode))


def make_region_maps(fabric_id, size, color=None, source_maps=None, *, overrides=None):
    """Return RGB uint8 BC, N_DX and ORM. size is an integer or (width, height).

    Optional scanned N_DX and Rough maps cover the full physical scan in _meta.tile_mm.
    Neutral data maps preserve the recipe's sRGB dye. A lone digital mask has AO=1, metal=0.
    """
    if isinstance(size, numbers.Integral):
        size = (size, size)
    if len(size) != 2 or not all(isinstance(n, numbers.Integral) and 8 <= n <= 4096 for n in size):
        raise ValueError("Choose a (width,height) or square size in 8..4096")
    dims = tuple(map(int, size))
    spec = get_fabric(fabric_id, overrides)
    overrides = overrides or {}
    if source_maps and source_maps.get("_meta", {}).get("tile_mm") and "tile_mm" not in overrides:
        spec["tile_mm"] = _pair(source_maps["_meta"]["tile_mm"])
    maps = _maps(spec, dims, spec["dye"] if color is None else color)
    if source_maps:
        if not {"Rough", "N_DX"} <= source_maps.keys():
            raise ValueError("Inject source maps with both Rough and N_DX channels")
        norm = _source_channel(source_maps["N_DX"], "RGB")
        rough = _source_channel(source_maps["Rough"], "L")
        if norm.shape[:2] != rough.shape:
            raise ValueError("Injected normal and roughness maps must cover the same pixels")
        # An authored relief override scales the scan's slope relative to the preset.
        default = FABRICS[fabric_id]
        strength = spec["relief_mm"] / default["relief_mm"]
        maps["N_DX"] = _normalise_normals(_resize(norm, dims), strength)
        rough = _resize(rough, dims)
        if {"roughness", "roughness_variation"} & overrides.keys():
            scan = rough.astype(np.float32) / 255
            midpoint = scan.mean()
            contrast = spec["roughness_variation"] / default["roughness_variation"]
            rough = _byte(overrides.get("roughness", midpoint) + (scan - midpoint) * contrast)
        maps["ORM"][..., 1] = rough
    return maps


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fabric", required=True, choices=FABRICS)
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--color", help="sRGB dye, e.g. '#69684C'")
    ap.add_argument("--roughness", type=float)
    ap.add_argument("--relief-mm", type=float)
    ap.add_argument("--sheen-weight", type=float, help="Fibre sheen weight in manifest (0..1)")
    ap.add_argument("--sheen-roughness", type=float, help="Fibre sheen roughness in manifest (0..1)")
    ap.add_argument("--stitch-mm", nargs=2, type=float, metavar=("WALE", "COURSE"))
    ap.add_argument("--tile-mm", nargs=2, type=float, metavar=("WIDTH", "HEIGHT"))
    ap.add_argument("--source", help="Asset ID from config/sources.json")
    ap.add_argument("--cache", type=Path, help="Local cache (defaults to OUT/source-cache)")
    ap.add_argument("--source-resolution", choices=ALLOWED_RESOLUTIONS, default="1k")
    ap.add_argument("--download", action="store_true", help="Allow official downloads when verified cache is missing")
    ap.add_argument("--strict-source", action="store_true", help="Error if the selected source is unavailable")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    if args.download and not args.source:
        ap.error("--download needs an explicit --source")
    source, fallback = None, None
    if args.source:
        try:
            source = resolve_source(args.source, args.cache or args.out / "source-cache",
                                    args.source_resolution, args.download)
        except FabricSourceError as err:
            if args.strict_source:
                ap.error(str(err))
            fallback = str(err)
            warnings.warn(f"Using procedural {args.fabric}. {fallback}", stacklevel=1)
    overrides = {k: v for k, v in vars(args).items() if k in OVERRIDES and v is not None}
    spec = get_fabric(args.fabric, overrides)
    maps = make_region_maps(args.fabric, args.size, args.color, source, overrides=overrides)
    args.out.mkdir(parents=True, exist_ok=True)
    report = {"fabric": args.fabric, "parameters": spec, "dye": args.color or spec["dye"],
              "tile_mm": (source["_meta"]["tile_mm"] if source and "tile_mm" not in overrides else spec["tile_mm"]),
              "size_px": [args.size, args.size], "normal": "DirectX", "orm": ["AO", "roughness", "metallic"],
              "requested_source": args.source, "source": source["_meta"] if source else None,
              "fallback_reason": fallback}
    with TemporaryDirectory(dir=args.out) as tmp:
        staging = Path(tmp)
        staged = []
        for ch, pixels in maps.items():
            path = staging / f"{args.fabric}_{ch}.png"
            Image.fromarray(pixels).save(path)
            staged.append(path)
        manifest = staging / "manifest.json"
        manifest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for path in [*staged, manifest]:
            path.replace(args.out / path.name)


if __name__ == "__main__":
    main()
