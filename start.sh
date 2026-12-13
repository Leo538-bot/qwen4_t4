#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
docker info >/dev/null
docker compose version
if [[ $# == 1 ]]; then
  docker load -i "$1"
  export IMAGE=qwen4-t4:1.1.0
  docker compose up -d --no-build --pull never
elif [[ $# == 0 ]]; then
  docker compose up -d --build
else
  echo 'Usage: bash start.sh [path-to-image.tar.gz]' >&2
  exit 2
fi
echo 'docker compose logs -f qwen4'
