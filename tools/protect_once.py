"""Build a "protect once, repeat" condition from a per-frame protected condition.

An artist can protect each drawing once and reuse that file on every frame the drawing is held,
instead of protecting every copy separately. For each frame, this copies the protected version of the
first frame in the clip that shows the same drawing (manifest `drawing` field). New drawings are
unchanged; held copies become identical to their first copy.
Usage: python tools/protect_once.py --in ~/animprot/frames/mist --manifest ~/animprot/frames/none/_manifest.jsonl \
           --out ~/animprot/frames/mist_once
"""
import argparse
import json
import shutil
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--in", dest="inp", type=Path, required=True)
ap.add_argument("--manifest", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
args = ap.parse_args()

first, copied = {}, 0
rows = [json.loads(l) for l in args.manifest.open()]
for m in rows:
    key = (m["clip"], m["drawing"])
    first.setdefault(key, m["frame"])
    src = args.inp / m["clip"] / f"{first[key]}.png"
    dst = args.out / m["clip"] / f"{m['frame']}.png"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copyfile(src, dst.with_suffix(".tmp"))
        dst.with_suffix(".tmp").rename(dst)
    copied += first[key] != m["frame"]
print(f"{len(rows)} frames, {len(first)} distinct drawings, {copied} frames reuse an earlier protected copy")
