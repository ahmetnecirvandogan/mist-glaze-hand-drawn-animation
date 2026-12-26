#!/bin/bash
# CPU job: denoising attacker (tools/denoise.py) on the SVD input frames.
# Usage (from ~/animprot/code):  sbatch slurm/denoise.sbatch                      compare filters in pixels
#        METHOD=<name:params> sbatch --export=ALL slurm/denoise.sbatch none mist  write frames/<cond>_den
#SBATCH --job-name=denoise
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

ROOT=${DATA_ROOT:-$HOME/animprot}
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate svd
if [ -n "$METHOD" ]; then
    python "$ROOT/code/tools/denoise.py" --method "$METHOD" --frames "$ROOT/frames" --conditions "$@" --out "$ROOT/frames"
else
    python "$ROOT/code/tools/denoise.py" --sweep --frames "$ROOT/frames" \
        --conditions none noise mist none_crf32 noise_crf32 mist_crf32 --out "$ROOT/scores/denoise_sweep.tsv"
fi
