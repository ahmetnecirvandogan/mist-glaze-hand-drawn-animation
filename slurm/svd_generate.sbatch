#!/bin/bash
# GPU job: run SVD on frames/<condition>/<clip>/<frame>.png for every seed in configs/svd.yaml.
# Usage (from ~/animprot/code):  sbatch slurm/svd_generate.sbatch [condition ...] [--shard i/n]
# FRAMES=<dir> (exported) reads inputs from another frames root, e.g. a pilot subset of symlinks.
# CONFIG / OUTPUTS / MODEL override the config, output root and weights (e.g. SVD-XT).
# PYTHON=<path> uses another environment (Wan2.2 needs a newer diffusers).
# Completed outputs are skipped, so the same command can be resubmitted after an interruption.
#SBATCH --job-name=svd_gen
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --gres=gpu:ampere_a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=24:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

ROOT=${DATA_ROOT:-$HOME/animprot}
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate svd
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv

COND=(); EXTRA=()
while [ $# -gt 0 ]; do
    case $1 in --shard) EXTRA+=(--shard "$2"); shift 2;; *) COND+=("$1"); shift;; esac
done
[ ${#COND[@]} -gt 0 ] && EXTRA+=(--conditions "${COND[@]}")

"${PYTHON:-python}" "$ROOT/code/svd/generate.py" \
    --config "${CONFIG:-$ROOT/code/configs/svd.yaml}" \
    --frames-root "${FRAMES:-$ROOT/frames}" \
    --outputs-root "${OUTPUTS:-$ROOT/outputs}" \
    --model-dir "${MODEL:-$ROOT/weights/svd-img2vid}" \
    "${EXTRA[@]}"
