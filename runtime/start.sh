#!/bin/bash
set -Eeuo pipefail
export LC_ALL=C
readonly root=/opt/qwen4
readonly server=/app/llama-server
readonly url=https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF/resolve/a13293c9b6e09d4a3d767b3f5cad8e0b8491eb11
readonly model=Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf
readonly projector=mmproj-Qwen4-35B-A3B-Q8_0.gguf
export HOME=/tmp
export LD_LIBRARY_PATH="/app${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
die() { echo "Qwen4: $*" >&2; exit 1; }
mode=${1:-serve}
case "$mode" in
  --version|--help|--list-devices) exec "$server" "$mode" ;;
  serve|download|verify) ;;
  *) die "Use serve, download, verify, --version, --help or --list-devices." ;;
esac
if [[ $mode == serve ]]; then
  devices=$("$server" --list-devices)
  printf '%s\n' "$devices"
  grep -Eq '^[[:space:]]*CUDA0:' <<<"$devices" ||
    die 'No CUDA0. Check NVIDIA driver, Container Toolkit and --gpus. Will not fall back to CPU.'
fi
cd "$root/data"
command -v flock >/dev/null || die 'Missing flock'
# Only one writer per model volume. Verify works with a read-only mount.
exec 9<.
flock -n 9 || die 'Model volume is busy.'
valid() {
  [[ -f $1 && $(wc -c < "$1") == "$size" ]] &&
    printf '%s  %s\n' "$sha" "$1" | sha256sum --check --status -
}
while read -r sha size name; do
  echo "SHA256: $name"
  if [[ -e $name ]]; then
    valid "$name" || die "Corrupt file: $name. Move it out of the volume and retry."
    continue
  fi
  [[ $mode != verify && ${OFFLINE:-0} == 0 ]] || die "Missing file: $name"
  part=$name.part
  if [[ ! -f $part || $(wc -c < "$part") -lt $size ]]; then
    echo "Downloading $name ($size bytes) ..."
    curl --proto '=https' --proto-redir '=https' -fsSL --retry 5 --connect-timeout 30 \
      --speed-limit 1024 --speed-time 180 -C - -o "$part" "$url/$name"
  fi
  valid "$part" || die "Invalid download: $part. Move that partial file away and retry."
  mv -- "$part" "$name"
done < "$root/models.lock"
echo 'All model files verified.'
[[ $mode == serve ]] || exit 0
export CUDA_CACHE_PATH="$PWD/.cuda-cache"
export CUDA_CACHE_MAXSIZE=1073741824
mkdir -p "$CUDA_CACHE_PATH"
export QWEN_DEVICE
QWEN_DEVICE=$(grep -E '^[[:space:]]*CUDA0:' <<<"$devices" | cut -d '(' -f1)
data=$PWD
cd /app
exec /usr/bin/python3 -I -u "$root/tune.py" "$data/$model" "$data/$projector"
