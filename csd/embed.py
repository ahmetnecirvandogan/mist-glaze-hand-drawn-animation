"""Embed images with CSD and save the style vectors.

  frames : <root>/<condition>/<clip>/NNNN.png        -> every frame (originals = condition "none")
  outputs: <root>/<condition>/<clip>/<frame>/seed<N>/01.png .. last (13 for SVD, 24 for SVD-XT)
           (00.png is skipped: SVD's first frame closely reproduces the input)
Only complete SVD outputs (meta.json present) are used.
Writes <out>.npz (emb: N x 768 float32, L2-normalised) and <out>.jsonl (one record per row).
Usage: python csd/embed.py --kind frames|outputs --root DIR --weights DIR --out PATH [--conditions ...]
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as csd  # noqa: E402
from items import list_items  # noqa: E402


ap = argparse.ArgumentParser()
ap.add_argument("--kind", choices=["frames", "outputs"], required=True)
ap.add_argument("--root", type=Path, required=True)
ap.add_argument("--weights", type=Path, required=True, help="dir with pytorch_model.bin and REVISION")
ap.add_argument("--out", type=Path, required=True, help="output path without extension")
ap.add_argument("--conditions", nargs="*")
ap.add_argument("--batch", type=int, default=64)
args = ap.parse_args()

items = list_items(args.kind, args.root, args.conditions)
if not items:
    sys.exit(f"nothing to embed under {args.root}")
print(f"{len(items)} images", flush=True)

torch.backends.cuda.matmul.allow_tf32 = False
torch.backends.cudnn.allow_tf32 = False
dev = "cuda" if torch.cuda.is_available() else "cpu"
ckpt = args.weights / "pytorch_model.bin"
t0 = time.perf_counter()
net = csd.load(ckpt).to(dev)
embs = []
with torch.no_grad():
    for i in range(0, len(items), args.batch):
        x = torch.stack([csd.preprocess(f) for _, f in items[i:i + args.batch]]).to(dev)
        embs.append(net(x).float().cpu().numpy())
emb = np.concatenate(embs)
assert np.isfinite(emb).all() and np.allclose(np.linalg.norm(emb, axis=1), 1, atol=1e-4)

args.out.parent.mkdir(parents=True, exist_ok=True)
np.savez(args.out.with_suffix(".npz"), emb=emb)
with args.out.with_suffix(".jsonl").open("w") as fh:
    for rec, _ in items:
        fh.write(json.dumps(rec) + "\n")
meta = {"kind": args.kind, "root": str(args.root), "n": len(items), "device": dev,
        "gpu": torch.cuda.get_device_name(0) if dev == "cuda" else None, "torch": torch.__version__,
        "weights": (args.weights / "REVISION").read_text().strip(),
        "weights_sha256": hashlib.sha256(ckpt.read_bytes()).hexdigest(),
        "seconds": round(time.perf_counter() - t0, 1)}
args.out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=1))
print(json.dumps(meta), flush=True)
