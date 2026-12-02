"""Original seamless textile tiles. All distances in the tile are in millimetres."""

from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

TILE_MM = 64.0
ROLES = ("lace", "net", "satin", "solid", "ribbon", "print")


def rgb(hexcode):
    return np.array([int(hexcode[i : i + 2], 16) for i in (1, 3, 5)], dtype=float)


def ornament(style, size, seed):
    """Draw original thread paths with wraparound, including branches crossing tile edges."""
    rng = np.random.default_rng(seed)
    base = Image.new("L", (size, size))
    accent = Image.new("L", (size, size))
    pens = [ImageDraw.Draw(base), ImageDraw.Draw(accent)]
    scale = size / TILE_MM

    def stroke(points, mm=0.65, tone=255, layer=0, fill=False):
        xs, ys = zip(*points)
        for dy in (-TILE_MM, 0, TILE_MM):
            for dx in (-TILE_MM, 0, TILE_MM):
                if max(xs) + dx < -1 or min(xs) + dx > 65 or max(ys) + dy < -1 or min(ys) + dy > 65:
                    continue
                pts = [(round((x + dx) * scale), round((y + dy) * scale)) for x, y in points]
                if fill:
                    pens[layer].polygon(pts, fill=tone)
                else:
                    pens[layer].line(pts, fill=tone, width=max(1, round(mm * scale)), joint="curve")

    def flower(x, y, r, rotation, layer):
        for i in range(5):
            a = rotation + i * 2 * pi / 5
            for frac in (1.0, 0.72):
                pts = []
                for t in np.linspace(0, 2 * pi, 33):
                    along = r * (0.46 - 0.48 * cos(t))
                    cross = frac * r * 0.245 * sin(t) * (0.75 + 0.25 * (1 - cos(t)))
                    pts.append(
                        (x + along * cos(a) - cross * sin(a), y + along * sin(a) + cross * cos(a))
                    )
                if style == "bloom" and frac == 1.0:
                    stroke(pts, tone=226, layer=layer, fill=True)
                    for j in range(2, 9):
                        length = r * j / 10
                        half_width = r * 0.19 * sin(pi * j / 10)
                        column = [
                            (
                                x + length * cos(a) - s * half_width * sin(a),
                                y + length * sin(a) + s * half_width * cos(a),
                            )
                            for s in (-1, 1)
                        ]
                        stroke(column, 0.24, 178, layer)
                stroke(pts, max(0.23, r * 0.072), 240 if frac == 1 else 166, layer)
        pts = [(x + r * 0.12 * cos(t), y + r * 0.12 * sin(t)) for t in np.linspace(0, 2 * pi, 19)]
        stroke(pts, layer=layer, fill=True)

    def leaf(x, y, length, a):
        pts = []
        for t in np.linspace(0, 2 * pi, 30):
            along = length * (1 - cos(t)) * 0.5
            cross = length * 0.18 * sin(t)
            pts.append((x + along * cos(a) - cross * sin(a), y + along * sin(a) + cross * cos(a)))
        if style == "bloom":
            stroke(pts, tone=211, fill=True)
        stroke(pts, 0.55)
        stroke([(x, y), (x + length * cos(a), y + length * sin(a))], 0.34, 210)

    if style in ("fans", "wave"):
        for y in (0, 16, 32, 48, 64):
            for offset in (0.0, 2.2, 4.6) if style == "fans" else (0.0, 3.1):
                pts = [
                    (x, y + offset + 4.4 * cos(2 * pi * x / 32)) for x in np.linspace(-2, 66, 170)
                ]
                stroke(pts, 0.85 if offset == 0 else 0.54, 240)
            for x in (8, 24, 40, 56):
                if style == "wave":
                    leaf(x, y + 2, 5, -0.65)
                else:
                    for dx in (-2, 0, 2):
                        stroke([(x + dx, y + 3), (x + dx * 0.55, y + 5.3)], 0.38, 200)
    elif style == "dots":
        for x, y in ((8, 13), (36, 22), (20, 48), (55, 56)):
            stroke(
                [(x + 0.90 * cos(t), y + 0.90 * sin(t)) for t in np.linspace(0, 2 * pi, 17)],
                layer=1,
                fill=True,
            )
    elif style == "spots":
        for i in range(24):
            x = (i % 5) * 13 + rng.uniform(-3, 3)
            y = (i // 5) * 14 + rng.uniform(-3, 3)
            a = rng.uniform(-pi, pi)
            pts = [
                (x + 3.5 * cos(a + t) * (1 + 0.18 * sin(3 * t)), y + 2.7 * sin(a + t))
                for t in np.linspace(0.22, 5.7, 24)
            ]
            stroke(pts, 1.05, 240, 1)
            stroke([(x - 1.2, y), (x + 1.1, y + 0.65)], 1.3, 144)
    elif style in ("sprigs", "meadow"):
        for x, y in ((11, 12), (43, 27), (22, 50), (56, 59)):
            a = rng.uniform(-0.5, 0.5)
            stroke([(x - 2, y + 5), (x, y), (x + 1.4, y - 3)], 0.48)
            leaf(x, y + 1, 3.0, -0.42 + a)
            flower(x + 1.2, y - 2.0, 2.5, a, 1)
    elif style == "bloom":
        for origin, phase in ((13.0, 0.0), (43.0, 2.2)):

            def branch_x(y):
                return (
                    origin + 7.4 * sin(y * 2 * pi / 64 + phase) + 2.7 * cos(y * 4 * pi / 64 + phase)
                )

            stroke([(branch_x(y), y) for y in np.linspace(-2, 66, 148)], 1.05)
            for j in range(5):
                y = (j * 12.8 + phase * 3.4) % 64
                side = 1 if j % 2 else -1
                a = -0.55 if side == 1 else -2.50
                leaf(branch_x(y), y, 7.4 if j % 3 == 0 else 4.3, a)
        for x, y, r, a in (
            (18, 19, 10.8, -0.55),
            (45, 43, 8.6, 0.10),
            (49, 8, 4.8, 0.82),
            (11, 52, 3.8, -0.45),
        ):
            flower(x, y, r, a, 0)
            if r > 8:
                flower(x, y, r * 0.51, a + 0.48, 0)
    else:
        # Two staggered vines. The path and its tangent agree at the repeat boundary.
        for origin in (9.0, 41.0):
            pts = [(origin + 6.5 * sin(y * 2 * pi / 64), y) for y in np.linspace(-2, 66, 118)]
            stroke(pts, 0.76 if style == "vine" else 0.95)
            for j in range(4):
                y = (j * 16 + (7 if origin > 10 else 0)) % 64
                x = origin + 6.5 * sin(y * 2 * pi / 64)
                direction = -1 if j % 2 else 1
                leaf(x, y, 6.1, (-0.65 if direction > 0 else -2.45))
                x2 = x + direction * 5.2
                stroke([(x, y), (x2, y - 4)], 0.48)
                flower(
                    x2,
                    y - 4,
                    4.2 if style == "vine" else 7.2,
                    rng.random(),
                    1 if style == "vine" else 0,
                )
    return [
        np.asarray(im.filter(ImageFilter.GaussianBlur(max(0.25, 0.033 * scale))), dtype=np.float32)
        / 255
        for im in (base, accent)
    ]


def save_maps(directory, palette, motif, size, seed):
    directory = Path(directory)
    directory.mkdir()
    ground, thread, accent, binding, lining = map(rgb, palette)
    row, col = np.indices((size, size), dtype=np.float32)
    u = (col + 0.5) / size
    v = (row + 0.5) / size
    twopi = 2 * np.pi
    grain = (
        0.52 * np.sin(twopi * (79 * u + 3 * v))
        + 0.31 * np.sin(twopi * (5 * u + 97 * v))
        + 0.17 * np.cos(twopi * (53 * u - 61 * v))
    )

    def cord(q, count, width):
        dist = np.abs((q * count + 0.5) % 1 - 0.5)
        aa = max(0.012, count / size * 0.52)
        return np.clip((width + aa - dist) / (2 * aa), 0, 1)

    net_width = 0.128 if motif == "bloom" else 0.085
    net = np.maximum(cord(u + v, 31, net_width), cord(u - v, 31, net_width))
    mesh = np.maximum(cord(u + 0.16 * np.sin(twopi * 6 * v) / twopi, 42, 0.10), cord(v, 48, 0.10))
    lace_pattern = motif if motif in ("bloom", "vine", "fans", "wave", "sprigs") else "bloom"
    stitch, bud = ornament(lace_pattern, size, seed)
    printed, ink = ornament(motif if motif in ("meadow", "spots", "dots") else "dots", size, seed)

    def mix(a, b, f):
        return a + (b - a) * f[..., None]

    def write(path, data):
        Image.fromarray(np.uint8(np.rint(np.clip(data, 0, 255)))).save(path)

    for role in ROLES:
        cover = np.ones_like(u)
        if role == "lace":
            cover = np.maximum.reduce([net, stitch, bud])
            color = mix(mix(ground, thread, stitch), accent, bud)
            height = 0.036 * net + 0.15 * stitch + 0.19 * bud + 0.010 * grain
            rough = 0.77 - 0.17 * np.maximum(stitch, bud) + 0.025 * grain
        elif role == "net":
            cover = mesh
            color = ground
            if motif == "bloom":
                # A fine secondary mesh under the visible point pattern, integrated at this texel scale.
                fine = np.maximum(cord(u + v, 93, 0.085), cord(u - v, 93, 0.085))
                cover = np.maximum(cover, fine)
                cover = np.maximum(cover, np.maximum(cord(u, 42, 0.135), cord(v, 48, 0.135)))
            if motif in ("fans", "bloom", "dots"):
                dot = cord(u, 9, 0.09) * cord(v, 9, 0.09)
                cover = np.maximum(cover, dot)
                color = mix(ground, thread, dot)
            if motif == "fans":
                cover = np.maximum(cover, stitch)
                color = mix(color, thread, stitch)
            height = 0.036 * cover + 0.007 * grain
            if motif == "fans":
                height += 0.14 * stitch
            rough = 0.73 + 0.034 * grain
        elif role == "satin":
            color = ground
            height = 0.009 * np.cos(twopi * (103 * u + 2 * v)) + 0.003 * grain
            rough = 0.365 + 0.034 * np.sin(twopi * (79 * u + v)) + 0.013 * grain
        elif role == "ribbon":
            color = binding
            height = 0.018 * np.cos(twopi * 108 * u) + 0.007 * grain
            rough = 0.46 + 0.045 * grain
        elif role == "print":
            color = mix(mix(ground, thread, printed), accent, ink)
            if motif == "dots":
                heather = (
                    np.sin(twopi * (6 * u + 79 * v)) * 0.5
                    + np.cos(twopi * (9 * u - 163 * v)) * 0.3
                    + np.sin(twopi * (14 * u + 49 * v)) * 0.2
                )
                color *= 1 + 0.095 * heather[..., None]
            height = 0.015 * grain
            rough = 0.73 + 0.033 * grain
        else:
            color = lining
            height = 0.012 * grain
            rough = 0.68 + 0.03 * grain
        color = color * (1 + 0.038 * grain[..., None])
        # Pixel rows increase downward whereas tangent V increases upward.
        dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * (size / (2 * TILE_MM))
        dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * (size / (2 * TILE_MM))
        normal = np.stack((-dx, dy, np.ones_like(u)), axis=-1)
        normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
        for suffix, data in [
            ("BC", color),
            ("N_GL", (normal * 0.5 + 0.5) * 255),
            ("Rough", rough * 255),
            ("Coverage", cover * 255),
        ]:
            write(directory / f"{role}_{suffix}.png", data)
