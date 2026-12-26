"""I3D features of every finished SVD output video, for FVD (a second, general video metric next to CSD).

Detector: the StyleGAN-V I3D torchscript (`i3d_torchscript.pt`, sha256 in weights/i3d/SHA256), called as
StyleGAN-V does: uint8-range input [B, 3, T, H, W], rescale=True (-> [-1, 1]), resize=True (-> 224x224),
return_features=True (400-d logits before softmax). All frames of a run (14 for SVD, 25 for SVD-XT) form one video.
Writes <out>.npz (feats: N x 400) and <out>.jsonl (condition, clip, frame, seed per row).
Usage: python fvd/embed.py --outputs ~/animprot/outputs --weights ~/animprot/weights/i3d --out <prefix> [--conditions ...]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--outputs", type=Path, required=True)
ap.add_argument("--weights", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--conditions", nargs="*")
ap.add_argument("--batch", type=int, default=4)
args = ap.parse_args()

dirs = lambda p: sorted(d for d in p.iterdir() if d.is_dir() and d.name[0] not in "_.")
items = []
for cond in dirs(args.outputs):
    if args.conditions and cond.name not in args.conditions:
        continue
    for clip in dirs(cond):
        for frame in dirs(clip):
            for sd in sorted(frame.glob("seed*")):
                if not sd.name.endswith(".tmp") and (sd / "meta.json").is_file():
                    items.append(({"condition": cond.name, "clip": clip.name, "frame": frame.name,
                                   "seed": int(sd.name[4:])}, sd))
print(f"{len(items)} videos", flush=True)

torch.set_num_threads(max(1, torch.get_num_threads()))
dev = "cuda" if torch.cuda.is_available() else "cpu"
det = torch.jit.load(str(args.weights / "i3d_torchscript.pt"), map_location=dev).eval()
feats = []
with torch.no_grad():
    for i in range(0, len(items), args.batch):
        vids = []
        for _, sd in items[i:i + args.batch]:
            fr = [np.asarray(Image.open(f).convert("RGB")) for f in sorted(sd.glob("[0-9][0-9].png"))]
            vids.append(np.stack(fr).transpose(3, 0, 1, 2))  # C, T, H, W
        x = torch.from_numpy(np.ascontiguousarray(np.stack(vids), dtype=np.float32)).to(dev)  # I3D uses .view
        feats.append(det(x, rescale=True, resize=True, return_features=True).cpu().numpy())
        if (i // args.batch) % 50 == 0:
            print(f"{i + len(vids)}/{len(items)}", flush=True)
feats = np.concatenate(feats).astype(np.float64)
assert np.isfinite(feats).all()
args.out.parent.mkdir(parents=True, exist_ok=True)
np.savez(args.out.with_suffix(".npz"), feats=feats)
with args.out.with_suffix(".jsonl").open("w") as fh:
    for rec, _ in items:
        fh.write(json.dumps(rec) + "\n")
print("feature dim", feats.shape, flush=True)
