#!/usr/bin/env bash
# Stage inference independently of the converters. Never patch a cached checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
version=0.10.0
bundle=patches/v$version
mkdir -p .build
work=$(mktemp -d .build/runtime-010.XXXXXXXX)
archive=.build/$version.tar.gz
if [[ ! -f $archive ]]; then
    curl -fsSL --retry 3 "https://codeload.github.com/jesdga95/basalt/tar.gz/refs/tags/v$version" -o "$work/archive"
    archive="$work/archive"
fi
python3 "$bundle/prepare.py" --archive "$archive" --output "$work/source"
if [[ $archive == "$work/archive" ]]; then mv "$archive" ".build/$version.tar.gz"; fi
printf '%s\n' "$work/source" >"$work/current"
mv "$work/current" .build/runtime-source
