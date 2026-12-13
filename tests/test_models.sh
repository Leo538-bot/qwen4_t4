#!/bin/bash
# Test the menu in an isolated folder. No Docker daemon or model download.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp "$(dirname "$0")/../modell.sh" "$tmp/"
cd "$tmp"
export PATH="$tmp:$PATH"
cat > docker <<'DOCKER'
#!/bin/bash
set -eu
case "$*" in
  'compose -f compose.yaml -f compose.local.yaml up -d --no-build --pull never qwen4')
    printf '%s\n' "$LOCAL_FILE" > active ;;
  'compose -f compose.yaml up -d --no-build --pull never qwen4') echo qwen4 > active ;;
  'compose -f compose.yaml ps -aq qwen4')
    [[ ! -e unavailable ]] || exit 1
    if [[ -f active ]]; then echo test-id; fi ;;
  'inspect --format '*t4.local.filename*' test-id') cat active ;;
  'compose -f compose.yaml rm -s -f qwen4') rm -f active ;;
  *) exit 99 ;;
esac
DOCKER
chmod +x docker
fail() { if "$@"; then echo 'Unexpected success' >&2; exit 1; fi; }
m() { bash modell.sh "$@"; }
name="Ein Test \$5.gguf"
printf 'GGUFtest' > "$name"
printf 'error' > bad.gguf
printf 'GGUF' > mmproj-test.gguf
printf 'GGUF' > test-00001-of-00002.gguf
m liste
printf '+\n%s\n' "$name" | m
cmp "$name" "models/$name"
fail m add "$name"
fail m add bad.gguf
fail m add mmproj-test.gguf
fail m add test-00001-of-00002.gguf
ln -s ../bad.gguf models/link.gguf
fail m start link.gguf
fail m start "../$name"
fail m remove "../$name" <<< JA
fail m <<< 999
m <<< 1
[[ $(<active) == "$name" ]]
fail m remove "$name" <<< JA
m qwen4
[[ $(<active) == qwen4 ]]
touch unavailable
fail m remove "$name" <<< JA
rm unavailable
m remove "$name" <<< nein
[[ -f models/$name ]]
m start "$name"
m stop
[[ ! -e active ]]
printf '%s\n' - 1 JA | m
[[ ! -e models/$name && -e $name ]]
echo 'OK: local model menu'
