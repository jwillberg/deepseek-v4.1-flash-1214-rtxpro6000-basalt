#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
scripts/runtime-source.sh
docker build --platform linux/amd64 --build-arg JOBS="${JOBS:-4}" \
  -t deepseek-basalt:0.10.0-sm120-r12.1-source -f Dockerfile "$(cat .build/runtime-source)"
