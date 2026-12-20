# v1.0.2 · Cached follow-ups during long prompt reads

[v1.0.7](v1.0.7.md) expires scheduling estimates after cache loss. The native engine continues to verify each prefix. The following sections describe the original v1.0.2 behavior.

A 100K conversation with 51 new tokens used to wait behind a 100K cold prompt. The scheduler saw two jobs of roughly the same length. This release estimates the work still needed before asking the native engine to verify its cache. A long prompt can give way at an existing synchronized boundary and retain its completed work.

## What changes

- The Python scheduler keeps at most 32 keyed prefix fingerprints per process. Entries expire for matching after 15 minutes. They include the engine generation and a digest of the supplied session identifier. Requests without an identifier share an anonymous scope. Use a trusted endpoint. A scheduling hint provides no tenant isolation.
- Eligible text prompts have at least 8,192 tokens, no pinned session or media, and fit below the context limit. The estimate compares all but the last 256 characters of the prior rendered prompt and allows a difference of up to 8,192 tokens. A waiting request qualifies when its estimated work is at most half the running prompt's full length. Stale hits can cost a scheduling turn. The engine still validates the actual tokens, slot state and KV coverage.
- Idle long reads over 32,768 tokens use the batch admission path. With prior history the scheduler gives near-simultaneous returns up to 220 ms to arrive, then up to 1.5 s to finish. A cold read may incur that first delay even if no follow-up arrives.
- A running read needs a free slot for the shorter request. Basalt handles BYIELD at an eligible grid boundary. The original request keeps its slot. At most two yields are allowed per request. A final chunk may finish before a yield is possible.
- After parking, the scheduler releases the admission lock. With cached requests outstanding it waits for them to finish up to the smallest of 2.6 s, 1.1 s plus 0.5 s per other hot request, and the remaining prompt length divided by 10,000 tokens/s. This divisor bounds waiting time. It is not a measured processing rate. Normal contention for admission or a slot may add time beyond those bounds.
- Once the head start expires, Basalt can interleave decoding and prefill. Individual output gaps can still be long. No response budget, new sampler setting, expert skipping or precision change is introduced.

## One-GPU measurements

Single observations on the reference Heabsy deployment, with thinking enabled, temperature 0 and top_p 1. Each follow-up used a previously generated assistant answer and asked for markers in reverse order. Time starts at that request's HTTP submission. TTFT is the first nonempty reasoning or answer event. Each 100,085-token cold request retained its slot.

| Follow-ups and delay | Cold pause and resume offset | Follow-up TTFT | Last follow-up completed | Cold TTFT |
|---|---:|---:|---:|---:|
| One after 2 s | 32,768 | 3.54 s | 4.01 s | 23.20 s |
| Three after 6 s | 65,536 | 3.98–4.67 s | 5.40 s | 24.08 s |
| Three after 120 ms, previously repeated | Before cold admission | 70–118 ms | 0.80 s | 20.34 s |

The mid-read follow-ups reused 100,029 to 100,059 tokens and needed 51 more each. The 120 ms case needed just one new token per request. These are different cache states. Native logs showed 67,317 and 34,549 tokens remaining on the two resumes. All short marker checks passed. Cold seed requests of similar length alone reached their first event in roughly 19.5–19.8 s. The extra cold latency is a trade-off.

With immediate resumption after admitting three follow-ups, the last follow-up finished in 8.37 s and the cold request reached first output in 26.21 s. With a fixed 1.6 s head start those times were 8.35 s and 26.17 s. The bounded policy above improved both in this workload. One trial per configuration cannot establish a universal optimum.

A separate 570-token follow-up (122 reasoning tokens) ran alongside another 100K read. It started streaming after 3.78 s and finished in 12.85 s. Two visible answer gaps exceeded 1 s, with a maximum of 3.05 s. The cold TTFT was 30.25 s. A solo replay of that reply showed a 30 ms maximum visible gap, with one new input token versus 98 in the mixed run. These are illustrative cases with different cache coverage. A changed final instruction also returned the requested new marker order after the engine reused 94,208 tokens.

The reference runtime reuses the native r7 binary and installs the updated Python scheduler. The public Dockerfile builds from source. Toolchain differences and different input distributions can affect timings. See [the original measurement notes](results.md).

## Reproduce

Use the [normal build](../README.md#quick-start) and a quiet server. Run inside the container so the probe can use the local API key and installed Python sources as test material. Use fresh labels for each run. Each seed performs a full 100K read. The second probe fills all four slots.

```bash
docker compose exec -T heabsy .venv/bin/python -Bu - 2 1 A < bench/hot_prefill.py
docker compose exec -T heabsy .venv/bin/python -Bu - 6 3 B < bench/hot_prefill.py
```

The arguments give the delay in seconds, number of returning conversations and a unique label. The probe checks the visible marker order, finish status, cache count and completion before the cold request's first streamed event. Inspect the engine log at the path printed on startup. Find the cold slot's "read gives way" line, then verify the same slot and prompt length resume at exactly that offset using the next "read_from" entry. The final API cached-token counter for the cold request can still be zero because it reports reuse at initial admission.

## Rollback

Set `BASALT_HOT_PREFILL=0` in .env and run `./serve.sh start`. This recreates the container and loses in-memory conversations. Short joint admission remains independently controlled by `BASALT_COHORT61`. For the previous recipe and image tag, use a separate checkout at `v1.0.1` with the same model and local secrets. Stop one deployment before starting the other on that GPU.
