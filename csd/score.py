"""Check CSD on the original frames, then score SVD outputs and compare conditions.

1. Check: clips by the same artist must be closer in CSD than clips by different artists.
   Clip vector = normalised mean of its frame embeddings (condition "none").
2. Score of a generated frame = cosine similarity to the artist's original frames (mean over both
   of the artist's clips); score of a run = mean over generated frames 01..13.
   "other" variant: reference = only the artist's other clip (less shared content with the input).
3. Each protected condition vs "none" at the same compression, on matched (clip, frame, seed) runs:
   Wilcoxon signed-rank (two-sided), mean difference with bootstrap 95% CI, Holm correction.
   Also: clip-level CI (average per clip first, bootstrap over clips, so seeds and frames of one
   clip are not counted as independent), and the difference split by held / not held input frames
   (held = same drawing as the previous frame, from --manifest).
Usage: python csd/score.py --clips configs/clips.yaml --frames <csd_frames> --outputs <csd_outputs> --out <dir>
       (also scores metric2/embed.py vectors: --name metric2)
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml
from scipy.stats import wilcoxon

LEVELS = ("", "_crf23", "_crf28", "_crf32", "_crf32intra", "_br23", "_vp9br23", "_hevcbr23", "_av1br23", "_av1sz23")
COMPARISONS = [(p + s, "none" + s) for s in LEVELS for p in ("noise", "glaze", "mist")]
# protect each drawing once and repeat it: vs unprotected, and directly vs per-copy protection
COMPARISONS += [(p + "_once" + s, "none" + s) for s in ("", "_crf32") for p in ("noise", "mist")]
COMPARISONS += [(p + "_once" + s, p + s) for s in ("", "_crf32") for p in ("noise", "mist")]
# frame-averaging attacker: held copies averaged before SVD; clean none_avg == none
AVG_BASE = {"": "none", "_crf32": "none_crf32_avg"}
COMPARISONS += [(p + s + "_avg", AVG_BASE[s]) for s in AVG_BASE for p in ("noise", "mist", "glaze")]
COMPARISONS += [(p + s + "_avg", p + s) for s in AVG_BASE for p in ("noise", "mist")]
# neighbour averaging (t-1, t, t+1) also blurs motion, so its baseline is none averaged the same way
COMPARISONS += [(p + s + "_nbr", "none" + s + "_nbr") for s in ("", "_crf32") for p in ("noise", "mist", "glaze")]
# denoising attacker (tools/denoise.py): baseline is none denoised the same way
COMPARISONS += [(p + s + "_den", "none" + s + "_den") for s in ("", "_crf32") for p in ("noise", "mist", "glaze")]
# the two tools directly, each at its default settings
COMPARISONS += [("glaze" + s, "mist" + s) for s in ("", "_crf32intra", "_den")]
# start-frame conditions: frames coded alone at CRF 23 / 28, and noise as small as Glaze's change (3/255)
COMPARISONS += [("glaze" + s, "none" + s) for s in ("_crf23intra", "_crf28intra")]
COMPARISONS += [("noise3", "none"), ("glaze", "noise3")]
COMPARISONS += [("noise3_crf32intra", "none_crf32intra"), ("glaze_crf32intra", "noise3_crf32intra")]
# difference of differences: is the protection effect different between two encodings? (A vs B)
CONTRASTS = [(f"{p}_crf32", "none_crf32", f"{p}_crf32intra", "none_crf32intra") for p in ("noise", "mist", "glaze")]
CONTRASTS += [(f"{p}_br23", "none_br23", f"{p}_crf23", "none_crf23") for p in ("mist", "glaze")]
CONTRASTS += [(f"{p}_{c}br23", f"none_{c}br23", f"{p}_br23", "none_br23")
              for c in ("vp9", "hevc", "av1") for p in ("noise", "mist", "glaze")]
CONTRASTS += [(f"{p}_av1sz23", "none_av1sz23", f"{p}_br23", "none_br23") for p in ("noise", "mist", "glaze")]
CONTRASTS += [(p + s + "_avg", AVG_BASE[s], p + s, "none" + s) for s in AVG_BASE for p in ("noise", "mist", "glaze")]
CONTRASTS += [(p + s + a, "none" + s + a, p + s, "none" + s)
              for a in ("_nbr", "_den") for s in ("", "_crf32") for p in ("noise", "mist", "glaze")]
CONTRASTS += [(p + "_crf32intra", "none_crf32intra", p, "none") for p in ("glaze", "mist")]
CONTRASTS += [(f"glaze_crf{q}intra", f"none_crf{q}intra", "glaze", "none") for q in (23, 28)]


def load(prefix):
    p = Path(prefix)
    return np.load(p.with_suffix(".npz"))["emb"], [json.loads(l) for l in p.with_suffix(".jsonl").open()]


def unit(v):
    return v / np.linalg.norm(v)


def holm(ps):
    order = np.argsort(ps)
    adj, run = np.empty(len(ps)), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = run
    return adj


ap = argparse.ArgumentParser()
ap.add_argument("--clips", required=True)
ap.add_argument("--frames", required=True)
ap.add_argument("--outputs")
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--manifest", help="frames/none/_manifest.jsonl (held flag per frame)")
ap.add_argument("--boot", type=int, default=10000)
ap.add_argument("--name", default="csd", help="prefix of the output files (metric2 for the second measure)")
args = ap.parse_args()
args.out.mkdir(parents=True, exist_ok=True)

artist = {c["id"]: c["source"].split("/")[0] for c in yaml.safe_load(open(args.clips))["clips"]}
F, frecs = load(args.frames)
ref = defaultdict(list)
for e, r in zip(F, frecs):
    if r["condition"] == "none":
        ref[r["clip"]].append(e)
ref = {c: np.array(v) for c, v in ref.items()}
clips = sorted(ref)
summary = {}

# 1. check
cent = np.array([unit(ref[c].mean(0)) for c in clips])
S = cent @ cent.T
same = [(i, j) for i in range(len(clips)) for j in range(i + 1, len(clips)) if artist[clips[i]] == artist[clips[j]]]
diff = [(i, j) for i in range(len(clips)) for j in range(i + 1, len(clips)) if artist[clips[i]] != artist[clips[j]]]
s_same, s_diff = [S[i, j] for i, j in same], [S[i, j] for i, j in diff]
nearest_ok = sum(artist[clips[int(np.argsort(-S[i])[1])]] == artist[c] for i, c in enumerate(clips))
# frame level: each original frame vs the other clips' centroids; is its partner clip the closest?
frame_ok = frame_n = 0
for i, c in enumerate(clips):
    others = [j for j in range(len(clips)) if j != i]
    best = np.array(others)[np.argmax(ref[c] @ cent[others].T, axis=1)]
    frame_ok += sum(artist[clips[b]] == artist[c] for b in best)
    frame_n += len(best)
check = {"same_artist_pairs": len(same), "same_min": float(min(s_same)), "same_mean": float(np.mean(s_same)),
         "diff_max": float(max(s_diff)), "diff_mean": float(np.mean(s_diff)),
         "separated": bool(min(s_same) > max(s_diff)),
         "clip_nearest_is_same_artist": f"{nearest_ok}/{len(clips)}",
         "frame_nearest_clip_is_same_artist": f"{frame_ok}/{frame_n}"}
summary["check"] = check
print("CSD check on originals:", json.dumps(check, indent=1))
with open(args.out / f"{args.name}_clip_similarity.tsv", "w") as fh:
    fh.write("\t" + "\t".join(clips) + "\n")
    for i, c in enumerate(clips):
        fh.write(c + "\t" + "\t".join(f"{v:.4f}" for v in S[i]) + "\n")

# input-frame CSD: how far does each protection move the frame itself (vs its own original)
orig = {(r["clip"], r["frame"]): e for e, r in zip(F, frecs) if r["condition"] == "none"}
moved = defaultdict(list)
for e, r in zip(F, frecs):
    moved[r["condition"]].append(float(e @ orig[(r["clip"], r["frame"])]))
summary["input_cos_to_original"] = {k: round(float(np.mean(v)), 4) for k, v in sorted(moved.items())}
print("input frames, mean CSD cosine to the unprotected original:", summary["input_cos_to_original"])

if args.outputs:
    O, orecs = load(args.outputs)
    art_ref = {a: np.concatenate([ref[c] for c in clips if artist[c] == a]) for a in set(artist.values())}
    other_ref = {c: np.concatenate([ref[d] for d in clips if artist[d] == artist[c] and d != c]) for c in clips}
    runs = defaultdict(lambda: [[], []])
    for e, r in zip(O, orecs):
        k = (r["condition"], r["clip"], r["frame"], r["seed"])
        runs[k][0].append(float((art_ref[artist[r["clip"]]] @ e).mean()))
        runs[k][1].append(float((other_ref[r["clip"]] @ e).mean()))
    run_score = {k: (np.mean(a), np.mean(b), len(a)) for k, (a, b) in runs.items()}
    assert len({n for _, _, n in run_score.values()}) == 1, "runs with different frame counts"
    with open(args.out / f"{args.name}_runs.tsv", "w") as fh:
        fh.write("condition\tclip\tframe\tseed\tcsd\tcsd_other\n")
        for k in sorted(run_score):
            fh.write("\t".join(map(str, k)) + f"\t{run_score[k][0]:.5f}\t{run_score[k][1]:.5f}\n")

    by_cond = defaultdict(dict)
    for (cond, clip, frame, seed), v in run_score.items():
        by_cond[cond][(clip, frame, seed)] = v
    summary["conditions"] = {c: {"runs": len(d), "csd_mean": float(np.mean([v[0] for v in d.values()])),
                                 "csd_sd": float(np.std([v[0] for v in d.values()], ddof=1)),
                                 "csd_other_mean": float(np.mean([v[1] for v in d.values()]))}
                             for c, d in sorted(by_cond.items())}
    print("\ncondition       runs   CSD mean (sd)     CSD other-clip")
    for c, s in summary["conditions"].items():
        print(f"{c:14s} {s['runs']:5d}   {s['csd_mean']:.4f} ({s['csd_sd']:.4f})   {s['csd_other_mean']:.4f}")

    held = {}
    if args.manifest:
        for l in open(args.manifest):
            m = json.loads(l)
            held[(m["clip"], m["frame"])] = bool(m["held"])
    rng = np.random.default_rng(0)
    comps = []
    for prot, base in COMPARISONS:
        if prot not in by_cond or base not in by_cond:
            continue
        keys = sorted(set(by_cond[prot]) & set(by_cond[base]))
        d = np.array([by_cond[prot][k][0] - by_cond[base][k][0] for k in keys])
        boot = d[rng.integers(0, len(d), (args.boot, len(d)))].mean(1)
        clip_mean = defaultdict(list)
        for k, v in zip(keys, d):
            clip_mean[k[0]].append(v)
        cm = np.array([np.mean(v) for v in clip_mean.values()])
        cboot = cm[rng.integers(0, len(cm), (args.boot, len(cm)))].mean(1)
        rec = {"protected": prot, "baseline": base, "pairs": len(d), "mean_diff": float(d.mean()),
               "ci95": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
               "ci95_clip": [float(np.percentile(cboot, 2.5)), float(np.percentile(cboot, 97.5))],
               "p": float(wilcoxon(d).pvalue),
               "clips_lower": f"{int((cm < 0).sum())}/{len(cm)}"}
        if held:
            for name, flag in (("held", True), ("not_held", False)):
                sel = np.array([held[(k[0], k[1])] == flag for k in keys])
                rec[name] = {"pairs": int(sel.sum()), "mean_diff": float(d[sel].mean()) if sel.any() else None}
        comps.append(rec)
    if comps:
        for c, a in zip(comps, holm(np.array([c["p"] for c in comps]))):
            c["p_holm"] = float(a)
        print("\nprotected vs baseline          pairs  mean diff  95% CI (runs)       95% CI (clips)      p_holm   clips lower")
        for c in comps:
            print(f"{c['protected']:12s} vs {c['baseline']:11s} {c['pairs']:5d}  {c['mean_diff']:+.4f}  "
                  f"[{c['ci95'][0]:+.4f}, {c['ci95'][1]:+.4f}]  [{c['ci95_clip'][0]:+.4f}, {c['ci95_clip'][1]:+.4f}]  "
                  f"{c['p_holm']:.2g}   {c['clips_lower']}")
        if held:
            print("\nheld vs not held input frames (mean diff vs baseline)")
            for c in comps:
                h, n = c["held"], c["not_held"]
                fmt = lambda x: "  n/a  " if x["mean_diff"] is None else f"{x['mean_diff']:+.4f}"
                print(f"{c['protected']:12s} held {fmt(h)} (n={h['pairs']})   not held {fmt(n)} (n={n['pairs']})")
    summary["comparisons"] = comps

    cons = []
    for pa, ba, pb, bb in CONTRASTS:
        if not all(c in by_cond for c in (pa, ba, pb, bb)):
            continue
        keys = sorted(set(by_cond[pa]) & set(by_cond[ba]) & set(by_cond[pb]) & set(by_cond[bb]))
        d = np.array([(by_cond[pa][k][0] - by_cond[ba][k][0]) - (by_cond[pb][k][0] - by_cond[bb][k][0]) for k in keys])
        clip_mean = defaultdict(list)
        for k, v in zip(keys, d):
            clip_mean[k[0]].append(v)
        cm = np.array([np.mean(v) for v in clip_mean.values()])
        cboot = cm[rng.integers(0, len(cm), (args.boot, len(cm)))].mean(1)
        cons.append({"effect_a": f"{pa}-{ba}", "effect_b": f"{pb}-{bb}", "pairs": len(d), "mean_dd": float(d.mean()),
                     "ci95_clip": [float(np.percentile(cboot, 2.5)), float(np.percentile(cboot, 97.5))],
                     "p": float(wilcoxon(d).pvalue), "clips_a_stronger": f"{int((cm < 0).sum())}/{len(cm)}"})
    if cons:
        print("\ndifference of effects (A - B; negative = protection stronger under A)")
        for c in cons:
            print(f"{c['effect_a']:28s} vs {c['effect_b']:30s} {c['pairs']:4d}  {c['mean_dd']:+.4f}  "
                  f"[{c['ci95_clip'][0]:+.4f}, {c['ci95_clip'][1]:+.4f}] (clips)  p {c['p']:.2g}  A stronger in {c['clips_a_stronger']}")
    summary["contrasts"] = cons

(args.out / f"{args.name}_summary.json").write_text(json.dumps(summary, indent=1))
