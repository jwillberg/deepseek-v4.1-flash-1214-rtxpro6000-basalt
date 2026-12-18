# v1.0.3 · Reading long prompts during generation

On the reference machine, the last of four concurrent PHP jobs started streaming **48.7 seconds earlier**. The first job still started in about 19.7 seconds. A single cold 100K prompt still took about 19.4 seconds to process.

## How it works

The first long read can still use 32,768 rows. While another slot generates, the server can combine two aligned 8,192-row text windows within the same request. The wider window needs 16,384 rows remaining before the applicable turn or checkpoint boundary. Partial resumes, short tails, images and perplexity reads retain their previous grid. The [v1.0.2 follow-up policy](hot-prefill.md) and [short-prompt grouping](checkpoint.md) remain available.

On one GPU with the 384-expert, six-route NVFP4 profile, the engine keeps small RAM-resident expert groups eligible for CPU computation through 16,384 rows. For reads larger than the original pinned input buffer (8,334 rows), a CUDA gather copies just the selected FP32 rows before the existing CPU activation conversion. The code checks capacity before copying and orders scratch reuse on the compute stream. Larger reads retain staging ahead. The six selected routes, model file and drafter stay intact. Changes to batch shape and the choice of CPU or GPU can still change numerical results.

## GPU measurements

[Per-request numbers and payload hashes](results-window.json) include the start of the actual PHP as well as the first reasoning token.

One RTX PRO 6000 Blackwell Server Edition 96 GB, Heabsy 1214 NVFP4, DSpark 128, four slots, FP8 KV, 28 workers and the same CPU quota. Each run started with a 15,800-token warm-up, then one cold PHP job, then four distinct cold jobs submitted together. Each user prompt had 100,000 tokens (100,030–100,085 after formatting). SHA-256 matched for all five serialized request bodies between runs. Cached prompt tokens were zero. Thinking was enabled with temperature and top_p at 1 and seeds 7281–7285. All five responses on both builds finished with stop. Times come from a local streaming client unless marked as server measurements.

| Metric | v1.0.2 | v1.0.3 |
|---|---:|---:|
| Single prompt, server prefill | 19.39 s | 19.40 s |
| Single prompt, first reasoning token | 19.67 s | 19.69 s |
| Single prompt, start of PHP | 43.00 s | 49.32 s |
| Single prompt, finished | 48.96 s | 56.85 s |
| Single prompt, completion / reasoning tokens | 2,943 / 2,090 | 4,140 / 3,080 |
| Single prompt, server generation rate | 100.4 tok/s | 111.3 tok/s |
| Four, first reasoning token in arrival order of the responses (s) | 19.68 / 82.19 / 147.14 / 204.92 | 19.69 / 68.40 / 110.00 / 156.25 |
| Four, mean time to first reasoning token | 113.48 s | 88.59 s |
| Four, last completion | 289.82 s | 235.21 s |
| Four, total generated tokens | 18,222 | 16,917 |
| Four, longest gap within a stream | 7.42 s | 7.38 s |
| All four actively streaming, observed interval | 25.71 s | 33.77 s |
| Estimated total generation during that interval | 172.2 tok/s | 159.7 tok/s |

The earlier last start and 15 logged full 16K windows are evidence of faster concurrent ingestion. The four jobs finished 18.8% sooner in this run. They also generated 7.2% fewer tokens. One sample per configuration cannot separate all sources of variation, including slot order and sampling. The estimate for the overlapping interval re-tokenizes the streamed text between the last first token and the earliest final token. There is no demonstrated gain in sustained four-way generation. The single answer took longer because it generated substantially more text.

### Correctness and limitations

Both versions passed 45/45 ordinary PHP checks in isolated, offline PHP 8.3 containers. These covered empty lines, valid readings, limits, types, malformed JSON, duplicates, invalid then valid records, mixed input and sums. All five programs on each build included the three correct markers and strict typing. One previous response needed a Markdown fence removed, compared with zero on the candidate.

The additional cases scored 21/25 on v1.0.2 and 18/25 on the candidate. Every failure involved a raw NUL. Four previous programs and five candidate programs ignored a lone NUL as a blank line. Two candidate programs also accepted a NUL-prefixed record after trimming it. Both versions handled the other cases, including 64-bit sequence IDs. This is a real difference in the sampled code. These checks do not establish equal model quality.

The candidate passed four separate PHP, Bash, Finnish JSON and tool-selection probes and six marker probes around the read thresholds. Server prefill times at 8,333 and 8,334 rows were 3.287 and 3.296 seconds. A step remains at 16,384 to 16,385 rows (4.225 to 5.692 seconds).

One or three cached follow-ups submitted two seconds into a separate cold 100K read began streaming in 3.50 or 3.94–3.97 seconds. Both interrupted reads completed correctly. A changed ending reused 94,208 tokens and returned the new marker. The ten checks include three seeds, four follow-ups, two cold prompts and one edit.

## Reproduce

Run on a quiet service with fresh cache state. This generates long requests and can delay other users. The benchmark uses the Python source inside the image as filler and prints visible, untrusted PHP together with timing records. Keep results local and inspect them as data. It does not execute generated code.

```bash
./scripts/test.sh
docker compose exec -T heabsy .venv/bin/python -Bu - <bench/window_php.py >window.jsonl
```

Compare the per-job request hashes across builds. A different source tree can change the filler. Each PHP record contains server timings, token counts, the first reasoning and PHP timestamps, and a monotonic start and end. The final row summarizes the four concurrent jobs. This script omits the separate PHP execution tests and overlapping-interval analysis. The GPU measurements used a locally rebuilt executable on the existing Basalt runtime image. The source recipe was checked by reconstructing and comparing the changed files with the GPU build inputs. Building on another host may produce a different binary.

The optional gather test uses nvcc, a free SM120 device and the prepared source tree. Run `CUDA_VISIBLE_DEVICES=0 python3 scripts/test_gather.py` with the appropriate GPU index. On the reference GPU, 0, 1, 2, 17, 384 and 8,334 selected rows of width 5,120 passed bitwise comparison. The guard row after the destination was intact. This checks the standalone gather operation only.

## Rollback

Keep the previous image and model. Select the previous image in Compose and recreate only the heabsy service, or use a separate checkout at v1.0.2. Check the image tag before starting the service. Existing packs do not require conversion. The live conversation cache is in memory and will start cold after a restart.
