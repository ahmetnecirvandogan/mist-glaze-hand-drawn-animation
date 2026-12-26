#!/bin/bash
# Download fp16 SVD weights at a pinned commit with curl (repos are not gated), and check every file
# against the sha256 Hugging Face lists for it. Use on a fast machine, then copy <out_dir> to the cluster.
# Usage: tools/fetch_svd_weights.sh <out_dir> [repo] [commit]
#   SVD (14 frames, default): stabilityai/stable-video-diffusion-img2vid 9cf024d5bfa8f56622af86c884f26a52f6676f2e
#   SVD-XT (25 frames):       stabilityai/stable-video-diffusion-img2vid-xt 9e43909513c6714f1bc78bcb44d96e733cd242aa
set -eo pipefail
OUT=${1:?out dir}
REPO=${2:-stabilityai/stable-video-diffusion-img2vid}
SHA=${3:-9cf024d5bfa8f56622af86c884f26a52f6676f2e}
FILES="model_index.json
LICENSE.md
feature_extractor/preprocessor_config.json
image_encoder/config.json
image_encoder/model.fp16.safetensors
scheduler/scheduler_config.json
unet/config.json
unet/diffusion_pytorch_model.fp16.safetensors
vae/config.json
vae/diffusion_pytorch_model.fp16.safetensors"
for f in $FILES; do
    mkdir -p "$OUT/$(dirname "$f")"
    curl -sfL -C - --retry 5 -o "$OUT/$f" "https://huggingface.co/$REPO/resolve/$SHA/$f"
done
# verify the LFS files against the hashes in the HF API
curl -s "https://huggingface.co/api/models/$REPO/revision/$SHA?blobs=true" | python3 -c "
import json, sys, hashlib, os
out = sys.argv[1]
for s in json.load(sys.stdin)['siblings']:
    p = os.path.join(out, s['rfilename'])
    if s.get('lfs') and os.path.exists(p):
        h = hashlib.sha256()
        with open(p, 'rb') as fh:
            for b in iter(lambda: fh.read(1 << 24), b''):
                h.update(b)
        ok = h.hexdigest() == s['lfs']['sha256']
        print(('OK  ' if ok else 'BAD ') + s['rfilename'])
        if not ok:
            sys.exit(1)
" "$OUT"
echo "$REPO@$SHA" > "$OUT/REVISION"
