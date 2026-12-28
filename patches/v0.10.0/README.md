# Basalt v0.10.0 inference patches

The [upstream release](https://github.com/jesdga95/basalt/releases/tag/v0.10.0) points to `a4cfc94f798402d9895a55a68fdd3fafcc6ec429`. This directory only changes inference. Keep the existing source trees for model conversion. The on-disk Heabsy pack and downloader stay unchanged.

## Check the release

Run from the root of this repository with Python 3, patch, tar, curl and a C++20 compiler.

```bash
bash scripts/check-v010.sh
# Optionally build the release container and run the offline server tests.
JOBS=8 bash scripts/check-v010.sh --build
```

The check uses a fresh directory, pins the archive digest, checks a manifest before and after applying the patches, and tests for corrupted inputs. It also checks the window policy, warm hints, long groups and a synthetic NVFP4 round trip. Linux hosts also run the C++ conversation cache and prefix boundary tests. The optional target builds `deepseek-basalt:0.10.0-sm120-r18-source`. Neither command starts an inference service. The repository Compose file selects the same local build tag. A local build has its own image ID, so validate that image on the target hardware before switching to it.

## Port to a later upstream release

1. Unpack the next upstream archive separately. Verify its provenance. Compare the touched files without modifying them.

   ```bash
   python3 patches/v0.10.0/prepare.py --audit /path/to/clean/upstream
   ```

2. Review every reported file. Compare the previous clean release, its patched tree and the new upstream tree. Keep upstream changes to interfaces, synchronization, buffer bounds, cancellation and ownership. Retire duplicated features. Inspect unchanged patches for new callers and changed semantics too.
3. Put the result in a new version directory. Recreate the diffs from the clean release and compute the archive, patch and before/after hashes independently. Review the diff before approving the manifest. Never refresh hashes automatically after a failed check.
4. Build stock and patched sources with the same compiler, dependencies and architecture. Run the server tests, a model load, a fixed prompt comparison, PHP correctness checks and checkpoint reuse after edits. Record first-token latency, full batch duration and actual overlap. Keep the previous image and Compose file until the new service passes the authenticated follow-up test.

## Upgrade notes for v1.0.6

The old patch series had 39 of 163 hunks that failed to apply directly. A three-way merge produced 23 conflicts across 14 files. The rewritten patches retain the v0.10.0 activation preparation, CUDA checks and scheduling interfaces. The runtime entry point is `scripts/runtime-source.sh`. Older top-level patches document earlier releases. Only `sm120.patch` is still applied by the optional converter setup.

[Validation and remaining limitations](../../docs/v1.0.6.md) include the independent public image build and reference deployment.

## Ownership

| Patch | Review first |
|---|---|
| 01-runtime | Session state, prefix eligibility, slot selection and eviction |
| 02-scheduler | Python admission, cancellation, warm requests and grouped prompt reads |
| 03-dspark | Draft sampling and GPU lookup |
| 04-compact | Expert layout, loader, CPU and CUDA kernels |
| 05-prefill | DeepSeek integration, prompt chunks and activation state |
| 06-draft-metrics | Combined proposal counters across internal passes, with a scripted DeepSeek EOS regression test |
| 07-cache-hints | Expire scheduler estimates after eviction and cache clears |
| 08-group-slots | Bind each prepared prefix to its request until admission, cancellation or release |
| 09-single-miss-cpu | Post-ranking CPU decision, bus sampling, background admission and per-round statistics. Applies after 01 and 04. |
| 10-request-log | Keep concurrent budget, progress, thinking and completion messages on separate lines in stdout and the server log buffer. Includes a four-slot regression test. |
| 11-tool-lookup | Limit extra verification rows to long tool copies. Update lookup confidence using observed results even when DSpark supplied the proposals. |
| 12-short-reads | Increase the reusable workspace when it fits. Assign small NVFP4 groups by estimated cost on one GPU. |
| 13-q8-router | Split Q8 WoA work, avoid underfilled MMA launches, and store eligible FP32 router weights in BF16 only after checking every value. |
| 14-tool-choice | Stop DeepSeek output before forbidden DSML calls on the chat, messages and responses APIs. |
| 15-bounded-reads | Scope transfer scheduling to complete mid-size reads. Allow up to 24 rows per eligible expert in jobs of at most eight rows for short final reads. |
| 16-php-lookup | Track the visible PHP opening tag per slot. Extend high-confidence copies under the existing verification and room limits. |

These are separate review units. Apply the full set in order. Layout changes span the loader and the reader. A build containing a partial set can compile with incompatible representations. For an incompatible future archive the staging tool exits before writing the destination. A successful source check still requires a runtime comparison.

All upstream code retains the [Basalt MIT license](../LICENSE).
