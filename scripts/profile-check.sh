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
c++ -std=c++20 -O2 -pthread -I"$tree/include" -I"$tree/src" scripts/test_read_policy.cpp -o "$tmp/read-policy"
BASALT_SHORT_READ_EXTENDED=1 BASALT_SHORT_READ_CPU=on "$tmp/read-policy" enabled
BASALT_SHORT_READ_EXTENDED=1 BASALT_SHORT_READ_CPU=off "$tmp/read-policy" disabled
BASALT_SHORT_READ_EXTENDED=0 BASALT_SHORT_READ_CPU=on "$tmp/read-policy" disabled
c++ -std=c++20 -O2 -pthread -I"$tree/include" -I"$tree/src" scripts/test_short_jobs.cpp -o "$tmp/short-jobs"
"$tmp/short-jobs"
