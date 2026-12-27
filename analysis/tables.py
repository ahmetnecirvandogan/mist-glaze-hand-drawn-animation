"""Paper tables from the result files -> paper/tables/*.tex. No number is typed by hand.
Usage: python analysis/tables.py
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / "paper/tables"
T.mkdir(parents=True, exist_ok=True)


def load(path):
    s = json.load(open(ROOT / path))
    return {(c["protected"], c["baseline"]): c for c in s["comparisons"]}


CSD, VGG, XT, WCSD, WVGG = (load(p) for p in ("results/k5/csd_summary.json", "results/k5/metric2_summary.json", "results/xt_k5/csd_summary.json",
                                               "results/wan_pilot/csd_summary.json", "results/wan_pilot/metric2_summary.json"))

# noise as small as Glaze's change after CRF 32, scored in its own run (the shared conditions agree exactly)
for E, m in ((CSD, "csd"), (VGG, "metric2")):
    E.update({k: v for k, v in load(f"results/noise3/{m}_summary.json").items() if k not in E})


def num(v, d=2):
    return f"{v:.{d}f}".replace("-", "$-$") if abs(v) >= 0.5 * 10 ** -d else f"{0:.{d}f}"


def val(E, a, b):
    return num(E[a, b]["mean_diff"]) if (a, b) in E else "--"


def ci(E, a, b):
    if (a, b) not in E:
        return ""
    lo, hi = E[a, b]["ci95_clip"]
    return f"{{\\scriptsize[{num(lo)}, {num(hi)}]}}"


def frames(cols, *paths):  # mean over the 60 start frames, per condition
    d = defaultdict(list)
    for path in paths:
        for r in csv.DictReader(open(ROOT / path), delimiter="\t"):
            if r["frame"] in ("0001", "0013", "0025", "0037", "0048"):
                d[r["condition"]].append([float(r[c]) for c in cols])
    return {k: (np.mean(v, 0), len(v)) for k, v in d.items()}


Q = "results/quality/"
q = frames(("psnr", "ssim"), Q + "quality.tsv", Q + "quality_start_frames.tsv", Q + "quality_noise3.tsv")
lp = frames(("lpips_alex", "lpips_vgg"), Q + "lpips.tsv")

# Table 1. Largest change: Mist's and the noise's budgets are settings, Glaze's was measured at import.
rows = []
for name, c, mx in (("Mist", "mist", 17), ("Glaze", "glaze", 3), ("Noise, 16", "noise", 16), ("Noise, 3", "noise3", 3)):
    assert q[c][1] == lp[c][1] == 60, c
    conds = [(E, c + s, "none" + s) for E in (CSD, VGG) for s in ("", "_crf32intra", "_den")]
    a = [name, str(mx), num(q[c][0][0], 1), num(q[c][0][1]), num(lp[c][0][0])] + [val(*x) for x in conds]
    b = [""] * 5 + [ci(*x) for x in conds]
    rows.append(" & ".join(a) + " \\\\\n" + " & ".join(b) + " \\\\")
head = ("\\begin{tabular*}{\\textwidth}{@{\\extracolsep{\\fill}}lcccccccccc@{}}\n\\toprule\n"
        " & \\multicolumn{4}{c}{Change to the drawing} & \\multicolumn{3}{c}{Style similarity, CSD} & \\multicolumn{3}{c}{Style similarity, VGG statistics} \\\\\n"
        "\\cmidrule(lr){2-5}\\cmidrule(lr){6-8}\\cmidrule(l){9-11}\n"
        " & Max & PSNR & SSIM & LPIPS & as posted & CRF 32 & denoised & as posted & CRF 32 & denoised \\\\\n\\midrule\n")
(T / "main.tex").write_text(head + "\n".join(rows[:2]) + "\n\\midrule\n" + "\n".join(rows[2:]) + "\n\\bottomrule\n\\end{tabular*}\n")

# Table 2. Mist, and both tools on Wan2.2.
groups = [("Codec", [("H.264, CRF 32", "mist_crf32", "none_crf32"), ("H.264, CRF 32, frames alone", "mist_crf32intra", "none_crf32intra"),
                     ("H.264, bitrate budget", "mist_br23", "none_br23"), ("H.265, same budget", "mist_hevcbr23", "none_hevcbr23"),
                     ("VP9, same budget", "mist_vp9br23", "none_vp9br23"), ("AV1, same file size", "mist_av1sz23", "none_av1sz23")]),
          ("Attacker", [("Averages held copies", "mist_avg", "none"), ("Averages neighbours", "mist_nbr", "none_nbr"),
                        ("Denoises, after CRF 32", "mist_crf32_den", "none_crf32_den")]),
          ("Artist", [("Protects once, CRF 32", "mist_once_crf32", "none_crf32")])]
body = []
for i, (g, rs) in enumerate(groups):
    body += (["\\midrule"] if i else []) + [f"{l} & {val(CSD, a, b)} {ci(CSD, a, b)} & {val(VGG, a, b)} {ci(VGG, a, b)} \\\\" for l, a, b in rs]
body += ["\\midrule"] + [f"SVD-XT, {l} & {val(XT, 'mist' + s, 'none' + s)} {ci(XT, 'mist' + s, 'none' + s)} & -- \\\\" for l, s in (("as posted", ""), ("CRF 32", "_crf32"))]
body += ["\\midrule"] + [f"Wan2.2, {l} & {val(WCSD, a, b)} {ci(WCSD, a, b)} & {val(WVGG, a, b)} {ci(WVGG, a, b)} \\\\" for l, a, b in (
    ("Mist, as posted", "mist", "none"), ("Mist, CRF 32", "mist_crf32", "none_crf32"),
    ("Glaze, as posted", "glaze", "none"), ("Glaze, CRF 32", "glaze_crf32intra", "none_crf32intra"))]
(T / "mist.tex").write_text("\\begin{tabular*}{\\columnwidth}{@{\\extracolsep{\\fill}}lcc@{}}\n\\toprule\n & CSD & VGG statistics \\\\\n\\midrule\n"
                            + "\n".join(body) + "\n\\bottomrule\n\\end{tabular*}\n")
