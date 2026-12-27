# Do Mist and Glaze Protect Hand-Drawn Animation from Image-to-Video Models?

Code and scores for the paper of the same name.


Artists protect their drawings against style mimicry with tools such as Mist and Glaze, which add a small
adversarial perturbation to each image. Hand-drawn animation is published as **video**: every frame is
protected separately, then the clip is **compressed** (H.264, H.265, VP9, AV1), and an attacker can take
any frame and animate it in the artist's style with an **image-to-video** model. This repository measures
whether the protection is still there at the end of that chain.

**Setup.** 12 clips (6 artists x 2, 48 frames each, 1024x576, 24 fps) from the CC BY works of the Anita
dataset, with real held drawings (one drawing on 2-3 frames). Protection: Mist v1 on every
frame, Glaze 2.2 on the 60 frames the attacker uses, both at default settings, and a uniform-noise control matched to Mist. Compression of whole clips at several levels and codecs.
Attacker: Stable Video Diffusion (SVD, and SVD-XT) on single frames, 5 frames per clip x 3 seeds; Wan2.2 as a second model family, 1 frame per clip x 3 seeds.
Style closeness of the generated videos to the artist's frames: CSD (Somepalli et al., 2024), checked with
a second style measure (VGG-16 feature statistics); FVD as a general metric. Every number is compared with unprotected frames under the same compression.

## Main results

Each tool at its default settings: how much it changes the drawing, and how much it lowers the style
similarity (CSD) of the attacker's videos, compared with unprotected frames treated the same way (more negative =
more protection). 95% CI over clips. Full numbers, caveats and data paths: [FINDINGS.md](FINDINGS.md).

| | Mist | Glaze |
|---|---|---|
| **change to the drawing:** largest pixel change (of 255) / SSIM | 17 / 0.63 | 3 / 0.99 |
| **visible difference:** LPIPS, AlexNet / VGG (0 = identical) | 0.61 / 0.67 | 0.07 / 0.16 |
| **effect,** no compression | -0.555 [-0.610, -0.504] | -0.106 [-0.132, -0.085] |
| **effect** after CRF 32 (each frame coded alone) | -0.251 [-0.267, -0.236] | -0.030 [-0.039, -0.022] |
| **effect** after a simple denoising filter | -0.181 [-0.199, -0.164] | -0.004 [-0.006, -0.001] |

- **Glaze's effect is real but fragile:** random noise of its size changes nothing (0.000), and Glaze lowers the score in
  all 12 clips. CRF 23 / 28 / 32 leave -0.066 / -0.044 / -0.030, but after CRF 32 noise of its size also gives -0.017,
  so more than half of the remainder is not specific to Glaze.
- **Mist before compression looks more like a damaged video than a lost style:** its videos score 0.32 against their own artist,
  while unprotected videos score 0.48 against other artists.
- **Same pattern on Wan2.2:** Mist -0.439, Glaze -0.093; after CRF 32 -0.235 and -0.042.
- **So at default settings,** the effect that lasts (Mist) comes with a large change to the drawing, and the small change (Glaze) comes with
  an effect that mostly does not last.
- **Each column stands on its own:** is this tool useful as it ships? It is not a comparison of the two methods, whose
  defaults differ a lot in strength. For scale, in the Glaze paper's survey 32.8% of artists
  were willing to use a change of LPIPS 0.2; every Mist frame here is above that. We did not ask artists or viewers which change they would accept.
- Neither result tests the tools' own claims: Glaze's paper is about text-to-image models that learn a style from many images.

### More detail for Mist

These conditions need every frame of a clip protected, which was done for Mist only.

| setting | Mist | noise control |
|---|---|---|
| no compression | -0.555 | -0.074 |
| H.264 CRF 23 / 28 / 32 | -0.42 / -0.34 / -0.28 | -0.17 / -0.13 / -0.10 |
| bitrate budget, H.264 / H.265 / VP9 / AV1 (equal file size) | -0.38 / -0.39 / -0.33 / -0.34 | -0.19 / -0.18 / -0.10 / -0.05 |
| attacker averages the held copies of each drawing (none / CRF 32) | -0.549 / -0.283 | -0.041 / -0.102 |
| attacker averages each frame with its neighbours (none / CRF 32) | -0.521 / -0.284 | -0.044 / -0.097 |
| attacker denoises the frame (none / CRF 32) | -0.181 / -0.167 | -0.015 / -0.068 |

- Per-frame Mist lowers the score in all 12 clips. Compression removes part of it, more the stronger the
  compression: about half is left at CRF 32.
- A real video keeps slightly more protection than coding each frame as a separate image, because
  inter-frame prediction carries it into held drawings; single-image tests slightly underestimate it.
- Mist survives all four codecs in all 12 clips; at an equal file size H.265 = H.264. By CSD, VP9 and AV1
  remove more, but the second style measure does not confirm that. AV1 removes most of the noise control.
- The second style measure agrees on the main points: -0.67 without compression, -0.32 at CRF 32, 12/12 clips,
  and Mist above noise at every level. It reacts more to noise than CSD does.
- Averaging held copies (a known attack on per-frame protection) does not reduce Mist here: with Mist's
  fixed seed, identical copies get nearly the same perturbation, so there is little to average out. Averaging neighbouring frames takes back only 0.03.
- A simple denoising filter (total variation) takes back most of Mist's effect: a third is left by CSD, about half by
  the second style measure. The rest is still measurable in all 12 clips.
- FVD agrees: Mist moves SVD's videos far outside the no-change noise floor at every level; noise does not, and
  Glaze only reaches its upper edge without compression.

**Not covered:** Glaze in a fully protected video, a viewer study, image-to-video models other than SVD, SVD-XT and Wan2.2, learned purification
attackers, other datasets. Both style measures
partly measure scene content as well as style: neither recognises an artist across scenes (see FINDINGS.md).

## Repository

```
configs/     clips.yaml (the 12 clips), svd.yaml / svd_xt.yaml (attacker), mist.yaml (protection)
mist/        protect.py: Mist v1 on a frames folder
svd/         generate.py: SVD on a frames folder, one run per (frame, seed)
csd/         CSD ViT-L model, embedding and statistics (score.py)
metric2/     second style measure: VGG-16 feature statistics
fvd/         I3D embedding and FVD with a noise floor
tools/       frame preparation, noise, codec round trips, attackers, survival, quality, Glaze import
slurm/       one Slurm job per step (A40 GPU)
env/         pinned requirements for the `svd` and `mist` environments
results/     per-run score tables (csd_runs.tsv: one row per SVD run), summaries, contact sheets
docs/        METHOD.md (setup details), REPRODUCE.md (commands)
FINDINGS.md  every result, newest first
```

Frames, videos, weights and generated outputs are not in git (several hundred GB). Score tables in
`results/` are enough to recompute every statistic in FINDINGS.md.

## Data and model credits

Frames: Anita dataset, works from the Blender Cloud gallery (CC BY): Pirate (Sergi Miranda), Hero
(Daniel Martinez Lara), Trapeze Artist (Jordi Porras), Dance (Lien-ze Tsao), Sierra Dragon (Pepe
Sanchez), Big Bad Fox (Christoph Lendenfeld). Models: Stable Video Diffusion (Stability AI), Mist v1
(psyker-team), Wan2.2 (Team Wan), CSD ViT-L (Somepalli et al.), I3D from StyleGAN-V. Exact revisions and checksums:
[docs/METHOD.md](docs/METHOD.md).

Code: [MIT License](LICENSE). Links, licences and our changes to the frames: [THIRD_PARTY.md](THIRD_PARTY.md).
