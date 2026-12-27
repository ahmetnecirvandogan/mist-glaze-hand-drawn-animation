#!/bin/bash
# GPU job: CSD embeddings of all frames (frames/) and all finished SVD outputs (outputs/), then scores.
# Usage (from ~/animprot/code):  sbatch slurm/csd_score.sbatch
#        OUTPUTS=~/animprot/outputs_xt SCORES=~/animprot/scores_xt sbatch slurm/csd_score.sbatch   (SVD-XT)
# Output: ~/animprot/scores/{csd_frames,csd_outputs}.{npz,jsonl,meta.json}, csd_summary.json, csd_runs.tsv
#SBATCH --job-name=csd_score
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --gres=gpu:ampere_a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

ROOT=${DATA_ROOT:-$HOME/animprot}; C=$ROOT/code; S=${SCORES:-$ROOT/scores}; O=${OUTPUTS:-$ROOT/outputs}; W=$ROOT/weights/csd-vit-l
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate svd
# every protection x compression level; leaves out frames/test and outputs/test (placeholder runs)
CONDS=()
for p in none noise mist glaze; do for s in "" _crf23 _crf28 _crf32 _crf32intra _br23 _vp9br23 _hevcbr23 _av1br23 _av1sz23; do CONDS+=("$p$s"); done; done
CONDS+=(mist_once noise_once mist_once_crf32 noise_once_crf32)
CONDS+=(noise3 noise3_crf32intra none_crf23intra none_crf28intra glaze_crf23intra glaze_crf28intra)
for p in none noise mist glaze; do CONDS+=(${p}_avg ${p}_crf32_avg ${p}_nbr ${p}_crf32_nbr ${p}_den ${p}_crf32_den); done
[ -z "$ONLY" ] || CONDS=($ONLY)   # ONLY="none noise3 ..." with its own SCORES dir: just these conditions
python "$C/csd/embed.py" --kind frames --root "$ROOT/frames" --weights "$W" --out "$S/csd_frames" \
    --conditions "${CONDS[@]}"
OUT=()
if ls "$O"/*/*/*/seed*/meta.json >/dev/null 2>&1; then
    python "$C/csd/embed.py" --kind outputs --root "$O" --weights "$W" --out "$S/csd_outputs" \
        --conditions "${CONDS[@]}"
    OUT=(--outputs "$S/csd_outputs")
fi
python "$C/csd/score.py" --clips "$C/configs/clips.yaml" --frames "$S/csd_frames" "${OUT[@]}" \
    --manifest "$ROOT/frames/none/_manifest.jsonl" --out "$S"
