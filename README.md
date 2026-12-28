# DeepSeek V4.1 Flash 1214 on a single NVIDIA RTX PRO 6000 Blackwell GPU

Run DeepSeek locally on **one 96 GB GPU** with [Basalt v0.10.0](https://github.com/jesdga95/basalt/releases/tag/v0.10.0), DSpark speculative decoding and Docker Compose. This repository provides the patches, verified model download, launch configuration and benchmarks for an OpenAI-compatible text API.

**All 15,360 routed experts retain their Heabsy NVFP4 weights.** The [lossless expert cache](docs/compact.md) packs duplicate scale data more efficiently. All 15,360 experts passed a byte-for-byte round trip. We keep all six routes per token at full expert width, without pruning or further quantization. This guarantee covers the routed expert weights. [Other model components use different formats](docs/models.md#full-preparation-on-linux), and generated answers can vary.

**How a 398 GiB model runs on one card.** Basalt keeps frequently used experts in VRAM and adapts their placement as requests change. The CPU computes missing experts from system RAM in parallel with the GPU, or transfers their weights over PCIe. The service runs on loopback without a second GPU or a separate API gateway.

**[Single-GPU benchmarks](docs/v1.0.12.md)** · On a 96 GB RTX PRO 6000 Blackwell at 400 W, the v1.0.12 candidate cut median time for a three-turn PHP workflow from **21.05 to 17.86 seconds**. On single-client cold 100K PHP prompts, the first token arrived **0.50 seconds sooner**. Generation with thinking enabled was similar at 134.9 vs 133.8 tokens/s.

**Reference deployment** · 96 GB VRAM · 512 GiB host RAM · 4 active slots · up to 1,048,576 tokens per slot · 32 parked conversations sharing 8 GiB of RAM.

**[v1.0.12](https://github.com/jwillberg/deepseek-v4.1-flash-1214-rtxpro6000-basalt/releases/tag/v1.0.12)** improves prefill scheduling for medium prompts and short continuations. It also extends verified text lookup when copying visible PHP code. The three-turn test read a reference, copied 120 settings and changed one port. All four paired runs finished sooner. Four concurrent 100K requests showed no consistent gain. [Measurements and limits](docs/v1.0.12.md) · [CSV](docs/results-v1.0.12.csv)

Use **`--spec 8`** with this release. Ordinary verification stays at six rows or fewer. Eligible tool copies and visible PHP copies can use eight after a match of at least 64 tokens. The CPU timing rule assumes 44 workers and a 52-vCPU quota. Set `BASALT_SHORT_READ_EXTENDED=0` for the previous eight-row CPU ceiling. Set `BASALT_SHORT_READ_CPU=off` to disable both cost-based CPU policies. Explicit `tool_choice: none` suppresses DSML calls and can return an empty answer if the model only attempted a call.

**Running v1.0.5 through v1.0.11?** [Upgrade the runtime and keep the same model](docs/operations.md#upgrade-to-v1012). [New installations](#quick-start) can use the [ready-to-run model with DSpark](https://huggingface.co/jwillberg/DeepSeek-V4.1-Flash-1214-NVFP4-DSpark-Basalt/tree/0aa5d163a4b900d73e562f2399a97f61aad649ca). The source build verifies the pinned upstream archive and all sixteen patches before compiling.

<details>
<summary>Earlier releases</summary>

**[v1.0.11](https://github.com/jwillberg/deepseek-v4.1-flash-1214-rtxpro6000-basalt/releases/tag/v1.0.11)** speeds up short additions to long cached conversations and long copies inside tool calls. On the reference host the first token arrived **31–47% sooner** for 368–2,048 new tokens. A 300-line tool copy took **10.79 s instead of 12.87 s** including thinking. Ordinary single-client PHP generation showed no clear improvement. [Results and limits](docs/v1.0.11.md) · [CSV](docs/results-v1.0.11.csv)

**[v1.0.10](https://github.com/jwillberg/deepseek-v4.1-flash-1214-rtxpro6000-basalt/releases/tag/v1.0.10)** defaults to **44 CPU workers and a 52-vCPU quota** for four concurrent clients on the 64-vCPU reference host. Concurrent request logs now keep each message on its own line. The model, DSpark and expert routing policy are unchanged.

In one fixed-settings comparison with four 100K PHP prompts and thinking enabled, combined generation rose from **179.1 to 198.2 tokens/s** while all four clients were generating. Matching the mix of verification row counts put the gain at **4.0%**. The second batch produced longer answers and finished 1.85 seconds later. CPU time per output token rose about 40%. Both batches passed 36/36 core and 15/20 extra checks. [Measurements and limitations](docs/v1.0.10.md) · [Results CSV](docs/results-v1.0.10.csv).

Existing `.env` files keep their settings. To adopt the new profile, set `WORKERS=44` and `CPU_LIMIT=52` before recreating the service. For less CPU demand, keep `WORKERS=28` and `CPU_LIMIT=36`.

**[v1.0.9](https://github.com/jwillberg/deepseek-v4.1-flash-1214-rtxpro6000-basalt/releases/tag/v1.0.9)** can compute a small missing expert on the CPU while the GPU processes the rest of the layer. With one 100K PHP request and thinking enabled, mean generation rose from **121.9 to 132.4 tokens/s** in three paired trials with 28 CPU workers and a 36-vCPU quota. Four concurrent clients showed no consistent gain. Both arms passed 270/270 core checks. Extra checks dropped from 115/150 to 110/150. [Timing, quality and limits](docs/v1.0.9.md) · [Per-pair data](docs/results-v1.0.9.csv).

Set `BASALT_SINGLE_MISS_CPU=off` and recreate the container to restore the previous routing policy. The existing model pack works unchanged.

**[v1.0.8](https://github.com/jwillberg/deepseek-v4.1-flash-1214-rtxpro6000-basalt/releases/tag/v1.0.8)** keeps a prepared prompt in its assigned slot until its request starts. Previously, a competing request could take the slot and force the server to read the same input again. The [GPU comparison](docs/v1.0.8.md) showed six short groups on each build. The new scheduler kept **12/12 prepared prefixes**, up from 10/12. The two affected batches started streaming to all clients about **2.35 s earlier**. Grouping can still be deferred when the slot or KV queue is backed up.

One cold 100K PHP prompt took **16.47 s** to read. Four concurrent clients received their first reasoning tokens in **16.5–76.5 s** and produced **180.8 tokens/s combined** while all four were generating. The five programs passed 45/45 core checks and 20/25 extra checks. All five missed the standalone NUL case. These are measurements from one run with thinking enabled. The fix targets redundant input work. [Results and limitations](docs/v1.0.8.md#cold-php-workload).

**[v1.0.7](https://github.com/jwillberg/deepseek-v4.1-flash-1214-rtxpro6000-basalt/releases/tag/v1.0.7)** fixes stale queue priority after a conversation cache clear or automatic eviction. The scheduler drops old estimates. Conversations still in the cache can reuse their actual prefix. In the [GPU test](docs/v1.0.7.md), an evicted prompt reused zero tokens and a surviving prompt reused 11,824 of 11,825 tokens. Its first output arrived in 22 ms.

A cold 100K PHP prompt took **16.53 s** to read and generated at **115.6 tokens/s**. Four concurrent clients started receiving reasoning after **16.5–76.3 s** and generated **181.8 tokens/s combined** during the measured overlap. All five programs passed the core tests (45/45). Each missed one additional case involving an input line containing only a NUL byte (20/25). This is one run with thinking enabled and no fixed seed. [Measurements and limits](docs/v1.0.7.md#cold-php-workload).

**[v1.0.6](https://github.com/jwillberg/deepseek-v4.1-flash-1214-rtxpro6000-basalt/releases/tag/v1.0.6)** brings lightweight prompt checkpoints and a faster DSpark proposal lookup to the single-GPU runtime. A cold 100K PHP prompt took **16.45 s** to read (6,084 tokens/s), down from 19.06 s on v1.0.5. Generation reached **110.2 tokens/s** alone and **176.1 tokens/s combined** while all four clients were generating.

The five generated PHP programs passed 45/45 core checks and 17/25 additional checks. All eight failures involved NUL handling in the generated code. [Results and limitations](docs/v1.0.6.md) include stock v0.10.0, response lengths and cache reuse after edits.

**v1.0.6 reporting fix.** The updated [source](patches/v0.10.0/06-draft-metrics.patch) counts drafts across internal continuations. Four-request acceptance was **88.07%** (previously reported as 90.93%). The measured throughput is unchanged. [Three repeat trials](docs/v1.0.6.md#repeat-trials) returned 15/15 answers and passed 135/135 core checks. [Refresh an existing v1.0.6 build](docs/operations.md#refresh-the-original-v106-build) to get the corrected counters.

**v1.0.5** · [Download the ready-to-run Basalt model](https://huggingface.co/jwillberg/DeepSeek-V4.1-Flash-1214-NVFP4-DSpark-Basalt/tree/0aa5d163a4b900d73e562f2399a97f61aad649ca) with DSpark. Skip local conversion using [the verified downloader](docs/models.md#download-the-prebuilt-pack). The [compact expert cache](docs/compact.md) fits 102 decode experts per layer on the reference card, up from 93. All 15,360 experts passed a byte-for-byte round trip. Throughput was similar in our 100K PHP sample.

**v1.0.4** · [Dynamic shared prefill for four long requests](docs/long-pairs.md). In one four-way 100K PHP run the last stream started at 81.32 s versus 156.25 s with v1.0.3. The first stream started 4.5 s later. See [measurements and quality limits](docs/long-pairs.md#correctness).

**v1.0.3** · [16K windows while another slot generates](docs/window.md). In a four-way 100K PHP run the last stream began at 156.25 s versus 204.92 s in v1.0.2. A single cold prompt still took 19.4 s to read. See the [benchmark](bench/window_php.py) and [quality limitations](docs/window.md#correctness-and-limitations).

**v1.0.2** · [Cached follow-ups during a long prefill](docs/hot-prefill.md). A running prompt can give way at a chunk boundary, keep its slot and continue from the last completed token. The change is in scheduling. Existing Heabsy weights and the DSpark drafter are unchanged.

**v1.0.1** · [Joint short prefill, measurements and rollback](docs/checkpoint.md). Four concurrent short prompts finished in 6.38 s versus 17.36 s with ordinary admission in one controlled run.

</details>

## Requirements

| Resource | Reference and planning guidance |
|---|---|
| GPU | One NVIDIA RTX PRO 6000 Blackwell Server Edition, SM120, 96 GB. Start with the card free. Older RTX 6000 and RTX 6000 Ada cards differ. |
| Host | Linux x86-64, 64 vCPUs on the reference host. Use a high-bandwidth CPU with AVX-512, populated memory channels and a fast PCIe link. Defaults are 44 workers and a 52-vCPU quota. Adjust both to fit the host. |
| **Minimum RAM (estimated)** | **384 GiB** for a dedicated DeepSeek inference host. Untested at this capacity. See [memory checks](docs/operations.md#host-memory). |
| **Recommended RAM** | **512 GiB**. Budget separately for other models and services. |
| **Measured RAM usage** | **310.5 GiB** container peak in the v1.0.8 trial, 309.2 GiB in v1.0.7. The earlier reference used 334.7 GiB in one observation. The container limit remains 372 GiB. Usage varies with workload. |
| **VRAM** | **96 GB** on a single RTX PRO 6000 Blackwell. |
| Storage | The final model alone occupies 398.1 GiB. Allow at least 450 GiB free for the prebuilt download, plus Docker and caches. For conversion, budget **1.7 TiB free** on a local filesystem, plus Docker space. |
| Software | NVIDIA driver compatible with CUDA 13, NVIDIA Container Toolkit, Docker Engine with Compose v2 or newer, Bash, curl, tar, patch, Python 3.12 and venv. The original host used driver 595.104.02. |

The RAM figures apply to inference with the prepared model. The minimum has not been validated on a 384 GiB host. The service can use one card in a multi-GPU machine by selecting its index or UUID.

## Quick start

Run from the root of this checkout. Read the [model license](https://huggingface.co/jwillberg/DeepSeek-V4.1-Flash-1214-NVFP4-DSpark-Basalt/blob/0aa5d163a4b900d73e562f2399a97f61aad649ca/LICENSE.md) before downloading. The [prebuilt pack](docs/models.md#download-the-prebuilt-pack) requires about 398.1 GiB plus staging and cache space. The image is built locally.

```bash
nvidia-smi -L
free -h
df -h .
docker compose version
# Choose the free host card, then set the same GPU_ID in .env.
GPU_ID=0
docker run --rm --gpus "device=$GPU_ID" nvidia/cuda:13.4.3-runtime-ubuntu24.04 nvidia-smi -L
./serve.sh init
./build.sh
```

1. Edit `.env` to select the host GPU. The default is GPU 0. The process sees its single assigned card as GPU 0 regardless of the host index.
2. **Prepare the model.** For an existing verified pack, set `MODEL_FILE` to its absolute path. For a fresh install, download the pinned pack with the following commands. [Source conversion](docs/models.md#full-preparation-on-linux) is optional.

   ```bash
   python3.12 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   .venv/bin/python scripts/fetch_pack.py
   ```

3. Review the memory plan before starting the server. Confirm that the GPU has space, DSpark is present and the disk expert count is zero. Keep the service stopped if the plan shows spills.

```bash
./serve.sh header
./serve.sh plan
./serve.sh start
./serve.sh status
curl -fsS http://127.0.0.1:8011/health
python3 bench/check.py
```

The first start reads hundreds of GiB. The health endpoint can return HTTP 503 while loading. In another terminal, use `./serve.sh logs`. Stop with `./serve.sh stop`. The stop command removes the Compose container and its network. It keeps the model and local key.

## Use

Point a local OpenAI-compatible client at `http://127.0.0.1:8011/v1`. Select `heabsy-local` and use the contents of `secrets/api-key` as a bearer token. The init command creates a random key once. Keep the key and model outside version control.

```bash
python3 bench/check.py --parallel 4
python3 bench/check.py --rows 10000
```

The second command sends a synthetic prefix and a follow-up. It measures streaming time to first reasoning or answer content. Check the server logs for actual token counts and cache hits. Adjust `--port` if you changed the port. [Operations and troubleshooting](docs/operations.md) cover memory, access, tuning and verification.

## What's included

- [Build](build.sh) and [Dockerfile](Dockerfile) for an independent Linux amd64 image. Only the prepared Basalt source directory enters the build context.
- [Versioned inference patch set and upgrade instructions](patches/v0.10.0/README.md) with a [manifest](patches/v0.10.0/manifest.json) and [offline checks](scripts/check-v010.sh).
- [Checkpoint and session handling](patches/v0.10.0/01-runtime.patch), [four-slot scheduling](patches/v0.10.0/02-scheduler.patch) and [DSpark sampling](patches/v0.10.0/03-dspark.patch).
- [Reversible NVFP4 expert layout](patches/v0.10.0/04-compact.patch) with AVX-512, CUDA decode and MMQ prefill readers. Set `BASALT_TIGHT85=0` in `.env` to disable it.
- [Long prompt processing](patches/v0.10.0/05-prefill.patch) with intermediate checkpoints, 16K pairing and a lower-memory fallback.
- [Draft accounting](patches/v0.10.0/06-draft-metrics.patch) and [cache eviction handling](patches/v0.10.0/07-cache-hints.patch).
- [Prepared slot reservations](patches/v0.10.0/08-group-slots.patch) and [concurrent admission tests](scripts/test_group_threads.py).
- [Small expert misses on the CPU](patches/v0.10.0/09-single-miss-cpu.patch) and [concurrent request logging](patches/v0.10.0/10-request-log.patch).
- [Tool lookup and confidence](patches/v0.10.0/11-tool-lookup.patch), [short reads](patches/v0.10.0/12-short-reads.patch), [Q8 dispatch and exact BF16 router storage](patches/v0.10.0/13-q8-router.patch) and [explicit tool suppression](patches/v0.10.0/14-tool-choice.patch).
- [Bounded prefill scheduling](patches/v0.10.0/15-bounded-reads.patch) and [visible PHP text lookup](patches/v0.10.0/16-php-lookup.patch).
- [Compose service](compose.yaml), [model preparation](docs/models.md), [reference hashes](reference.json), [44-shard manifest](shards.json) and [smoke test](bench/check.py).
- [Reproduction status](docs/results.md). Rebuilding the complete model requires additional downloads and substantial disk I/O.

## Credits and licensing

Based on [Basalt](https://github.com/jesdga95/basalt/tree/v0.10.0), including the upstream [tool-turn checkpoint fix](https://github.com/jesdga95/basalt/commit/c9dfe786c97c69e17ae86eb0cda76d53df1e0bd6). The upstream MIT notice is preserved in [patches/LICENSE](patches/LICENSE). Model weights, tokenizer data, CUDA images and dependencies retain their respective terms. No weights, credentials, inference histories or prebuilt binaries are distributed here.
