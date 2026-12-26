"""FVD of each condition's SVD outputs vs the unprotected outputs (for comparability with IPV-Bench).

FVD = Fréchet distance between Gaussian fits of I3D features (as StyleGAN-V). With 180 videos per
condition FVD is noisy and biased by sample size, so it is computed on random half splits of the
matched (clip, frame, seed) keys: FVD(protected[A], baseline[B]) vs a noise floor FVD(baseline[A],
baseline[B]); both use the same split. Reported: median over splits, and the floor's 95th percentile
(IPV-Bench also compares with a 95th-percentile noise floor). Baselines: `none` at the same compression,
and uncompressed `none` (the attacker's clean result).
Usage: python fvd/score.py --feats <prefix> --out <tsv> [--splits 200]
"""
import argparse
import json
import re
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np


def fvd(a, b):
    mu1, mu2 = a.mean(0), b.mean(0)
    s1, s2 = np.cov(a, rowvar=False), np.cov(b, rowvar=False)
    # tr(sqrtm(s1 s2)) = sum of sqrt eigenvalues of s1 s2 (same value as scipy sqrtm, much faster)
    tr = np.sqrt(np.clip(np.linalg.eigvals(s1 @ s2).real, 0, None)).sum()
    return float(((mu1 - mu2) ** 2).sum() + np.trace(s1) + np.trace(s2) - 2 * tr)


ap = argparse.ArgumentParser()
ap.add_argument("--feats", required=True)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--splits", type=int, default=200)
args = ap.parse_args()

p = Path(args.feats)
F = np.load(p.with_suffix(".npz"))["feats"]
recs = [json.loads(l) for l in p.with_suffix(".jsonl").open()]
by = defaultdict(dict)
for f, r in zip(F, recs):
    by[r["condition"]][(r["clip"], r["frame"], r["seed"])] = f

rows = []
for cond in sorted(by):
    m = re.search(r"(_(crf\d+(intra)?|(vp9|hevc|av1)?(br|sz)\d+))?(_avg|_nbr|_den)?$", cond)
    level = m.group(0) if m else ""
    for base in sorted({"none" + level, "none"}):
        if cond == base or base not in by:
            continue
        keys = sorted(set(by[cond]) & set(by[base]))
        P = np.array([by[cond][k] for k in keys]); B = np.array([by[base][k] for k in keys])
        rng = np.random.default_rng(zlib.crc32(f"{cond} {base}".encode()))  # same splits whatever else is scored
        vals, floor = [], []
        for _ in range(args.splits):
            idx = rng.permutation(len(keys)); a, b = idx[: len(keys) // 2], idx[len(keys) // 2:]
            vals.append(fvd(P[a], B[b])); floor.append(fvd(B[a], B[b]))
        rows.append((cond, base, len(keys), np.median(vals), np.percentile(vals, 2.5), np.percentile(vals, 97.5),
                     np.median(floor), np.percentile(floor, 95)))
args.out.parent.mkdir(parents=True, exist_ok=True)
with args.out.open("w") as fh:
    fh.write("condition\tbaseline\tpairs\tfvd_median\tfvd_lo\tfvd_hi\tfloor_median\tfloor_p95\n")
    print(f"{'condition':18s} {'baseline':11s} pairs  FVD median [2.5, 97.5]      floor median  floor p95")
    for r in rows:
        fh.write("\t".join([r[0], r[1], str(r[2])] + [f"{v:.2f}" for v in r[3:]]) + "\n")
        print(f"{r[0]:18s} {r[1]:11s} {r[2]:5d}  {r[3]:8.1f} [{r[4]:7.1f}, {r[5]:7.1f}]   {r[6]:8.1f}   {r[7]:8.1f}")
