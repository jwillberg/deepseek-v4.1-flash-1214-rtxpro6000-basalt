# Operations

The [v1.0.6 trial](v1.0.6.md) peaked at 310.6 GiB with the [compact cache](compact.md). Check the engine log for `NVFP4 cache both tiers`. If the placement fails, stop the service and check available RAM, AVX-512 support and the model digests before switching layouts.

## Host memory

The recommended host has **512 GiB RAM** and one GPU with **96 GB VRAM**. The estimated **384 GiB minimum** assumes a dedicated inference host. We have not tested that capacity. The DeepSeek container used **334.7 GiB** in one observation, including 230.6 GiB for experts and 97.3 GiB for Engram. This measurement excludes the host OS and other services. Peak use can be higher.

On a 384 GiB host the default 372 GiB container limit leaves little room for the OS if the container reaches its limit. Check `free -h` and `./serve.sh plan` before launch. Confirm zero disk experts, then monitor `docker stats` and swap during concurrent long prompts. If memory pressure appears, stop the test and reassess placement before using this configuration in production.

## Launch and placement

Use the same Linux account for initialization, planning and serving. The wrapper maps the calling UID/GID into the service for key access and writable cache files. Check that the model file is readable. Keep your key private, use a dedicated service account and avoid changing the bind address. An existing model path must refer to a complete pack, not a sparse planning file.

The Compose file assigns one host GPU and publishes only 127.0.0.1. In a separate proxy container, loopback means the proxy itself. For a containerized proxy, join both services to a private Docker network, use the service DNS name and keep API authentication on. The example uses no external network names or host-specific GPU identifiers.

```bash
./serve.sh plan
./serve.sh start
./serve.sh status
docker compose exec heabsy nvidia-smi
./serve.sh logs
```

The plan opens a CUDA context. Run it with the target card free before starting the service. When bringing a new image online, first record the old image ID and keep its pack and configuration. Stopping loses active requests and warm conversations. Drain traffic before restarting.

## What changes performance

- **Prefill.** A solo request can use chunks up to 32,768 tokens. The actual chunk size depends on memory and concurrent work. Larger chunks reduce how often offloaded expert weights must be fetched. This does not turn every operation into native FP4 math.
- **Caching.** Eligible single-card reads save lightweight checkpoints at completed 32K boundaries and near the end. A new request must have the same token prefix and enough remaining rows to rebuild upper-layer state. Otherwise the engine uses an earlier eligible checkpoint or rereads the prompt. Changing system text, tool schemas or old messages can reduce reuse.
- **Memory.** The 8,192 MiB parked-conversation budget is shared across up to 32 entries. A 32,768 MiB free-memory floor can prevent saving another entry. The disk conversation tier is off. Engine logs can still be written under `.build/cache`. Protect them like other local operational data.
- **Generation.** The patch specializes the DSpark bias calculation for one to four slots. The target model validates proposals. The 128 draft experts belong to the drafter. They are separate from the target model's 384 routed experts per layer.
- **CPU.** The worker pool may spin while waiting. Compare token latency and cgroup throttling before increasing the worker count. Change one parameter at a time and repeat the same workload.

## Troubleshooting

| Symptom | Check |
|---|---|
| GPU unavailable | Driver, Container Toolkit and selected host GPU. Check the device list inside a CUDA runtime container. |
| Model fails to load | Inspect the first error in Compose logs, check the exact file path, permissions, model hashes and RAM limit. |
| Host memory pressure or disk experts | Free host memory first. Review the placement plan and reduce concurrency or context if needed. Never assume that the host's entire RAM is available in the container. |
| HTTP 401 | Read the key from the local key file. Recreating the file requires restarting the service to renew the bind mount. |
| Slow follow-ups | Compare server prefill counts and restored tokens. Keep the beginning of the prompt stable and test a second turn within the same process. |
| Failed build | Confirm x86-64, free Docker storage and network access to NVIDIA, Ubuntu, GitHub and Python packages. Try `JOBS=2 ./build.sh` for lower build memory use. |

## Refresh the original v1.0.6 build

