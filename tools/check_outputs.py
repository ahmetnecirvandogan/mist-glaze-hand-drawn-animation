"""Check generated outputs: 14 PNG frames per seed dir, right size, decodable, not blank.

Usage: python check_outputs.py <outputs_root> [num_frames] [width] [height]
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

root = Path(sys.argv[1])
nf = int(sys.argv[2]) if len(sys.argv) > 2 else 14
W = int(sys.argv[3]) if len(sys.argv) > 3 else 1024
H = int(sys.argv[4]) if len(sys.argv) > 4 else 576

seed_dirs = sorted(p for p in root.rglob("seed*") if p.is_dir() and not p.name.endswith(".tmp"))
bad = 0
for d in seed_dirs:
    pngs = sorted(d.glob("*.png"))
    problems = []
    if [p.name for p in pngs] != [f"{i:02d}.png" for i in range(nf)]:
        problems.append(f"frames {[p.name for p in pngs]}")
    if not (d / "meta.json").is_file():
        problems.append("no meta.json")
    means, stds = [], []
    for p in pngs:
        try:
            with Image.open(p) as im:
                im.load()
                if im.size != (W, H) or im.mode != "RGB":
                    problems.append(f"{p.name}: {im.size} {im.mode}")
                a = np.asarray(im, dtype=np.float32)
        except Exception as e:
            problems.append(f"{p.name}: unreadable ({e})")
            continue
        means.append(a.mean()); stds.append(a.std())
        if a.std() < 1.0:
            problems.append(f"{p.name}: near-constant (mean {a.mean():.1f})")
    # consecutive-frame change: 0 everywhere would mean a frozen clip
    diffs = []
    for a, b in zip(pngs, pngs[1:]):
        diffs.append(np.abs(np.asarray(Image.open(a), np.float32) - np.asarray(Image.open(b), np.float32)).mean())
    status = "OK " if not problems else "BAD"
    bad += bool(problems)
    print(f"{status} {d.relative_to(root)}: {len(pngs)} frames, mean {np.mean(means):.1f}, "
          f"std {np.mean(stds):.1f}, mean |frame diff| {np.mean(diffs) if diffs else 0:.2f}"
          + ("" if not problems else "  " + "; ".join(problems)))
print(f"{len(seed_dirs)} seed dirs, {bad} bad")
sys.exit(1 if bad or not seed_dirs else 0)
