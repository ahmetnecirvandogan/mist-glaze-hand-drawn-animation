"""How close are the videos to the artist's own frames, and to the frames of the five other artists?

Gives the style scores a scale: a video that scores lower against its own artist than unprotected videos score
against other artists is damaged, not moved to another style. Needs numpy; reads the embeddings of csd/ and metric2/.
Usage: python csd/other_artists.py --root $DATA_ROOT --out results/other_artists.tsv
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--root", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
args = ap.parse_args()
CONDS = ("none", "mist", "glaze", "none_crf32", "mist_crf32", "none_crf32intra", "mist_crf32intra", "glaze_crf32intra", "none_den", "mist_den", "glaze_den")


def load(prefix):
    recs = [json.loads(l) for l in open(args.root / f"{prefix}.jsonl")]
    return recs, np.load(args.root / f"{prefix}.npz")["emb"]


def unit(x):
    return x / np.linalg.norm(x, axis=1, keepdims=True)


rows = ["model\tmeasure\tcondition\town_artist\tother_artists\tother_pairs_min\tother_pairs_max"]
for model, scores in (("SVD", "scores"), ("Wan2.2", "scores_wan")):
    for measure, m in (("CSD", "csd"), ("VGG", "m2")):
        recs, emb = load(f"{scores}/{m}_frames")
        idx = defaultdict(list)
        for i, r in enumerate(recs):
            if r["condition"] == "none":
                idx[r["clip"][:-2]].append(i)
        artists = sorted(idx)
        ref = np.stack([unit(emb[idx[a]].astype(np.float32)).mean(0) for a in artists])
        recs, emb = load(f"{scores}/{m}_outputs")
        for cond in CONDS:
            keep = [i for i, r in enumerate(recs) if r["condition"] == cond and r["gen"] > 0]  # frame 0 is the input
            if not keep:
                continue
            sim = unit(emb[keep].astype(np.float32)) @ ref.T
            own = np.array([artists.index(recs[i]["clip"][:-2]) for i in keep])
            pair = np.array([sim[own == a].mean(0) for a in range(len(artists))])  # artists have equally many videos
            off = pair[~np.eye(len(artists), dtype=bool)]
            rows.append(f"{model}\t{measure}\t{cond}\t{np.diag(pair).mean():.4f}\t{off.mean():.4f}\t{off.min():.4f}\t{off.max():.4f}")
args.out.write_text("\n".join(rows) + "\n")
