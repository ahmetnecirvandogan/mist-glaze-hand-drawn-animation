#!/bin/bash
# CPU job: round trip at a platform-like bitrate budget (the unprotected clip's size at H.264 CRF 23),
# with another codec -> frames/<cond>_<codec>br23 (+ videos/...).
# Usage (from ~/animprot/code):  sbatch slurm/codec_budget.sbatch hevc none noise mist
#        MATCH=1 sbatch slurm/codec_budget.sbatch av1 ...  -> <cond>_av1sz23 (CRF bisected to the budget size)
#SBATCH --job-name=codec
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=08:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

ROOT=${DATA_ROOT:-$HOME/animprot}; CODEC=$1; shift
T=br; X=(); [ -n "$MATCH" ] && T=sz && X=(--match-size)
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate svd
for c in "$@"; do
    python "$ROOT/code/tools/h264_roundtrip.py" --in "$ROOT/frames/$c" --out "$ROOT/frames/${c}_${CODEC}${T}23" \
        --videos "$ROOT/videos/${c}_${CODEC}${T}23" --codec "$CODEC" --bitrate-from "$ROOT/videos/none_crf23" --fps 24 "${X[@]}"
done
