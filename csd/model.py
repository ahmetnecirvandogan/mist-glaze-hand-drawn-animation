"""CSD (Somepalli et al., ECCV 2024) style encoder: CLIP ViT-L/14 vision tower + CSD style head.

The layers are the CLIP vision transformer as in github.com/learn2phoenix/CSD (models/clip/model.py,
MIT, from OpenAI CLIP; notices in THIRD_PARTY.md), named so the released checkpoint loads strictly. The style embedding is
normalize(backbone(x) @ last_layer_style), as CSD_CLIP.forward. Preprocessing is CSD's
transforms_branch0 (bicubic resize of the short side to 224, centre crop 224, CLIP mean/std),
done here with PIL/numpy because the svd env has no torchvision.
"""
from collections import OrderedDict

import numpy as np
import torch
from PIL import Image
from torch import nn

SIZE = 224
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)


class LayerNorm(nn.LayerNorm):
    def forward(self, x):
        return super().forward(x.float()).type(x.dtype)


class QuickGELU(nn.Module):
    def forward(self, x):
        return x * torch.sigmoid(1.702 * x)


class ResidualAttentionBlock(nn.Module):
    def __init__(self, d, heads):
        super().__init__()
        self.attn = nn.MultiheadAttention(d, heads)
        self.ln_1 = LayerNorm(d)
        self.mlp = nn.Sequential(OrderedDict([
            ("c_fc", nn.Linear(d, d * 4)), ("gelu", QuickGELU()), ("c_proj", nn.Linear(d * 4, d))]))
        self.ln_2 = LayerNorm(d)

    def forward(self, x):
        h = self.ln_1(x)
        x = x + self.attn(h, h, h, need_weights=False)[0]
        return x + self.mlp(self.ln_2(x))


class Transformer(nn.Module):
    def __init__(self, width, layers, heads):
        super().__init__()
        self.resblocks = nn.Sequential(*[ResidualAttentionBlock(width, heads) for _ in range(layers)])

    def forward(self, x):
        return self.resblocks(x)


class VisionTransformer(nn.Module):
    """CLIP ViT without its own projection (CSD sets backbone.proj = None)."""

    def __init__(self, resolution=224, patch=14, width=1024, layers=24, heads=16):
        super().__init__()
        self.conv1 = nn.Conv2d(3, width, patch, patch, bias=False)
        self.class_embedding = nn.Parameter(torch.zeros(width))
        self.positional_embedding = nn.Parameter(torch.zeros((resolution // patch) ** 2 + 1, width))
        self.ln_pre = LayerNorm(width)
        self.transformer = Transformer(width, layers, heads)
        self.ln_post = LayerNorm(width)

    def forward(self, x):
        x = self.conv1(x).flatten(2).permute(0, 2, 1)
        cls = self.class_embedding.to(x.dtype) + torch.zeros(x.shape[0], 1, x.shape[-1], dtype=x.dtype, device=x.device)
        x = self.ln_pre(torch.cat([cls, x], 1) + self.positional_embedding.to(x.dtype))
        x = self.transformer(x.permute(1, 0, 2)).permute(1, 0, 2)
        return self.ln_post(x[:, 0, :])


class CSDStyle(nn.Module):
    def __init__(self):
        super().__init__()
        self.backbone = VisionTransformer()
        self.last_layer_style = nn.Parameter(torch.zeros(1024, 768))
        self.last_layer_content = nn.Parameter(torch.zeros(1024, 768))  # unused, loaded so strict=True works

    def forward(self, x):
        return nn.functional.normalize(self.backbone(x) @ self.last_layer_style, dim=1, p=2)


def load(path):
    ckpt = torch.load(path, map_location="cpu")
    sd = ckpt.get("model_state_dict", ckpt)
    sd = OrderedDict((k[len("module."):] if k.startswith("module.") else k, v.float()) for k, v in sd.items())
    model = CSDStyle()
    model.load_state_dict(sd, strict=True)  # the official loader uses strict=False; fail loudly instead
    return model.eval()


def preprocess(path):
    """transforms_branch0: Resize(224, BICUBIC) on the short side, CenterCrop(224), ToTensor, Normalize."""
    with Image.open(path) as im:
        im = im.convert("RGB")
        w, h = im.size
        if w <= h:
            nw, nh = SIZE, int(SIZE * h / w)
        else:
            nw, nh = int(SIZE * w / h), SIZE
        im = im.resize((nw, nh), Image.BICUBIC)
        left, top = int(round((nw - SIZE) / 2.0)), int(round((nh - SIZE) / 2.0))
        a = np.asarray(im.crop((left, top, left + SIZE, top + SIZE)), dtype=np.float32) / 255.0
    return torch.from_numpy(((a - MEAN) / STD).transpose(2, 0, 1).copy())
