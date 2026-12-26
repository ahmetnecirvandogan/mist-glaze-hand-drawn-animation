"""Demo video: side-by-side SVD clips from unprotected, protected and
protected+compressed frames. One row per clip, one column per condition; each tile is the 14-frame SVD
output of the same input frame and seed, played at 7 fps and looped. Input frame shown first.
Usage: python tools/demo_video.py --frames ~/animprot/frames --outputs ~/animprot/outputs --out demo.mp4 \
           [--clips pirate_a dance_a fox_b] [--conditions none mist mist_crf32] [--frame 0001 --seed 0]
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw

LABEL = {"none": "unprotected", "noise": "noise 16/255", "mist": "Mist", "glaze": "Glaze",
         "none_crf32": "unprotected + H.264", "noise_crf32": "noise + H.264", "mist_crf32": "Mist + H.264 (CRF 32)",
         "glaze_crf32": "Glaze + H.264 (CRF 32)"}
ap = argparse.ArgumentParser()
ap.add_argument("--frames", type=Path, required=True)
ap.add_argument("--outputs", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--clips", nargs="*", default=["pirate_a", "dance_a", "fox_b"])
ap.add_argument("--conditions", nargs="*", default=["none", "mist", "mist_crf32"])
ap.add_argument("--frame", default="0001")
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--loops", type=int, default=3)
args = ap.parse_args()

W, H, TOP, GAP = 512, 288, 34, 6
cols = ["input"] + args.conditions
sheet_w = len(cols) * W + (len(cols) - 1) * GAP
sheet_h = TOP + len(args.clips) * (H + GAP)
tiles = {}
for clip in args.clips:
    tiles[(clip, "input")] = [Image.open(args.frames / "none" / clip / f"{args.frame}.png").convert("RGB").resize((W, H), Image.LANCZOS)] * 14
    for c in args.conditions:
        sd = args.outputs / c / clip / args.frame / f"seed{args.seed}"
        tiles[(clip, c)] = [Image.open(sd / f"{t:02d}.png").convert("RGB").resize((W, H), Image.LANCZOS) for t in range(14)]
with tempfile.TemporaryDirectory() as tmp:
    n = 0
    for _ in range(args.loops):
        for t in range(14):
            img = Image.new("RGB", (sheet_w, sheet_h), "white")
            d = ImageDraw.Draw(img)
            for j, c in enumerate(cols):
                d.text((j * (W + GAP) + 8, 10), "input frame (unprotected)" if c == "input" else "SVD output: " + LABEL.get(c, c), fill="black")
                for i, clip in enumerate(args.clips):
                    img.paste(tiles[(clip, c)][t], (j * (W + GAP), TOP + i * (H + GAP)))
            img.save(Path(tmp) / f"{n:04d}.png")
            n += 1
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-framerate", "7",
                    "-i", str(Path(tmp) / "%04d.png"), "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", str(args.out)], check=True)
print(args.out, n, "frames")
