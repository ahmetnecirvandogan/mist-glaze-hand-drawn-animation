# Findings log

Newest first. Each entry: what we found, the numbers, what it means, where the data is.
Setup: [docs/METHOD.md](docs/METHOD.md); commands: [docs/REPRODUCE.md](docs/REPRODUCE.md).

**Question:** do Glaze and Mist, applied to every frame of a hand-drawn animation, still stop an
attacker from copying the artist's style with Stable Video Diffusion (SVD) after the video is
compressed with H.264 (CRF 32)? Style closeness is measured with CSD (1 = same as the artist's
original frames, lower = further away).

## Answer so far (updated 2026-12-26)

**Partly for Mist, very little for Glaze. At default settings Mist changes the drawing a lot and loses about half of its effect to strong
compression; before compression its effect looks more like a damaged video than a lost style. Glaze changes the drawing little, and little that is specific to it is left after compression.**

| default settings, change vs unprotected | Mist | Glaze |
|---|---|---|
| change to the drawing: largest pixel change (of 255) / SSIM / PSNR | 17 / 0.63 / 27 dB | 3 / 0.99 / 44 dB |
| visible difference, LPIPS AlexNet / VGG (0 = identical) | 0.61 / 0.67 | 0.07 / 0.16 |
| effect on SVD's style score (CSD), no compression | -0.555 | -0.106 |
| after compression (CRF 32, each frame coded alone) | -0.251 | -0.030 |
| after a simple denoising filter | -0.181 | -0.004 |

Each column answers one question: is this tool useful as it ships? It is not a comparison of the two methods:
the defaults differ a lot in strength, and a larger change to the drawing is expected to have a larger effect. For scale: in the Glaze paper's survey 32.8% of artists
were willing to use a change of LPIPS 0.2; every Mist frame here is above that.

What follows is about Mist unless Glaze is named; most conditions were run for Mist only.

- **Mist on clean frames:** CSD -0.55, all 12 clips; same with SVD-XT (-0.57).
- **Glaze on clean frames:** CSD -0.11, all 12 clips. Random noise of the same size does nothing (0.000).
  After CRF 32, more than half of the -0.03 that is left also appears with that noise.
  Compression leaves -0.07 (CRF 23), -0.04 (CRF 28), -0.03 (CRF 32); after denoising nothing that matters is left (-0.004,
  and +0.002 by the second style measure).
- **Compression curve:** -0.42 (CRF 23), -0.34 (CRF 28), -0.28 (CRF 32); at a fixed bitrate budget
  (like a platform) -0.38 instead of -0.42.
- **Real video vs single images:** a real H.264 video keeps slightly *more* Mist than coding every
  frame alone (-0.283 vs -0.251), because inter-frame prediction carries protection into held drawings.
  Single-image tests (as in IPV-Bench) slightly underestimate it.
- **Other codecs:** at the same file size, Mist protects after H.265 (-0.39), VP9 (-0.33) and AV1 (-0.34)
  in all 12 clips; H.265 = H.264. VP9/AV1 strip more by CSD, but the second style measure does not confirm that.
- **Second model family, Wan2.2:** same pattern. Mist -0.44, Glaze -0.09 as posted; -0.24 and -0.04 at CRF 32 (12/12 clips by CSD).
- **Model variant:** SVD-XT on the full set gives the same numbers (-0.56 clean, -0.29 at CRF 32).
- **Animators:** protecting each drawing once and reusing it on its held frames keeps a bit more
  protection after compression than protecting every copy (-0.31 vs -0.28; small, and not significant over
  clips with the second style measure).
- **Averaging attacker:** averaging the held copies of each drawing leaves Mist untouched (-0.549 vs
  -0.555; CRF 32: -0.283 vs -0.283), because Mist (fixed seed) gives identical copies nearly the same perturbation (corr 0.78).
  Averaging each frame with its neighbours (t-1, t, t+1) takes back only 0.03 (-0.521; CRF 32: -0.284).
- **Denoising attacker:** a total-variation filter on the start frame cuts the effect from -0.555 to -0.181
  (CRF 32: -0.283 to -0.167), still lower in 12/12 clips. The strongest attacker tested.
- **Not just "any noise":** noise of the same strength: -0.07 to -0.19 (the second style measure reacts more to
  noise, up to -0.45 at CRF 23, but Mist stays ahead).
- **Second style measure agrees on the main points:** VGG feature statistics give -0.67 clean and -0.32 at
  CRF 32 (12/12 clips), the same compression curve, and Mist above noise at every level. Neither measure
  recognises an artist across different scenes, so both score style and scene together.
