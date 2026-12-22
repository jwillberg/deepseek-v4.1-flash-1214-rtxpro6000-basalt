#!/usr/bin/env bash
# Stage a new runtime only. Conversion still uses the original pinned trees.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
version=0.10.0
bundle="$root/patches/v$version"
mkdir -p .build
work=$(mktemp -d "$root/.build/check-010.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
archive="$root/.build/$version.tar.gz"
if [[ ! -f $archive ]];then
    archive="$work/upstream.tar.gz"
    curl -fsSL --retry 3 "https://codeload.github.com/jesdga95/basalt/tar.gz/refs/tags/v$version" -o "$archive"
fi
tree="$work/source"
python3 "$bundle/prepare.py" --archive "$archive" --output "$tree"
PYTHONPYCACHEPREFIX="$work/cache" python3 -m compileall -q "$tree/serve"
mkdir "$work/.build"
# Point the existing tests at the candidate without touching the conversion or production pointer.
printf '%s\n' "$tree" >"$work/.build/runtime-source"
(
    cd "$work"
    python3 "$root/scripts/test_hot_prefill.py"
    python3 "$root/scripts/test_long_pairs.py"
)
c++ -std=c++20 -O2 -I"$tree/src" scripts/test_window.cpp -o "$work/window"
"$work/window"
c++ -std=c++20 -O2 -I"$tree/include" scripts/test_compact.cpp -o "$work/compact"
"$work/compact"
c++ -std=c++20 -O2 -I"$tree/include" -I"$tree/src" scripts/test_single_miss.cpp -o "$work/miss"
"$work/miss" 2>"$work/route.log"
grep -q 'clients=4 rounds=1 hits=80 groups=100 gpu_hit_pct=80.000 single_miss_cpu_jobs=3' "$work/route.log"
scripts/profile-check.sh "$tree"
if [[ $(uname -s) == Linux ]];then
    (cd "$bundle/tests" && bash host.sh "$tree")
fi
# Corrupt patch, wrong tarball and changed source must be rejected.
cp -R "$bundle" "$work/bad"
printf '\n' >>"$work/bad/01-runtime.patch"
if python3 "$work/bad/prepare.py" --archive "$archive" --output "$work/rejected" 2>"$work/error";then exit 1;fi
grep -q 'does not match' "$work/error"
if python3 "$bundle/prepare.py" --archive "$work/error" --output "$work/rejected" 2>"$work/hash";then exit 1;fi
grep -q 'Source archive differs' "$work/hash"
test ! -e "$work/rejected"
if python3 "$bundle/prepare.py" --archive "$archive" --output "$tree" 2>"$work/overwrite";then exit 1;fi
grep -q 'Refusing to overwrite' "$work/overwrite"
python3 "$bundle/prepare.py" --verify "$tree"
if [[ ${1:-} == --build ]];then
    docker build --platform linux/amd64 --build-arg JOBS="${JOBS:-4}" \
       -t deepseek-basalt:0.10.0-sm120-r17-source -f Dockerfile "$tree"
    for test in test_group_slots test_group_threads; do
      docker run --rm -i --network none --cpus=2 --memory=1g --cap-drop=ALL \
        -e NVIDIA_VISIBLE_DEVICES=void --entrypoint .venv/bin/python \
        deepseek-basalt:0.10.0-sm120-r17-source -B - /opt/basalt fixed <"scripts/$test.py"
    done
    docker run --rm --network none --cpus=2 --memory=1g --cap-drop=ALL \
      -e NVIDIA_VISIBLE_DEVICES=void --entrypoint .venv/bin/python \
      deepseek-basalt:0.10.0-sm120-r17-source -B -m unittest serve.tests.test_deepseek_no_calls serve.tests.test_deepseek41_dialect serve.tests.test_tool_choice serve.tests.test_hint_epoch serve.tests.test_parallel_slots \
      serve.tests.test_prompt_progress serve.tests.test_parallel_log serve.tests.test_engine_restart serve.tests.test_cache_clear \
      serve.tests.test_draft_counts serve.tests.test_thinking_budget_dialects serve.tests.test_concurrency
fi
printf '\n' >>"$tree/include/tight85.hpp"
if python3 "$bundle/prepare.py" --verify "$tree" 2>"$work/modified";then exit 1;fi
grep -q 'include/tight85.hpp' "$work/modified"
echo "Source and negative checks passed for v$version"
