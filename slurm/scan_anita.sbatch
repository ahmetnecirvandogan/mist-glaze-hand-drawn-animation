#!/bin/bash
# CPU job: unpack ~/animprot/data/Anita_Dataset.zip (once) and list every clip with its held drawings.
# Output: ~/animprot/data/anita_scan.jsonl (used to choose configs/clips.yaml)
#SBATCH --job-name=scan_anita
#SBATCH --partition=ai
#SBATCH --account=ai
#SBATCH --qos=ai
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=03:00:00
#SBATCH --output=../logs/%x_%j.out
set -eo pipefail

D=${DATA_ROOT:-$HOME/animprot}/data
source /opt/ohpc/pub/compiler/conda3/latest/etc/profile.d/conda.sh
conda activate svd
if [ ! -f "$D/Anita_Dataset/.unpacked" ]; then
    # sha256 of the zip as downloaded from Google Drive on 2026-12-20 (7,674,847,196 bytes)
    echo "447c5ba987768ae08ad5a3e637f7bb06359ace3ce2678ec2abddb7cb3c7f977a  $D/Anita_Dataset.zip" | sha256sum -c
    python -c "import zipfile, sys; z = zipfile.ZipFile(sys.argv[1]); assert z.testzip() is None; z.extractall(sys.argv[2])" \
        "$D/Anita_Dataset.zip" "$D/Anita_Dataset"
    touch "$D/Anita_Dataset/.unpacked"
fi
python "${DATA_ROOT:-$HOME/animprot}/code/tools/scan_anita.py" "$D/Anita_Dataset" "$D/anita_scan.jsonl"
