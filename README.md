# DeepSeek V4.1 Flash 1214 on one RTX PRO 6000 Blackwell

Run the Heabsy 1214 NVFP4 checkpoint with a DSpark drafter, a patched Basalt 0.8.0 engine and Docker Compose. The GPU holds the hottest experts. The CPU and system memory handle the rest. The server exposes an OpenAI-compatible text API on loopback. No Qwen image, LiteLLM or second GPU is required.

**Reference deployment** · 96 GB VRAM · 512 GiB host RAM · 4 active slots · up to 1,048,576 tokens per slot · 32 parked conversations sharing 8 GiB of RAM.

In one reference run a cold 100,181-token prompt reached **5,058 prefill tokens/s**. A follow-up reached its first token in **0.35 s**. [Measurements and limitations](docs/results.md) explain which settings and binaries were tested.

**v1.0.4** · [Dynamic shared prefill for four long requests](docs/long-pairs.md). In one four-way 100K PHP run the last stream started at 81.32 s versus 156.25 s with v1.0.3. The first stream started 4.5 s later. See [measurements and quality limits](docs/long-pairs.md#correctness).

**v1.0.3** · [16K windows while another slot generates](docs/window.md). In a four-way 100K PHP run the last stream began at 156.25 s versus 204.92 s in v1.0.2. A single cold prompt still took 19.4 s to read. See the [benchmark](bench/window_php.py) and [quality limitations](docs/window.md#correctness-and-limitations).

**v1.0.2** · [Cached follow-ups during a long prefill](docs/hot-prefill.md). A running prompt can give way at a chunk boundary, keep its slot and continue from the last completed token. The change is in scheduling. Existing Heabsy weights and the DSpark drafter are unchanged.

**v1.0.1** · [Joint short prefill, measurements and rollback](docs/checkpoint.md). Four concurrent short prompts finished in 6.38 s versus 17.36 s with ordinary admission in one controlled run.

## Requirements

| Resource | Reference and planning guidance |
|---|---|
| GPU | One NVIDIA RTX PRO 6000 Blackwell Server Edition, SM120, 96 GB. Start with the card free. Older RTX 6000 and RTX 6000 Ada cards differ. |
| Host | Linux x86-64, 64 vCPUs on the reference host. Use a high-bandwidth CPU with AVX-512, populated memory channels and a fast PCIe link. The container has a 36 CPU quota and 28 pool workers. |
| **Minimum RAM (estimated)** | **384 GiB** for a dedicated DeepSeek inference host. Untested at this capacity. See [memory checks](docs/operations.md#host-memory). |
| **Recommended RAM** | **512 GiB**. Budget separately for other models and services. |
| **Measured RAM usage** | **334.7 GiB** for the DeepSeek container at one point in time, with a 372 GiB container limit. Usage varies with workload. |
| **VRAM** | **96 GB** on a single RTX PRO 6000 Blackwell. |
| Storage | The final model alone occupies 398.1 GiB. Allow at least 450 GiB free with an existing pack, plus Docker space. For conversion, budget **1.7 TiB free** on a local filesystem, plus Docker space. |
| Software | NVIDIA driver compatible with CUDA 13, NVIDIA Container Toolkit, Docker Engine with Compose v2 or newer, Bash, curl, tar, patch, Python 3.12 and venv. The original host used driver 595.104.02. |

The RAM figures apply to inference with the prepared model. The minimum has not been validated on a 384 GiB host. The service can use one card in a multi-GPU machine by selecting its index or UUID.

## Quick start

Run from the root of this checkout. Only the commands in [Model preparation](docs/models.md) download weights. Read the upstream terms and confirm access before allocating storage.

```bash
nvidia-smi -L
free -h
df -h .
docker compose version
docker run --rm --gpus all nvidia/cuda:13.4.3-runtime-ubuntu24.04 nvidia-smi -L
./serve.sh init
./build.sh
```

1. Edit `.env` to select the host GPU. The default is GPU 0. The process sees its single assigned card as GPU 0 regardless of the host index.
2. **Prepare the model.** If the final pack already exists, set `MODEL_FILE` to its absolute path. Otherwise [download and convert the pinned sources](docs/models.md). A raw Hugging Face checkpoint cannot be mounted directly.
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
- [Joint prefill patch](patches/cohort.patch) for short prompts.
- [Long-prompt pairing patch](patches/long-pairs.patch) with a 1,536 MiB reserve and a lower-memory fallback.
- [Concurrent 16K window patch](patches/window.patch) including compact CPU input transfers.
- [Priority and pause patch](patches/hot-prefill.patch) for the four-slot profile.
- [Engine patch](patches/sm120.patch) for DSpark, prompt processing and conversation checkpoints.
- [Compose service](compose.yaml), [model preparation](docs/models.md), [reference hashes](reference.json), [44-shard manifest](shards.json) and [smoke test](bench/check.py).
- [Reproduction status](docs/results.md). Rebuilding the complete model requires additional downloads and substantial disk I/O.

## Credits and licensing

Based on [Basalt](https://github.com/jesdga95/basalt/tree/v0.8.0), including the upstream [tool-turn checkpoint fix](https://github.com/jesdga95/basalt/commit/c9dfe786c97c69e17ae86eb0cda76d53df1e0bd6). The upstream MIT notice is preserved in [patches/LICENSE](patches/LICENSE). Model weights, tokenizer data, CUDA images and dependencies retain their respective terms. No weights, credentials, inference histories or prebuilt binaries are distributed here.
