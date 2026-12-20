#!/bin/bash
set -euo pipefail
D=$1
cxx=c++
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
mkdir -p "$temp"/{tests/program,src/models/deepseek41}
cp "$D/tests/program/prompt_parts_test.cpp" "$temp/tests/program/"
cp "$D/src/models/deepseek41/prefill_plan_test.cpp" "$temp/src/models/deepseek41/"
patch -F0 -d "$temp" -p1 <fixtures107.patch
"$cxx" -std=c++20 -O1 -Iinclude -Isrc -I"$D/include" -I"$D/src" "$temp"/src/models/deepseek41/prefill_plan_test.cpp -o "$temp/plan"
"$temp/plan"
"$cxx" -std=c++20 -O1 -pthread -ffunction-sections -fdata-sections -Wl,--gc-sections -Iinclude -Isrc -I"$D/include" -I"$D/src" host.cpp "$D"/src/platform/memory_available.cpp "$D"/tests/core/conversation_cache{,_slots}_test.cpp "$D"/tests/program/conv_cache_test.cpp "$temp"/tests/program/prompt_parts_test.cpp -o "$temp/host"
"$temp/host"
