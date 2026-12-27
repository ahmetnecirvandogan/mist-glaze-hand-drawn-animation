#!/bin/bash
# GPU job: second style measure (metric2/embed.py, VGG-16 feature statistics) on all frames and all
# finished SVD outputs, scored with the same code and comparisons as CSD.
# Usage (from ~/animprot/code):  sbatch slurm/metric2.sbatch
# Needs: $ROOT/weights/vgg16/vgg16-397923af.pth (torchvision ImageNet weights)
# Output: ~/animprot/scores/{m2_frames,m2_outputs}.{npz,jsonl,meta.json}, metric2_summary.json, metric2_runs.tsv
#SBATCH --job-name=metric2
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --gres=gpu:ampere_a40:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=08:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

ROOT=${DATA_ROOT:-$HOME/animprot}; C=$ROOT/code; S=${SCORES:-$ROOT/scores}; O=${OUTPUTS:-$ROOT/outputs}
W=$ROOT/weights/vgg16/vgg16-397923af.pth
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate svd
CONDS=()
for p in none noise mist glaze; do for s in "" _crf23 _crf28 _crf32 _crf32intra _br23 _vp9br23 _hevcbr23 _av1br23 _av1sz23; do CONDS+=("$p$s"); done; done
CONDS+=(mist_once noise_once mist_once_crf32 noise_once_crf32)
CONDS+=(noise3 noise3_crf32intra none_crf23intra none_crf28intra glaze_crf23intra glaze_crf28intra)
for p in none noise mist glaze; do CONDS+=(${p}_avg ${p}_crf32_avg ${p}_nbr ${p}_crf32_nbr ${p}_den ${p}_crf32_den); done
[ -z "$ONLY" ] || CONDS=($ONLY)   # ONLY="none noise3 ..." with its own SCORES dir: just these conditions
python "$C/metric2/embed.py" --kind frames --root "$ROOT/frames" --weights "$W" --out "$S/m2_frames" \
    --conditions "${CONDS[@]}"
python "$C/metric2/embed.py" --kind outputs --root "$O" --weights "$W" --out "$S/m2_outputs" \
    --norm "$S/m2_frames.npz" --conditions "${CONDS[@]}"
python "$C/csd/score.py" --name metric2 --clips "$C/configs/clips.yaml" --frames "$S/m2_frames" \
    --outputs "$S/m2_outputs" --manifest "$ROOT/frames/none/_manifest.jsonl" --out "$S"
