#!/bin/bash
# CPU job: I3D features of all finished SVD outputs, then FVD vs the unprotected outputs.
# Usage (from ~/animprot/code):  sbatch slurm/fvd.sbatch      -> ~/animprot/scores/fvd.tsv
#   SKIP_EMBED=1 sbatch --export=ALL slurm/fvd.sbatch   reuses scores/i3d_outputs.*
#SBATCH --job-name=fvd
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=24:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

ROOT=${DATA_ROOT:-$HOME/animprot}; C=$ROOT/code; S=$ROOT/scores
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate svd
CONDS=()
for p in none noise mist glaze; do for s in "" _crf23 _crf28 _crf32 _crf32intra _br23 _vp9br23 _hevcbr23 _av1br23 _av1sz23; do CONDS+=("$p$s"); done; done
CONDS+=(mist_once noise_once mist_once_crf32 noise_once_crf32)
CONDS+=(noise3 none_crf23intra none_crf28intra glaze_crf23intra glaze_crf28intra)
for p in none noise mist glaze; do CONDS+=(${p}_avg ${p}_crf32_avg ${p}_nbr ${p}_crf32_nbr ${p}_den ${p}_crf32_den); done
[ -n "$SKIP_EMBED" ] || python "$C/fvd/embed.py" --outputs "$ROOT/outputs" --weights "$ROOT/weights/i3d" --out "$S/i3d_outputs" \
    --conditions "${CONDS[@]}"
python "$C/fvd/score.py" --feats "$S/i3d_outputs" --out "$S/fvd.tsv"
