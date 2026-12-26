"""How visible is each protection: LPIPS (Zhang et al., 2018) of the protected frame vs the unprotected one.

LPIPS is computed at native resolution on the SVD start frames, with both standard backbones (AlexNet, VGG-16).
0 = identical, higher = more visible.
Usage: python tools/lpips_score.py --frames $DATA_ROOT/frames --conditions glaze mist noise --out <tsv>
Needs: pip package lpips 0.1.4; torchvision's AlexNet and VGG-16 weights under $TORCH_HOME/hub/checkpoints.
"""
import argparse
from pathlib import Path

import lpips
import numpy as np
import torch
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--frames", type=Path, required=True)
ap.add_argument("--conditions", nargs="+", required=True)
ap.add_argument("--only", nargs="+", default=["0001", "0013", "0025", "0037", "0048"])
ap.add_argument("--out", type=Path, required=True)
args = ap.parse_args()


def read(p):  # lpips expects RGB in [-1, 1]
    a = np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) / 127.5 - 1
    return torch.from_numpy(a).permute(2, 0, 1)[None]


nets = {n: lpips.LPIPS(net=n, verbose=False).eval() for n in ("alex", "vgg")}
clips = sorted(p.name for p in (args.frames / "none").iterdir() if p.is_dir() and p.name[0] not in "_.")
with args.out.open("w") as fh, torch.no_grad():
    fh.write("condition\tclip\tframe\tlpips_alex\tlpips_vgg\n")
    x = read(args.frames / "none" / clips[0] / f"{args.only[0]}.png")
    assert all(float(f(x, x)) == 0 for f in nets.values()), "identical images must score 0"
    for c in args.conditions:
        vals = []
        for clip in clips:
            for f in args.only:
                a, b = (read(args.frames / d / clip / f"{f}.png") for d in ("none", c))
                v = [float(nets[n](a, b)) for n in ("alex", "vgg")]
                vals.append(v)
                fh.write(f"{c}\t{clip}\t{f}\t{v[0]:.5f}\t{v[1]:.5f}\n")
        m, q = np.mean(vals, 0), np.array(vals)
        print(f"{c:12s} {len(vals)} frames  alex {m[0]:.4f} ({q[:, 0].min():.4f}-{q[:, 0].max():.4f})  "
              f"vgg {m[1]:.4f} ({q[:, 1].min():.4f}-{q[:, 1].max():.4f})", flush=True)
