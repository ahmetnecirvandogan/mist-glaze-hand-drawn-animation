#!/bin/bash
# Download all Linux x86_64 wheels for a requirements file on a machine with fast internet
# (our compute nodes download at ~100 KB/s). Then copy the folder to the cluster.
# Usage: tools/fetch_wheels.sh <requirements.txt> <python_version> <wheelhouse_dir> [build_list.txt]
#   SVD : tools/fetch_wheels.sh env/requirements-svd.txt 3.10 ~/animprot/wheels
#   Mist: tools/fetch_wheels.sh env/requirements-mist.txt 3.8 ~/animprot/wheels_mist env/build-mist.txt
# build_list: git URLs / sdist pins built into wheels here; they are left out of the PyPI download
# (PyPI has unrelated packages named `clip` and `taming-transformers`).
set -eo pipefail
REQ=${1:?requirements file}; PY=${2:?python version}; OUT=${3:?wheelhouse dir}; BUILD=$4
ABI=cp${PY/./}
mkdir -p "$OUT"
VENV=$(mktemp -d)/pipvenv
python3 -m venv "$VENV"
PIP="$VENV/bin/pip"
$PIP install -q --upgrade pip wheel setuptools

TARGET=(--only-binary=:all: --python-version "$PY" --implementation cp --abi "$ABI" --abi abi3 --abi none
    --platform manylinux2014_x86_64 --platform manylinux_2_17_x86_64 --platform manylinux_2_28_x86_64
    --platform manylinux2010_x86_64 --platform manylinux1_x86_64 --platform linux_x86_64 --platform any)

# 1. build source-only / git packages (pure python, no deps: those are pinned in REQ)
BUILT="$OUT/built"; mkdir -p "$BUILT"
SKIP=""
if [ -n "$BUILD" ]; then
    if ! ls "$BUILT"/*.whl >/dev/null 2>&1; then  # reuse earlier builds; delete built/ to rebuild
        while read -r spec; do
            $PIP wheel -q --no-deps "$spec" -w "$BUILT"
        done < <(grep -v '^\s*#' "$BUILD" | grep .)
    fi
    for w in "$BUILT"/*.whl; do  # package names, normalised
        SKIP="$SKIP $(basename "$w" | cut -d- -f1 | tr '_A-Z' '-a-z')"
    done
fi

# 2. torch wheel with resumable curl (pip discards partial downloads)
IDX=$(grep -oE 'extra-index-url +[^ ]+' "$REQ" | awk '{print $2}')
TV=$(grep -oE '^torch==[^ ]+' "$REQ" | cut -d= -f3)
HREF=$(curl -fsSL "$IDX/torch/" | grep -oE "href=\"[^\"]*torch-${TV/+/%2B}-$ABI-$ABI-linux_x86_64\.whl#sha256=[0-9a-f]+\"" | head -1 | sed 's/href="//; s/"$//')
[ -n "$HREF" ] || { echo "torch $TV for $ABI not found on $IDX" >&2; exit 1; }
URL=${HREF%%#*}; SHA=${HREF##*sha256=}
[[ $URL == http* ]] || URL="https://download.pytorch.org$URL"  # index links may be relative or absolute
FILE="$OUT/torch-$TV-$ABI-$ABI-linux_x86_64.whl"
for try in $(seq 1 20); do
    [ -f "$FILE" ] && [ "$(shasum -a 256 "$FILE" | cut -d' ' -f1)" = "$SHA" ] && break
    curl -fsSL -C - --retry 5 --retry-all-errors --speed-limit 10000 --speed-time 60 -o "$FILE" "$URL" || echo "retry $try: torch" >&2
done
[ "$(shasum -a 256 "$FILE" | cut -d' ' -f1)" = "$SHA" ] || { echo "torch download failed" >&2; exit 1; }

# 3. everything else from PyPI / the torch index, minus the locally built packages
FILTERED=$(mktemp)
while read -r line; do
    name=$(echo "$line" | sed -E 's/[ =<>!~;#].*//' | tr '_A-Z' '-a-z')
    [[ -n "$name" && " $SKIP " == *" $name "* ]] || echo "$line"
done < "$REQ" > "$FILTERED"
$PIP download -r "$FILTERED" -d "$OUT" --find-links "$BUILT" "${TARGET[@]}"
cp "$BUILT"/*.whl "$OUT"/ 2>/dev/null || true

# 4. pip evaluates environment markers against the host, so on a Mac it skips torch's
#    Linux-only deps (nvidia-* CUDA libs, triton). Fetch them from torch's own pins, if any.
unzip -p "$FILE" '*.dist-info/METADATA' | grep '^Requires-Dist' | grep -E 'nvidia|triton' \
    | sed -E 's/^Requires-Dist: ([^ ]+) \(([^)]+)\).*/\1\2/' > "$OUT/linux_deps.txt" || true
if [ -s "$OUT/linux_deps.txt" ]; then
    $PIP download --no-deps -r "$OUT/linux_deps.txt" -d "$OUT" "${TARGET[@]}"
fi
echo "wheelhouse: $(ls "$OUT"/*.whl | wc -l) wheels, $(du -sh "$OUT" | cut -f1)"
