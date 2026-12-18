# v1.0.4 · Shared expert reads for long text prompts

The first long request starts on its own. If one slot is generating and three other callers have eligible cold prompts, the scheduler can read the remaining prompts in rotating pairs. It groups rows for expert computation, so a streamed expert can serve both requests in one load. Each request keeps its own attention state, positions, Engram history, DSpark features and cache checkpoints.

## When the group is eligible

* This profile targets one RTX PRO 6000, the Heabsy 1214 NVFP4 pack and four slots. Both `BASALT_COHORT61` and `BASALT_LONG_PAIRS` default to 1.
* The Python admission path looks for three pending text requests of 65,536–131,072 tokens with lengths within 1,024 tokens of the group leader. It skips cancelled jobs, session pins, repeated identified sessions, embedding work and active cache-priority traffic. The response cap is settled before selection. Leaving the cap unset works.
* The engine checks actual prefix and conversation cache matches, free slots, model geometry, turn boundaries and the common periodic checkpoint. An ordinary single-request read is still available when a group cannot run.
* During a shared read, the active generator can receive up to 1.2 s between groups. This is a cooperative schedule with a fixed set of choices. It does not learn a model of PCIe costs.

## Memory and fairness

The reference profile reserves another 1,536 MiB of VRAM. During prefill the resident expert count changed from 73 to 71 per layer. All six routed experts still contribute. The first attempt uses up to 16,384 rows per reader. If the measured margin is insufficient before the first group starts, the engine can try 13,312 instead. The last rows run at full depth and may form smaller combined groups. Check the engine log for `PAIR77` (rows per step), `ADMIT77 retry` and `GROUP61 done`. The latter reports elapsed time **once** for the entire group. The same shared time may appear in multiple client records.

An earlier experiment paired two waiting prompts while a fourth slot remained free. A cached follow-up arrived 26 seconds after the three cold requests. It reused 100,109 tokens but waited 30.39 seconds for its first token. The control path was occupied by the group. That observation motivated the three-waiter requirement. A slot becoming available after an eligible group has already started can still cause waiting. Cancellation and new admissions can be delayed until the synchronous group returns. This implementation does not preempt every layer.

## Comparison

[Same PHP workload as v1.0.3](window.md). The measured system used a locally rebuilt executable on the existing Basalt runtime image. The public source patches reconstruct its changed source inputs and the two Python scheduling files. The portable Docker build can produce a different binary. The measurements cover one cold run per profile with the specified prompts. They do not establish numerical equivalence or steady-state throughput for all tasks.

| Metric | v1.0.2 | v1.0.3 | Experimental 13K pairs | v1.0.4 |
|---|---:|---:|---:|---:|
| Single prefill, s | 19.39 | 19.4 | 19.41 | 19.45 |
| Single generation, tok/s | 100.4 | 111.3 | 105.1 | 99.3 |
| Single reasoning / total tokens | 2090 / 2943 | 3080 / 4140 | 4158 / 4877 | 1592 / 2283 |
| Single completion, s | 48.96 | 56.85 | 66.06 | 42.7 |
| First reasoning tokens, sorted (s) | 19.68 / 82.19 / 147.14 / 204.92 | 19.69 / 68.4 / 110.0 / 156.25 | 23.93 / 84.62 / 84.71 / 84.71 | 24.2 / 81.23 / 81.32 / 81.32 |
| Mean first reasoning token, s | 113.48 | 88.59 | 69.49 | 67.02 |
| Mean PHP start, s | 238.37 | 204.29 | 174.83 | 128.29 |
| Last completion, s | 289.82 | 235.21 | 213.28 | 151.72 |
| Generated tokens, total | 18222 | 16917 | 20959 | 12133 |
| Longest streaming gap, s | 7.42 | 7.38 | 6.35 | 6.38 |
| During four-way overlap, estimated tok/s | 172.2 | 159.7 | 157.8 | 158.8 |
| PHP behavior | 45/45 | 45/45 | 45/45 | 45/45 |
| Additional PHP cases | 21/25 | 18/25 | 17/25 | 17/25 |
| Bare PHP output | 4/5 | 5/5 | 4/5 | 5/5 |

[Per-request timings and SHA-256 digests](results-pairs.json) compare all five PHP request bodies. All runs used the same user inputs, templates, sampling parameters, DSpark and expert weights. The previous service was measured locally with authentication. Candidates used isolated containers on the same GPU. No answer-length limit was added. The first token is the first streamed reasoning token. The code start is the first appearance of the PHP opening tag.

The four-way run finished 47.6% earlier than v1.0.2. **It also emitted 33.4% fewer tokens.** The more direct measure of scheduling is the last stream starting 123.6 s earlier. The earliest stream started 4.5 s later and the second started slightly earlier in this run. A single 100K prompt still takes about 19.4 s to read. Generation during actual four-way overlap did not get faster.

On the first attempt at shared reads the worker allowed only explicitly capped responses. These jobs had no requested maximum, so the trial fell back to the single-reader scheduler. We checked the native log before attributing any gains to sharing. After correcting admission, the experimental run used 13,312 rows per reader because 4,827 MiB were free against a 5,693 MiB workspace requirement. The three waiting prompts shared 64.82 seconds of processing. In the release run 6,341 MiB were available. The engine logged seven 32,768-row steps, one 16,384-row step and three smaller final steps. The three prompts reached independent 94,208-token checkpoints and shared 61.41 seconds of processing. The profiles also differ in admission policy and VRAM use. The full completion-time difference cannot be attributed to the change in pair size alone.

The CUDA gather test, 79,360 host scheduling checks and 15 Python admission checks cover portions of this path. Benchmarks used a single GPU with active conversations and synthetic inputs. They do not measure other architectures, multiple GPUs, one million tokens per client, mixed media or numerical parity across all model outputs.

### Correctness

The release run passed 45/45 ordinary PHP checks. All five programs contained the correct identifiers, declared strict types and returned bare PHP. Extra cases scored 17/25 against 21/25 in v1.0.2. Five programs skipped a lone raw NUL as a blank line. Three also accepted a NUL-prefixed JSON record after trimming. Both previous profiles also produced NUL errors. This sample leaves uncertainty about code quality. No expert pruning, routing bias or additional weight quantization was used.

The separate PHP, Bash, Finnish JSON and tool-selection probes passed. All 17 cache and marker checks returned the expected values. In the late-arrival test the cached client began streaming after **5.99 s**, compared with 30.39 s in the earlier two-reader experiment. The three subsequent continuations reused their own state. Editing the end of a prompt preserved 94,208 cached tokens and returned the changed marker.

## Reproduce or disable

Follow the [build instructions](../README.md) with an existing compatible model. Run `./scripts/test.sh` and the [PHP benchmark](window.md#reproduce) on an otherwise quiet host. Changing the slot count, drafter or model changes memory headroom. Keep the four-slot configuration when comparing this profile.

To turn off the new long-group admission while keeping the memory reserve, set `BASALT_LONG_PAIRS=0` in the Compose environment and recreate the service. To recover the full earlier configuration including the old reserve, use the [v1.0.3 release](https://github.com/jwillberg/deepseek-v4.1-flash-1214-rtxpro6000-basalt/releases/tag/v1.0.3) and its Compose file. Recreating the service discards its in-memory conversation cache.
