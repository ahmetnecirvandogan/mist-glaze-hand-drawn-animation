"""Per-frame survival of each perturbation through H.264, with the frame type H.264 chose.

For every protection p (noise, mist, ...) and compression level s, per frame:
  before = mean |p - none|            (the perturbation as applied)
  after  = mean |p_s - none_s|        (what is left after both are compressed the same way)
  survival = after / before
plus the H.264 picture type (I/P/B, ffmpeg showinfo) and coded size in bytes (packet sizes from
`ffmpeg -c copy -f framecrc`, sorted by pts) of that frame in videos/<p><s>/<clip>.mp4 and in the
unprotected video videos/none<s>/<clip>.mp4.
Usage: python tools/frame_survival.py --frames ~/animprot/frames --videos ~/animprot/videos \
           --protections noise mist --levels _crf23 _crf28 _crf32 _crf32intra --out survival.tsv
"""
import argparse
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image

FF = imageio_ffmpeg.get_ffmpeg_exe()


def frame_info(video):
    """Picture type and packet size per decoded frame, in display order."""
    out = subprocess.run([FF, "-hide_banner", "-i", str(video), "-vf", "showinfo", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    types = re.findall(r"n:\s*\d+.*?type:([IPB?])", out)  # AV1 decoders report "?"
    # framecrc rows: stream, dts, pts, duration, size, crc (decode order)
    pk = subprocess.run([FF, "-hide_banner", "-i", str(video), "-c", "copy", "-f", "framecrc", "-"],
                        capture_output=True, text=True).stdout
    sizes = []
    for line in pk.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        f = [x.strip() for x in line.split(",")]
        sizes.append((int(f[2]), int(f[4])))  # pts, size
    sizes = [s for _, s in sorted(sizes)]
    return types, sizes


ap = argparse.ArgumentParser()
ap.add_argument("--frames", type=Path, required=True)
ap.add_argument("--videos", type=Path, required=True)
ap.add_argument("--protections", nargs="+", required=True)
ap.add_argument("--levels", nargs="+", required=True)
ap.add_argument("--out", type=Path, required=True)
args = ap.parse_args()

load = lambda p: np.asarray(Image.open(p).convert("RGB"), dtype=np.int16)
clips = sorted(d.name for d in (args.frames / "none").iterdir() if d.is_dir() and d.name[0] not in "_.")
args.out.parent.mkdir(parents=True, exist_ok=True)
with args.out.open("w") as fh:
    fh.write("protection\tlevel\tclip\tframe\tbefore\tafter\tsurvival\ttype\tbytes\tbase_type\tbase_bytes\n")
    for p in args.protections:
        for s in args.levels:
            tot = []
            for clip in clips:
                ti, si = frame_info(args.videos / f"{p}{s}" / f"{clip}.mp4")
                tb, sb = frame_info(args.videos / f"none{s}" / f"{clip}.mp4")
                frames = sorted((args.frames / "none" / clip).glob("[0-9]*.png"))
                assert len(ti) == len(si) == len(frames) == len(tb), (p, s, clip, len(ti), len(si), len(frames))
                for k, f in enumerate(frames):
                    n = load(f)
                    before = np.abs(load(args.frames / p / clip / f.name) - n).mean()
                    after = np.abs(load(args.frames / f"{p}{s}" / clip / f.name) - load(args.frames / f"none{s}" / clip / f.name)).mean()
                    tot.append(after / before)
                    fh.write(f"{p}\t{s}\t{clip}\t{f.stem}\t{before:.4f}\t{after:.4f}\t{after / before:.4f}\t{ti[k]}\t{si[k]}\t{tb[k]}\t{sb[k]}\n")
            print(f"{p}{s}: mean survival {np.mean(tot):.3f} over {len(tot)} frames", flush=True)
