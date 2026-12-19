# Compact expert cache on a single RTX PRO 6000

v1.0.5 keeps routed NVFP4 experts in a reversible layout across system RAM and VRAM. The file stays in standard Basalt v2 format. No training, pruning, rerouting, tail skipping or change in expert width is involved. DSpark and the conversation cache retain the previous settings.

## When to enable

Compose enables `BASALT_TIGHT85=1` for the verified Heabsy 1214 pack. The patch checks for a single card, the 40-layer 384-expert layout, six routes, 5,120 × 2,304 matrices, the AVX-512 path and no disk experts. Each block must have two pairs of duplicated unsigned scales with zero fraction bits. Unsupported scales fail at load. Avoid enabling this on unrelated NVFP4 checkpoints. The raw upstream executable does not implement this setting.

The loader retains all 32 code bytes, including both signed zeros. Each 36-byte block has four scale bytes of the form [a,a,b,b]. The two distinct scale exponents fit in one byte. The compact layout stores codes followed by scale bytes per row and keeps the original 16-byte expert trailer. CPU and CUDA kernels read those rows directly. Total storage across both tiers drops from 284.77 to 261.04 GiB. Additional experts fill the available VRAM. This saving is **not** 23.73 GiB of free GPU memory.

## Single-host comparison

One run per configuration, 400 W limit, four slots, 128 draft experts, thinking enabled, temperature and top_p 1.0. One warm-up followed by one cold 100K PHP request and four staggered cold 100K PHP requests. The same request bodies were used. Timing is in seconds unless noted.

| Metric | v1.0.4 | Compact A | Alternative B |
|---|---:|---:|---:|
| Bytes per expert | 19,906,576 | 18,247,696 | 18,247,696 |
| GPU slots per layer, prefill / decode | 71 / 93 | 78 / 102 | 78 / 102 |
| Peak container memory, GiB | 334.05 | 309.83 | 309.85 |
| Single prefill | 19.43 | 19.08 | 19.10 |
| Single decode, tokens/s | 102.7 | 101.4 | 100.3 |
| Four active, aggregate tokens/s | 161.06 | 162.61 | 155.88 |
| Last of four starts | 81.30 | 80.53 | 80.63 |
| Single completion tokens | 3,178 | 2,945 | 2,434 |
| All four completion tokens | 17,557 | 14,378 | 13,876 |
| Single direct GPU fetch payload, estimated MB/output token | 184.75 | 162.19 | 152.90 |

v1.0.5 uses A. Its estimated direct fetch payload fell by 12.2% on the single request. This estimate multiplies the engine counter by the expert size and excludes promotions and other traffic. It is not a hardware PCIe trace. The four-active rate uses only the common generation interval, which lasted 69.5, 62.7 and 17.6 seconds respectively. Differences in response length account for much of the wall-time variation. These samples do not demonstrate a throughput increase.

## Correctness and recovery

All 15,360 experts passed a byte-for-byte round trip. On expert 7 of layers 0, 19 and 39 the AVX-512 and prefill MMQ checks matched their respective original outputs exactly on 289,536 CPU and 49,554,432 GPU values. This does not establish full-model logit equality. Moving an expert between CPU and GPU can change rounding.

All three runs passed 45/45 main PHP checks and 6/7 mixed checks. Extra PHP edge cases scored 19/25, 18/25 and 17/25. Failures involved NUL handling in generated code. The Finnish check missed the requested inflection in all three runs. With a single sampled run it is unclear whether the extra failure with A is reproducible. **Unchanged end-to-end quality has not been demonstrated.**

To use the original layout, set `BASALT_TIGHT85=0` in `.env`, run `./serve.sh plan` and recreate the service via `./serve.sh start` with the card available. This discards the in-memory conversation cache. For the original binary, rebuild from the v1.0.4 tag. The same file can be used in either configuration.

## Second paired run

We reversed the run order, changed the PHP seed from 7281 to 8521 plus the request index, and ran A from a dedicated image containing the same binary. A model upload was active during this pair. One request reached 104.5 vs 108.1 tokens/s (v1.0.4 vs A), taking 54.13 vs 56.80 s because A wrote more tokens. The four-active rates were 156.80 vs 165.05 tokens/s, with overlap windows of 69.95 vs 35.01 s. The last stream started at 82.14 vs 80.64 s. The container peaked at 334.41 vs 310.18 GiB. Estimated direct fetch bytes per output token fell by 16.8% on the single request.

Both passed 45/45 main PHP checks, 18/25 extra checks and 6/7 mixed checks in the second pair. Across both pairs the extra checks were 37/50 vs 36/50. Each program was used for several checks. These are small, correlated samples. No third-party scoring service was used.
