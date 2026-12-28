# Reference runs and reproduction status

[**v1.0.12 results**](v1.0.12.md) compare the three-turn PHP workflow and cold 100K PHP requests against v1.0.11. The [paired measurements](results-v1.0.12.csv) separate prompt latency, generation and end-to-end time.

[**v1.0.11 results**](v1.0.11.md) separate first-token latency, tool output rate and end-to-end time. The [CSV](results-v1.0.11.csv) contains the six-start reference comparison. See the [release checks](https://github.com/jwillberg/deepseek-v4.1-flash-1214-rtxpro6000-basalt/releases/tag/v1.0.11) for the production build.

[**v1.0.10 results**](v1.0.10.md) compare 28, 36, 44 and 52 CPU workers with four concurrent 100K PHP prompts. The [CSV](results-v1.0.10.csv) separates the rotating trials from the fixed 28/36 and 44/52 comparison.

[**v1.0.9 results**](v1.0.9.md) compare small expert misses on the CPU and GPU under one and four concurrent requests.

[**v1.0.8 results**](v1.0.8.md) track how many requests joined a shared prefill and how many kept their prepared prefix, with a v1.0.7 control.

[**v1.0.7 results**](v1.0.7.md) cover automatic eviction, manual clear, a surviving conversation and cold 100K PHP requests with one and four clients.

[**v1.0.6 results**](v1.0.6.md) compare stock and optimized Basalt v0.10.0 with the earlier deployment. The sections below preserve the measurements for previous releases.

[v1.0.5 compact expert results](compact.md) cover one and four 100K PHP requests. The [published file](https://huggingface.co/jwillberg/DeepSeek-V4.1-Flash-1214-NVFP4-DSpark-Basalt/tree/0aa5d163a4b900d73e562f2399a97f61aad649ca) differs from the original test pack only in metadata and the corresponding header fields.

[v1.0.4 shared long-prompt results](long-pairs.md) cover rotating pairs, workspace, late cache hits and the time until actual PHP output.

[v1.0.3 long prompt results](window.md) compare one and four cold PHP requests against v1.0.2, including time to first reasoning token, completion time and PHP behavior.

See [v1.0.2 scheduling results](hot-prefill.md) for mixed cold and cached requests and the cost of pausing a 100K prefill. The original measurements below predate that change.

## Original reference deployment

The reference host ran Basalt 0.8.0 with Linux x86-64, a single NVIDIA RTX PRO 6000 Blackwell Server Edition (97,887 MiB reported), driver 595.104.02, 64 virtual CPUs and about 503 GiB of RAM visible. Other GPUs were excluded from the container. Host workloads and sampling vary. Figures below are observations from December 2026 on this host.

The final service used the custom 427,427,364,227-byte Heabsy pack with the embedded 1214 drafter, 128 draft experts, suffix drafting 3, speculation 6, 28 CPU workers, 36 CPU quota, FP8 KV, four slots, no route-tail skipping. The original binary SHA-256 was `c902a522415926617661dfcb44a3f88d526f9335a98a6e18fc84a7e42f63efaa`. That binary was assembled with CUDA 13.3 and selected object files. This project rebuilds the corresponding source changes with a clean CUDA 13.4.3 toolchain. Different compilers, runtime libraries and link ordering can affect speed and numerics.

### Prompt processing

One synthetic code retrieval run per case with the final cache changes. The first-token clock includes reasoning output. The cold engine prefill rate was **5,057.6 tokens/s**.

| Case | Input tokens | Restored prefix | Engine prefill | First token |
|---|---:|---:|---:|---:|
| Cold | 100,181 | 0 | 19.81 s | 19.92 s |
| Edited near end | 100,182 | 94,208 | 4.54 s | 4.59 s |
| Follow-up | 100,219 | 100,181 | 0.27 s | 0.35 s |

All three retrieved the requested identifier. The test did not fill four million-token prompts. Allocated context capacity does not predict full-window throughput. The included benchmark uses fresh random markers for functional testing and will produce different token counts.

### Generation

Earlier isolated runs with the same model, reasoning enabled, temperature and top-p 1.0, suffix drafting 3. Throughput includes reasoning. The concurrent figure is aggregate output divided by wall time through the last answer.

| Draft experts | PHP alone | Bash alone | Four coding requests combined |
|---|---:|---:|---:|
| 32 | 91.71 tok/s | 92.42 tok/s | 138.54 tok/s |
| 128 | 107.58 tok/s | 108.07 tok/s | 160.50 tok/s |

These were separate experiments before the last prompt-cache patch. Five of six generated programs passed the small checks at 128. Long reasoning loops were observed in the broader test series. Do not equate faster generation with better accuracy or a shorter time to a usable solution.

## Reproduction checklist

- Both tagged Basalt source archives matched the SHA-256 pins, and the 14-file patch applied to a fresh 0.8.0 tree.
- The DSpark range probe returned a GGUF header. Hugging Face reported matching LFS hashes for Mix and all 44 selected Heabsy shards. A plan with the reference metadata selected exactly those files.
- Seven synthetic cross-version converter tests passed in a fresh Python 3.12 environment. The streaming client passed a four-client, two-turn loopback fixture. Compose configuration and single-device selection were checked locally.
- A fresh Linux amd64 Docker build succeeded on the reference host with three build jobs. The rebuilt engine SHA-256 was `f615f5f879dfd46af4f0b307c32245517f6521beb2320f5e8b4d6ad03c85bd53`. The image was built without the Qwen image or the previous object files. The engine and server help commands succeeded.
- The rebuilt image opened the existing pack read-only, verified the metadata and matched the recorded payload digests in the header. This check does not rehash 398 GiB. With the mock engine, the authenticated model list returned HTTP 200 and `heabsy-local`. Real lazy startup without a visible NVIDIA driver failed at device discovery. Even lazy mode requires the NVIDIA runtime.
- The packaged full-file conversion has not yet been rerun on the complete checkpoint. The reference deployment used a staged converter. Verify payload hashes against `reference.json`.
- The clean image still needs an end-to-end GPU run with the regenerated pack. The figures above belong to the reference deployment.
