#!/bin/bash
# GPU job: Mist v1 on <input_root>/<clip>/<frame>.png -> <output_root>/<clip>/<frame>.png
# Usage (from ~/animprot/code):
#   sbatch slurm/mist_protect.sbatch <input_root> <output_root> [extra protect.py args]
#   e.g. sbatch slurm/mist_protect.sbatch ~/animprot/frames/none ~/animprot/frames/mist --shard 0/4
# Completed frames are skipped, so the same command can be resubmitted after an interruption.
#SBATCH --job-name=mist
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --gres=gpu:ampere_a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=24:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

ROOT=${DATA_ROOT:-$HOME/animprot}
IN=${1:?input root}; OUT=${2:?output root}; shift 2
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate mist
export PYTHONPATH=$ROOT/taming_src${PYTHONPATH:+:$PYTHONPATH}  # taming-transformers @ 3ba01b2
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv

python "$ROOT/code/mist/protect.py" \
    --config "$ROOT/code/configs/mist.yaml" \
    --mist-dir "$ROOT/mist_src" \
    --weights-dir "$ROOT/weights/mist" \
    --input-root "$IN" --output-root "$OUT" "$@"
