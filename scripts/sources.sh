#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .build
fetch() {
  local v="$1" hash="$2" tarball=".build/$1.tar.gz"
  if [[ ! -f $tarball ]]; then
    curl -fLSs --retry 3 "https://codeload.github.com/jesdga95/basalt/tar.gz/refs/tags/v$v" -o "$tarball.tmp"
    mv "$tarball.tmp" "$tarball"
  fi
  python3 - "$tarball" "$hash" <<'PY'
import hashlib,sys
if hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest()!=sys.argv[2]:
    sys.exit("Unexpected Basalt archive hash: "+sys.argv[1])
PY
  if [[ ! -f ".build/basalt-$v/.ready" ]]; then
    local dir
    dir=$(mktemp -d .build/source.XXXXXXXX)
    tar -xzf "$tarball" --strip-components=1 -C "$dir"
    if [[ $v == 0.8.0 ]]; then
      patch -s -d "$dir" -p1 < patches/sm120.patch
    fi
    touch "$dir/.ready"
    test ! -e ".build/basalt-$v"
    mv "$dir" ".build/basalt-$v"
  fi
}
fetch 0.8.0 efcfdbdc8ce9bd59d93c1d3f9619c2d4af4f9621b66d009af56def74680f6799
fetch 0.7.3 7667bcef363cf2c2c462f9d059f30fdc738ac7e07ea3d7c1a7175622c74e1857

# Preserve the r6/conversion tree. Rebuild the inference tree when a runtime patch changes.
key=$(python3 -c 'from pathlib import Path; import hashlib; print(hashlib.sha256(b"".join(Path(x).read_bytes() for x in ("patches/sm120.patch","patches/cohort.patch","patches/hot-prefill.patch","patches/window.patch","patches/long-pairs.patch","patches/compact.patch"))).hexdigest()[:16])')
dest=".build/basalt-0.8.0-r11-compact-$key"
if [[ ! -f "$dest/.ready" ]]; then
  dir=$(mktemp -d .build/source.XXXXXXXX)
  tar -xzf .build/0.8.0.tar.gz --strip-components=1 -C "$dir"
  for p in sm120 cohort hot-prefill window long-pairs compact; do
    patch -s -d "$dir" -p1 < "patches/$p.patch"
  done
  touch "$dir/.ready"
  test ! -e "$dest"
  mv "$dir" "$dest"
fi
printf '%s\n' "$dest" >.build/r11-compact-source
