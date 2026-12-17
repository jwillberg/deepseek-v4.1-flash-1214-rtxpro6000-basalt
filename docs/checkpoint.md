# v1.0.1 · r7 short prefill checkpoint

The image enables joint prefill when two to four eligible cold text requests arrive together on an otherwise idle four-slot server. Each request keeps its own attention, positions, Engram history and DSpark window. The engine groups rows using the same expert in a layer and overlaps the existing CPU and GPU paths. Expert selection, weights and generation settings stay unchanged. Different batch shapes can change floating-point rounding.

## When it runs

Eligible prompts contain 320–8,192 tokens each. The combined prefix must contain 2,049–8,192 tokens. The scheduler collects work for up to 35 ms, which can add latency to a single request. Cache hits, pinned sessions, media and long prompts use the ordinary path. Busy slots and memory availability can prevent grouping. Check the engine log for `GROUP61 done` and measure first response events at the client.

## Reference measurements

One RTX PRO 6000 Blackwell, 96 GB, Heabsy 1214 NVFP4, 128 draft experts, thinking enabled. Four distinct text prompts (1,447 / 1,538 / 1,601 / 1,732 tokens) each required three markers in order. A follow-up reversed the order. The comparison used the same server process after warm-up, temperature zero, no output cap and cold prefixes. TTFT is the first visible reasoning or text delta timed from the earliest request start.

| Mode | First TTFT | Last TTFT | All finished |
|---|---:|---:|---:|
| Ordinary admission | 4.20 s | 16.04 s | 17.36 s |
| Joint prefill with CPU assistance | 4.74 s | 4.82 s | 6.38 s |

The first response started 0.54 s later. The whole batch finished 63% sooner. All eight initial and follow-up checks passed on the reference deployment. This is a small workload, with no general quality or tail-latency guarantee. At 100,182 tokens the original path reached 5,127 prompt tokens/s for one request. Four concurrent prompts reached 4,630 tokens/s combined through the last first event. A separate experimental long-prefix implementation was slower and is excluded.

The reference deployment used a locally linked engine. This release distributes the source changes with laboratory-only switches and diagnostics removed. No prebuilt image or weights are attached. A rebuild may have different performance.

## Restore or disable

Keep your existing model, .env and access key. Use a clean checkout for each version, then follow the [build instructions](../README.md#quick-start). Check out tag `v1.0.1` for this version or commit `dbe0b3b56ec2f8ccff57aa9fce0aca3f214e9adb` for the preceding r6 recipe. The two builds use different Docker image tags. Stop the old service before starting a replacement on the same GPU.

To disable only joint prefill, set `BASALT_COHORT61=0` in .env and run `./serve.sh start`. This recreates the container. Restore the value to 1 to enable it again.
