#!/bin/bash
# Download what Mist v1 needs at pinned commits (neither repo is gated), then verify SHA-256.
# Use on a fast machine, then copy <out_dir> to the cluster ($DATA_ROOT/weights/mist).
# Usage: tools/fetch_mist_weights.sh <out_dir>
set -eo pipefail
OUT=${1:?out dir}

fetch() {  # repo sha file
    mkdir -p "$OUT/$4/$(dirname "$3")"
    local done_mark="$OUT/$4/.$(basename "$3").done"
    [ -f "$done_mark" ] && return 0
    for try in 1 2 3 4 5 6 7 8 9 10; do  # resume after connection resets
        curl -fsSL -C - --retry 5 --retry-all-errors --speed-limit 10000 --speed-time 60 \
            -o "$OUT/$4/$3" "https://huggingface.co/$1/resolve/$2/$3" && touch "$done_mark" && return 0
        echo "retry $try: $3" >&2
    done
    return 1
}
verify() {  # repo sha dir
    curl -s "https://huggingface.co/api/models/$1/tree/$2?recursive=true" | python3 -c "
import sys, json, hashlib, os
bad = 0
for e in json.load(sys.stdin):
    p = os.path.join('$OUT/$3', e['path'])
    if 'lfs' not in e or not os.path.exists(p):
        continue
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''):
            h.update(b)
    ok = h.hexdigest() == e['lfs']['oid']
    bad += not ok
    print('OK ' if ok else 'BAD', p)
sys.exit(bad)"
}

SD=CompVis/stable-diffusion-v-1-4-original
SD_SHA=f0bb45b49990512c454cf2c5670b0952ef2f9c71
fetch $SD $SD_SHA sd-v1-4.ckpt sd-v1-4
verify $SD $SD_SHA sd-v1-4
echo "$SD@$SD_SHA" > "$OUT/sd-v1-4/REVISION"

CLIP=openai/clip-vit-large-patch14
CLIP_SHA=32bd64288804d66eefd0ccbe215aa642df71cc41
for f in config.json merges.txt vocab.json tokenizer.json tokenizer_config.json \
         special_tokens_map.json preprocessor_config.json pytorch_model.bin; do
    fetch $CLIP $CLIP_SHA $f clip-vit-large-patch14
done
verify $CLIP $CLIP_SHA clip-vit-large-patch14
echo "$CLIP@$CLIP_SHA" > "$OUT/clip-vit-large-patch14/REVISION"
