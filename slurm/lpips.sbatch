#!/bin/bash
# CPU job: LPIPS of protected vs unprotected start frames -> scores/lpips.tsv
# Usage (from ~/animprot/code):  sbatch slurm/lpips.sbatch glaze mist noise
#SBATCH --job-name=lpips
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --cpus-per-task=8
#SBATCH --mem=24G
#SBATCH --time=02:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

ROOT=${DATA_ROOT:-$HOME/animprot}
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate mist   # this environment has torchvision, which lpips needs
export TORCH_HOME=$ROOT/weights/torch PYTHONPATH=$ROOT/pylib/lpips
K=$TORCH_HOME/hub/checkpoints; mkdir -p "$K"
[ -d "$PYTHONPATH/lpips" ] || pip install -q --no-deps --target "$PYTHONPATH" lpips==0.1.4
ln -sfn "$ROOT/weights/vgg16/vgg16-397923af.pth" "$K/vgg16-397923af.pth"
A=alexnet-owt-7be5be79.pth   # 233 MB; the name carries the start of its sha256
[ -f "$K/$A" ] || { curl -sfL -C - --retry 10 -o "$K/$A.part" "https://download.pytorch.org/models/$A"
                    sha256sum "$K/$A.part" | grep -q '^7be5be79'; mv "$K/$A.part" "$K/$A"; }
python "$ROOT/code/tools/lpips_score.py" --frames "$ROOT/frames" --conditions "$@" --out "$ROOT/scores/lpips.tsv"
