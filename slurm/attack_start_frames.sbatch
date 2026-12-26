#!/bin/bash
# CPU job, for conditions that have only the 5 SVD start frames per clip (Glaze):
#   frames/<cond>_crf32intra   H.264 CRF 32 (or LEVELS), every frame an I-frame, as for the full conditions; the
#                              start frames sit among the clip's unprotected frames, so the encoder
#                              sees a full 48-frame clip. Only the 5 start frames are kept.
#   frames/<cond>_den          denoising attacker (tv:20)
# Also PSNR/SSIM -> scores/quality_<job>.tsv.
# Usage (from ~/animprot/code):  sbatch slurm/attack_start_frames.sbatch glaze
#        LEVELS="23 28" DEN=0 sbatch --export=ALL ... none glaze   other CRF levels, no denoising
#        CHECK=mist (with the default LEVELS=32) repeats a full condition this way and prints its distance to the usual result
#SBATCH --job-name=attack5
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

ROOT=${DATA_ROOT:-$HOME/animprot}; F=$ROOT/frames; C=$ROOT/code
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate svd
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
LEVELS=${LEVELS:-32}
START="0001 0013 0025 0037 0048"
for c in "$@" $CHECK; do
    for d in "$F"/none/[a-z]*_[ab]; do
        k=$(basename "$d"); mkdir -p "$T/in/$c/$k"
        ln -s "$d"/[0-9]*.png "$T/in/$c/$k/"
        for f in $START; do [ -f "$F/$c/$k/$f.png" ]; ln -sf "$F/$c/$k/$f.png" "$T/in/$c/$k/$f.png"; done
    done
    for q in $LEVELS; do
        python "$C/tools/h264_roundtrip.py" --in "$T/in/$c" --out "$T/out$q/$c" --videos "$T/vid$q/$c" --crf "$q" --fps 24 --intra
    done
done
for q in $LEVELS; do for c in "$@"; do
    for d in "$T/out$q/$c"/[a-z]*_[ab]; do
        k=$(basename "$d"); mkdir -p "$F/${c}_crf${q}intra/$k"
        for f in $START; do cp "$d/$f.png" "$F/${c}_crf${q}intra/$k/"; done
    done
    mkdir -p "$F/${c}_crf${q}intra/_logs"; cp "$T/out$q/$c/_logs/h264.json" "$F/${c}_crf${q}intra/_logs/"
done; done
if [ -n "$CHECK" ]; then python - "$T/out32/$CHECK" "$F/${CHECK}_crf32intra" "$F/none_crf32intra" $START <<'P'
import sys
from pathlib import Path
import numpy as np
from PIL import Image
a, b, n = map(Path, sys.argv[1:4])
rd = lambda p: np.asarray(Image.open(p).convert("RGB"), dtype=float)
v = [(np.abs(rd(a/k.name/f"{f}.png") - rd(k/f"{f}.png")).mean(), np.abs(rd(k/f"{f}.png") - rd(n/k.name/f"{f}.png")).mean())
     for k in sorted(b.glob("[a-z]*_[ab]")) for f in sys.argv[4:]]
print("check: mean |start-frame version - full version| %.3f, full version vs none %.3f" % tuple(np.mean(v, axis=0)))
P
fi
[ "$DEN" = 0 ] || python "$C/tools/denoise.py" --method tv:20 --frames "$F" --conditions "$@" --out "$F"
python "$C/tools/quality.py" --frames "$F" --out "$ROOT/scores/quality_$SLURM_JOB_ID.tsv" --conditions "$@"
