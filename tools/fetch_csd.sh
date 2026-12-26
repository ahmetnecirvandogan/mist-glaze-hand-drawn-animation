#!/bin/bash
# Download the CSD ViT-L checkpoint (2.4 GB) in 8 parallel byte ranges and check its sha256.
# Single-stream downloads from our compute nodes run at ~0.3 MB/s. Run on a compute node:
#   srun -p ai -A ai --qos=ai -c 8 --mem=4G -t 04:00:00 bash tools/fetch_csd.sh ~/animprot/weights/csd-vit-l
set -eo pipefail
D=$1; N=8
REV=5bc26a6fb0487f3f00a2a7313135103a005b1b67
URL=https://huggingface.co/tomg-group-umd/CSD-ViT-L/resolve/$REV/pytorch_model.bin
SHA=40e92fad63a361b8136100cd234c42d401ef9b34ff1748234318929ebcc7e7a1  # lfs.sha256 from the HF API (?blobs=true), not the etag
SIZE=2438228893
mkdir -p "$D"; cd "$D"
for i in $(seq 0 $((N-1))); do
    a=$((i*SIZE/N)); b=$(((i+1)*SIZE/N-1)); want=$((b-a+1))
    ( until [ "$(stat -c %s part$i 2>/dev/null || echo 0)" -ge $want ]; do
          have=$(stat -c %s part$i 2>/dev/null || echo 0)
          curl -sfL --retry 5 -r $((a+have))-$b "$URL" >> part$i || sleep 5
      done ) &
done
wait
cat $(seq -f part%g 0 $((N-1))) > pytorch_model.bin.part
echo "$SHA  pytorch_model.bin.part" | sha256sum -c
mv pytorch_model.bin.part pytorch_model.bin && rm part*
echo "tomg-group-umd/CSD-ViT-L@$REV" > REVISION
ls -l
