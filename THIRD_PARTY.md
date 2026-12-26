# Third-party material

The code in this repository is under the [MIT License](LICENSE). The following parts come from others.

## Animation frames

The paper's figures and the sample sheets in `results/` show frames from these works, all marked CC BY by their publisher
([licence](https://creativecommons.org/licenses/by/4.0/)). We got the frames through the
[Anita dataset](https://github.com/zhenglinpan/AnitaDataset).

| work | artist | source |
|---|---|---|
| Pirate | Sergi Miranda | [Blender archive](https://download.blender.org/archive/gallery/grease-pencil-samples/anim-01-pirate-by-sergi-miranda-blend-for-2-83-or-above/) |
| Hero | Daniel Martinez Lara | [Blender archive](https://download.blender.org/archive/gallery/grease-pencil-samples/anim-hero-p13-for-2-83-or-above/) |
| Trapeze Artist | Jordi Porras | [Blender archive](https://download.blender.org/archive/gallery/grease-pencil-samples/anim-11-trapeze-artist-by-jordi-porras-for-2-83-or-above/) |
| Dance | Lien-ze Tsao | [Blender archive](https://download.blender.org/archive/gallery/grease-pencil-samples/anim-dance-by-lien-ze-tsao-for-2-83-or-above/) |
| Sierra Dragon | Pepe Sanchez | [Blender archive](https://download.blender.org/archive/gallery/grease-pencil-samples/anim-03-sierra-dragon-by-pepe-sanchez/) |
| Big Bad Fox (fan art) | Christoph Lendenfeld | [Blender archive](https://download.blender.org/archive/gallery/grease-pencil-samples/anim-07-big-bad-fox-fan-art-by-christoph-lendenfeld-for-2-83-or-above/) |

**Changes we made:** we picked short clips, cropped some works to 16:9 and resized the frames to 1024x576. Depending on the image, we also
applied Mist, Glaze, noise, video compression or a denoising filter, or generated new frames from one of them with a video model.
The artists did not take part in this work and do not endorse it.

## Code

`csd/model.py` follows the vision transformer code of [CSD](https://github.com/learn2phoenix/CSD) and [OpenAI CLIP](https://github.com/openai/CLIP).
Both are under the MIT License:

- Copyright (c) 2024 learn2phoenix
- Copyright (c) 2021 OpenAI

```
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Tools and models we use but do not include

| name | licence |
|---|---|
| [Mist v1](https://github.com/psyker-team/mist) | GPL-3.0; `mist/protect.py` calls a separate copy that you download yourself |
| [Glaze 2.2](https://glaze.cs.uchicago.edu/) | University of Chicago end-user licence |
| [Stable Video Diffusion](https://huggingface.co/stabilityai/stable-video-diffusion-img2vid) | Stability AI Community License |
| [Wan2.2-TI2V-5B](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers) | Apache-2.0 |
| [CSD ViT-L weights](https://huggingface.co/tomg-group-umd/CSD-ViT-L) | see the model page |
