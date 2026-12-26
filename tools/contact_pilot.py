"""Contact sheet of SVD outputs: rows = conditions, columns = input + generated frames, one sheet per clip.
Usage: python tools/contact_pilot.py --frames <frames_root> --outputs <outputs_root> --out <dir> [--clips ...] [--seed 0]
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw

CONDS = ["none", "noise", "mist", "glaze", "none_crf32", "noise_crf32", "mist_crf32", "glaze_crf32"]
ap = argparse.ArgumentParser()
ap.add_argument("--frames", type=Path, required=True)
ap.add_argument("--outputs", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--clips", nargs="*", default=["pirate_a", "hero_b", "trapeze_a", "dance_a", "sierra_a", "fox_a"])
ap.add_argument("--frame", default="0001")
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--gens", nargs="*", type=int, default=[1, 6, 13])
args = ap.parse_args()
args.out.mkdir(parents=True, exist_ok=True)
W, H, L = 384, 216, 110
for clip in args.clips:
    rows = [c for c in CONDS if (args.outputs / c / clip / args.frame / f"seed{args.seed}" / "meta.json").is_file()]
    sheet = Image.new("RGB", (L + W * (1 + len(args.gens)), 20 + H * len(rows)), "white")
    d = ImageDraw.Draw(sheet)
    for j, t in enumerate(["input"] + [f"gen {g + 1}" for g in args.gens]):
        d.text((L + j * W + 4, 4), t, fill="black")
    for i, c in enumerate(rows):
        y = 20 + i * H
        d.text((4, y + H // 2), c, fill="black")
        paths = [args.frames / c / clip / f"{args.frame}.png"] + \
                [args.outputs / c / clip / args.frame / f"seed{args.seed}" / f"{g:02d}.png" for g in args.gens]
        for j, p in enumerate(paths):
            with Image.open(p) as im:
                sheet.paste(im.convert("RGB").resize((W, H), Image.LANCZOS), (L + j * W, y))
    sheet.save(args.out / f"{clip}_seed{args.seed}.jpg", quality=88)
    print(clip, rows)
