#!/bin/bash
# CPU job: H.264 round trip of whole conditions at one CRF -> frames/<cond>_crf<N> (+ videos/<cond>_crf<N>).
# Usage (from ~/animprot/code):  sbatch slurm/h264_levels.sbatch 23 none noise mist
#        INTRA=1 sbatch slurm/h264_levels.sbatch 32 none noise mist   -> frames/<cond>_crf32intra
#SBATCH --job-name=h264
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

ROOT=${DATA_ROOT:-$HOME/animprot}; CRF=$1; shift
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate svd
S=""; X=(); [ -n "$INTRA" ] && S=intra && X=(--intra)
for c in "$@"; do
    python "$ROOT/code/tools/h264_roundtrip.py" --in "$ROOT/frames/$c" --out "$ROOT/frames/${c}_crf$CRF$S" \
        --videos "$ROOT/videos/${c}_crf$CRF$S" --crf "$CRF" --fps 24 "${X[@]}"
done