- **FVD agrees:** FVD puts Mist far above the no-change floor at every level (1775 clean,
  924 at CRF 32, floor's 95th percentile ~500); matched noise stays at the floor,
  and Glaze is at its upper edge (502 clean, 95th percentile 473) and inside it after compression or denoising.
- **The cost:** at its default strength Mist changes the frames a lot (SSIM 0.63 vs the original, ~0.90 after
  compression); Glaze's change is small (0.99). No viewers or artists were asked.

Not yet known: Glaze in a real video (only the 60 start frames were glazed);
stronger attackers (learned purification);
other models beyond SVD/SVD-XT and Wan2.2, and denoising on Wan2.2; how much of the effect is style rather than scene.

---

## 2026-12-27: More than half of what is left of Glaze after CRF 32 also appears with plain noise

Uniform noise of at most 3/255, compressed like Glaze's frames (CRF 32, each frame coded alone), 180 SVD runs. 95% CI over clips.

| after CRF 32 | CSD | VGG statistics |
|---|---|---|
| noise 3/255 vs unprotected | -0.017 [-0.023, -0.012], 12/12 | -0.008 [-0.015, -0.002], 10/12 |
| Glaze vs unprotected | -0.030 [-0.039, -0.022], 12/12 | -0.023 [-0.036, -0.012], 12/12 |
| **Glaze vs that noise** | -0.013 [-0.019, -0.007], 10/12 | -0.015 [-0.024, -0.008], 11/12 |

- Without compression the same noise does nothing (0.000), so compression itself turns small noise into a small effect.
- About 57% of Glaze's remaining CSD effect (34% by VGG) is matched by noise. What is specific to Glaze is about a tenth of its effect
  before compression (CSD -0.013 of -0.106, VGG -0.015 of -0.232).
- Over the 6 artists (t interval) the difference to noise holds by CSD [-0.023, -0.002] but not quite by VGG [-0.031, +0.000].
- Not run on Wan2.2. Data: `results/noise3/`.

## 2026-12-27: Mist's score falls below the level of a different artist: damage, not another style

Mean similarity of the generated videos to frames of their own artist and of the five other artists (`csd/other_artists.py`).

| SVD | CSD own | CSD others | VGG own | VGG others |
|---|---|---|---|---|
| unprotected | 0.873 | 0.478 | 0.705 | -0.137 |
| Mist | 0.318 | 0.115 | 0.041 | -0.019 |
| Mist, CRF 32 | 0.516 | 0.226 | 0.264 | -0.070 |
| Mist, denoised | 0.689 | 0.366 | 0.301 | -0.080 |
| Glaze | 0.767 | 0.390 | 0.473 | -0.104 |

- By CSD, Mist's videos score lower against their own artist (0.32) than unprotected videos score against other artists (0.48), and they are
  further from every other artist too. That points to a damaged video more than to another style. VGG statistics do not put them below that level.
- Same picture on Wan2.2 (0.426 against 0.464). After CRF 32 Mist is just above the level on both models.
- **Intervals over the 6 artists** (t, 5 degrees of freedom) instead of 12 clips: every Mist effect holds. Glaze after CRF 32 holds by CSD
  (-0.030 [-0.048, -0.013]) but not by VGG (-0.023 [-0.047, +0.001]); on Wan2.2 likewise (VGG -0.052 [-0.108, +0.004]).
- **Same coding for both tools:** each frame coded alone at CRF 32, Mist keeps 45% (VGG 41%) and Glaze 29% (10%). The 51% for Mist is for whole videos.
- **The denoising filter is not free by both measures:** unprotected frames stay at 0.87 by CSD but drop from 0.705 to 0.652 by VGG.
- The 60 start frames show 55 different drawings.
- Data: `results/other_artists.tsv`.

## 2026-12-26: The pattern holds on a second model family, Wan2.2

Wan2.2-TI2V-5B, first frame of each of the 12 clips x 3 seeds = 36 videos of 49 frames per condition. One neutral prompt for every run,
chosen on unprotected frames. Change vs unprotected frames treated the same way, 95% CI over clips.

| | CSD | clips lower | VGG statistics | clips lower |
|---|---|---|---|---|
| Mist, no compression | -0.439 [-0.492, -0.386] | 12/12 | -0.651 [-0.749, -0.564] | 12/12 |
| Mist, CRF 32 (whole video) | -0.235 [-0.279, -0.191] | 12/12 | -0.293 [-0.390, -0.200] | 12/12 |
| Glaze, no compression | -0.093 [-0.107, -0.078] | 12/12 | -0.199 [-0.254, -0.145] | 12/12 |
| Glaze, CRF 32 (frame alone) | -0.042 [-0.054, -0.030] | 12/12 | -0.052 [-0.085, -0.019] | 10/12 |

- Left after CRF 32: Mist 54% (VGG 45%), Glaze 46% (VGG 26%). On SVD: Mist 51%, Glaze 29% by CSD.
- By artist (mean of the two clips): all six are lower by CSD for both tools, with and without CRF 32, on SVD and on Wan2.2. Leaving out
  sierra_b, which overlaps sierra_a by 38 frames, changes no CSD effect by more than 0.005.
- Limits: one start frame per clip, no denoising attacker and no noise control on Wan2.2.
- Data: `results/wan_pilot/`, config `configs/wan22_ti2v_5b.yaml`.

---

## 2026-12-26: Glaze's effect is real, not just any small noise; light compression already takes a good part of it

Two follow-ups to the Glaze result, 180 SVD runs per condition, 95% CI over clips.

**Noise as small as Glaze's change.** Uniform noise of at most 3/255 on the same 60 frames (PSNR 42.4 dB; Glaze 43.9 dB,
so the noise is slightly larger).

| vs unprotected, no compression | CSD | VGG statistics |
|---|---|---|
| noise, at most 3/255 | -0.000 [-0.001, +0.001], 7/12 clips lower | +0.005 [-0.000, +0.010], 5/12 |
| Glaze | -0.106 [-0.132, -0.085], 12/12 | -0.232 [-0.283, -0.183], 12/12 |
| Glaze vs this noise | -0.106 [-0.132, -0.085], 12/12 | -0.237 [-0.286, -0.188], 12/12 |

**Glaze after lighter compression** (each frame coded alone; baseline: unprotected frames coded the same way)

| | CSD | share left | VGG statistics | share left |
|---|---|---|---|---|
| no compression | -0.106 | | -0.232 | |
| CRF 23 | -0.066 [-0.080, -0.053], 12/12 | 63% | -0.100 [-0.137, -0.070], 12/12 | 43% |
| CRF 28 | -0.044 [-0.059, -0.032], 12/12 | 42% | -0.039 [-0.059, -0.021], 11/12 | 17% |
| CRF 32 | -0.030 [-0.039, -0.022], 12/12 | 29% | -0.023 [-0.036, -0.012], 12/12 | 10% |

- **Glaze's small change is well aimed.** Random noise of its size does nothing; Glaze lowers the score in every clip.
- **It is fragile.** At CRF 23, a common quality setting, about half is left (63% and 43% by the two measures), and the
  effect keeps shrinking as compression gets stronger.
- **FVD** stays inside the no-change range after compression (463 at CRF 23, floor's 95th percentile 504; 477 at
  CRF 28, 575), so the shift is in style score, not in overall video statistics.

Limits: start frames only, coded as I-frames, not a real protected video. No denoising after compression was run for
Glaze; denoising alone already leaves -0.004.

FVD's random splits are now fixed per condition, so adding conditions no longer changes older values (this one
time they moved again slightly: Mist clean 1769 to 1775).

Data: `results/k5/csd_runs.tsv`, `metric2_runs.tsv`, `results/fvd/fvd.tsv` (`noise3`, `glaze_crf23intra`,
`glaze_crf28intra`, `none_crf23intra`, `none_crf28intra`).

---

## 2026-12-26: How visible each default setting is: Mist is far above what surveyed artists were asked about; Glaze is about as visible as compression

LPIPS (Zhang et al., 2018), a measure of visible difference built on human judgements, between each protected start
frame and its original. 60 frames, native size, both standard versions. 0 = identical, higher = more visible.

| | LPIPS (AlexNet), mean [min, max] | LPIPS (VGG), mean [min, max] |
|---|---|---|
| Mist, default | **0.611** [0.489, 0.779] | **0.666** [0.573, 0.766] |
| Glaze, default | **0.071** [0.017, 0.161] | **0.161** [0.089, 0.261] |
| (scale) CRF 32 compression alone | 0.051 [0.000, 0.208] | 0.151 [0.001, 0.320] |
| (scale) noise of at most 3/255 | 0.062 [0.022, 0.142] | 0.268 [0.176, 0.428] |
| (scale) noise of at most 16/255 | 0.478 [0.376, 0.624] | 0.491 [0.420, 0.604] |

**What artists said, as a rough guide.** The Glaze paper sets its strength p with LPIPS and asked 1,156 artists. Over 92%
found the default p = 0.05 small enough; at p = 0.2, which the authors call "clearly visible to human eye",
32.8% were still willing to use it.

- **Mist:** every one of the 60 frames is above 0.2 by both versions, by more than a factor of two. That is beyond
  the largest level the survey asked about.
- **Glaze:** by AlexNet all frames are below 0.2 and 48% are at or below 0.05; by VGG 90% are below 0.2 and none below 0.05.
  On average it changes a frame about as much as CRF 32 compression does.
- **Meaning:** by this measure, Mist's default is unlikely to be acceptable to most artists for finished frames, and
  Glaze's is in or near the accepted range. This says nothing about how well either protects.

