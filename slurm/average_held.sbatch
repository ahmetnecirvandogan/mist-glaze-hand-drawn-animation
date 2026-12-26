#!/bin/bash
# CPU job: frame-averaging attacker. frames/<cond> -> frames/<cond>_avg (held copies averaged).
# Usage (from ~/animprot/code):  sbatch slurm/average_held.sbatch mist noise none_crf32 mist_crf32 noise_crf32
#   MODE=neighbours SUFFIX=_nbr sbatch --export=ALL ...   mean of frames t-1, t, t+1 instead
#SBATCH --job-name=avg_held
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

ROOT=${DATA_ROOT:-$HOME/animprot}; F=$ROOT/frames
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate svd
for c in "$@"; do
    echo "== $c"
    python "$ROOT/code/tools/average_held.py" --in "$F/$c" --manifest "$F/none/_manifest.jsonl" \
        --out "$F/${c}${SUFFIX:-_avg}" --mode "${MODE:-held}"
done
