"""List every Anita clip (<work>/<kind>/<scene>, kind = sketch|color|composition) with frame count, size and held drawings.

A frame is "held" when it is pixel-identical to the previous frame. Writes one JSON line per clip.
Usage: python tools/scan_anita.py <Anita_Dataset root> <out.jsonl>
"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from PIL import Image

root, out = Path(sys.argv[1]), Path(sys.argv[2])
with out.open("w") as fh:
    for kind_dir in sorted(p for p in root.glob("*/*/*") if p.is_dir()):
        frames = sorted(f for f in kind_dir.iterdir() if f.suffix.lower() == ".png" and not f.name.startswith("."))
        if not frames:
            continue
        sizes, modes, held, runs, run = Counter(), Counter(), 0, [], 1
        prev = None
        for f in frames:
            with Image.open(f) as im:
                sizes[f"{im.size[0]}x{im.size[1]}"] += 1
                modes[im.mode] += 1
                h = hashlib.sha1(im.convert("RGBA").tobytes()).hexdigest()
            if h == prev:
                held += 1
                run += 1
            elif prev is not None:
                runs.append(run)
                run = 1
            prev = h
        runs.append(run)
        rec = {
            "clip": str(kind_dir.relative_to(root)),
            "frames": len(frames),
            "first": frames[0].name, "last": frames[-1].name,
            "sizes": dict(sizes), "modes": dict(modes),
            "held_frames": held, "held_fraction": round(held / len(frames), 3),
            "run_lengths": dict(sorted(Counter(runs).items())),
        }
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(rec["clip"], rec["frames"], rec["sizes"], rec["modes"], "held", rec["held_fraction"], flush=True)
