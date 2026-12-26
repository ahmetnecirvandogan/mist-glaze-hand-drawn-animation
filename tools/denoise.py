"""Denoising attacker: classical filters applied to the input frame before SVD.

Methods (name:params):
  median:K         K x K median per channel
  gauss:S          Gaussian blur, sigma S
  down:F           Lanczos downscale by F and back up
  bilat:R,S,N      colour bilateral filter, radius R, range sigma S (0-255), N passes
  tv:W             total-variation denoising (Chambolle), weight W (0-255 scale)
--sweep compares methods in pixels only (PSNR to the unprotected original), on one frame per clip.
The filter used before SVD is chosen from that table, never from style scores.
Usage: python tools/denoise.py --sweep --frames ~/animprot/frames --conditions none mist mist_crf32 --out sweep.tsv
       python tools/denoise.py --method bilat:4,30,2 --suffix _den --frames ~/animprot/frames \
           --conditions none mist --out ~/animprot/frames
"""
import argparse
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, median_filter

START = ("0001", "0013", "0025", "0037", "0048")  # SVD input frames
SWEEP = ["identity", "median:3", "median:5", "median:7", "median:9", "gauss:1", "gauss:1.5", "gauss:2", "gauss:3",
         "down:2", "down:3", "down:4", "bilat:4,20,1", "bilat:4,30,1", "bilat:4,45,1", "bilat:4,30,3",
         "bilat:7,30,1", "bilat:7,45,1", "bilat:7,30,3", "tv:10", "tv:20", "tv:40", "tv:60"]


def bilateral(x, radius, sigma, passes):
    """Edge-preserving mean; the range weight uses the RGB distance."""
    ss = radius / 2
    h, w = x.shape[:2]
    for _ in range(passes):
        p = np.pad(x, ((radius, radius), (radius, radius), (0, 0)), mode="reflect")
        num, den = np.zeros_like(x), np.zeros((h, w, 1), np.float32)
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                q = p[radius + dy:radius + dy + h, radius + dx:radius + dx + w]
                d2 = ((q - x) ** 2).mean(2, keepdims=True)
                k = np.exp(-(dy * dy + dx * dx) / (2 * ss * ss) - d2 / (2 * sigma * sigma))
                num += k * q
                den += k
        x = num / den
    return x


def tv(x, weight, steps=100):
    """Chambolle 2004 dual projection for min |u - x|^2 / 2 + weight * TV(u), colour channels coupled."""
    def div(p):
        d = np.zeros_like(x)
        d[:-1] += p[0, :-1]
        d[1:] -= p[0, :-1]
        d[:, :-1] += p[1, :, :-1]
        d[:, 1:] -= p[1, :, :-1]
        return d

    p, tau = np.zeros((2,) + x.shape, np.float32), 0.125
    for _ in range(steps):
        u, g = div(p) - x / weight, np.zeros_like(p)
        g[0, :-1] = u[1:] - u[:-1]
        g[1, :, :-1] = u[:, 1:] - u[:, :-1]
        p = (p + tau * g) / (1 + tau * np.sqrt((g ** 2).sum((0, 3), keepdims=True)))
    return x - weight * div(p)


def apply(method, a):
    name, _, par = method.partition(":")
    v = [float(t) for t in par.split(",")] if par else []
    x = a.astype(np.float32)
    if name == "identity":
        y = x
    elif name == "median":
        y = median_filter(x, size=(int(v[0]), int(v[0]), 1))
    elif name == "gauss":
        y = gaussian_filter(x, (v[0], v[0], 0))
    elif name == "down":
        im = Image.fromarray(a)
        y = np.asarray(im.resize((round(im.width / v[0]), round(im.height / v[0])), Image.LANCZOS)
                       .resize(im.size, Image.LANCZOS), dtype=np.float32)
    elif name == "bilat":
        y = bilateral(x, int(v[0]), v[1], int(v[2]))
    elif name == "tv":
        y = tv(x, v[0])
    else:
        raise SystemExit(f"unknown method {method}")
    return np.clip(np.rint(y), 0, 255).astype(np.uint8)


def read(path):
    return np.asarray(Image.open(path).convert("RGB"))


def sweep_one(job):
    root, cond, clip, frame, method = job
    y = apply(method, read(root / cond / clip / f"{frame}.png")).astype(np.float64)
    mse = ((y - read(root / "none" / clip / f"{frame}.png")) ** 2).mean()
    return cond, clip, frame, method, float(10 * np.log10(255 ** 2 / max(mse, 1e-3)))


def write_one(job):
    root, cond, clip, frame, method, out = job
    dst = out / clip / f"{frame}.png"
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(".tmp.png")
        Image.fromarray(apply(method, read(root / cond / clip / f"{frame}.png"))).save(tmp)
        tmp.rename(dst)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=Path, required=True)
    ap.add_argument("--conditions", nargs="+", required=True)
    ap.add_argument("--out", type=Path, required=True, help="sweep table, or the frames root to write to")
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--method")
    ap.add_argument("--suffix", default="_den")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    if args.sweep == bool(args.method):
        ap.error("give either --sweep or --method")
    clips = sorted(d.name for d in (args.frames / "none").iterdir() if d.is_dir() and d.name[0] not in "_.")
    with Pool(args.workers) as pool:
        if args.sweep:
            jobs = [(args.frames, c, k, "0025", m) for c in args.conditions for k in clips for m in SWEEP]
            rows = pool.map(sweep_one, jobs, chunksize=4)
            with args.out.open("w") as fh:
                fh.write("condition\tclip\tframe\tmethod\tpsnr\n")
                fh.writelines("\t".join(map(str, r[:4])) + f"\t{r[4]:.3f}\n" for r in rows)
            print("mean PSNR to the original (dB)\n" + f"{'method':14s}" + "".join(f"{c:>14s}" for c in args.conditions))
            for m in SWEEP:
                print(f"{m:14s}" + "".join(f"{np.mean([r[4] for r in rows if r[0] == c and r[3] == m]):14.2f}"
                                           for c in args.conditions))
        else:
            jobs = [(args.frames, c, k, f, args.method, args.out / f"{c}{args.suffix}")
                    for c in args.conditions for k in clips for f in START]
            pool.map(write_one, jobs, chunksize=2)
            print(f"{len(jobs)} frames, {args.method}")
