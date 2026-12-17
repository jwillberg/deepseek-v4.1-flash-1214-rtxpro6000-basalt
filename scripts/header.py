"""Fast check inside the built container. Does not read the full weight payload."""
import json
from pathlib import Path
import sys

sys.path.insert(0, "/opt/basalt/tools")
from model_file import ModelFile

model = ModelFile("/models/target.basalt", one_file=True)
reference = json.load(sys.stdin)
if not model.verify("meta"):
    sys.exit("Metadata checksum failed")
if set(model.names()) != set(reference["sections"]):
    sys.exit("Unexpected sections")
for name, digest in reference["sections"].items():
    if name != "meta" and model.sections[name][2].hex() != digest:
        sys.exit("Header mismatch: " + name)
print("Metadata verified. All recorded payload hashes match the reference header.")
print("For a full payload read, run scripts/pack.py verify on the host.")
