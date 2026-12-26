"""Blind pairs for a human style check.

Each pair is one MP4: [artist's original frame | output A | output B], where A and B are SVD outputs
from the same input frame and seed, one from the protected and one from the unprotected condition at the
same compression, in random order. Raters answer "which of A/B is closer to the original's style?".
Writes <out>/pairs/pair_NN.mp4, <out>/rating_sheet.csv (to fill in) and <out>/KEY.json (keep it away
from the raters until all ratings are in).
Usage: python tools/export_pairs.py --frames ~/animprot/frames --outputs ~/animprot/outputs --out <dir> \
           --design mist:none:20 mist_crf32:none_crf32:20 noise_crf32:none_crf32:20 [--seed 0]
"""
import argparse
import json
import random
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument("--frames", type=Path, required=True)
ap.add_argument("--outputs", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--design", nargs="+", required=True, help="protected:baseline:count")
ap.add_argument("--seed", type=int, default=0)
args = ap.parse_args()

rng = random.Random(args.seed)
W, H, TOP = 512, 288, 30
pairs = []
for d in args.design:
    prot, base, n = d.split(":")
    keys = sorted((c.name, f.name, int(s.name[4:]))
                  for c in (args.outputs / prot).iterdir() if c.is_dir() and c.name[0] not in "_."
                  for f in c.iterdir() if f.is_dir()
                  for s in f.glob("seed*") if (s / "meta.json").is_file()
                  and (args.outputs / base / c.name / f.name / s.name / "meta.json").is_file())
    for k in rng.sample(keys, int(n)):
        pairs.append({"protected": prot, "baseline": base, "clip": k[0], "frame": k[1], "seed": k[2],
                      "protected_is": rng.choice("AB")})
rng.shuffle(pairs)
(args.out / "pairs").mkdir(parents=True, exist_ok=True)
FF = imageio_ffmpeg.get_ffmpeg_exe()
for i, p in enumerate(pairs, 1):
    p["pair"] = f"pair_{i:02d}"
    ref = Image.open(args.frames / "none" / p["clip"] / f"{p['frame']}.png").convert("RGB").resize((W, H), Image.LANCZOS)
    a_cond, b_cond = (p["protected"], p["baseline"]) if p["protected_is"] == "A" else (p["baseline"], p["protected"])
    load = lambda c: [Image.open(f).convert("RGB").resize((W, H), Image.LANCZOS)
                      for f in sorted((args.outputs / c / p["clip"] / p["frame"] / f"seed{p['seed']}").glob("[0-9][0-9].png"))]
    A, B = load(a_cond), load(b_cond)
    with tempfile.TemporaryDirectory() as tmp:
        n = 0
        for _ in range(3):
            for t in range(len(A)):
                img = Image.new("RGB", (3 * W + 12, TOP + H), "white")
                d = ImageDraw.Draw(img)
                for j, (lab, im) in enumerate((("original (reference)", ref), ("A", A[t]), ("B", B[t]))):
                    d.text((j * (W + 6) + 6, 8), f"{p['pair']}   {lab}" if j == 0 else lab, fill="black")
                    img.paste(im, (j * (W + 6), TOP))
                img.save(Path(tmp) / f"{n:04d}.png"); n += 1
        subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-framerate", "7", "-i", str(Path(tmp) / "%04d.png"),
                        "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                        str(args.out / "pairs" / f"{p['pair']}.mp4")], check=True)
(args.out / "KEY.json").write_text(json.dumps(pairs, indent=1))
with (args.out / "rating_sheet.csv").open("w") as fh:
    fh.write("pair,rater,closer_to_original_style (A/B),confidence (1-3),notes\n")
    for p in pairs:
        fh.write(f"{p['pair']},,,,\n")
print(len(pairs), "pairs ->", args.out)
