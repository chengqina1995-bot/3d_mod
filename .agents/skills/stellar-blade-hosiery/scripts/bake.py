"""Bake stocking coverage into a copy of the body's sRGB base color (NumPy + Pillow)."""
from pathlib import Path
import argparse
import re
import numpy as np
from PIL import Image

PRESET = Path(__file__).resolve().parents[1] / "assets/eve62_uv.npz"
ORIGINAL_YARN = np.array([.013, .010, .014], dtype=np.float32)


def yarn_color(value):
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", value):
        raise argparse.ArgumentTypeError("Use a six-digit sRGB color, such as #4A3026.")
    rgb = np.frombuffer(bytes.fromhex(value.lstrip("#")), dtype=np.uint8).astype(np.float32) / 255
    return np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)


def density_factor(value):
    factor = float(value)
    if not 0 <= factor <= 2:
        raise argparse.ArgumentTypeError("Density must be between 0 and 2.")
    return factor


def sample(atlas, coords):
    height, width = atlas.shape[:2]
    x = np.clip(coords[:, 0] * width - .5, 0, width - 1)
    y = np.clip(coords[:, 1] * height - .5, 0, height - 1)
    j, i = x.astype(int), y.astype(int)
    j1, i1 = np.minimum(j + 1, width - 1), np.minimum(i + 1, height - 1)
    fx, fy = (x - j)[:, None], (y - i)[:, None]
    return ((1-fy)*((1-fx)*atlas[i,j]+fx*atlas[i,j1])
            + fy*((1-fx)*atlas[i1,j]+fx*atlas[i1,j1]))


def pad_islands(raw, *, wrap):
    field = raw.copy()
    for _ in range(8):
        previous = field.copy()
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            neighbor = np.roll(previous, step, axis=axis)
            if not wrap:
                border = 0 if step > 0 else -1
                np.swapaxes(neighbor, 0, axis)[border] = np.nan
            np.copyto(field, neighbor, where=~np.isfinite(field) & np.isfinite(neighbor))
    return field


def coverage_map(body, wear, atlas, size, *, raw=False):
    cov = np.full((size,size), np.nan, np.float32)
    for dest, source in zip(body, wear):
        pts = dest*size-.5
        lo = np.maximum(0,np.ceil(pts.min(axis=0)).astype(int))
        hi = np.minimum(size-1,np.floor(pts.max(axis=0)).astype(int))
        if (hi < lo).any():
            continue
        a,b = pts[1:]-pts[0]
        det = a[0]*b[1]-a[1]*b[0]
        if abs(det)<1e-7:
            continue
        yy,xx = np.mgrid[lo[1]:hi[1]+1,lo[0]:hi[0]+1]
        x,y = xx-pts[0,0],yy-pts[0,1]
        u,v = (x*b[1]-y*b[0])/det,(a[0]*y-a[1]*x)/det
        inside = (u>=-.00002)&(v>=-.00002)&(u+v<=1.00002)
        coords = source[0]+u[inside,None]*(source[1]-source[0])+v[inside,None]*(source[2]-source[0])
        strength,density = sample(atlas,coords).T[:2]
        t = np.clip((1-coords[:,1]-.174)/.053,0,1)
        strength = np.clip(strength+1-t*t*(3-2*t),0,1)
        cov[yy[inside],xx[inside]] = np.clip(strength*(density+.115),0,.90)
    if not np.isfinite(cov).any():
        raise ValueError("No triangles covered the target texture. Check UV coordinates.")
    if raw:
        return cov
    return np.nan_to_num(pad_islands(cov, wrap=True), nan=.46)[..., None]


def bake(args):
    coverage_out = getattr(args, "coverage_out", None)
    outputs = [args.output] if coverage_out is None else [args.output, coverage_out]
    destinations = {path.resolve() for path in outputs}
    if len(destinations) != len(outputs) or destinations.intersection(p.resolve() for p in (args.skin,args.wear,args.uv)):
        raise ValueError("Use distinct paths for both outputs and all inputs.")
    if coverage_out is not None and coverage_out.suffix.lower() != ".png":
        raise ValueError("Use a lossless .png file for the coverage mask.")
    for path in outputs:
        if not path.parent.is_dir() or path.is_dir():
            raise ValueError(f"Choose a file inside an existing output directory: {path}")
    with np.load(args.uv,allow_pickle=False) as pairs:
        body,wear = pairs["body_uv"],pairs["wear_uv"]
    if body.shape != wear.shape or body.ndim!=3 or body.shape[1:]!=(3,2) or not all(np.isfinite(x).all() for x in (body,wear)):
        raise ValueError("Supply matching finite UV arrays with shape (triangles,3,2).")
    size = 2048
    skin = np.array(Image.open(args.skin).convert("RGBA").resize((size,size),Image.Resampling.LANCZOS))
    atlas = np.asarray(Image.open(args.wear).convert("RGB"),dtype=np.float32)/255
    raw = coverage_map(body, wear, atlas, size, raw=True)
    # Retain the established color bake, including its wrapped gutter and unused-space fill.
    cov = np.nan_to_num(pad_islands(raw, wrap=True), nan=.46)[..., None]
    cov = np.clip(cov * args.density, 0, 1)
    rgb = skin[:,:,:3].astype(np.float32)/255
    linear = np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    linear = linear*(1-cov)+args.color*cov
    result = np.where(linear<=.0031308,12.92*linear,1.055*linear**(1/2.4)-.055)
    skin[:,:,:3] = np.rint(np.clip(result,0,1)*255).astype(np.uint8)
    Image.fromarray(skin).save(args.output)
    if coverage_out is not None:
        # A standalone data mask needs a bounded gutter and zero coverage outside it.
        mask = np.nan_to_num(pad_islands(raw, wrap=False), nan=0)
        mask = np.clip(mask * args.density, 0, 1)
        Image.fromarray(np.rint(mask * 255).astype(np.uint8)).save(coverage_out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("skin","wear","output"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--uv",type=Path,default=PRESET)
    parser.add_argument("--coverage-out", type=Path, metavar="MASK.png",
                        help="Also save effective yarn coverage as a linear grayscale PNG in body UVs.")
    parser.add_argument("--density", type=density_factor, default=1.0,
                        help="Coverage multiplier, 0 to 2. Lower is sheerer. Default: 1 (6759).")
    parser.add_argument("--color", type=yarn_color, default=ORIGINAL_YARN,
                        help="Yarn tint in sRGB hex, e.g. #4A3026. Default: original 6759 near-black.")
    bake(parser.parse_args())

