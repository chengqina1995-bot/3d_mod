"""Generate original woven fabric maps for UE4, using NumPy and Pillow."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image


# Dye colours are sRGB bytes. One tile represents a 100 mm square of cut cloth.
# Each stripe is (centre, width, dye index) in one repeat of the tartan sett.
STYLES = {
    "ink-double": {
        "name": "Ink", "dyes": [(29, 30, 35)], "stripes": [],
        "roughness": .83, "threads": 112, "relief_mm": .059,
    },
    "slate-check": {
        "name": "Slate", "dyes": [(64, 79, 92), (39, 51, 65), (89, 102, 113), (118, 120, 105)],
        "stripes": [(.20, .26, 1), (.72, .11, 1), (.17, .024, 2), (.24, .019, 2),
                    (.49, .016, 3), (.76, .022, 2)],
        "roughness": .80, "threads": 120, "relief_mm": .052,
    },
    "wine-check": {
        "name": "Wine", "dyes": [(104, 30, 43), (36, 27, 35), (108, 47, 56), (124, 96, 81)],
        "stripes": [(.24, .40, 1), (.78, .095, 1), (.19, .030, 2), (.28, .024, 2),
                    (.55, .015, 3), (.82, .016, 2)],
        "roughness": .78, "threads": 120, "relief_mm": .047,
    },
    "soft-white": {
        "name": "White", "dyes": [(215, 212, 205)], "stripes": [],
        "roughness": .73, "threads": 136, "relief_mm": .036,
    },
}


def sample_noise(rng, size, cells):
    """Smooth periodic value noise, including across both texture edges."""
    grid = rng.uniform(-1, 1, (cells, cells)).astype(np.float32)
    x = (np.arange(size, dtype=np.float32) + .5) * cells / size
    i = x.astype(np.int32)
    t = x - i
    t = (t * t * (3 - 2 * t)).astype(np.float32)
    j = (i + 1) % cells
    top = (1 - t) * grid[i[:, None], i] + t * grid[i[:, None], j]
    bottom = (1 - t) * grid[j[:, None], i] + t * grid[j[:, None], j]
    return (1 - t[:, None]) * top + t[:, None] * bottom


def linear_color(rgb):
    s = np.asarray(rgb, dtype=np.float32) / 255
    return np.where(s <= .04045, s / 12.92, ((s + .055) / 1.055) ** 2.4)


def byte_image(data):
    return np.rint(255 * np.clip(data, 0, 1)).astype(np.uint8)


def srgb(linear):
    return byte_image(np.where(linear <= .0031308, 12.92 * linear,
                               1.055 * np.maximum(linear, 0) ** (1 / 2.4) - .055))


def stripe(x, centre, width, pixel):
    distance = np.abs((x - centre + .5) % 1 - .5)
    return np.clip((width * .5 - distance) / pixel + .5, 0, 1)


def dye_sequence(spec, size, threads):
    # Dye entire yarns, so a pinstripe is still a set of woven threads in a close-up.
    positions = (np.arange(threads, dtype=np.float32) + .5) / threads
    dyes = np.broadcast_to(linear_color(spec["dyes"][0]), (threads, 3)).copy()
    for centre, width, index in spec["stripes"]:
        weight = stripe(positions, centre, width, 1 / threads)[:, None]
        dyes += weight * (linear_color(spec["dyes"][index]) - dyes)
    yarn = ((np.arange(size) + .5) * threads / size).astype(int)
    return dyes[yarn]


def normal_dx(height_mm, pixel_mm):
    # Both derivatives are in the direction of increasing image coordinates.
    dx = (np.roll(height_mm, -1, 1) - np.roll(height_mm, 1, 1)) / (2 * pixel_mm)
    dy = (np.roll(height_mm, -1, 0) - np.roll(height_mm, 1, 0)) / (2 * pixel_mm)
    xyz = np.stack((-dx, -dy, np.ones_like(dx)), axis=-1)
    xyz /= np.linalg.norm(xyz, axis=-1, keepdims=True)
    return byte_image(.5 + .5 * xyz)


def make_maps(style, size):
    spec = STYLES[style]
    threads = spec["threads"]
    t = (np.arange(size, dtype=np.float32) + .5) / size
    u, v = t[None, :], t[:, None]
    phase = np.float32(2 * np.pi)
    rng = np.random.default_rng(24783)
    grain = .6 * sample_noise(rng, size, 31) + .4 * sample_noise(rng, size, 71)
    warp_pos = threads * u + .048 * np.sin(phase * (9 * v + 2 * u))
    weft_pos = threads * v + .055 * np.sin(phase * (7 * u - 3 * v))
    warp = .5 - .5 * np.cos(phase * warp_pos)
    weft = .5 - .5 * np.cos(phase * weft_pos)
    # A four-yarn twill repeat. The exposed yarn direction changes across the diagonal.
    twill = .5 + .5 * np.sin(phase * (warp_pos - weft_pos + .5) / 4)
    warp_weight = (.13 + .87 * warp) * (.24 + .76 * twill)
    weft_weight = (.13 + .87 * weft) * (1 - .76 * twill)
    balance = (warp_weight / (warp_weight + weft_weight))[..., None]
    yarns = dye_sequence(spec, size, threads)
    pigment = yarns[None, :, :] * balance + yarns[:, None, :] * (1 - balance)
    yarn_height = warp_weight + weft_weight
    yarn_index = (t * threads).astype(int)
    dye_lot = rng.uniform(-1, 1, (2, threads)).astype(np.float32)
    yarn_variation = balance[..., 0] * dye_lot[0, yarn_index][None, :] + (1 - balance[..., 0]) * dye_lot[1, yarn_index][:, None]
    fibre = 1 + .095 * (yarn_height - .68) + .18 * grain + .075 * yarn_variation
    height = spec["relief_mm"] * (yarn_height + .24 * grain)
    rough = np.clip(spec["roughness"] + .048 * grain - .034 * (yarn_height - .68), 0, 1)
    orm = byte_image(np.stack((np.ones_like(rough), rough, np.zeros_like(rough)), axis=-1))
    maps = {"BC": srgb(pigment * fibre[..., None]),
            "N_DX": normal_dx(height, 100 / size), "ORM": orm}
    if style == "ink-double":
        # A 100 x 25 mm trim UV strip. Its bottom row is the physical garment edge.
        n = size // 4
        dist = ((np.arange(n, dtype=np.float32)[::-1] + .5) * 25 / n)[:, None]
        mm_per_pixel = 100 / size
        band = np.zeros_like(dist)
        for centre, width in ((4.3, 2.0), (10.0, 3.0)):
            band += np.clip((width / 2 - abs(dist - centre)) / mm_per_pixel + .5, 0, 1)
        hem_pigment = pigment[-n:] * (1 - band[..., None]) + linear_color((198, 193, 178)) * band[..., None]
        maps["Hem_BC"] = srgb(hem_pigment * fibre[-n:, :, None])
        maps["Hem_N_DX"] = maps["N_DX"][-n:]
        hem_orm = orm[-n:].copy()
        hem_orm[..., 1] = byte_image(rough[-n:] - .045 * band)
        maps["Hem_ORM"] = hem_orm
    return maps


def write_style(output, style, size):
    target = output / style / str(size)
    target.mkdir(parents=True, exist_ok=True)
    maps = make_maps(style, size)
    with TemporaryDirectory(dir=target) as staging:
        files = []
        for suffix, pixels in maps.items():
            name = f"T_{STYLES[style]['name']}_{suffix}.png"
            staged = Path(staging) / name
            Image.fromarray(pixels).save(staged)
            files.append(staged)
        for path in files:
            path.replace(target / path.name)
    print(f"{style}: {len(maps)} maps in {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--style", choices=["all", *STYLES], default="all")
    parser.add_argument("--size", choices=(512, 1024, 2048), type=int, default=1024)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    for selected in (STYLES if args.style == "all" else [args.style]):
        write_style(args.out, selected, args.size)

