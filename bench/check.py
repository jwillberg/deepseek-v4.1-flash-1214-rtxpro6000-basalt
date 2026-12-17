"""Local streaming smoke test. Never log the API key or reasoning content."""
import argparse
import concurrent.futures
import json
from pathlib import Path
import secrets
import time
import urllib.request

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--port", type=int, default=8011)
parser.add_argument("--parallel", choices=[1, 4], type=int, default=1)
parser.add_argument("--rows", type=int, default=0, help="Synthetic prefix lines, not token count")
args = parser.parse_args()
key = (Path(__file__).resolve().parents[1] / "secrets/api-key").read_text().strip()
url = f"http://127.0.0.1:{args.port}/v1/chat/completions"

def check(_):
    marker = secrets.token_hex(4)
    prefix = f"Batch {secrets.token_hex(8)}\n" + "".join(
        f"item_{i} = {i % 71}\n" for i in range(args.rows))
    messages = [{"role":"user", "content":prefix + "Reply only with the ID " + marker}]
    for turn in range(2 if args.rows else 1):
        body = {"model":"heabsy-local","messages":messages,"stream":True,
                "temperature":1.0,"top_p":1.0}
        request = urllib.request.Request(url, data=json.dumps(body).encode(),
            headers={"Authorization":"Bearer "+key, "Content-Type":"application/json"})
        start = time.monotonic()
        first = None
        answer = ""
        done = False
        with urllib.request.urlopen(request, timeout=600) as response:
            for line in response:
                if not line.startswith(b"data:"):
                    continue
                payload = line[5:].strip()
                if payload == b"[DONE]":
                    done = True
                    break
                event = json.loads(payload)
                for choice in event.get("choices", []):
                    delta = choice.get("delta") or {}
                    if first is None and any(delta.get(k) for k in ("content","reasoning_content","reasoning")):
                        first = time.monotonic() - start
                    answer += delta.get("content") or ""
        ok = done and marker in answer
        print(json.dumps(dict(turn=turn+1, ttft_s=first, elapsed_s=time.monotonic()-start,
                              marker_found=ok)), flush=True)
        if not ok:
            return False
        messages.extend([{"role":"assistant","content":answer},
                         {"role":"user","content":"Repeat the same ID only."}])
    return True

with concurrent.futures.ThreadPoolExecutor(max_workers=args.parallel) as pool:
    results = list(pool.map(check, range(args.parallel)))
raise SystemExit(0 if all(results) else 1)
