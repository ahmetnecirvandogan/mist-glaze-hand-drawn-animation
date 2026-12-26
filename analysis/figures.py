"""Paper figures -> paper/figures/*.pdf. Needs numpy, matplotlib, pillow.

  teaser_time  the artist's animation and the attacker's video, two moments each, per treatment
  pipeline     the situation in five steps, from the drawing to the attacker's video
  remains      one work: input and end of the video for each treatment
  curve        effect vs compression strength and denoising, both style measures (from results/k5)
Usage: python analysis/figures.py [--images DIR] [--fonts DIR]
  --images: folder with frames/<cond>/... and outputs/<cond>/... as in $DATA_ROOT (first three figures)
  --fonts : folder with LinBiolinum_R.otf, so the figures use the paper's own sans font
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "paper/figures"
W = 7.0  # text width in inches
INK, GRAY = "#1a1a1a", "#6b6b6b"
MIST, GLAZE, NOISE = "#257de0", "#00a383", "#8a8a8a"

ap = argparse.ArgumentParser()
ap.add_argument("--images", type=Path)
ap.add_argument("--fonts", type=Path)
args = ap.parse_args()
family = "sans-serif"
if args.fonts:
    for f in ("LinBiolinum_R.otf", "LinBiolinum_RI.otf", "LinBiolinum_RB.otf"):
        if (args.fonts / f).exists():
            font_manager.fontManager.addfont(str(args.fonts / f))
            family = font_manager.FontProperties(fname=str(args.fonts / f)).get_name()
plt.rcParams.update({"font.family": family, "font.size": 8, "text.color": INK, "axes.edgecolor": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.linewidth": 0.5, "axes.unicode_minus": True,
                     "axes.spines.top": False, "axes.spines.right": False})


class Canvas:
    """A page area measured in inches from the top left corner."""
    def __init__(self, h, w=W):
        self.w, self.h = w, h
        self.fig = plt.figure(figsize=(w, h))
        self.bg = self.fig.add_axes([0, 0, 1, 1])
        self.bg.set_xlim(0, w); self.bg.set_ylim(h, 0); self.bg.axis("off")

    def image(self, path, x, y, w, crop=None, frame=None):
        im = Image.open(path).convert("RGB")
        if crop:
            im = im.crop(crop)
        h = w * im.height / im.width
        px = round(w * 400)  # 400 dpi is enough in print
        if im.width > px:
            im = im.resize((px, round(h * 400)), Image.LANCZOS)
        ax = self.fig.add_axes([x / self.w, 1 - (y + h) / self.h, w / self.w, h / self.h])
        ax.imshow(np.asarray(im), interpolation="none", aspect="auto")
        ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_visible(bool(frame)); s.set_color(frame or "none"); s.set_linewidth(1.4)
        return h

    def text(self, x, y, s, **k):
        self.bg.text(x, y, s, **{"ha": "center", "va": "center", **k})

    def line(self, x0, x1, y, **k):
        self.bg.plot([x0, x1], [y, y], **{"color": INK, "lw": 0.5, "solid_capstyle": "butt", **k})

    def arrow(self, x0, x1, y):
        self.bg.annotate("", (x1, y), (x0, y), arrowprops=dict(arrowstyle="-|>,head_width=0.16,head_length=0.32", lw=0.8, color=INK, shrinkA=0, shrinkB=0))

    def save(self, name):
        self.fig.savefig(OUT / f"{name}.pdf", dpi=300)
        plt.close(self.fig)


def teaser(img, clip="sierra_a", shown=("0001", "0037"), taken="0001", seed=2, gens=(12, 30), crop=(180, 0, 988, 576)):
    """Two videos per treatment: the artist's animation, with the frame the attacker takes outlined, and the video made from it."""
    left, split, gap = 0.20, 0.42, 0.04
    w = (W - left - split - 2 * gap) / 4
    h = w * (crop[3] - crop[1]) / (crop[2] - crop[0])
    top = 0.24
    c = Canvas(top + 3 * h + 2 * gap)
    xa = [left, left + w + gap]
    xv = [left + 2 * w + gap + split + k * (w + gap) for k in range(2)]
    for x, s in ((xa, "Artist's animation"), (xv, "Attacker's video")):
        c.text((x[0] + x[1] + w) / 2, 0.08, s, fontsize=9)
        c.line(x[0], x[1] + w, 0.175)
    for i, (cond, name) in enumerate((("none", "Unprotected"), ("mist", "Mist"), ("glaze", "Glaze"))):
        y = top + i * (h + gap)
        c.text(0.08, y + h / 2, name, rotation=90, fontsize=9)
        for x, f in zip(xa, shown):
            c.image(img / f"frames/{cond}/{clip}/{f}.png", x, y, w, crop=crop, frame=INK if f == taken else None)
        c.arrow(xa[1] + w + 0.07, xv[0] - 0.07, y + h / 2)
        c.text((xa[1] + w + xv[0]) / 2, y + h / 2 - 0.16, "outlined\nframe", fontsize=7, linespacing=1.0)
        for x, g in zip(xv, gens):
            c.image(img / f"outputs_wan_pilot/{cond}/{clip}/{taken}/seed{seed}/{g:02d}.png", x, y, w, crop=crop)
    c.save("teaser_time")


