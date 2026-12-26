"""Encode each clip's frames as one H.264 video (libx264, CRF), then decode it back to PNG frames.
(--codec vp9/hevc/av1 use libvpx-vp9/libx265/libaom-av1 instead; --bitrate-from gives every clip a fixed bitrate budget.)

This is what the platform does to the posted video, so H.264's inter-frame prediction acts on the
per-frame noise. Same encoder settings for every condition; only the input frames differ.
In : <in>/<clip>/0001.png ..   (contiguous numbering, 1024x576 RGB)
Out: <out>/<clip>/0001.png ..  and the video <videos>/<clip>.mp4
Usage: python tools/h264_roundtrip.py --in ~/animprot/frames/mist --out ~/animprot/frames/mist_crf32 \
           --videos ~/animprot/videos/mist_crf32 [--crf 32 --fps 24] [--intra]
"""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--in", dest="inp", required=True, type=Path)
ap.add_argument("--out", required=True, type=Path)
ap.add_argument("--videos", required=True, type=Path)
ap.add_argument("--crf", type=int, default=32)
ap.add_argument("--fps", type=int, default=24)
ap.add_argument("--preset", default="medium")  # x264 / ffmpeg default
ap.add_argument("--intra", action="store_true",
                help="every frame an I-frame (-g 1): each frame coded on its own, like compressing single images")
ap.add_argument("--codec", choices=["h264", "vp9", "hevc", "av1"], default="h264",
                help="vp9 = libvpx-vp9, hevc = libx265, av1 = libaom-av1 (platforms also serve these); "
                     "use with --bitrate-from")
ap.add_argument("--bitrate-from", type=Path,
                help="instead of CRF: 2-pass encode each clip at the bitrate of <dir>/<clip>.mp4 (e.g. the "
                     "unprotected clip at CRF 23), like a platform with a fixed bitrate budget")
ap.add_argument("--match-size", action="store_true",
                help="with --bitrate-from: instead of 2-pass, bisect the CRF per clip for the largest file that "
                     "fits the budget (for encoders whose rate control undershoots, e.g. libaom)")
args = ap.parse_args()

FF = imageio_ffmpeg.get_ffmpeg_exe()
version = subprocess.run([FF, "-version"], capture_output=True, text=True).stdout.splitlines()[0]
# BT.709 limited range both ways, so the colour conversion is the same in and out.
ENC_VF = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
DEC_VF = "scale=in_color_matrix=bt709:in_range=tv,format=rgb24"
CODEC = {"h264": ["-c:v", "libx264", "-preset", args.preset],
         "vp9": ["-c:v", "libvpx-vp9", "-deadline", "good", "-cpu-used", "2", "-row-mt", "1"],
         "hevc": ["-c:v", "libx265", "-preset", args.preset, "-tag:v", "hvc1"],
         "av1": ["-c:v", "libaom-av1", "-strict", "-2", "-cpu-used", "6", "-row-mt", "1"]}
args.videos.mkdir(parents=True, exist_ok=True)
args.out.mkdir(parents=True, exist_ok=True)
log = []

for clip in sorted(p for p in args.inp.iterdir() if p.is_dir() and not p.name.startswith("_")):
    frames = sorted(clip.glob("[0-9]*.png"))
    frames = [f for f in frames if not f.name.endswith(".tmp.png")]
    names = [f"{i:04d}.png" for i in range(1, len(frames) + 1)]
    if [f.name for f in frames] != names:
        raise SystemExit(f"{clip}: frames must be numbered 0001.png..{len(frames):04d}.png without gaps")
    dst = args.out / clip.name
    if dst.exists() and len(list(dst.glob("[0-9]*.png"))) == len(frames):
        print(f"{clip.name}: done, skipped", flush=True)
        continue
    video = args.videos / f"{clip.name}.mp4"
    enc_in = [FF, "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(args.fps),
              "-start_number", "1", "-i", str(clip / "%04d.png"), "-vf", ENC_VF, *CODEC[args.codec],
              *(["-g", "1"] if args.intra else [])]
    color = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    target = None
    if args.bitrate_from and args.match_size:
        budget = (args.bitrate_from / f"{clip.name}.mp4").stat().st_size
        target = round(budget * 8 * args.fps / len(frames))
        lo, hi, best = 0, 63 if args.codec in ("vp9", "av1") else 51, None  # higher CRF = smaller file
        while lo <= hi:
            mid = (lo + hi) // 2
            rc = ["-crf", str(mid)] + (["-b:v", "0"] if args.codec in ("vp9", "av1") else [])
            subprocess.run(enc_in + rc + [*color, str(video)], check=True)
            if video.stat().st_size <= budget:
                best, hi = mid, mid - 1
            else:
                lo = mid + 1
        if best is None:
            raise SystemExit(f"{clip.name}: no CRF fits {budget} bytes")
        rc = ["-crf", str(best)] + (["-b:v", "0"] if args.codec in ("vp9", "av1") else [])
        subprocess.run(enc_in + rc + [*color, str(video)], check=True)
        target = {"bps": target, "crf": best}
    elif args.bitrate_from:
        target = round((args.bitrate_from / f"{clip.name}.mp4").stat().st_size * 8 * args.fps / len(frames))  # bit/s
        plog = str(args.videos / f".{clip.name}.2pass")
        for n, out in ((1, ["-f", "mp4", "/dev/null"]), (2, [str(video)])):
            # ffmpeg's libx265 wrapper ignores -pass; x265 takes it through its own params
            two_pass = (["-x265-params", f"pass={n}:stats={plog}:log-level=error"] if args.codec == "hevc"
                        else ["-pass", str(n), "-passlogfile", plog])
            subprocess.run(enc_in + ["-b:v", str(target), *two_pass, *color, *out], check=True)
        for f in args.videos.glob(f".{clip.name}.2pass*"):
            f.unlink()
    else:
        subprocess.run(enc_in + ["-crf", str(args.crf), *color, str(video)], check=True)
    tmp = args.out / f".{clip.name}.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-i", str(video), "-vf", DEC_VF,
                    "-start_number", "1", str(tmp / "%04d.png")], check=True)
    got = sorted(tmp.glob("*.png"))
    if [f.name for f in got] != names:
        raise SystemExit(f"{clip.name}: decoded {len(got)} frames, expected {len(frames)}")
    with Image.open(got[0]) as a, Image.open(frames[0]) as b:
        if a.size != b.size or a.mode != "RGB":
            raise SystemExit(f"{clip.name}: decoded {a.size} {a.mode}, expected {b.size} RGB")
    shutil.rmtree(dst, ignore_errors=True)
    tmp.rename(dst)
    log.append({"clip": clip.name, "frames": len(frames), "video_bytes": video.stat().st_size, "target_bps": target})
    print(f"{clip.name}: {len(frames)} frames, {video.stat().st_size / 1e6:.2f} MB", flush=True)

(args.out / "_logs").mkdir(exist_ok=True)
with (args.out / "_logs" / "h264.json").open("a") as fh:
    fh.write(json.dumps({"ffmpeg": version, "ffmpeg_exe": FF, "crf": args.crf, "fps": args.fps,
                         "preset": args.preset, "intra": args.intra, "codec": args.codec,
                         "bitrate_from": str(args.bitrate_from) if args.bitrate_from else None, "match_size": args.match_size, "enc_vf": ENC_VF, "dec_vf": DEC_VF, "input": str(args.inp),
                         "clips": log}) + "\n")
