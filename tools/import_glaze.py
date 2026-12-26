"""Bring Glaze outputs back into the frame layout: frames/glaze/<clip>/<frame>.png.

Glaze is a desktop app, so frames go out as <clip>_<frame>.png (tools: glaze_inputs.zip, 6 batches)
and come back with whatever suffix the app adds. Each output is matched by its <clip>_<frame> prefix,
checked against the unprotected frame (same size, really changed, not too changed), and saved as RGB PNG.
Usage: python tools/import_glaze.py --glazed <dir with returned files, searched recursively> \
           --none ~/animprot/frames/none --out ~/animprot/frames/glaze
"""
import argparse
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--glazed", required=True, type=Path)
ap.add_argument("--none", required=True, type=Path)
ap.add_argument("--out", required=True, type=Path)
ap.add_argument("--frames", nargs="+", default=["0001", "0013", "0025", "0037", "0048"],
                help="frames sent to Glaze from every clip (the SVD inputs, k=5)")
args = ap.parse_args()

pat = re.compile(r"^(?P<clip>[a-z]+_[ab])_(?P<frame>\d{4})")
found = {}
for p in sorted(args.glazed.rglob("*")):
    m = pat.match(p.name)
    if not m or p.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        continue
    key = (m["clip"], m["frame"])
    if key in found:
        raise SystemExit(f"two outputs for {key}: {found[key]} and {p}")
    found[key] = p

rows = []
for (clip, frame), p in sorted(found.items()):
    ref = args.none / clip / f"{frame}.png"
    a = np.asarray(Image.open(ref).convert("RGB"), dtype=np.int16)
    img = Image.open(p)
    if img.mode not in ("RGB", "RGBA"):
        raise SystemExit(f"{p}: mode {img.mode}")
    b = np.asarray(img.convert("RGB"), dtype=np.int16)
    if a.shape != b.shape:
        raise SystemExit(f"{p}: size {b.shape[1]}x{b.shape[0]}, expected {a.shape[1]}x{a.shape[0]} (resized?)")
    d = np.abs(b - a)
    if d.mean() < 0.5:
        raise SystemExit(f"{p}: almost identical to the original (mean |change| {d.mean():.2f}); not glazed?")
    if d.mean() > 40:
        raise SystemExit(f"{p}: mean |change| {d.mean():.1f}, wrong frame?")
    dst = args.out / clip / f"{frame}.png"
    dst.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(b.astype(np.uint8)).save(dst)
    rows.append({"clip": clip, "frame": frame, "source": str(p), "format": p.suffix.lower(),
                 "max_change": int(d.max()), "mean_change": round(float(d.mean()), 3)})

print(f"imported {len(rows)} frames into {args.out}")
if rows:
    mc = [r["mean_change"] for r in rows]
    print(f"mean |change| {np.mean(mc):.2f} (min {min(mc):.2f}, max {max(mc):.2f}); "
          f"formats {sorted({r['format'] for r in rows})}")
(args.out / "_logs").mkdir(parents=True, exist_ok=True)
with (args.out / "_logs" / "import_glaze.jsonl").open("a") as fh:
    for r in rows:
        fh.write(json.dumps(r) + "\n")
clips = sorted(d.name for d in args.none.iterdir() if d.is_dir() and d.name[0] not in "_.")
missing = [f"{c}_{f}" for c in clips for f in args.frames if (c, f) not in found]
extra = sorted(f"{c}_{f}" for c, f in found if c not in clips or f not in args.frames)
if missing or extra:
    raise SystemExit(f"missing {len(missing)}: {' '.join(missing)}" + (f"; unexpected: {' '.join(extra)}" if extra else ""))
