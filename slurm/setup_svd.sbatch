#!/bin/bash
# CPU job: build the `svd` conda env offline from ~/animprot/wheels and check the weights.
# Our compute nodes download at ~100 KB/s, so wheels and weights are fetched on a fast
# machine first (tools/fetch_wheels.sh, tools/fetch_svd_weights.sh) and rsynced over.
#SBATCH --job-name=svd_setup
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

ROOT=${DATA_ROOT:-$HOME/animprot}
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
if ! conda env list | grep -q "^svd "; then
    conda create -y -n svd python=3.10
fi
conda activate svd
python -c 'import sys; assert sys.version_info[:2] == (3, 10)' || conda install -y python=3.10
pip install --no-index --find-links "$ROOT/wheels" -r "$ROOT/code/env/requirements-svd.txt"
pip check
pip freeze > "$ROOT/logs/svd_env_freeze.txt"
python -c 'import torch, diffusers; print("torch", torch.__version__, "cuda", torch.version.cuda, "diffusers", diffusers.__version__)'

cat "$ROOT/weights/svd-img2vid/REVISION"
du -sh "$ROOT/weights/svd-img2vid"

# placeholder test frame for the timing job (until real Anita frames arrive)
python "$ROOT/code/tools/make_placeholder.py" "$ROOT/frames/test/placeholder/0001.png"
