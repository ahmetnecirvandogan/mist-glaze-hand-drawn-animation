# Reproducing

Everything heavy runs as Slurm jobs on one NVIDIA A40 per job. The `#SBATCH` partition / account / QoS
lines in `slurm/` are for our cluster: change them for yours. All big files live under one data folder,
`$DATA_ROOT` (default `~/animprot`), with this repo copied to `$DATA_ROOT/code`:

```
$DATA_ROOT/code/        this repo
$DATA_ROOT/data/        Anita_Dataset.zip (sha256 447c5ba9...977a) and anita_scan.jsonl
$DATA_ROOT/weights/     svd-img2vid, svd-img2vid-xt, mist/{sd-v1-4,clip-vit-large-patch14}, csd-vit-l, i3d
$DATA_ROOT/wheels*/     wheelhouses for the offline env builds
$DATA_ROOT/frames/      <condition>/<clip>/<frame>.png (1024x576 RGB) + _manifest.jsonl, _logs/
$DATA_ROOT/videos/      encoded clips per condition
$DATA_ROOT/outputs/     <condition>/<clip>/<frame>/seed<N>/00.png..13.png + meta.json; _logs/runs.jsonl
$DATA_ROOT/scores/      CSD and FVD embeddings and results
$DATA_ROOT/logs/        Slurm logs
```

Our compute nodes have almost no internet, so wheels and weights are fetched on another machine and
copied over; all versions and weight revisions are pinned and SHA-256 checked.

## 1. Environments and weights

```bash
tools/fetch_wheels.sh env/requirements-svd.txt 3.10 $DATA_ROOT/wheels
tools/fetch_wheels.sh env/requirements-mist.txt 3.8 $DATA_ROOT/wheels_mist env/build-mist.txt
tools/fetch_svd_weights.sh $DATA_ROOT/weights/svd-img2vid
tools/fetch_mist_weights.sh $DATA_ROOT/weights/mist
bash tools/fetch_csd.sh $DATA_ROOT/weights/csd-vit-l          # as a Slurm job (see the script)
sbatch slurm/setup_svd.sbatch                                 # conda env `svd`: Python 3.10, torch 2.5.1+cu124
sbatch slurm/setup_mist.sbatch                                # conda env `mist`: Python 3.8, torch 1.11.0+cu113
```

## 2. Frames

```bash
sbatch slurm/scan_anita.sbatch           # unpack Anita, list clips and held drawings
sbatch slurm/prepare_frames.sbatch       # 12 clips x 48 frames -> frames/none (+ manifest)
python tools/add_noise.py --in $DATA_ROOT/frames/none --out $DATA_ROOT/frames/noise
sbatch slurm/mist_protect.sbatch $DATA_ROOT/frames/none $DATA_ROOT/frames/mist   # --shard i/n to split
```

## 3. Compression and attackers

```bash
sbatch slurm/h264_levels.sbatch 32 none noise mist                 # -> frames/<p>_crf32 (also 23, 28)
sbatch slurm/codec_budget.sbatch vp9 none noise mist               # -> frames/<p>_vp9br23 (hevc, av1)
MATCH=1 sbatch --export=ALL slurm/codec_budget.sbatch av1 none noise mist   # -> <p>_av1sz23
sbatch slurm/average_held.sbatch mist noise none_crf32 mist_crf32 noise_crf32   # -> <p>_avg
```

## 4. SVD, scoring

SVD runs on every frame of the given condition folders; we point `FRAMES` at a folder of symlinks to
the 5 input frames per clip (0001, 0013, 0025, 0037, 0048).

```bash
FRAMES=$DATA_ROOT/frames_k5 sbatch --export=ALL slurm/svd_generate.sbatch mist mist_crf32   # resumable
sbatch slurm/csd_score.sbatch        # CSD -> scores/csd_summary.json, csd_runs.tsv
sbatch slurm/metric2.sbatch          # second style measure -> scores/metric2_summary.json, metric2_runs.tsv
sbatch slurm/fvd.sbatch              # FVD -> scores/fvd.tsv
python tools/check_outputs.py $DATA_ROOT/outputs
```

SVD-XT: `CONFIG=configs/svd_xt.yaml OUTPUTS=$DATA_ROOT/outputs_xt MODEL=$DATA_ROOT/weights/svd-img2vid-xt`.

## Glaze

Glaze has no command line. Run the Glaze app (Intensity DEFAULT, Render Quality DEFAULT) on the 60 SVD
input frames, then `python tools/import_glaze.py --glazed <dir> --none $DATA_ROOT/frames/none
--out $DATA_ROOT/frames/glaze` checks and imports them. `slurm/attack_start_frames.sbatch` then makes the compressed
and denoised versions (usage in its header); SVD and scoring run as in step 4.

## Paper

`python analysis/tables.py` writes the tables from `results/`; `python analysis/figures.py --images $DATA_ROOT --fonts DIR` (DIR holds LinBiolinum_R.otf, the paper's sans font) draws the
figures (numpy, matplotlib, pillow). Both write into `paper/`.
