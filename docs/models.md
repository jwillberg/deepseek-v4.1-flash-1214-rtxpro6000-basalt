# Prepare the model

## Download the prebuilt pack

[Ready-to-run model with DSpark](https://huggingface.co/jwillberg/DeepSeek-V4.1-Flash-1214-NVFP4-DSpark-Basalt/tree/0aa5d163a4b900d73e562f2399a97f61aad649ca) · [Heabsy Model License](https://huggingface.co/jwillberg/DeepSeek-V4.1-Flash-1214-NVFP4-DSpark-Basalt/blob/0aa5d163a4b900d73e562f2399a97f61aad649ca/LICENSE.md) · [Credits and changes](https://huggingface.co/jwillberg/DeepSeek-V4.1-Flash-1214-NVFP4-DSpark-Basalt/blob/0aa5d163a4b900d73e562f2399a97f61aad649ca/CHANGES.md)

Review the license before use. Section 3 restricts commercial hosted inference. The published file contains the updated license and all ten original payload sections, including DSpark and the tokenizer. This is a text-only Basalt v2 file. No HF source conversion is required.

Run from the root of this checkout on Linux. Use a fresh directory or an interrupted download created by the same version. Budget at least 450 GiB free plus space for Docker and caches.

```bash
./serve.sh init
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/fetch_pack.py
```

The downloader pins [Hub revision `0aa5d163a4b900d73e562f2399a97f61aad649ca`](https://huggingface.co/jwillberg/DeepSeek-V4.1-Flash-1214-NVFP4-DSpark-Basalt/tree/0aa5d163a4b900d73e562f2399a97f61aad649ca), checks the manifest, verifies the 25 transport parts as it appends them, and checks the final SHA-256. It retains license files in `models/notices-0aa5d163a4b900d73e562f2399a97f61aad649ca`. Complete parts in a partial output are verified and reused on restart. The downloader refuses to overwrite an existing final file. It requires hard link support in the destination directory. Use `--dir /absolute/path` for other storage and edit `MODEL_FILE` in `.env` accordingly.

| File | SHA-256 |
|---|---|
| manifest.json | `16f7ba838bc0fc398e6ba1717bfb491205660df72b40dbdf3c938e73e9074cbd` |
| Heabsy-1214-NVFP4-DSpark.basalt (427,427,372,165 bytes) | `3b56c69602cfb33bd7daf2caa2acff4a0fe96b27ee06b23357747db306d99390` |

The earlier locally converted pack has different metadata. Its ten payload hashes match. For a separate full read after preparing sources with `./scripts/sources.sh`, run `.venv/bin/python scripts/pack.py verify`. Build the image, select a free GPU in `.env` and follow the [startup steps](../README.md#quick-start). [Memory layout, quality checks and rollback](compact.md) describe the optional compact representation in RAM and VRAM. It does not change the stored file.

## Optional conversion inputs

For those who want to reproduce the conversion instead, the pinned sources are listed below. Keep all upstream licenses and notices with any copy you distribute. The earlier converter can embed a generic MIT notice, which does not replace the Heabsy terms.

| Input | Purpose |
|---|---|
| [Heabsy DeepSeek V4.1 Flash 1214 Uncensored NVFP4](https://huggingface.co/heabsy/DeepSeek-V4.1-Flash-1214-Uncensored-NVFP4/tree/bd544f463f8eafdd5488bde7c9dd9bf0ce9f7b72) | Language model weights. Accept access terms on your own account. The manifest selects 44 shards totaling 392 GiB plus config and index. |
| [disillusioned Mix-256G](https://huggingface.co/disillusioned/DeepSeek-V4.1-Flash-1214-abliterated-Basalt-256G/tree/5268ccb21960906646cdadd89555c6b8ddeb77e6) | 323.2 GiB reference for tensor mapping, validation, metadata and tokenizer. The pipeline attaches DSpark to a separate copy. |
| [jesdga 1214 UD-IQ1_M](https://huggingface.co/jesdga/DeepSeek-V4.1-Flash-1214-Basalt/tree/2370588d40897ed5d0c189e4bfad05edb5fddba0) | Only the 7,959,266,880-byte DSpark section is fetched using verified HTTP ranges. The IQ1_M target weights are not used. |

## Full preparation on Linux

Run from the repository root as the same unprivileged user who will launch Compose. Keep the model directory on one filesystem. The recipe retains every input. Conversion puts its temporary dense tensors under the model directory in `scratch/`. An ordinary copy adds about 331 GiB for the attached clone. A copy-on-write filesystem may save space. The mirror and model cache may consume additional storage.

```bash
./serve.sh init
./scripts/sources.sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
./scripts/test.sh
hf auth login
python scripts/dspark.py probe
python scripts/pack.py download
python scripts/pack.py attach
python scripts/pack.py plan
python scripts/pack.py convert --workers 5
```

Use a read token with access to the gated Heabsy repo. Do not store it in this checkout. A failed download can be retried. Check free space and any hash error before retrying. The DSpark endpoint must return HTTP 206. The attach step verifies the original Mix and drafter, then uses a reflink when available. Run attach once. Retain the clone's undo directory.

The plan should select 40 layers, 384 experts per layer and the 44 files in the manifest. This plan checks the conversion layout. The separate `./serve.sh plan` checks runtime memory placement. The conversion requires all selected local shards and refuses to overwrite the final output. Interrupted conversion requires inspecting partial files and restarting the conversion. No automatic input deletion is performed.

Output is `models/Heabsy-1214-NVFP4-DSpark.basalt`. Conversion verifies section checksums and compares payload hashes to the reference. To verify an existing pack separately run `python scripts/pack.py verify`. Use `--dir /absolute/path` consistently for a different working directory and update `MODEL_FILE` separately. The metadata hash is checked internally but excluded from reference equality because provenance fields can vary. Investigate any payload mismatch before serving.

## Why does conversion use older Basalt versions?

The [0.7.3 converter](https://github.com/jesdga95/basalt/tree/v0.7.3/tools/convert) supports the older NVFP4 route. The bridge reads the single-file base with 0.8.0, writes with 0.7.3 and verifies the result with 0.8.0. The [v1.0.7 inference engine](v1.0.7.md) builds separately from v0.10.0. Routed experts retain NVFP4 codes and scales. Engram is MXFP4. Selected dense projections are converted to Q8_0 or BF16. Do not assume identical logits or benchmark scores to Heabsy's original checkpoint.

The original deployment used staged per-shard conversion with immediate input release. This simpler recipe keeps all input files and uses the same underlying converter. Its complete large-file run still needs independent verification. Once the final pack passes verification, only that file is mounted for inference. Preserve a recovery copy before managing any source files.
