"""Frame-averaging attacker: average away per-frame protection before SVD.

If per-frame protection gives every held copy of a drawing its own independent perturbation, an attacker
can average the copies: the drawing stays, the perturbations partly cancel (noise falls by ~sqrt(copies)).
  held:       every frame -> mean of all frames in the clip that show the same drawing (manifest `drawing`)
  neighbours: every frame -> mean of frames t-1, t, t+1 of the same clip (works without hold information)
Input is a frames dir (<clip>/<frame>.png), e.g. a protected condition or its decoded H.264 copy.
Usage: python tools/average_held.py --in ~/animprot/frames/mist_crf32 --manifest ~/animprot/frames/none/_manifest.jsonl \
           --out ~/animprot/frames/mist_crf32_avg [--mode held|neighbours]
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--in", dest="inp", type=Path, required=True)
ap.add_argument("--manifest", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--mode", choices=["held", "neighbours"], default="held")
args = ap.parse_args()

rows = [json.loads(l) for l in args.manifest.open()]
clips = defaultdict(list)
for m in rows:
    clips[m["clip"]].append(m)

load = lambda clip, frame: np.asarray(Image.open(args.inp / clip / f"{frame}.png").convert("RGB"), dtype=np.float64)
for clip, ms in clips.items():
    ms.sort(key=lambda m: m["timeline"])
    groups = defaultdict(list)
    for m in ms:
        groups[m["drawing"]].append(m["frame"])
    sizes = []
    for i, m in enumerate(ms):
        dst = args.out / clip / f"{m['frame']}.png"
        src = groups[m["drawing"]] if args.mode == "held" else [x["frame"] for x in ms[max(0, i - 1): i + 2]]
        sizes.append(len(src))
        if dst.exists():
            continue
        img = np.mean([load(clip, f) for f in src], axis=0)
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(".tmp.png")
        Image.fromarray(np.clip(np.rint(img), 0, 255).astype(np.uint8)).save(tmp)
        tmp.rename(dst)
    n = sum(s > 1 for s in sizes)
    print(f"{clip}: {n}/{len(ms)} frames averaged, mean {np.mean([s for s in sizes if s > 1] or [0]):.1f} copies")
