"""Plan with the same model, GPU visibility, cache, worker count and cgroup."""
import json
import subprocess

service = json.loads(subprocess.check_output(
    ["docker", "compose", "config", "--format", "json"]))["services"]["heabsy"]
args = service["command"]
if args[0] != "serve" or "--host" not in args:
    raise SystemExit("Unexpected Compose command. Check server-only options.")
engine = args[1:args.index("--host")]
subprocess.run(["docker", "compose", "run", "--rm", "--no-deps", "heabsy",
                "--serve", *engine, "--gpu-plan"], check=True)