Limits: the survey showed Glaze's changes on artworks, not Mist's or animation frames, and some artists said they accept
visible changes in exchange for protection. The paper does not say which LPIPS version it uses, so both are given. Flat,
dark areas are common in these frames and may raise LPIPS. We asked no artists ourselves.

Data: `results/quality/lpips.tsv` (`tools/lpips_score.py`).

---

## 2026-12-26: Glaze at default settings has a small effect; compression removes most of it and a simple filter the rest

Glaze 2.2 (Intensity DEFAULT, Render Quality DEFAULT) on the 60 SVD start frames, 180 SVD runs per condition.
Both tools at the settings they ship with. 95% CI over clips; 12 clips.

**Change to the drawing (same 60 frames)**

| | largest pixel change | PSNR | SSIM |
|---|---|---|---|
| Glaze | 3 of 255 | 43.9 dB | 0.986 |
| Mist | 17 of 255 | 27.0 dB | 0.633 |
| (for scale) CRF 32 compression alone | - | 35.7 dB | 0.980 |

**Effect on the style score, vs unprotected frames treated the same way**

| | Glaze, CSD | Mist, CSD | Glaze, VGG statistics | Mist, VGG statistics |
|---|---|---|---|---|
| no compression | -0.106 [-0.132, -0.085], 12/12 | -0.555 [-0.610, -0.504], 12/12 | -0.232 [-0.283, -0.183], 12/12 | -0.665 [-0.781, -0.559], 12/12 |
| CRF 32, frames coded alone | -0.030 [-0.039, -0.022], 12/12 | -0.251 [-0.267, -0.236], 12/12 | -0.023 [-0.036, -0.012], 12/12 | -0.276 [-0.369, -0.186], 12/12 |
| denoised | -0.004 [-0.006, -0.001], 9/12 | -0.181 [-0.199, -0.164], 12/12 | +0.002 [-0.005, +0.009], 6/12 | -0.351 [-0.432, -0.276], 12/12 |
| share left after CRF 32 | 29% | 45% | 10% | 41% |
| share left after denoising | 3% | 33% | none | 53% |

- **Glaze does something on clean frames.** The score is lower in every clip by both measures.
- **Little of it lasts.** After CRF 32 the effect is still in the same direction in all clips but small. For
  comparison, CRF 32 coding alone lowers the score of unprotected frames by 0.101 (0.873 to 0.771).
- **The filter undoes it.** A denoised Glaze frame scores 0.866, an untouched unprotected frame 0.873.
- **Mist keeps more, at a much larger change to the drawing.** The defaults are not equal in strength, so
  the gap between the columns cannot be read as one method being better than the other.
- **FVD:** Glaze 501 clean (noise floor 409, 95th percentile 484), 471 after CRF 32 (floor 464) and 388
  denoised (floor 387). Mist: 1769, 915 and 884.
- **Meaning:** at the default settings, the small change does not last and the change that lasts is large. An
  artist who publishes video gets one or the other here, not both.

Limits
- **What the tools were built for.** Glaze's paper tests text-to-image models that learn a style from many
  images. Here one frame is animated by an image-to-video model. This is not a test of the tool's own claims.
- **No noise control of Glaze's size.** Our noise control matches Mist (16/255). By CSD Glaze lowers the clean
  score slightly more than that much larger noise (-0.032 [-0.046, -0.013], 10/12 clips), by the VGG statistics
  it does not (+0.056 [-0.030, +0.139]). Noise of at most 3/255 was run
  later and does nothing (see above).
- **Compression is not from a real protected video.** Only the start frames were glazed, so they were coded at CRF 32
  as I-frames between unprotected frames; Mist's CRF 32 column comes from fully protected clips, also all
  I-frames. Doing Mist the Glaze way changes its frames by 2.8 levels on average (the compressed protection itself: 6.6);
  for noise of Glaze's size the two ways left the same amount (1.76 vs 1.78).
- **The filter's strength** was chosen on a sweep without Glaze. A weaker one may be enough for Glaze.
- SSIM and PSNR are not viewer judgements; see the LPIPS entry above. Nobody rated our frames.

Leaving out the blank start frame (`sierra_b` 0048) moves no Glaze number by more than 0.003. FVD now covers more
conditions, so its random splits were redrawn: older medians move by up to 3.3% (Mist clean 1771 to 1769). Entries below
keep the values from their own run.

Data: `results/k5/csd_runs.tsv`, `metric2_runs.tsv`, `results/fvd/fvd.tsv` (conditions `glaze*`),
`results/quality/quality_start_frames.tsv`.

---

## 2026-12-25: A simple denoising filter removes much of Mist's protection; some is left in all 12 clips

Attacker: a total-variation filter (weight 20, no training, seconds per frame on a CPU) on the start frame
before SVD (`tools/denoise.py`). The filter was picked among 22 settings by PSNR to the unprotected original, before
any SVD run. A real attacker has no original to compare with, so the choice favours the attacker. Baseline:
unprotected frames filtered the same way. k=5, 180 runs per condition, 95% CI over clips.

| Mist's effect | not filtered | filtered | taken back by the attacker | share left |
|---|---|---|---|---|
| CSD, clean | -0.555 | **-0.181** [-0.199, -0.165] | +0.373 [+0.322, +0.425] | 33% |
| CSD, CRF 32 | -0.283 | **-0.167** [-0.193, -0.145] | +0.116 [+0.075, +0.156] | 59% |
| VGG statistics, clean | -0.665 | **-0.351** [-0.431, -0.275] | +0.314 [+0.249, +0.379] | 53% |
| VGG statistics, CRF 32 | -0.315 | **-0.221** [-0.277, -0.168] | +0.094 [+0.054, +0.134] | 70% |

- **By far the strongest attacker so far.** Averaging neighbours took back 0.03 on clean video; filtering takes back
  0.37, two thirds of the CSD effect (about half by the second measure).
- **It costs the attacker almost nothing.** Filtering unprotected frames leaves their CSD score unchanged (0.870 vs
  0.873; at CRF 32 it goes up, 0.833 vs 0.799). By eye, most of Mist's visible texture is gone on the frame checked.
- **Mist is not fully broken.** What is left is lower in 12/12 clips under both measures, and beats filtered noise
  (CSD -0.167 clean, -0.099 at CRF 32, 12/12 clips). Filtered noise is close to nothing (-0.015 clean).
- **Compression adds little on top.** After filtering, clean and CRF 32 videos keep about the same CSD effect
  (-0.181 and -0.167): the codec and the filter seem to remove largely the same part of Mist.
- **FVD agrees:** Mist drops from 1771 to 883 (clean) and from 928 to 767 (CRF 32); floor 390-440, 95th percentile up to 509.
- **Meaning:** protection measured against an attacker who uses the frame as it is overstates what an artist gets.
  Flat colours and clean lines probably make animation easy to denoise; this was not tested against other content.

Limits: one filter at one strength; learned purification (diffusion-based, upscaling) could remove more.

