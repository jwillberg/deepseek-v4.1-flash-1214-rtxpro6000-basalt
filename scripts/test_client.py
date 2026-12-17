"""Offline local SSE fixture for the benchmark client. No GPU or secrets required."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest


class Stream(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != "/v1/chat/completions" or self.headers.get("Authorization") != "Bearer fixture":
            self.send_error(403)
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        messages = body["messages"]
        marker = messages[0]["content"].split()[-1]
        if len(messages) == 3 and messages[1]["content"] != marker:
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for delta in [{"reasoning_content": "private fixture"}, {"content": marker[:4]}, {"content": marker[4:]}]:
            data = json.dumps({"choices": [{"delta": delta}]})
            self.wfile.write(f"data: {data}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


class ClientTest(unittest.TestCase):
    def test_followups(self):
        with tempfile.TemporaryDirectory() as folder, ThreadingHTTPServer(("127.0.0.1", 0), Stream) as srv:
            root = Path(folder)
            (root / "bench").mkdir()
            (root / "secrets").mkdir()
            (root / "secrets/api-key").write_text("fixture\n")
            script = root / "bench/check.py"
            shutil.copyfile(Path(__file__).resolve().parents[1] / "bench/check.py", script)
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:
                output = subprocess.check_output([sys.executable, script, "--port", str(srv.server_port),
                                                  "--parallel", "4", "--rows", "50"], text=True, timeout=30)
            finally:
                srv.shutdown()
                thread.join()
            self.assertNotIn("fixture", output)
            rows = [json.loads(line) for line in output.splitlines()]
            self.assertEqual(sorted(row["turn"] for row in rows), [1]*4 + [2]*4)
            self.assertTrue(all(row["marker_found"] for row in rows))


if __name__ == "__main__":
    unittest.main()
