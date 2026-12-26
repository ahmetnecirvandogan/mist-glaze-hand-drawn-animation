"""List images to embed: originals (frames) or complete SVD outputs. Shared by csd/ and metric2/."""
import json
import sys


def dirs(p):
    return sorted(d for d in p.iterdir() if d.is_dir() and d.name[0] not in "_.")


def list_items(kind, root, conditions):
    items = []
    for cond in dirs(root):
        if conditions and cond.name not in conditions:
            continue
        for clip in dirs(cond):
            if kind == "frames":
                for f in sorted(clip.glob("[0-9]*.png")):
                    items.append(({"condition": cond.name, "clip": clip.name, "frame": f.stem}, f))
                continue
            for frame in dirs(clip):
                for sd in sorted(frame.glob("seed*")):
                    if sd.name.endswith(".tmp") or not (sd / "meta.json").is_file():
                        continue
                    n = json.loads((sd / "meta.json").read_text()).get("num_frames") or len(list(sd.glob("[0-9][0-9].png")))
                    for i in range(1, n):
                        f = sd / f"{i:02d}.png"
                        if not f.is_file():
                            sys.exit(f"incomplete output {sd}: no {f.name}")
                        items.append(({"condition": cond.name, "clip": clip.name, "frame": frame.name,
                                       "seed": int(sd.name[4:]), "gen": i}, f))
    return items
