#!/bin/bash
# CPU job: selected Anita clips -> frames/none (1024x576), frames/noise, and their CRF 32 copies.
# Usage (from ~/animprot/code): sbatch slurm/prepare_frames.sbatch
# Glaze/Mist CRF 32 copies are made later with tools/h264_roundtrip.py (see README).
#SBATCH --job-name=prep_frames
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

ROOT=${DATA_ROOT:-$HOME/animprot}
F=$ROOT/frames
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate svd
cd "$ROOT/code"
python tools/prepare_frames.py --clips configs/clips.yaml --anita "$ROOT/data/Anita_Dataset" --out "$F/none"
python tools/add_noise.py --in "$F/none" --out "$F/noise" --eps 16 --seed 0
for c in none noise; do
    python tools/h264_roundtrip.py --in "$F/$c" --out "$F/${c}_crf32" --videos "$ROOT/videos/${c}_crf32" --crf 32 --fps 24
done
