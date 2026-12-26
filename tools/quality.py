"""How visibly each condition changes the frames: PSNR and SSIM of every frame vs frames/none.

SSIM as Wang et al. 2004 on luminance (BT.601 Y), Gaussian window sigma 1.5 (11x11),
K1 0.01, K2 0.03, data range 255. PSNR on RGB.
Usage: python tools/quality.py --frames ~/animprot/frames --out <tsv> [--conditions ...]
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


def luma(a):
    return a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114


def ssim(x, y, L=255.0):
    f = lambda z: gaussian_filter(z, 1.5, truncate=3.5)
    c1, c2 = (0.01 * L) ** 2, (0.03 * L) ** 2
    mx, my = f(x), f(y)
    vx, vy, cxy = f(x * x) - mx * mx, f(y * y) - my * my, f(x * y) - mx * my
    return float(np.mean(((2 * mx * my + c1) * (2 * cxy + c2)) / ((mx * mx + my * my + c1) * (vx + vy + c2))))


ap = argparse.ArgumentParser()
ap.add_argument("--frames", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--conditions", nargs="*")
args = ap.parse_args()

base = args.frames / "none"
conds = args.conditions or sorted(p.name for p in args.frames.iterdir()
                                  if p.is_dir() and p.name not in ("none", "test") and p.name[0] not in "_.")
args.out.parent.mkdir(parents=True, exist_ok=True)
with args.out.open("w") as fh:
    fh.write("condition\tclip\tframe\tpsnr\tssim\n")
    print(f"{'condition':14s} frames  PSNR dB  SSIM")
    for c in conds:
        ps, ss = [], []
        for clip in sorted(p for p in (args.frames / c).iterdir() if p.is_dir() and p.name[0] not in "_."):
            for f in sorted(clip.glob("[0-9]*.png")):
                a = np.asarray(Image.open(base / clip.name / f.name).convert("RGB"), dtype=np.float64)
                b = np.asarray(Image.open(f).convert("RGB"), dtype=np.float64)
                mse = np.mean((a - b) ** 2)
                p = 10 * np.log10(255 ** 2 / mse) if mse > 0 else float("inf")
                s = ssim(luma(a), luma(b))
                ps.append(p)
                ss.append(s)
                fh.write(f"{c}\t{clip.name}\t{f.stem}\t{p:.3f}\t{s:.5f}\n")
        print(f"{c:14s} {len(ps):6d}  {np.mean(ps):7.2f}  {np.mean(ss):.4f}", flush=True)