def pipeline(img, clip="dance_b"):
    """The situation in five steps. A pile of frames is a video, a single image is one frame."""
    c = Canvas(1.72)
    crop = (150, 100, 150 + 600, 100 + 420)
    w, off = 1.02, 0.075
    h = w * 420 / 600
    pitch = (W - w - 2 * off) / 4
    y = 0.42
    f = lambda cond, k: img / f"frames/{cond}/{clip}/{k:04d}.png"
    g = lambda k: img / f"outputs/mist_crf32/{clip}/0025/seed0/{k:02d}.png"
    steps = (("Draw", "The artist draws\nthe animation.", [f("none", k) for k in (22, 26, 25)]),
             ("Protect", "Mist or Glaze changes\nevery frame a little.", [f("mist", k) for k in (22, 26, 25)]),
             ("Post", "The platform\ncompresses the video.", [f("mist_crf32", k) for k in (22, 26, 25)]),
             ("Take one frame", "The attacker saves\na single frame.", [f("mist_crf32", 25)]),
             ("Generate", "A model turns it into\na new video.", [g(3), g(5), g(10)]))
    for i, (name, what, ims) in enumerate(steps):
        x = i * pitch
        for k, p in enumerate(ims):  # the last one lies on top, at the lower left
            d = (len(ims) - 1 - k) * off if len(ims) > 1 else off
            c.image(p, x + d, y + 2 * off - d, w, crop=crop, frame="white")
        mid = x + off + w / 2
        c.text(mid, 0.28, name, fontsize=9, fontweight="bold")
        c.text(mid, y + 2 * off + h + 0.08, what, va="top", fontsize=8, linespacing=1.15)
        if i < 4:
            c.arrow(x + w + 2 * off + 0.05, (i + 1) * pitch - (0.05 if i != 2 else 0.05 - off), y + off + h / 2)
    for a, b, s in ((0, 1, "Artist"), (2, 2, "Platform"), (3, 4, "Attacker")):
        x0, x1 = a * pitch, b * pitch + w + 2 * off
        c.text((x0 + x1) / 2, 0.07, s, fontsize=9)
        c.line(x0, x1, 0.165)
    c.save("pipeline")


def remains(img, clip="pirate_b", frame="0025", gen=13, crop=(200, 0, 840, 536)):
    """What is left of the effect: one work, one column per treatment."""
    cols = (("none", "Unprotected"), ("mist", "Mist"), ("mist_crf32intra", "Mist, compressed"), ("mist_den", "Mist, denoised"), ("glaze", "Glaze"))
    left, gap = 0.20, 0.05
    w = (W - left - (len(cols) - 1) * gap) / len(cols)
    h = w * (crop[3] - crop[1]) / (crop[2] - crop[0])
    c = Canvas(0.20 + 2 * h + gap)
    for j, (cond, name) in enumerate(cols):
        x = left + j * (w + gap)
        c.text(x + w / 2, 0.08, name, fontsize=9)
        c.image(img / f"frames/{cond}/{clip}/{frame}.png", x, 0.20, w, crop=crop)
        c.image(img / f"outputs/{cond}/{clip}/{frame}/seed0/{gen:02d}.png", x, 0.20 + h + gap, w, crop=crop)
    for i, s in enumerate(("Attacker's input", "End of the video")):
        c.text(0.08, 0.20 + h / 2 + i * (h + gap), s, rotation=90, fontsize=8.5)
    c.save("remains")


def curve():
    fig, axes = plt.subplots(1, 2, figsize=(W, 2.45))
    tools = (("glaze", GLAZE, "^", "Glaze", "intra", -0.13), ("noise", NOISE, "s", "Random noise (16)", "", 0.0), ("mist", MIST, "o", "Mist", "", 0.13))
    x, xf = np.arange(4), 4.5
    for ax, name, title in ((axes[0], "csd", "Measured with CSD"), (axes[1], "metric2", "Measured with VGG statistics")):
        s = json.load(open(ROOT / f"results/k5/{name}_summary.json"))
        E = {(c["protected"], c["baseline"]): c for c in s["comparisons"]}
        ax.axvspan(3.85, 5.15, color="0.955", lw=0)
        ax.axhline(0, color=INK, lw=0.6)
        for tool, col, mk, label, suf, dodge in tools:
            rows = [E[tool, "none"]] + [E[f"{tool}_crf{q}{suf}", f"none_crf{q}{suf}"] for q in (23, 28, 32)] + [E[f"{tool}_den", "none_den"]]
            y = np.array([r["mean_diff"] for r in rows])
            lo, hi = np.array([r["ci95_clip"] for r in rows]).T
            ax.fill_between(x, lo[:4], hi[:4], color=col, alpha=0.15, lw=0)
            ax.plot(x, y[:4], color=col, lw=1.5, marker=mk, ms=5, mec="white", mew=0.6, label=label, zorder=3)
            ax.plot([xf + dodge * 2] * 2, [lo[4], hi[4]], color=col, lw=1.1)
            ax.plot(xf + dodge * 2, y[4], mk, color=col, ms=5, mec="white", mew=0.6, zorder=3)
        ax.set_title(title, fontsize=9, pad=5)
        ax.set_xticks([0, 1, 2, 3, xf], ["not\ncompressed", "CRF 23", "CRF 28", "CRF 32", "denoised"], fontsize=8)
        ax.set_xlim(-0.35, 5.15); ax.set_ylim(-0.82, 0.06)
        ax.set_yticks([0, -0.2, -0.4, -0.6, -0.8], ["0", "\u22120.2", "\u22120.4", "\u22120.6", "\u22120.8"])
        ax.tick_params(width=0.5, length=2.5, labelsize=8, pad=3)
        ax.set_ylabel("Change in style similarity", fontsize=8.5, labelpad=3)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=3, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 1.015), columnspacing=2.5)
    fig.subplots_adjust(left=0.07, right=0.995, top=0.82, bottom=0.15, wspace=0.17)
    fig.savefig(OUT / "curve.pdf")
    plt.close(fig)


OUT.mkdir(parents=True, exist_ok=True)
curve()
if args.images:
    teaser(args.images)
    pipeline(args.images)
    remains(args.images)
