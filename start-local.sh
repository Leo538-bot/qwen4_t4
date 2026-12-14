#!/bin/bash
# Bypass the Qwen4 downloader, vision projector and optimizer completely.
set -euo pipefail
export HOME=/tmp LD_LIBRARY_PATH="/app${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
die() { echo "Lokales Modell: $*" >&2; exit 1; }
if [[ -n ${T4_LAN_ORIGINS:-} && ! ${LLAMA_API_KEY:-} =~ ^[0-9a-f]{64}$ ]]; then
  die 'LAN ohne gültigen API-Key verweigert.'
fi
file=${LOCAL_FILE:?}
[[ $file != */* && $file != .* && ${file,,} == *.gguf ]] || die 'Ungültiger Dateiname.'
path=/opt/qwen4/data/$file
[[ -f $path && ! -L $path ]] || die 'Keine reguläre Modelldatei gefunden.'
header=$(head -c 4 -- "$path") || die 'Datei für UID 10001 nicht lesbar.'
[[ $header == GGUF ]] || die 'Kein GGUF-Header.'
[[ $CTX_SIZE =~ ^[1-9][0-9]{0,6}$ && $FIT_MIB =~ ^[0-9]{1,6}$ ]] || die 'LOCAL_CTX oder FIT_MIB ungültig.'
cd /app
devices=$(./llama-server --list-devices)
printf '%s\n' "$devices"
grep -Eq '^[[:space:]]*CUDA0:' <<<"$devices" || die 'CUDA0 fehlt. NVIDIA-Treiber und Container Toolkit prüfen.'
printf 'Lokales Modell: %s | Kontext: %s | API: local | ohne AutoOptimizer\n' "$file" "$CTX_SIZE"
exec ./llama-server --host 0.0.0.0 --port 8080 --cors-origins "${T4_LAN_ORIGINS:-localhost}" \
  --model "$path" --alias local --device CUDA0 --fit on --fit-target "$FIT_MIB" \
  --ctx-size "$CTX_SIZE" --parallel 1 --flash-attn auto --cache-ram 512 --jinja
