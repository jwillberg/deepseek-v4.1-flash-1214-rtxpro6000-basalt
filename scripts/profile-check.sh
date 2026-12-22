#!/usr/bin/env bash
set -euo pipefail
tree=$1
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
c++ -std=c++20 -O2 -I"$tree/include" -I"$tree/src/program/serve" scripts/test_lookup.cpp "$tree/src/spec/draft_policy.cpp" -o "$tmp/lookup"
"$tmp/lookup"
c++ -std=c++20 -O2 -I"$tree/include" scripts/test_q8_short.cpp -o "$tmp/share"
env -u BASALT_SHORT_READ_CPU "$tmp/share"
BASALT_SHORT_READ_CPU=on "$tmp/share"
BASALT_SHORT_READ_CPU=off "$tmp/share" legacy
BASALT_SHORT_READ_CPU=0 "$tmp/share" legacy
