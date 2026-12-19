#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
scripts/sources.sh
docker build --platform linux/amd64 --build-arg JOBS="${JOBS:-4}" \
  -t deepseek-basalt:0.8.0-sm120-r11-compact-source -f Dockerfile "$(cat .build/r11-compact-source)"
