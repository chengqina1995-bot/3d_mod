"""Apply an original fine diamond knit to the density channel of an EVE wear atlas."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image


def smoothstep(start, end, x):
    t = np.clip((x - start) / (end - start), 0, 1)
    return t * t * (3 - 2 * t)


def thread(phase, footprint):
    distance = abs((phase + .5) % 1 - .5)
    return 1 - smoothstep(.065 - footprint, .065 + footprint, distance)


def apply_pattern(source, output, strength=.7):
    if not 0 <= strength <= 1:
        raise ValueError("Strength must be between 0 and 1.")
    if source.resolve() == output.resolve() or output.suffix.lower() != ".png":
        raise ValueError("Choose a separate .png output.")
    with Image.open(source) as image:
        if image.mode not in ("RGB", "RGBA"):
            raise ValueError("Supply an RGB or RGBA wear atlas with retention in R and density in G.")
        pixels = np.array(image)
    height, width = pixels.shape[:2]
    if min(height, width) < 2:
        raise ValueError("The wear atlas needs at least two samples on each axis.")
    # Two leg charts share the atlas. Integer repeats meet at each leg's wrap seam.
    around, along = 28, 64
    u = (2 * np.arange(width, dtype=np.float64) / (width - 1)) % 1
    footprint = .5 * (2 * around / (width - 1) + along / (height - 1))
    for start in range(0, height, 128):
        strip = pixels[start:start + 128]
        v = 1 - np.arange(start, start + len(strip), dtype=np.float64)[:, None] / (height - 1)
        up = thread(around * u + along * v, footprint)
        down = thread(around * u - along * v, footprint)
        crossings = 1 - (1 - up) * (1 - down)
        retain, density = strip[..., 0] / 255, strip[..., 1] / 255
        # The 6759 wear chart turns sharply at the upper thigh (v about .64).
        # Finish the patterned panel below that change in yarn direction.
        leg = smoothstep(.227, .270, v) * (1 - smoothstep(.565, .625, v))
        intact = smoothstep(.65, .95, retain) * (1 - smoothstep(.05, .17, abs(density - .34)))
        delta = strength * leg * intact * (.33 * crossings - .075)
        strip[..., 1] = np.rint(255 * np.clip(density + delta, 0, 1)).astype(np.uint8)
    Image.fromarray(pixels).save(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--strength", type=float, default=.7,
                        help="Pattern contrast from 0 to 1. Default: 0.7.")
    args = parser.parse_args()
    apply_pattern(args.source, args.output, args.strength)