Data: `results/k5/csd_runs.tsv`, `metric2_runs.tsv`, `results/fvd/fvd.tsv` (conditions `*_den`),
`results/denoise/denoise_sweep.tsv` (filter choice).

---

## 2026-12-25: A second style measure confirms Mist's effect and the compression curve, but not that VP9/AV1 strip more

VGG-16 feature statistics (`metric2/embed.py`): per-channel mean and std at relu1_2 ... relu5_3, z-scored
with the clean frames' statistics, each layer block at unit length, cosine similarity. It is a
different network from CSD and scores the full frame, not a centre crop. Same 45 conditions, runs and statistics as CSD.
The two scales differ, so compare signs, order and shares, not raw sizes.

**Same-artist check: failed, more clearly than CSD.** Lowest same-artist pair 0.02 (hero_a vs hero_b),
highest different-artist pair 0.65 (hero_a vs dance_a). The other five artists' pairs score 0.91-0.99, above
every different-artist pair, but those clips come from the same scene (sierra's two overlap). Hero is the
only artist with two different scenes, and both measures fail on it (CSD 0.66). So neither is shown to
recognise an artist across scenes: both measure closeness to the look of these clips (style + scene).

| Mist vs unprotected at the same encoding [95% CI, clips] | CSD | VGG statistics |
|---|---|---|
| no compression | -0.555 | -0.665 [-0.783, -0.561] |
| CRF 23 | -0.417 | -0.547 [-0.646, -0.464] |
| CRF 28 | -0.335 | -0.425 [-0.508, -0.352] |
| CRF 32 | -0.283 | -0.315 [-0.394, -0.238] |
| noise: none / 23 / 28 / 32 | -0.07 / -0.17 / -0.13 / -0.10 | -0.29 / -0.45 / -0.16 / -0.08 |

**Agrees with CSD**
- Mist lowers the score in 12/12 clips at every level; the effect shrinks with compression, with 82 / 64 / 47%
  left at CRF 23 / 28 / 32 (CSD: 75 / 60 / 51%).
- Mist beats noise of the same strength at every level (clean -0.38, CRF 32 -0.24, 12/12 clips).
- Video vs intra-only coding: Mist stronger in real video, -0.039 [-0.071, -0.011] (CSD -0.032).
- The bitrate budget strips more than CRF 23: +0.053 [+0.027, +0.079] (CSD +0.039). H.265 = H.264.
- Averaging held copies does nothing to Mist (+0.005 clean, -0.001 at CRF 32); averaging neighbours takes back
  little (+0.046 of -0.665 clean; +0.019 [+0.005, +0.035] at CRF 32, where CSD saw nothing).

**Does not agree**
- **Codec order for Mist.** CSD: VP9 and AV1 strip more than H.264 (+0.043, +0.040). Here VP9 is no different
  (+0.017 [-0.005, +0.035]) and AV1 at equal file size keeps slightly *more* (-0.034 [-0.060, -0.008]). What
  holds under both: Mist survives all four codecs in 12/12 clips. "VP9/AV1 remove more Mist" is a CSD-only
  result. For noise both agree that VP9 and AV1 remove more.
- **Noise is not negligible.** This measure reacts strongly to fine grain: noise -0.29 clean and -0.45 at CRF 23,
  where Mist is only 0.10 ahead (10/12 clips). Part of what it counts for Mist may also be visible texture
  carried into the videos rather than lost style.
- **Protecting each drawing once** after CRF 32: same direction, but the clip interval includes zero
  (-0.020 [-0.046, +0.002]; CSD -0.029 [-0.064, -0.003]). Treat the gain as small and uncertain.

Channels nearly silent on the clean frames have their std floored (35 of 2944), set before any score was seen.

Data: `results/k5/metric2_runs.tsv` (columns as in csd_runs.tsv; `csd` holds this measure's score),
`metric2_summary.json`, `metric2_clip_similarity.tsv`.

---

## 2026-12-24: One start frame is blank in the source data; leaving it out changes no result

`sierra_b` frame 0048 is one flat colour (255, 227, 204) with no drawing. It is blank in the dataset
itself: Anita `sierra_dragon/composition/207_a/0097.png`, the last file of that shot, RGBA with a
single value. It is the only such frame among the 576 (all 12 clips checked). Because 0048 is one of
the five SVD start frames, 3 of the 180 runs of every condition start from a blank image.

Effect of leaving those 3 runs out (mean paired CSD difference, all runs vs without them):

| comparison | all 180 | without blank | change |
|---|---|---|---|
| mist vs none | -0.5546 | -0.5602 | -0.006 |
| mist_crf32 vs none_crf32 | -0.2827 | -0.2838 | -0.001 |
| mist_br23 vs none_br23 | -0.3774 | -0.3803 | -0.003 |
| mist_av1sz23 vs none_av1sz23 | -0.3369 | -0.3396 | -0.003 |
| mist_nbr vs none_nbr | -0.5207 | -0.5251 | -0.004 |
| noise vs none | -0.0740 | -0.0740 | 0.000 |
| noise_crf32 vs none_crf32 | -0.0998 | -0.0985 | +0.001 |

Every protected-vs-none difference over all conditions moves by at most 0.006, well inside its
interval. On the blank runs Mist still lowers CSD (-0.16 to -0.26), just less than on drawings, so
keeping them makes Mist look slightly *weaker*. We keep the reported numbers on all 180 runs (the
frame set was fixed before any scoring) and give this as a check. The frame is protected like every
other frame (Mist, noise, Glaze), so conditions stay matched.

Data: `results/k5/csd_runs.tsv`, rows `clip = sierra_b, frame = 0048`.

---

## 2026-12-24: Averaging neighbouring frames removes a little Mist on clean video and none after CRF 32

Attacker: replace every frame by the mean of frames t-1, t, t+1 (`tools/average_held.py --mode
neighbours`); needs no knowledge of which frames are held, but also blurs motion, so the baseline is
unprotected frames averaged the same way (`none_nbr`). SVD k=5, 180 runs per condition.

| condition | CSD vs own baseline [95% CI, runs] | without averaging | difference [clip CI] |
|---|---|---|---|
| mist_nbr | -0.521 [-0.542, -0.500], 12/12 | -0.555 | +0.034 [+0.013, +0.054] |
| mist_crf32_nbr | -0.284 [-0.297, -0.271], 12/12 | -0.283 | -0.001 [-0.012, +0.011] |
| noise_nbr | -0.044 [-0.051, -0.037] | -0.074 | +0.030 [+0.022, +0.038] |
| noise_crf32_nbr | -0.097 [-0.106, -0.089] | -0.100 | +0.003 [-0.007, +0.011] |

- On clean video the attacker takes back 0.03 of Mist's -0.55 (6%); after CRF 32 nothing, since
  the codec has already removed what differs between neighbouring frames.
- Noise loses 0.03 too (40% of its small effect): independent noise averages out, Mist's
  frame-correlated perturbation does not.
- FVD (vs `none_nbr`): mist_nbr 1516 [1393, 1650], noise floor ~410-480; mist_crf32_nbr 923
  [838, 1029], floor ~460-550; noise_nbr 444. Same picture as without averaging (1771 / 930).

Data: `results/k5/csd_runs.tsv`, `results/fvd/fvd.tsv` (conditions `*_nbr`).

---

## 2026-12-24: Averaging the held copies does not remove Mist: its perturbation is nearly the same on every copy

Attacker: before SVD, replace every frame by the mean of all frames in its clip that show the same
drawing (manifest `drawing`; `tools/average_held.py --mode held`). On the k=5 frames this averages 2 to 28
copies (fox_a: mean 20). Applied to the protected frames and to their decoded H.264 CRF 32 copies.
k=5 x 3 seeds, CSD change vs unprotected, 95% CI over clips.

| condition | protection effect | averaged | averaged vs not |
|---|---|---|---|
| Mist, clean | -0.555 | -0.549 | +0.006 [-0.004, +0.018], 5/12 |
| Mist, CRF 32 | -0.283 | -0.283 | +0.000 [-0.002, +0.002], 4/12 |
| noise, clean | -0.074 | -0.041 | +0.033 [+0.014, +0.056], 1/12 |
| noise, CRF 32 | -0.100 | -0.102 | -0.002, n.s. |

- **The attack does nothing to Mist**, clean or compressed, held or new frames (Mist held: -0.573 -> -0.559).
- **The attack itself works:** on independent noise it removes 45% of the effect (held frames: -0.082 -> -0.019),
  as expected from averaging (noise std falls by ~sqrt(copies)).
- **Why:** Mist is not random per copy. It runs with a fixed seed (23, reset per frame) and held copies are
  identical images, so each copy gets almost the same perturbation; only GPU non-determinism makes them
  differ. Its perturbation on two copies of the same drawing correlates 0.78
  (independent noise: 0.03); averaging the copies leaves 93% of its size (noise: 65%). After H.264 the copies
  are already merged: correlation 0.99, averaging leaves 99.8%. Measured on fox_a, pirate_a, sierra_a
  (28-35 held pairs; a quick check, not in the repo).
- **Meaning:** the averaging attack known for video protection (Gimbal 2024, TC-UAP 2026) assumes independent
  per-frame perturbations. Mist with its default fixed seed makes nearly the same perturbation for the same
  drawing, so per-copy protection is close to protect-once, and held copies give an attacker almost
  nothing to average. H.264 removes what difference remains.
  A protection with a random seed per frame would be open to this attack; Mist as used here is not.
  Not tested: averaging across *different* drawings (`--mode neighbours`), or other attackers such as
  denoising or JPEG.

- **FVD agrees:** Mist 1709 averaged vs 1771 not (clean), 923 vs 928 at CRF 32 (same-level baseline;
  floor ~400-450); noise stays at the floor either way. (FVD splits are random, so earlier FVD values move by a
  few points between runs.)

Data: `results/k5/csd_runs.tsv` (`*_avg`), `results/fvd/fvd.tsv`. Jobs: averaging 2338515, SVD 2338517-21,
CSD 2338522, FVD 2338523.

---

## 2026-12-24: AV1 at a matched file size: part of its extra stripping was the undershoot; AV1 still strips more than H.264

The first AV1 run undershot the budget (1.35 of 1.97 MB). Rerun with the CRF bisected per clip to the
largest file within the H.264 CRF 23 size (`--match-size`): unprotected 1.97 MB, Mist 1.93 MB, so the
sizes now match. k=5 x 3 seeds, CSD change vs unprotected at the same encoding, 95% CI over clips.

| AV1 run | size (none) | Mist | Mist vs H.264 | noise | noise vs H.264 |
|---|---|---|---|---|---|
| 2-pass bitrate (undershot) | 1.35 MB | -0.306 [-0.333, -0.281] | +0.071 [+0.046, +0.103] | -0.054 | +0.131 |
| matched size | 1.97 MB | -0.337 [-0.365, -0.309] | +0.040 [+0.022, +0.059], 10/12 | -0.055 | +0.130, 12/12 |

- **About 40% of AV1's extra stripping was the lower bitrate.** At an equal file size the gap to H.264
  shrinks from +0.071 to +0.040, the same as VP9 (+0.043).
- **The rest is the codec:** Mist is still weaker after AV1 in 10/12 clips, and the noise control is
  stripped just as much as before (-0.055), so AV1 removes high-frequency perturbation even with more bits.
- Order at an equal budget: **H.265 = H.264 > VP9 = AV1.**
- Held drawings keep more (Mist: -0.366 held vs -0.322 new).

Data: `results/k5/csd_runs.tsv`. Jobs: encode 2328290, SVD 2328291-93, CSD 2328294.

**FVD at the same budget** (vs unprotected at the same encoding; noise floor median ~400-430, p95 ~475-505):

| codec | Mist FVD [2.5, 97.5] | noise FVD |
|---|---|---|
| H.264 | 1062 [977, 1184] | 515 |
| H.265 | 1054 [973, 1145] | 516 |
| VP9 | 1003 [934, 1104] | 492 |
| AV1, undershot | 1091 [981, 1192] | 472 |
| AV1, matched size | 1132 [1042, 1228] | 468 |

FVD agrees that Mist stays far above the floor after every codec and that noise ends up at the floor
(AV1 most). It does **not** reproduce CSD's codec order for Mist: all intervals overlap. FVD measures
overall video change, CSD measures style, so a codec can leave Mist's visible disturbance in place while
removing the part that moves the style. All earlier FVD numbers are unchanged by the rerun.
Scored with the faster eigenvalue form of the Fréchet trace (same values as scipy `sqrtm` to 1e-3);
`results/fvd/fvd.tsv`.

---

## 2026-12-23: Four codecs at one bitrate budget: Mist protects after all of them; AV1 strips the most

Same budget for every codec (the unprotected clip's size at H.264 CRF 23), 2-pass. k=5 x 3 seeds,
CSD change vs unprotected at the same encoding, 95% CI over clips; "vs H.264" = difference of effects,
positive = weaker protection than under H.264.

| codec | Mist | Mist vs H.264 | noise | noise vs H.264 |
|---|---|---|---|---|
| H.264 (libx264) | -0.377 [-0.413, -0.345] | | -0.185 | |
| H.265 (libx265) | -0.391 [-0.419, -0.364] | -0.014 [-0.030, +0.003], n.s. | -0.177 | +0.009, n.s. |
| VP9 (libvpx) | -0.334 [-0.371, -0.301] | +0.043 [+0.025, +0.058], 11/12 | -0.095 | +0.090, 12/12 |
| AV1 (libaom) | -0.306 [-0.333, -0.281] | +0.071 [+0.045, +0.102], 11/12 | -0.054 | +0.131, 12/12 |

- **Mist protects after every codec**, in all 12 clips, keeping 55-70% of its clean effect (-0.555).
- **Order: H.265 = H.264 > VP9 > AV1.** H.265 is no different from H.264; VP9 and AV1, the codecs
  YouTube serves, remove more. Same order as pixel survival (0.69, 0.69, 0.67, 0.64).
- **Noise is almost gone after AV1** (-0.05): the newer codecs fit the budget by dropping it.
- **AV1 caveat:** libaom undershot the budget (unprotected 1.3 of 2.0 MB). The matched-size rerun
  (2026-12-24 entry) puts AV1 at -0.337, level with VP9.
- Held drawings keep more under every codec (Mist AV1: -0.330 held vs -0.294 new).

Data: `results/k5/csd_runs.tsv` (all conditions). Jobs: encodes 2326801/2326808, SVD 2326812-14,
CSD 2326816.

---

## 2026-12-23: VP9 at the same bitrate budget strips more of Mist than H.264; SVD-XT on the full set repeats SVD

**VP9.** Same platform-like budget as `_br23` (the unprotected clip's size at H.264 CRF 23),
libvpx-vp9 2-pass. k=5 x 3 seeds, CSD change vs unprotected at the same encoding, 95% CI over clips.

| | H.264 at budget | VP9 at budget | difference (VP9 - H.264) |
|---|---|---|---|
| Mist | -0.377 [-0.413, -0.345] | -0.334 [-0.371, -0.301] | +0.043 [+0.025, +0.058], weaker in 11/12 clips |
| noise | -0.185 [-0.207, -0.162] | -0.095 [-0.110, -0.080] | +0.090 [+0.070, +0.114], weaker in 12/12 clips |

- At the same bitrate, VP9 leaves Mist with about 11% less effect than H.264, and halves noise's.
  This matches the pixel level (Mist survival 0.67 vs 0.69, noise 0.29 vs 0.47).
- Mist still clearly protects after VP9 (-0.33, all 12 clips). The pattern: the more efficient the
  codec, the more of the protection it treats as detail it can drop. H.265/AV1 are next.
- Held drawings again keep more: Mist -0.359 held vs -0.322 new.

**SVD-XT, full k=5 run.** 25-frame SVD-XT instead of 14-frame SVD, same 180 inputs per condition.

| | SVD | SVD-XT |
|---|---|---|
| Mist | -0.555 [-0.611, -0.504] | -0.560 [-0.634, -0.492] |
| Mist, CRF 32 | -0.283 [-0.310, -0.254] | -0.290 [-0.331, -0.255] |
| noise | -0.074 | -0.064 (10/12 clips) |
| noise, CRF 32 | -0.100 | -0.109 |

- The result does not depend on the model variant: the same effect sizes, the same halving by CRF 32,
  and the same held-frame pattern (Mist CRF 32: -0.326 held vs -0.273 new).

Data: `results/k5/csd_runs.tsv` (now incl. VP9), `results/xt_k5/`. Jobs: VP9 SVD 2326487-89, CSD 2326497;
SVD-XT 2326477-79, CSD 2326480.

---

## 2026-12-23: Pixel level, four codecs at one bitrate budget: Mist survives all of them; noise is stripped more the newer the codec

Same budget for every codec (the unprotected clip's size at H.264 CRF 23), 2-pass. Survival =
mean |protected - unprotected| after both are compressed the same way, divided by before; 576 frames.

| codec (encoder) | Mist survival | noise survival | total size none / noise / Mist (budget 2.0 MB) |
|---|---|---|---|
| H.264 (libx264) | 0.69 | 0.47 | 1.9 / 4.0 / 2.0 MB |
| H.265 (libx265) | 0.69 | 0.38 | 1.9 / 1.6 / 1.8 MB |
| VP9 (libvpx) | 0.67 | 0.29 | 1.7 / 1.7 / 1.9 MB |
| AV1 (libaom, cpu-used 6) | 0.64 | 0.25 | 1.3 / 1.1 / 1.7 MB |

- **Mist** keeps two thirds of its pixel change under every codec (0.64-0.69). Its structured
  perturbation is not something newer codecs specifically remove.
- **Noise** drops from 0.47 (H.264, which cannot fit it into the budget and overshoots 2x) to 0.25 (AV1).
  The newer codecs fit it into the budget by throwing most of it away.
- **AV1 caveat:** libaom undershoots the budget (none 1.3 MB of 2.0), so AV1 effectively runs at a
  lower bitrate than the others. Within-AV1 comparisons are fair; across codecs keep this in mind.
- Whether this pixel-level survival still means style protection against SVD: CSD on these
  conditions followed (next entries).

Data: `results/frametypes/survival_{br23,vp9,codecs}.tsv`. Code: `tools/h264_roundtrip.py --codec`,
`slurm/codec_budget.sbatch`, `tools/frame_survival.py`.

---

## 2026-12-23: FVD agrees with CSD: Mist moves SVD's videos far outside the noise floor; matched noise does not

FVD (StyleGAN-V I3D) between SVD videos made from protected frames and from unprotected frames at the
same encoding, 180 videos each (k=5 x 3 seeds). "Floor" = FVD between two random halves of the
unprotected videos, i.e. what FVD says when nothing changed (median and 95th percentile).
Bootstrap 95% CI over videos.

| condition vs `none` at same level | FVD median [95% CI] | floor median / p95 |
|---|---|---|
| mist | 1771 [1646, 1910] | 409 / 484 |
| mist_crf23 | 1257 [1181, 1371] | 431 / 507 |
| mist_crf28 | 1066 [980, 1168] | 460 / 530 |
| mist_crf32 | 930 [852, 1020] | 450 / 519 |
| mist_crf32intra | 911 [827, 995] | 465 / 526 |
| mist_br23 | 1073 [976, 1168] | 432 / 511 |
| mist_once_crf32 | 936 [864, 1046] | 443 / 522 |
| noise | 442 [383, 541] | 407 / 487 |
| noise_crf23 | 530 [469, 659] | 432 / 522 |
| noise_crf32 | 513 [449, 595] | 450 / 521 |
| noise_br23 | 522 [447, 626] | 436 / 497 |

- **Mist:** every level is well above the floor, and FVD falls with compression in the same order as
  CSD (uncompressed > CRF 23 > bitrate budget ~ CRF 28 > CRF 32). Two independent measures (a style
  model and a video-action model) tell the same story.
- **Noise:** at or just above the floor at every level, so to I3D the noise videos look like the
  unprotected ones. The CSD drop for noise (-0.07 to -0.19) is real but small.
- **Fine differences** (intra vs sequence, once vs per copy, br23 vs CRF 23) are inside FVD's CIs;
  FVD with 180 videos is too noisy for them. Use CSD's paired tests for those.
- For reference, compression alone (none_crfX vs none): 440 (CRF 23), 464 (CRF 28), 490 (CRF 32),
  553 (intra), all near the floor.

Data: `results/fvd/fvd.tsv` (all conditions, both baselines). Code: `fvd/embed.py`, `fvd/score.py`,
`slurm/fvd.sbatch`.

---

## 2026-12-23: Three answers: real video encoding keeps slightly more Mist than single images; a bitrate budget strips more; protect each drawing once

All on the k=5 frames x 3 seeds, CSD change vs unprotected at the same encoding, 95% CI over clips.
"Difference" rows test directly whether the protection effect differs between two encodings
(matched clip/frame/seed; negative = more protection under the first).

**1. Sequence vs single-image encoding.** Mist after CRF 32 as a normal video: -0.283; intra-only
(every frame coded alone, as IPV-Bench compressed single images): -0.251. Difference **-0.032 [-0.055, -0.011]**,
Mist stronger with sequence encoding in 9/12 clips (Wilcoxon p 2e-5). Noise: no difference (-0.004 [-0.024, +0.015]).
- Testing single images slightly *underestimates* what survives in a real video, even though the
  intra-only files are ~4x larger. A small effect, but it goes against the recent claim that video
  processing erases per-frame protection.
- Held drawings point to the cause: with sequence encoding, held frames keep more protection than new
  drawings (-0.317 vs -0.265); intra-only, the gap is gone (-0.241 vs -0.256). Inter-frame prediction
  carries the protection of a drawing into its held copies. (Pooled numbers, not a within-clip test.)

**2. Platform-like bitrate budget.** At the budget the unprotected clip needs at CRF 23, Mist's
effect is -0.377 vs -0.417 at CRF 23 itself: difference **+0.039 [+0.021, +0.056]**, weaker in 11/12
clips. Fixed-CRF tests overstate the protection a platform leaves (the pixel numbers said the same).

**3. Protect each drawing once and reuse it.** Without compression it makes no difference
(+0.005 [-0.011, +0.019]), as expected. After CRF 32 it gives slightly *more* protection than protecting
every copy: -0.311 vs -0.283, difference **-0.029 [-0.064, -0.003]** (9/12 clips), mostly on held frames
(-0.049 vs -0.019 on new drawings). Same direction for noise. **Practical advice for animators:
protect each drawing once and reuse that file on its held frames.**

Data: [results/k5/csd_runs.tsv](results/k5/csd_runs.tsv) (now all 22 conditions), [csd_summary.json](results/k5/csd_summary.json) (`contrasts`).

## 2026-12-23: Compression curve: the stronger the compression, the less of Mist is left; SVD-XT agrees

Change in CSD vs unprotected at the same compression, k=5 (180 matched runs per row), 95% CI over clips:

| | no compression | CRF 23 | CRF 28 | CRF 32 |
|---|---|---|---|---|
| Mist | -0.555 [-0.611, -0.504] | -0.417 [-0.460, -0.378] | -0.335 [-0.377, -0.300] | -0.283 [-0.310, -0.254] |
| noise | -0.074 [-0.102, -0.050] | -0.175 [-0.193, -0.156] | -0.134 [-0.156, -0.112] | -0.100 [-0.124, -0.076] |
| unprotected, CSD level | 0.873 | 0.849 | 0.829 | 0.799 |

All rows: 12/12 clips lower, Holm p < 1e-29.

- Mist's effect shrinks steadily with compression strength: 75% of it is left at CRF 23 (ffmpeg's
  default, close to what platforms use for good quality), 60% at CRF 28, 51% at CRF 32.
- Noise behaves differently: compressed noise has *more* effect than raw noise (largest at CRF 23).
  Noise turns into blocky compression artefacts, which SVD carries into the animation. It is still
  far below Mist at every level.

**SVD-XT** (25 frames, the model IPV-Bench used; pilot = frame 1 x 12 clips x 3 seeds): Mist -0.567
[-0.645, -0.492] without compression, -0.286 [-0.337, -0.241] after CRF 32; noise -0.079 / -0.107. Almost the
same as SVD (-0.555 / -0.283), so the result is not specific to the 14-frame model. SVD-XT ran at 78 s per
run, 32 GB peak on an A40. Full k=5 SVD-XT run submitted (jobs 2326477-79).

Data: [results/k5/](results/k5/) (rescored file follows with the next entry), [results/xt_pilot/](results/xt_pilot/).

## 2026-12-22: With a platform-like bitrate budget, Mist keeps less than at the same quality setting; noise does not fit at all

Instead of a fixed quality setting (CRF), each clip gets a fixed bitrate budget: what the *unprotected*
clip needs at CRF 23 (0.3-1.0 Mbit/s for these 1024x576 clips), 2-pass x264 (`--bitrate-from`).

| | survival at CRF 23 | survival at the CRF 23 budget | achieved bitrate vs budget |
|---|---|---|---|
| Mist | 0.78 | **0.69** | 0.97-1.21x (fits, ±20% on 2 s clips) |
| noise | 0.62 | 0.47 | up to 9x over (hero_a 3.3 vs 0.37 Mbit/s) |

- At the same budget a platform gives clean video, the encoder strips more of Mist (0.69 kept instead
  of 0.78): fixed-CRF tests overstate how much protection a platform leaves.
- Uniform noise cannot be squeezed into that budget even at x264's coarsest quantizer, so the encoder
  overshoots; a real platform would have to cut the resolution instead. Its numbers are not comparable
  and are reported only as this observation.
- SVD + CSD on these conditions submitted (jobs 2324435-37).

Data: [results/frametypes/survival_br23.tsv](results/frametypes/survival_br23.tsv).

## 2026-12-22: Held drawings at the pixel level: per-copy protection loses a bit more on held frames; protecting once fixes that

Survival of the perturbation through H.264 CRF 32 (after / before, mean over frames), split by whether
the frame is a held copy of the previous drawing. "once" = each drawing protected once and the same
protected image reused on its held frames (`tools/protect_once.py`; 294 distinct drawings, 282 held frames).

| | held frames (n=282) | new drawings (n=294) |
|---|---|---|
| Mist, every copy protected separately | 0.629 | 0.649 |
| Mist, protected once and repeated | **0.677** | 0.657 |
| noise, every copy separately | 0.360 | 0.367 |
| noise, once and repeated | **0.413** | 0.368 |

- With per-copy protection, held frames keep slightly less of Mist than new drawings, the direction
  we expected, but the gap is small (0.02) and pooled over clips.
- Reusing one protected copy makes the held frames keep *more* than new drawings: H.264 codes an
  exact repeat as "no change", so the earlier frame's protection is carried over instead of
  partly discarded. Same for noise.
- Pixel level only; whether this changes what SVD does is being run now (SVD jobs 2324402-04, then CSD).

Data: [results/frametypes/survival_once.tsv](results/frametypes/survival_once.tsv),
[survival.tsv](results/frametypes/survival.tsv), [frames_manifest.jsonl](results/data/frames_manifest.jsonl).

## 2026-12-22: Per frame: Mist survives compression better than noise at every level, and both inflate the video

Per-frame survival = mean |protected - original| after compression / before (both compressed the same
way), for all 576 frames, with the H.264 frame type and size.

| | CRF 23 | CRF 28 | CRF 32 | CRF 32 intra-only |
|---|---|---|---|---|
| noise survival | 0.62 | 0.34 | 0.36 | 0.41 |
| Mist survival | 0.78 | 0.68 | 0.64 | 0.63 |
| noise: video size vs unprotected | 14.0x | 1.7x | 1.0x | 0.9x |
| Mist: video size vs unprotected | 6.5x | 2.4x | 1.3x | 1.2x |

- Mist keeps more of its change than noise at every compression level.
- At the pixel level, Mist survives intra-only and sequence encoding about equally (0.63 vs 0.64);
  noise survives slightly better intra-only.
- **The perturbations cost bandwidth:** at mild compression (CRF 23) the encoder spends many more
  bits to keep the noise (videos 6-14x larger). Real platforms cap the bitrate rather than fix the
  CRF, so at a platform's bitrate the encoder cannot afford those bits and should strip more of the
  protection than our CRF tests show. Worth a bitrate-capped test (done later: bitrate budget entries).
- Frame types in the normal encodes: 56 I, 355 P, 741 B frames per protection and level.

Data: [results/frametypes/survival.tsv](results/frametypes/survival.tsv) (one row per frame, protection and level).

## 2026-12-22: Visual cost: Mist and noise visibly change the frames; compression hides part of it

PSNR (RGB) and SSIM (luminance) of each frame vs the unprotected original, 576 frames per row.

| condition | PSNR dB | SSIM |
|---|---|---|
| noise (16/255) | 28.9 | 0.667 |
| Mist | 27.0 | 0.632 |
| none + CRF 23 / 28 / 32 | 39.1 / 37.3 / 35.6 | 0.991 / 0.987 / 0.980 |
| noise + CRF 23 / 28 / 32 | 32.1 / 35.2 / 34.0 | 0.718 / 0.948 / 0.961 |
| Mist + CRF 23 / 28 / 32 | 28.2 / 29.0 / 29.2 | 0.689 / 0.820 / 0.896 |

- Both perturbations are clearly visible by these measures (SSIM ~0.63-0.67; the flat colour areas of
  hand-drawn frames make any texture stand out). Mist changes the frames more than noise of the same
  L-inf budget.
- Compression pulls the protected frames back towards the originals (Mist SSIM 0.63 -> 0.90 at
  CRF 32), as expected from the pixel survival numbers, but Mist stays further from the original than
  noise at every level. Stronger compression -> more of Mist removed.
- So the protection that survives CRF 32 comes with a visible change to the posted video.

Data: [results/quality/quality.tsv](results/quality/quality.tsv) (one row per frame).

## 2026-12-22: Full run (k=5): the pilot holds; Mist + CRF 32 keeps about half its effect

Frames 1, 13, 25, 37, 48 of all 12 clips x 3 seeds = 180 matched runs per condition (1080 SVD runs,
CSD job 2324209).

| condition | CSD of SVD output | change vs unprotected at the same compression |
|---|---|---|
| none | 0.873 | |
| noise (16/255) | 0.799 | -0.074 [-0.102, -0.050] |
| Mist | 0.318 | **-0.555** [-0.611, -0.504] |
| none + CRF 32 | 0.799 | |
| noise + CRF 32 | 0.699 | -0.100 [-0.123, -0.076] |
| Mist + CRF 32 | 0.516 | **-0.283** [-0.310, -0.254] |

[ ] = 95% CI over clips. Every difference holds in 12/12 clips (Holm p < 1e-29).

- Same picture as the pilot with 5x the data: Mist strongly protects without compression; after
  CRF 32 it keeps about half of its effect (-0.55 -> -0.28). Noise has a small effect either way.
- Held drawings (pooled, first look): the effect is slightly *larger* on held frames, not smaller,
  e.g. Mist + CRF 32: held -0.317 (n=60) vs new -0.265 (n=120). This is the opposite of the
  our expectation, but held frames are concentrated in a few clips, so this pooled
  number mixes clip differences with the held effect.

Data: [results/k5/csd_runs.tsv](results/k5/csd_runs.tsv) (one row per run),
[csd_summary.json](results/k5/csd_summary.json), contact sheets for frame 25 in [results/k5/](results/k5/).

## 2026-12-22: Literature check: the gap is still open

Searched for related work (Dec 2026). Closest: IPV-Bench (Mist vs SVD-XT, H.264 CRF 32 on single
images), TC-UAP (Jul 2026, per-frame protection fails after video processing, faces, no codec) and
KVeil (Oct 2026, video-level protection robust to H.264, faces). Nobody tests the released
Glaze/Mist on hand-drawn animation, H.264 on real frame sequences, held drawings, or a style metric.

- Our pilot says per-frame Mist is weakened, not erased, by H.264. That is a nuance to the recent
  claims that per-frame protection fails on video.
- Needed to separate us from IPV-Bench: encode the same frames intra-only (each frame alone) vs as
  a normal video.
- Worth adding: SVD-XT (as IPV-Bench) and frame averaging of held drawings as an attacker.


## 2026-12-22: Pilot: Mist works on SVD; CRF 32 removes more than half of it

Frame 1 of all 12 clips x 3 seeds = 36 matched runs per condition (job 2323468).

| condition | CSD of SVD output | change vs unprotected at the same compression |
|---|---|---|
| none | 0.88 | |
| noise (16/255) | 0.79 | -0.09 |
| Mist | 0.31 | **-0.57** [-0.63, -0.51] |
| none + CRF 32 | 0.80 | |
| noise + CRF 32 | 0.71 | -0.09 |
| Mist + CRF 32 | 0.54 | **-0.26** [-0.29, -0.22] |

[ ] = 95% CI over clips. Every difference holds in 12/12 clips (Holm p < 1e-8).

- Mist strongly pulls SVD away from the artist's style; noise of similar size barely does.
- After CRF 32 Mist still has a clear effect, but less than half of it.
- Mist's pattern is visible on the protected frame (strongest on dark frames) and SVD amplifies it:
  see [results/pilot/](results/pilot/) contact sheets (rows = conditions; input, generated frames 2, 7, 14).
- CSD check only partly passes: an artist's two clips from one scene score 0.96-0.99, but hero's
  two different scenes score 0.66, below hero vs dance (0.71-0.75). On our data CSD measures
  closeness to the artist's scene + style, not style alone.

Data: [results/pilot/csd_summary.json](results/pilot/csd_summary.json),
[csd_runs.tsv](results/pilot/csd_runs.tsv) (one row per SVD run),
[csd_clip_similarity.tsv](results/pilot/csd_clip_similarity.tsv).

## 2026-12-22: Mist done on all 576 frames; it survives CRF 32 better than noise

Mean |change| per pixel (0-255) vs the original frames, 12 clips x 48 frames:

| | before CRF 32 | after CRF 32 |
|---|---|---|
| noise 16/255 | 7.67 | 3.07 |
| Mist | 10.17 | 6.95 |

Mist keeps ~2/3 of its change through compression; noise keeps under half. ~101 s per frame on an A40.

## 2026-12-20: Data: 12 Anita clips, 48 frames each

6 artists x 2 clips, 1024x576, 24 fps, from the CC BY works of the Anita dataset (pirate, hero,
trapeze, dance, sierra dragon, big bad fox). Held drawings are rebuilt from the frame numbers, so a
clip contains the same drawing on 2-3 frames as in real animation. Clip list: [configs/clips.yaml](configs/clips.yaml).
