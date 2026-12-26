"""Noise control: add independent uniform noise in [-eps, eps] (integers, eps=16 -> 16/255) to every frame.

Each frame gets its own noise, as each frame gets its own Glaze/Mist perturbation. The noise is
seeded from (seed, clip, frame), so reruns give identical files.
Usage: python tools/add_noise.py --in ~/animprot/frames/none --out ~/animprot/frames/noise [--eps 16 --seed 0]
       --only 0001 0013 0025 0037 0048 --eps 3   (noise as small as Glaze's change, SVD start frames only)
"""
import argparse
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--in", dest="inp", required=True, type=Path)
ap.add_argument("--out", required=True, type=Path)
ap.add_argument("--eps", type=int, default=16)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--only", nargs="+", help="only these frame names (default: all)")
args = ap.parse_args()

for clip in sorted(p for p in args.inp.iterdir() if p.is_dir() and not p.name.startswith("_")):
    dst = args.out / clip.name
    dst.mkdir(parents=True, exist_ok=True)
    frames = [f for f in sorted(clip.glob("[0-9]*.png")) if not args.only or f.stem in args.only]
    for f in frames:
        out = dst / f.name
        if out.exists():
            continue
        x = np.asarray(Image.open(f).convert("RGB"), dtype=np.int16)
        rng = np.random.default_rng([args.seed, zlib.crc32(clip.name.encode()), int(f.stem)])
        y = np.clip(x + rng.integers(-args.eps, args.eps + 1, size=x.shape), 0, 255).astype(np.uint8)
        tmp = out.with_suffix(".tmp.png")
        Image.fromarray(y).save(tmp)
        tmp.rename(out)
    print(f"{clip.name}: {len(frames)} frames", flush=True)
