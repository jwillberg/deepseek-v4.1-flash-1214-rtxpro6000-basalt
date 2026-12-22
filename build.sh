#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
scripts/runtime-source.sh
revision=$(git rev-parse --verify HEAD 2>/dev/null || echo unversioned)
docker build --platform linux/amd64 --label org.opencontainers.image.revision="$revision" --label org.opencontainers.image.version=v1.0.11 --build-arg JOBS="${JOBS:-4}" \
  -t deepseek-basalt:0.10.0-sm120-r17-source -f Dockerfile "$(cat .build/runtime-source)"
