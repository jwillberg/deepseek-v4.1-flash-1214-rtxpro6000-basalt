#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
scripts/sources.sh
scripts/runtime-source.sh
docker compose config -q
python3 -m compileall -q scripts bench
python3 scripts/test_client.py
python3 scripts/test_fetch.py
python3 scripts/nvfp4_bridge.py --old .build/basalt-0.7.3 --new .build/basalt-0.8.0 --test
python3 - <<'PY'
import json
from pathlib import Path
plan=json.loads(Path("shards.json").read_text())
ref=json.loads(Path("reference.json").read_text())
assert len({r["file"] for r in plan["shards"]})==44
assert plan["commit"]==ref["commit"]
assert all(len(r["sha256"])==64 and r["bytes"]>0 for r in plan["shards"])
conf=json.loads(__import__("subprocess").check_output(["docker","compose","config","--format","json"]))
service=conf["services"]["heabsy"]
assert service["ports"][0]["host_ip"]=="127.0.0.1"
assert len(service["deploy"]["resources"]["reservations"]["devices"][0]["device_ids"])==1
assert service["image"]=="deepseek-basalt:0.10.0-sm120-r18-source"
# Test the shipped defaults independently of an operator's .env and shell.
import os, subprocess
for env_file, overrides, workers, quota in [
    (os.devnull, {}, 44, 52),
    (".env.example", {}, 44, 52),
    (".env.example", {"WORKERS":"28","CPU_LIMIT":"36"}, 28, 36),
]:
    env = {k:v for k,v in os.environ.items() if k not in ("CPU_LIMIT","WORKERS","BASALT_SHORT_READ_CPU","BASALT_SHORT_READ_EXTENDED")}
    config = subprocess.check_output(
        ["docker","compose","--env-file",env_file,"-f","compose.yaml","config","--format","json"],
        env={**env, **overrides})
    candidate = json.loads(config)["services"]["heabsy"]
    args = candidate["command"]
    assert args[args.index("--pool-workers")+1] == str(workers)
    assert float(candidate["cpus"]) == quota
    assert args[args.index("--spec")+1] == "8"
    assert candidate["environment"]["BASALT_SHORT_READ_CPU"] == "on"
    assert candidate["environment"]["BASALT_SHORT_READ_EXTENDED"] == "1"
assert service["environment"]["BASALT_SINGLE_MISS_CPU"] in ("on","off")
assert str(service["environment"]["BASALT_COHORT61"]) in ("0","1")
tree = Path(Path(".build/runtime-source").read_text().strip())
for name in ["process_slots.py", "process_batch.py", "hot_prefill.py"]:
    f = tree / "serve" / "engine" / name
    compile(f.read_text(), str(f), "exec")
assert str(service["environment"]["BASALT_HOT_PREFILL"]) in ("0", "1")
assert (tree/"include/basalt/group61.hpp").is_file()
assert "/trial/" not in Path("patches/v0.10.0/05-prefill.patch").read_text()
assert str(service["environment"]["BASALT_LONG_PAIRS"]) in ("0", "1")
assert service["command"][service["command"].index("--vram-reserve-mib") + 1] == "1536"
assert str(service["environment"]["BASALT_TIGHT85"]) in ("0", "1")
assert (tree/"include/tight85.hpp").is_file()
assert "--route-tail-skip" not in service["command"]
print("Manifest and deployment checks passed")
PY
python3 scripts/test_hot_prefill.py
if command -v c++ >/dev/null 2>&1; then
    exe=$(mktemp .build/test-window.XXXXXXXX)
    trap 'rm -f "$exe"' EXIT
    c++ -std=c++20 -I"$(cat .build/runtime-source)/src" scripts/test_window.cpp -o "$exe"
    "$exe"
    c++ -std=c++20 -O2 -I"$(cat .build/runtime-source)/include" scripts/test_compact.cpp -o "$exe"
    "$exe"
    c++ -std=c++20 -O2 -I"$(cat .build/runtime-source)/include" -I"$(cat .build/runtime-source)/src" scripts/test_single_miss.cpp -o "$exe"
    "$exe"
    scripts/profile-check.sh "$(cat .build/runtime-source)"
else
    echo "Skipped the scheduler test. It needs a C++20 compiler."
fi
python3 scripts/test_long_pairs.py

# Use the freshly built image to exercise the parser and the three HTTP APIs.
if [[ ${1:-} == --image ]]; then
    docker run --rm --network none --cpus=2 --memory=1g --cap-drop=ALL \
        -e NVIDIA_VISIBLE_DEVICES=void --entrypoint .venv/bin/python \
        deepseek-basalt:0.10.0-sm120-r18-source -B -m unittest serve.tests.test_deepseek_no_calls \
        serve.tests.test_deepseek41_dialect serve.tests.test_tool_choice
fi
