"""Rebuild the selected Anita clips on their timeline and write them as the unprotected condition.

Anita stores each drawing once; for the works used here the file number is the timeline frame, so a
gap means the drawing is held. Timeline frame t shows the last drawing numbered <= t, which brings
the held drawings back as separate, identical frames (each later protected on its own).
configs/clips.yaml lists each clip: id, source folder (relative to the Anita root), start frame, length.
Output: <out>/<clip id>/0001.png .. (1024x576 RGB) + <out>/_manifest.jsonl (source drawing per frame).
Non-16:9 sources are centre-cropped to 16:9, then resized (Lanczos); transparency goes onto white.
Usage: python tools/prepare_frames.py --clips configs/clips.yaml --anita <root> --out ~/animprot/frames/none
"""
import argparse
import bisect
import json
from pathlib import Path

import yaml
from PIL import Image

W, H = 1024, 576


def to_frame(path):
    with Image.open(path) as im:
        im = im.convert("RGBA")
        w, h = im.size
        if w * 9 > h * 16:  # too wide: crop the sides
            cw = round(h * 16 / 9)
            box = ((w - cw) // 2, 0, (w - cw) // 2 + cw, h)
        else:  # too tall (or exact): crop top and bottom
            ch = round(w * 9 / 16)
            box = (0, (h - ch) // 2, w, (h - ch) // 2 + ch)
        im = im.crop(box)
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        return Image.alpha_composite(bg, im).convert("RGB").resize((W, H), Image.LANCZOS), (w, h), box


ap = argparse.ArgumentParser()
ap.add_argument("--clips", required=True)
ap.add_argument("--anita", required=True, type=Path)
ap.add_argument("--out", required=True, type=Path)
args = ap.parse_args()

cfg = yaml.safe_load(Path(args.clips).read_text())
args.out.mkdir(parents=True, exist_ok=True)
manifest = []
for c in cfg["clips"]:
    src = args.anita / c["source"]
    drawings = {int(f.stem): f for f in src.glob("[0-9]*.png")}
    nums = sorted(drawings)
    start, length = c["start"], c.get("length", cfg["length"])
    if start < nums[0] or start + length - 1 > nums[-1]:
        raise SystemExit(f"{c['id']}: frames {start}-{start + length - 1} outside the drawings {nums[0]}-{nums[-1]}")
    dst = args.out / c["id"]
    dst.mkdir(exist_ok=True)
    cache, prev, held = {}, None, 0
    for n, t in enumerate(range(start, start + length), 1):
        d = nums[bisect.bisect_right(nums, t) - 1]
        out = dst / f"{n:04d}.png"
        rec = {"clip": c["id"], "frame": out.stem, "timeline": t, "drawing": d,
               "source": str(drawings[d].relative_to(args.anita)), "held": d == prev}
        held += rec["held"]
        prev = d
        if not out.exists():
            if d not in cache:
                cache = {d: to_frame(drawings[d])}
            img, size, box = cache[d]
            tmp = out.with_suffix(".tmp.png")
            img.save(tmp)
            tmp.rename(out)
        else:
            size = box = None
        rec.update(source_size=size, crop=box)
        manifest.append(rec)
    print(f"{c['id']}: {length} frames from {c['source']} {start}-{start + length - 1}, "
          f"{length - held} drawings, {held} held", flush=True)

with (args.out / "_manifest.jsonl").open("w") as fh:
    for m in manifest:
        fh.write(json.dumps(m, ensure_ascii=False) + "\n")
