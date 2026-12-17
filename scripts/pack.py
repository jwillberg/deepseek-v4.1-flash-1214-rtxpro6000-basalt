"""Build the single-file 1214 pack on Linux. No source weights are deleted."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import dspark

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / ".build/basalt-0.7.3"
NEW = ROOT / ".build/basalt-0.8.0"
MANIFEST = json.loads((ROOT / "shards.json").read_text())
REFERENCE = json.loads((ROOT / "reference.json").read_text())
MIX = "DeepSeek-V4.1-Flash-1214-abliterated-Mix-256G.basalt"
AUX = {
    "config.json": "159c690180af2de6d159df0ff7fc3eacc3c12af7239ca3c6101b129e3d181f18",
    "model.safetensors.index.json": "ea7383ef85f554fd1f7e3428d21187a56e24dcaba0d6fe4423b8380ddda3697e",
}

def download(work):
    from huggingface_hub import hf_hub_download
    files = {**AUX, **{r["file"]: r["sha256"] for r in MANIFEST["shards"]}}
    for name, digest in files.items():
        path = hf_hub_download(MANIFEST["repo"], name, revision=MANIFEST["commit"],
                               local_dir=work / "heabsy-check")
        dspark.verify(Path(path), digest)
    hf_hub_download("disillusioned/DeepSeek-V4.1-Flash-1214-abliterated-Basalt-256G",
                    MIX, revision="5268ccb21960906646cdadd89555c6b8ddeb77e6", local_dir=work)
    dspark.verify(work / MIX, dspark.BASE_HASH)
    dspark.fetch(work / "1214-dspark.gguf")

def run(script, *args):
    subprocess.run([sys.executable, ROOT / "scripts" / script, *args], check=True)

def verify(path):
    sys.path.insert(0, str(NEW / "tools"))
    from model_file import ModelFile
    pack = ModelFile(str(path), one_file=True)
    if set(pack.names()) != set(REFERENCE["sections"]):
        raise ValueError("Unexpected sections")
    for section, digest in REFERENCE["sections"].items():
        if not pack.verify(section):
            raise ValueError("Corrupt section: " + section)
        if section != "meta" and pack.sections[section][2].hex() != digest:
            raise ValueError("Payload differs from the reference: " + section)
        print("Verified", section, flush=True)
    meta = json.loads(pack.read("meta"))
    if meta["arch"] != "deepseek41" or meta["checkpoint"]["experts"]["format"] != "nvfp4":
        raise ValueError("Unexpected architecture or format")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["download", "attach", "plan", "convert", "verify"])
    parser.add_argument("--dir", type=Path, default=ROOT / "models")
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    work = args.dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    out = work / REFERENCE["path"]
    if args.action == "download":
        download(work)
    elif args.action == "verify":
        verify(out)
    elif args.action == "attach":
        if list(work.glob("mix256-dspark-*/Mix256-1214-DSpark.basalt")):
            parser.error("A clone already exists. Inspect it before retrying.")
        run("dspark.py", "attach", "--dir", work, "--source", NEW, "--base", work / MIX)
    else:
        clones = list(work.glob("mix256-dspark-*/Mix256-1214-DSpark.basalt"))
        if len(clones) != 1:
            parser.error("Expected one attached Mix clone. Run attach once.")
        extra = ["--out", out] if args.action == "convert" else []
        # Keep the converter's dense tensor spool off small system /tmp partitions.
        if extra:
            scratch = work / "scratch"
            scratch.mkdir(mode=0o700, exist_ok=True)
            os.environ["TMPDIR"] = str(scratch)
        run("nvfp4_bridge.py", "--old", OLD, "--new", NEW, "--base", clones[0],
            "--checkpoint", work / "heabsy-check", "--workers", str(args.workers), *extra)
        if extra:
            verify(out)

if __name__ == "__main__":
    main()