The original v1.0.6 commit was `04320e33fe9f93a34cba89de3df1bf374daf312b`. The updated tag includes the [draft counter fix](v1.0.6.md#draft-counter-correction) at `ae06bd7626a3e236ec6b02bc5341adfffa14735f`. A stale local tag may still select the original build. Both builds can upgrade directly to v1.0.8 with the same model.

## Upgrade from v1.0.5

Use the [v1.0.8 upgrade procedure](#upgrade-to-v108). Keep your v1.0.5 image and record its exact checkout for rollback.

## Upgrade to v1.0.12

Keep the existing model, secrets and CPU overrides. Record the current revision, image ID, startup arguments and local settings before changing anything. Use a clean checkout and keep the previous image for recovery. Existing active turns must finish before the restart. In-memory conversation state is lost.

```bash
git status --short
git rev-parse HEAD
docker compose images heabsy
git fetch --no-tags origin refs/tags/v1.0.12
git switch --detach FETCH_HEAD
scripts/check-v010.sh
./build.sh
docker compose config -q
```

The local build tag is `deepseek-basalt:0.10.0-sm120-r18-source`. Keep the existing Heabsy pack and DSpark. The reference profile still uses `--spec 8`, `--suffix-draft 3`, FP8 KV, four slots, 44 workers and 52 vCPUs. Custom Compose files should enable `BASALT_SHORT_READ_CPU=on` and `BASALT_SHORT_READ_EXTENDED=1` for the measured profile.

After draining requests, run `./serve.sh start` and `./serve.sh status`. Check the first token on a fresh prompt, a cached continuation, a PHP copy and a tool call. Watch memory pressure, restarts and last-client latency with four concurrent requests. See [measurements](v1.0.12.md).

On another CPU, compare with `BASALT_SHORT_READ_EXTENDED=0` to restore the previous eight-row limit. This setting leaves the medium-size transfer rule and visible PHP lookup enabled. Set `--spec 6` to disable both tool and visible PHP window extensions. Recreate the service to apply changes.

### Roll back from v1.0.12

Drain requests. Restore the saved v1.0.11 Compose settings and its `r17-source` image. Both versions use `--spec 8`. Remove any custom v1.0.12-only overrides from your local configuration.

```bash
git fetch --no-tags origin refs/tags/v1.0.11
git switch --detach FETCH_HEAD
docker compose config -q
./serve.sh start
./serve.sh status
```

Check a known response before resuming traffic.

## Upgrade to v1.0.11

Keep the existing model, secrets and CPU overrides. Record the current revision, image ID, startup arguments and local settings before changing anything. Use a clean checkout and keep the previous image for recovery. Existing active turns must finish before the restart. In-memory conversation state is lost.

```bash
git status --short
git rev-parse HEAD
docker compose images heabsy
git fetch --no-tags origin refs/tags/v1.0.11
git switch --detach FETCH_HEAD
scripts/check-v010.sh
./build.sh
docker compose config -q
```

The local image is `deepseek-basalt:0.10.0-sm120-r17-source`. Confirm the selected GPU, key and model paths. Custom Compose files need `--spec 8` for the tool-copy extension and its extra confidence updates. The previous `--spec 6` disables both. Keep `--suffix-draft 3`, four slots, FP8 KV and the same CPU settings during comparisons. The reference profile has 44 workers and a 52-vCPU quota. For other CPUs, measure cached follow-ups with `BASALT_SHORT_READ_CPU=on` and `off` using the same traffic. The switch only changes the short-read CPU assignment rule.

After draining requests, run `./serve.sh start` and `./serve.sh status`. Check health, a short answer, a cached follow-up and a known tool call before reopening traffic. Check that callers handle an empty completion when tools are explicitly disabled. Monitor restarts, errors and memory pressure, especially during concurrent additions. See [measurements](v1.0.11.md).

### Roll back from v1.0.11

Drain the service and restore the old configuration and image together. **Return to `--spec 6` on v1.0.10.** Its eight-row setting would widen ordinary requests too. The following assumes the previous local `r16-source` image is still available and the configuration is in Git.

```bash
git switch --detach 48295c1671f14fee8bf38989360598f8ee72d33e
docker compose config -q
./serve.sh start
./serve.sh status
```

Verify a known response and the worker, slot and window settings before resuming traffic.

## Upgrade to v1.0.10

Keep the existing model, secrets, cache directory and `.env`. Record the current revision, image ID, `WORKERS` and `CPU_LIMIT` for rollback. Use a clean checkout and keep the previous image locally.

```bash
git status --short
git rev-parse HEAD
docker compose images heabsy
git fetch --no-tags origin refs/tags/v1.0.10
git switch --detach FETCH_HEAD
bash scripts/check-v010.sh
./build.sh
```

The build produces `deepseek-basalt:0.10.0-sm120-r16-source`. Compose reads existing overrides first. For the tested 64-vCPU host, edit the two entries in `.env` or remove both to inherit the new defaults. Check for exported shell overrides too.

```dotenv
WORKERS=44
CPU_LIMIT=52
```

The worker count is fixed for the process at all client counts. The quota caps total CPU time across the service. It does not reserve 52 cores. On a smaller or shared host, consider keeping 28/36. Check CPU use, throttling and latency for other workloads. See the [four-client comparison](v1.0.10.md).

Check the resolved GPU, model path, quota and `--pool-workers` with `docker compose config`. Drain active requests before switching. Recreating the service clears in-memory conversation state.

```bash
docker compose config -q
./serve.sh start
./serve.sh status
docker compose logs --tail 200 heabsy | grep -E 'CPU pool|single_miss_cpu|decode_routes'
```

Verify a known prompt and cached follow-up. Check that parallel requests produce separate budget, read and completion lines.

### Roll back from v1.0.10

To keep the logging fix with the previous CPU settings, set `WORKERS=28` and `CPU_LIMIT=36` and recreate the service after draining it. For a full rollback, restore the original settings and switch to the recorded revision with its matching local image. For v1.0.9 the image suffix is `r15-source`.

```bash
git switch --detach 5254f2ebb16e26514d0651ab11f12ea315f00e00
./serve.sh start
./serve.sh status
```

## Upgrade to v1.0.9

Use a clean checkout. Record the current revision and image ID and keep that image locally. Preserve the existing model, `.env`, key and cache directory. Build before draining traffic.

```bash
git status --short
git rev-parse HEAD
docker compose images heabsy
git fetch --no-tags origin refs/tags/v1.0.9
git switch --detach FETCH_HEAD
bash scripts/check-v010.sh
./build.sh
docker compose config -q
```

Verify the selected GPU and resource limits before switching. The runtime image is `deepseek-basalt:0.10.0-sm120-r15-source`. After the last request finishes, run the following in the same project. Recreating the service loses in-memory conversation state.

```bash
./serve.sh start
./serve.sh status
docker compose logs --tail 200 heabsy | grep -E 'single_miss_cpu|decode_routes'
```

Check a known prompt and a cached follow-up. Read the [counters and limits](v1.0.9.md#monitoring). To turn off only this policy, set `BASALT_SINGLE_MISS_CPU=off` in `.env`, drain traffic and run `./serve.sh start`. Check for `single_miss_cpu=off` in the startup log. Remove the override or set `on` to enable it again.

### Roll back from v1.0.9

For a complete rollback to v1.0.8, drain traffic and confirm the local `r14-source` image is still available. Keep the same deployment directory and account. Use the revision you recorded if upgrading from a different version.

```bash
git switch --detach 4d37c18d7969592528a38b678d0b276234eb0a72
./serve.sh start
./serve.sh status
```

## Upgrade to v1.0.8

Start in a clean checkout. Record the current image ID, keep the old image, and retain your existing `.env`, key, model and cache directory. These commands assume the standard Compose project in this checkout. Finish active requests before switching. A restart loses in-memory conversation state.

```bash
git status --short
git rev-parse HEAD
docker compose images heabsy
git fetch --no-tags origin refs/tags/v1.0.8
git switch --detach FETCH_HEAD
./build.sh
./serve.sh stop
./serve.sh header
./serve.sh plan
./serve.sh start
./serve.sh status
python3 bench/check.py --parallel 4 --rows 500
```

The build uses `deepseek-basalt:0.10.0-sm120-r14-source`. Check that the selected GPU, context and placements match the plan before starting. Confirm normal responses and cache hits on the second turn. The runtime and model conversion use separate source trees. For a future upstream release, follow the [patch review procedure](../patches/v0.10.0/README.md).

### Roll back from v1.0.8

Drain traffic first. Use the same deployment directory, account and retained image. This example returns to v1.0.7 (`r13-source`). If you upgraded from another build, use the exact commit you recorded before the upgrade.

```bash
./serve.sh stop
git switch --detach 52196e16405135a1a004ad7e6f09a454f4c1946a
./serve.sh start
./serve.sh status
python3 bench/check.py --parallel 4 --rows 500
```

## Upgrade to v1.0.7

Start in a clean checkout. Record the current image ID, keep the old image, and retain your existing `.env`, key, model and cache directory. These commands assume the standard Compose project in this checkout. Finish active requests before switching. A restart loses in-memory conversation state.

```bash
git status --short
git rev-parse HEAD
docker compose images heabsy
git fetch --no-tags origin refs/tags/v1.0.7
git switch --detach FETCH_HEAD
./build.sh
./serve.sh stop
./serve.sh header
./serve.sh plan
./serve.sh start
./serve.sh status
python3 bench/check.py --parallel 4
```

The build uses `deepseek-basalt:0.10.0-sm120-r13-source`. Check that the selected GPU, context and placements match the plan before starting. Confirm normal responses and cache hits on the second turn. The runtime and model conversion use separate source trees. For a future upstream release, follow the [patch review procedure](../patches/v0.10.0/README.md).

### Roll back

Drain traffic first. Use the same deployment directory, account and retained image. This example returns to the corrected v1.0.6 build (`r12.1-source`). If you upgraded from another build, use the exact commit you recorded before the upgrade.

```bash
./serve.sh stop
git switch --detach ae06bd7626a3e236ec6b02bc5341adfffa14735f
./serve.sh start
./serve.sh status
python3 bench/check.py --parallel 4
```
