# Method details

What each condition is, how each tool is set up and pinned, and what the code checks.
Results are in [FINDINGS.md](../FINDINGS.md); commands in [REPRODUCE.md](REPRODUCE.md).

## Conditions

Each condition is a folder `frames/<name>/<clip>/<frame>.png`. SVD inputs are 5 frames per clip
(0001, 0013, 0025, 0037, 0048) x 12 clips x 3 seeds = 180 runs per condition.

| name | what | made by |
|---|---|---|
| `none`, `noise`, `mist` | unprotected, uniform noise 16/255, Mist v1 per frame | prepare_frames.py, add_noise.py, mist/protect.py |
| `<p>_crf23/28/32` | H.264 round trip of the whole clip at that CRF | h264_roundtrip.py (`slurm/h264_levels.sbatch`) |
| `<p>_crf32intra` | CRF 32, every frame an I-frame (each frame coded alone, like single images) | `--intra` |
| `<p>_br23` | 2-pass at the bitrate the unprotected clip needs at CRF 23 (a platform-like budget) | `--bitrate-from videos/none_crf23` |
| `<p>_vp9br23`, `<p>_hevcbr23`, `<p>_av1br23` | same budget with VP9 / H.265 / AV1 (2-pass) | `--codec`, `slurm/codec_budget.sbatch` |
| `<p>_once`, `<p>_once_crf32` | each drawing protected once and reused on its held frames | tools/protect_once.py |
| `<p>_av1sz23` | AV1 with CRF chosen per clip to match the H.264 CRF 23 file size | `--codec av1 --match-size` |
| `<p>_avg`, `<p>_crf32_avg` | attacker: every frame replaced by the mean of all copies of its drawing | tools/average_held.py |
| `<p>_nbr`, `<p>_crf32_nbr` | attacker: mean of frames t-1, t, t+1 | `--mode neighbours` |
| `glaze`, `glaze_crf32intra`, `glaze_den` | Glaze on the 60 start frames; coded as I-frames at CRF 32; denoised | tools/import_glaze.py, `slurm/attack_start_frames.sbatch` |
| `noise3` | uniform noise of at most 3/255 on the start frames (Glaze's largest change) | add_noise.py `--eps 3 --only ...` |
| `glaze_crf23intra`, `glaze_crf28intra`, `none_...` | the same start-frame coding at CRF 23 / 28 | `LEVELS="23 28" DEN=0` |
| `<p>_den`, `<p>_crf32_den` | attacker: start frames denoised (total variation, weight 20) | tools/denoise.py |

Other tools: `tools/quality.py` (PSNR/SSIM vs originals), `tools/frame_survival.py` (per-frame survival +
H.264 frame type/size), `tools/demo_video.py`, `tools/export_pairs.py` (blind pairs), `fvd/` (FVD),
`csd/` (CSD scoring). SVD-XT: `configs/svd_xt.yaml`, run with
`CONFIG=.../svd_xt.yaml OUTPUTS=$DATA_ROOT/outputs_xt MODEL=$DATA_ROOT/weights/svd-img2vid-xt`.


## SVD cost (A40, fp16, 14 frames, 25 steps, decode_chunk_size 14)

| | value |
|---|---|
| generation per run | 43.6 s (43.4–43.8 s over 3 seeds, first run incl.) |
| PNG save per run | 0.6 s |
| **total per run** | **44.2 s** |
| model load per job | 4.5 s |
| peak GPU memory | 20.0 GiB allocated, 38.2 GiB reserved by PyTorch |
| output size | 4.9 MB for 3 runs of the flat placeholder; real frames will be larger |


## Data (Anita)

Anita (Google Drive zip, 7,674,847,196 bytes, sha256 447c5ba9...977a, checked by `slurm/scan_anita.sbatch`)
stores each drawing once: no clip has a duplicated frame (`tools/scan_anita.py`, 367 clips).
Only the works from the Blender Cloud gallery (all CC BY) keep timeline frame numbers, where a gap
means a held drawing (e.g. Pirate: 206 drawings over 382 frames, mostly on twos). We use those, so
held drawings are real and each copy is protected separately.

`configs/clips.yaml`: 6 artists x 2 clips x 48 frames (2 s at 24 fps), composition (finished) frames.

One start frame is blank in the source: `sierra_b` 0048 (Anita `sierra_dragon/composition/207_a/0097.png`,
the last file of that shot) is a single flat colour. It is kept and protected like every other frame;
leaving its 3 runs out moves no protected-vs-none difference by more than 0.006 (see FINDINGS).

| clip | work (artist) | timeline | drawings / held |
|---|---|---|---|
| pirate_a, _b | Pirate (Sergi Miranda) | 1-48, 105-152 | 31/17, 32/16 |
| hero_a, _b | Hero (Daniel Martinez Lara), scenes 214, 216 | 2-49, 1-48 | 24/24, 25/23 |
| trapeze_a, _b | Trapeze Artist (Jordi Porras) | 1-48, 90-137 | 17/31, 44/4 |
| dance_a, _b | Dance (Lien-ze Tsao) | 1-48, 65-112 | 37/11, 41/7 |
| sierra_a, _b | Sierra Dragon (Pepe Sanchez) | 40-87, 50-97 | 14/34, 18/30 |
| fox_a, _b | Big Bad Fox (Christoph Lendenfeld) | 51-98, 111-158 | 4/44, 7/41 |

Per-frame source drawing, crop and held flag: `results/data/frames_manifest.jsonl`.
Choices: two segments of one scene count as two clips for single-scene works;
Sierra Dragon's timeline is only 58 frames, so its two clips overlap by 38 frames; Hero (2.39:1),
Sierra Dragon (960x409, upscaled) and Big Bad Fox (square) are centre-cropped to 16:9 before resizing.

Checks: H.264 keeps frame order (0 of 133 distinct frames matched a neighbour better); CRF 32 vs
original 32.5-39.2 dB PSNR per clip. Uniform noise (mean |change| 6.7-8.2) drops to 1.8-3.7 after CRF 32.


## Mist v1

Code: psyker-team/mist @ 99f5f3c, run through `mist/protect.py` (imports Mist's `mist_v3.init/infer`).
Weights: SD v1.4 `sd-v1-4.ckpt` (CompVis/stable-diffusion-v-1-4-original@f0bb45b) and the CLIP
text encoder (openai/clip-vit-large-patch14@32bd642), both SHA-256 checked and loaded offline.

Settings (`configs/mist.yaml`): fused mode (mode 2), strength 16 (L-inf budget 17/255 in
Mist's code), 100 steps, fused weight 1, seed 23 reset per frame. **Deviation from the docs:**
input_size 576 with no resize instead of 512, so 1024x576 frames come out at 1024x576 without
resampling. `protect.py` refuses a frame that Mist's resize would change, and checks
the output size and that no pixel moved more than 17.

### Cost (A40, job 2266128, 3 copies of the placeholder)

| | value |
|---|---|
| per frame | 101.1 s (101.14–101.16 s, first frame incl.) |
| model load per job | 16.7 s |
| peak GPU memory | 24.9 GiB allocated, 25.2 GiB reserved |
| max / mean pixel change | 17 / 10.5 (of 255) |

The texture pattern is clearly visible on flat colours (`samples/mist_test/placeholder/0001.png`).
Mist is not bit-exact on the GPU: identical inputs with the same seed gave slightly different
losses and outputs. Keep one protected copy per frame and reuse it for both the no-compression
and the CRF 32 conditions.

Budget: ~36 frames per A40 GPU-hour. Only the SVD input frames (12 x k) need Mist if
compression is applied per frame: 0.3 h (k=1) to 1.7 h (k=5). If every frame of each clip is
protected before H.264 encoding, it is (total clip frames) x 101 s, e.g. 12 clips x 100 frames = 34 h.

Envs: conda `mist` (Python 3.8, torch 1.11.0+cu113, pytorch-lightning 1.4.2, transformers 4.19.2).
taming-transformers has no `__init__.py`, so it is used from a source checkout on `PYTHONPATH`
(commit 3ba01b2), not installed.

### How much survives CRF 32 (mean |change| per pixel, 0-255, 12 clips x 48 frames)

| | before CRF 32 | after CRF 32, vs `none` | after CRF 32, vs `none_crf32` |
|---|---|---|---|
| noise 16/255 | 7.67 | 3.07 | - |
| Mist | 10.17 | 6.95 | 6.48 |

Mist keeps ~64% of its change through CRF 32; uniform noise keeps far less. Per clip: Mist after
CRF 32 ranges 6.2-7.9 (most on pirate/sierra, least on trapeze/hero).


## Glaze

Glaze 2.2 desktop app, Intensity DEFAULT, Render Quality DEFAULT, on the 60 SVD start frames. It has no command line
and its source is not public, so only the version and settings can be pinned. `tools/import_glaze.py` matches
each file by name, refuses resized or unchanged frames, and saves RGB PNG. Result: mean pixel change 1.29, largest 3 (of 255), PSNR 43.9 dB, SSIM 0.986.

Because the other frames were not glazed, `glaze_crf32intra` puts the glazed start frames among the clip's
unprotected frames and encodes them at CRF 32 with every frame an I-frame. Its partner is `mist_crf32intra`, not
`mist_crf32`. Conditions that need whole protected clips (real protected videos, codecs, averaging) were not run for Glaze.


## Visibility

`tools/quality.py`: PSNR and SSIM. `tools/lpips_score.py`: LPIPS 0.1.4 with its AlexNet and VGG versions, protected vs
unprotected start frames at 1024x576. Both compare the drawings themselves, before any video model.


## CSD scoring

CSD ViT-L (Somepalli et al., ECCV 2024), checkpoint `tomg-group-umd/CSD-ViT-L@5bc26a6`
(CC BY 4.0, sha256 40e92fad...), in `$DATA_ROOT/weights/csd-vit-l/`. `csd/model.py` rebuilds the
CLIP ViT-L/14 vision tower + CSD style head and loads the checkpoint with `strict=True` (the official
loader uses `strict=False`, which would hide missing weights). Preprocessing = CSD's
`transforms_branch0`: bicubic resize of the short side to 224, centre crop 224, CLIP mean/std, so a
1024x576 frame is scored on its central 576x576 square. Run in fp32, TF32 off.

`slurm/csd_score.sbatch` embeds every frame of every condition and every finished SVD output, then
`csd/score.py` does:

1. **Check** on the originals: clip vector = normalised mean of its frame embeddings; same-artist
   clip pairs must be more similar than any different-artist pair (`csd_clip_similarity.tsv`).
   Caveat: an artist's two clips mostly come from one scene (not hero), sierra_a/b overlap.
2. **Score** of a generated frame = mean cosine to the artist's original frames (both clips);
   run score = mean over generated frames 01..13 (00 reproduces the input). Also `csd_other`:
   reference = only the artist's other clip.
3. **Compare** each protected condition with `none` at the same compression on matched
   (clip, frame, seed) runs: Wilcoxon signed-rank, mean difference + bootstrap 95% CI (10k, over
   runs), Holm over all comparisons; plus how many of the 12 clips go down.

Also written: each protected input frame's CSD cosine to its unprotected original.
Tested on synthetic embeddings (planted differences recovered with the right sign).

**Second style measure** (`metric2/embed.py`, `slurm/metric2.sbatch`): per-channel mean and std of VGG-16
features (torchvision ImageNet weights `vgg16-397923af.pth`) at relu1_2, relu2_2, relu3_3, relu4_3 and relu5_3,
at native resolution. Each of the 2944 statistics is z-scored over the clean frames (std floored at 0.1 x the
median of its group), each layer block and then the vector is scaled to unit length. Scored by `csd/score.py --name metric2`.


## Rules the code enforces

- Inputs must already be 1024x576 RGB PNG; anything else stops the job with a list. Nothing is resized.
- Outputs are PNG only, never MP4.
- Only the input frame and seed vary. `config_sha256` is stored per run; `generate.py` refuses
  weights whose `REVISION` differs from `configs/svd.yaml`.
- `decode_chunk_size` is fixed: SVD's temporal VAE decoder gives different frames for different chunk sizes.
- Each run is written to `seed<N>.tmp` and renamed after all frames pass the check, so a
  `seed<N>` folder with `meta.json` is complete. Resubmitting skips completed runs and redoes
  partial ones (the script removes their `.tmp` folder).
- All runs on A40 (`--gres=gpu:ampere_a40:1`) so the GPU type is the same for every condition.


## Compression

`tools/h264_roundtrip.py` encodes each whole 48-frame clip at 24 fps (yuv420p, BT.709 limited range) and
decodes it back to PNG; the decoded frames are what the attacker gets. ffmpeg 4.2.2 (static build, via
imageio-ffmpeg) with libx264 (preset medium), libx265, libvpx-vp9 and libaom-av1. Levels:

- CRF 23 / 28 / 32 (H.264), and CRF 32 with every frame an I-frame (`--intra`).
- A bitrate budget: 2-pass at the bitrate the unprotected clip needs at H.264 CRF 23, the same for every
  codec (`--bitrate-from`). libaom undershoots this budget, so AV1 is also run with the CRF bisected per
  clip to the largest file within the budget size (`--match-size`).

Every encode writes a log with the ffmpeg version, the exact arguments and per-clip sizes
(`frames/<cond>/_logs/`). `tools/frame_survival.py` measures how much of each perturbation survives per
frame, with the codec's frame type (I/P/B) and size.

## Attackers

- **Plain:** SVD (or SVD-XT) on one protected or decoded frame, default settings (`configs/svd.yaml`).
- **Second model family:** Wan2.2-TI2V-5B on frame 0001 of each clip, 3 seeds, 49 frames, 50 steps, guidance 5, one neutral
  prompt (`configs/wan22_ti2v_5b.yaml`).
- **Averaging held copies:** `tools/average_held.py --mode held` replaces every frame by the mean of all
  frames in its clip that show the same drawing (manifest `drawing` field), before SVD.
- **Averaging neighbours:** `--mode neighbours`, the mean of frames t-1, t, t+1 (needs no hold
  information, but also blurs motion, so its baseline is unprotected frames averaged the same way).
- **Denoising:** `tools/denoise.py`, total-variation filter (weight 20) on the start frame. Chosen among
  22 settings of median, Gaussian, rescaling, bilateral and TV filters by PSNR to the unprotected original
  on one frame per clip (`results/denoise/denoise_sweep.tsv`), before any SVD run. A real attacker has no
  original to compare with, so this favours the attacker. Baseline: unprotected frames denoised the same way.

## FVD

`fvd/embed.py`: StyleGAN-V's I3D torchscript (400-d features), all frames of a run as one video.
`fvd/score.py`: FVD of each condition vs unprotected at the same encoding, on 200 random half splits of
the matched (clip, frame, seed) runs, next to a noise floor FVD(unprotected half A, unprotected half B)
on the same split. Reported: median and 2.5/97.5 percentiles, floor median and 95th percentile.
