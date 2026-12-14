#!/bin/bash
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp "$(dirname "$0")"/../lan.sh "$tmp/"
cd "$tmp"
for ip in 0.0.0.0 127.0.0.1 8.8.8.8 172.32.0.1 10.1.1.256 192.168.01.2 '10.0.0.1:8080'; do
  if bash lan.sh "$ip" 2>/dev/null; then exit 1; fi
done
[[ ! -e compose.override.yaml && ! -e .env.lan ]]
bash lan.sh 192.168.1.20
key=$(bash lan.sh key)
[[ $key =~ ^[0-9a-f]{64}$ && $(stat -c %a .env.lan) == 600 ]]
# shellcheck disable=SC2016  # Compose, not Bash, expands PORT.
grep -qF '192.168.1.20:${PORT:-8080}:8080' compose.override.yaml
! grep -qF "$key" compose.override.yaml || exit 1
bash lan.sh 172.16.0.10
[[ $(bash lan.sh key) == "$key" ]]
bash lan.sh off
[[ ! -e compose.override.yaml ]]
echo '# custom' > compose.override.yaml
if bash lan.sh off 2>/dev/null; then exit 1; fi
[[ $(<compose.override.yaml) == '# custom' ]]
echo 'OK: LAN'
