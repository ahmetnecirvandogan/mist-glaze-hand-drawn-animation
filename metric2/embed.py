"""Second style measure: VGG-16 feature statistics (per-channel mean and std at five layers).

Channel means and standard deviations of VGG features carry an image's style without its layout
(Huang & Belongie 2017, AdaIN; a compact relative of Gatys et al.'s Gram matrices). Layers relu1_2,
relu2_2, relu3_3, relu4_3, relu5_3 (Johnson et al. 2016), images at native resolution, ImageNet
weights (torchvision vgg16-397923af.pth).

Vector: 2 x (64+128+256+512+512) = 2944 statistics, each z-scored with the mean/std over the
unprotected original frames (condition "none"), every layer block scaled to unit length, then the
whole vector to unit length, so cosine similarity weights the five layers equally. The std is floored
at 0.1 x the median of its layer, so channels that are silent on the originals cannot dominate.
Same file layout as csd/embed.py (<out>.npz with emb, <out>.jsonl), so csd/score.py scores it.

Usage: python metric2/embed.py --kind frames --root DIR --weights vgg16-397923af.pth --out PATH
       python metric2/embed.py --kind outputs --root DIR --weights ... --norm <frames out>.npz --out PATH
"""
import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "csd"))
from items import list_items  # noqa: E402

CFG = [64, 64, "M", 128, 128, "M", 256, 256, 256, "M", 512, 512, 512, "M", 512, 512, 512]
TAPS = (3, 8, 15, 22, 29)  # indices in vgg16.features of relu1_2, relu2_2, relu3_3, relu4_3, relu5_3
WIDTHS = (64, 128, 256, 512, 512)
MEAN = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
STD = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)


class VGGStats(torch.nn.Module):
    def __init__(self, weights):
        super().__init__()
        layers, c = [], 3
        for v in CFG:
            if v == "M":
                layers.append(torch.nn.MaxPool2d(2, 2))
            else:
                layers += [torch.nn.Conv2d(c, v, 3, padding=1), torch.nn.ReLU()]
                c = v
        self.features = torch.nn.Sequential(*layers)
        sd = torch.load(weights, map_location="cpu")
        self.features.load_state_dict({k[9:]: v for k, v in sd.items() if k.startswith("features.")})
        self.eval()

    def forward(self, x):
        x = (x - MEAN.to(x)) / STD.to(x)
        out = []
        for i, layer in enumerate(self.features):
            x = layer(x)
            if i in TAPS:
                f = x.flatten(2)
                out += [f.mean(2), f.std(2)]
            if i == TAPS[-1]:
                break
        return torch.cat(out, 1)


def load_image(path):
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float32) / 255
    return torch.from_numpy(a).permute(2, 0, 1)


def floor_sd(sd):
    out, i = sd.copy(), 0
    for w in np.repeat(WIDTHS, 2):  # each layer: w channel means, then w channel stds
        out[i:i + w] = np.maximum(sd[i:i + w], 0.1 * np.median(sd[i:i + w]))
        i += w
    assert i == len(sd) and (out > 0).all()
    return out


def normalise(raw, mu, sd):
    z = (raw - mu) / sd
    blocks, i = [], 0
    for w in WIDTHS:  # forward() writes [mean, std] per layer, so a layer is 2w consecutive columns
        b = z[:, i:i + 2 * w]
        blocks.append(b / np.linalg.norm(b, axis=1, keepdims=True))
        i += 2 * w
    assert i == z.shape[1]
    e = np.concatenate(blocks, 1)
    return (e / np.linalg.norm(e, axis=1, keepdims=True)).astype(np.float32)


ap = argparse.ArgumentParser()
ap.add_argument("--kind", choices=["frames", "outputs"], required=True)
ap.add_argument("--root", type=Path, required=True)
ap.add_argument("--weights", type=Path, required=True, help="vgg16-397923af.pth")
ap.add_argument("--out", type=Path, required=True, help="output path without extension")
ap.add_argument("--norm", type=Path, help="frames .npz to take the z-score mean/std from (outputs)")
ap.add_argument("--conditions", nargs="*")
ap.add_argument("--batch", type=int, default=8)
args = ap.parse_args()
if args.kind == "outputs" and not args.norm:
    sys.exit("--norm is required for outputs")

items = list_items(args.kind, args.root, args.conditions)
if not items:
    sys.exit(f"nothing to embed under {args.root}")
print(f"{len(items)} images", flush=True)

torch.backends.cuda.matmul.allow_tf32 = False
torch.backends.cudnn.allow_tf32 = False
dev = "cuda" if torch.cuda.is_available() else "cpu"
t0 = time.perf_counter()
net = VGGStats(args.weights).to(dev)
raw = []
with torch.no_grad(), ThreadPoolExecutor(4) as pool:
    for i in range(0, len(items), args.batch):
        x = torch.stack(list(pool.map(load_image, [f for _, f in items[i:i + args.batch]]))).to(dev)
        raw.append(net(x).double().cpu().numpy())
        if i // args.batch % 200 == 0:
            print(f"{i + len(x)}/{len(items)}  {time.perf_counter() - t0:.0f}s", flush=True)
raw = np.concatenate(raw)
assert np.isfinite(raw).all()

if args.norm:
    n = np.load(args.norm)
    mu, sd = n["norm_mu"], n["norm_sd"]
else:
    ref = raw[[r["condition"] == "none" for r, _ in items]]
    if not len(ref):
        sys.exit("frames need condition 'none' for the z-score statistics")
    mu, sd = ref.mean(0), floor_sd(ref.std(0))
    print(f"z-score std floored for {int((sd > ref.std(0)).sum())}/{len(sd)} statistics", flush=True)
emb = normalise(raw, mu, sd)

args.out.parent.mkdir(parents=True, exist_ok=True)
np.savez(args.out.with_suffix(".npz"), emb=emb, raw=raw.astype(np.float32), norm_mu=mu, norm_sd=sd)
with args.out.with_suffix(".jsonl").open("w") as fh:
    for rec, _ in items:
        fh.write(json.dumps(rec) + "\n")
meta = {"kind": args.kind, "root": str(args.root), "n": len(items), "device": dev,
        "gpu": torch.cuda.get_device_name(0) if dev == "cuda" else None, "torch": torch.__version__,
        "weights": args.weights.name, "weights_sha256": hashlib.sha256(args.weights.read_bytes()).hexdigest(),
        "norm": str(args.norm) if args.norm else "self", "seconds": round(time.perf_counter() - t0, 1)}
args.out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=1))
print(json.dumps(meta), flush=True)
