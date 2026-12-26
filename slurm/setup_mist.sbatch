#!/bin/bash
# CPU job: build the `mist` conda env (Python 3.8) offline from ~/animprot/wheels_mist and check
# that Mist's code, SD 1.4 checkpoint and CLIP text encoder are in place.
#SBATCH --job-name=mist_setup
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
if ! conda env list | grep -q "^mist "; then
    conda create -y -n mist python=3.8
fi
conda activate mist
export PYTHONPATH=$ROOT/taming_src${PYTHONPATH:+:$PYTHONPATH}  # taming-transformers @ 3ba01b2
pip uninstall -y taming-transformers 2>/dev/null || true  # empty wheel from an earlier build
pip install --no-index --find-links "$ROOT/wheels_mist" -r "$ROOT/code/env/requirements-mist.txt"
pip check
pip freeze > "$ROOT/logs/mist_env_freeze.txt"

cat "$ROOT/mist_src/MIST_COMMIT" "$ROOT/weights/mist/sd-v1-4/REVISION" "$ROOT/weights/mist/clip-vit-large-patch14/REVISION"
du -sh "$ROOT/weights/mist"/*
# import Mist's run path on CPU (no GPU work)
cd "$ROOT/mist_src" && python -c 'import torch, mist_v3, ldm.models.diffusion.ddpmAttack, ldm.modules.encoders.modules; print("torch", torch.__version__, "cuda", torch.version.cuda, "mist imports OK")'
