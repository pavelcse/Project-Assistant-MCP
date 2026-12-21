"""Development bridge: lets the API in Docker answer AI calls with Claude Code on this machine (the signed-in Claude
subscription) instead of an API key. Evaluation and development only; production never uses it.

  python3 tools/claude/bridge.py            # listens on 127.0.0.1:8791 (FIR_CLAUDE_BRIDGE_PORT)

The API reaches it at http://host.docker.internal:8791 when AI provider "claude-code" is chosen.
  POST /generate {"system", "prompt", "schema", "effort"} -> {"output", "model", "ms", "usage": {"input", "output"}}
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(__file__))
from claude_call import ClaudeError, call  # noqa: E402

PORT = int(os.environ.get("FIR_CLAUDE_BRIDGE_PORT", "8791"))
HOST = os.environ.get("FIR_CLAUDE_BRIDGE_HOST", "127.0.0.1")


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: dict):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(200, {"ok": True}) if self.path == "/health" else self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/generate":
            return self._send(404, {"error": "not found"})
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            r = call(req["system"], req["prompt"], req["schema"], effort=req.get("effort", "medium"), model=req.get("model"))
            self._send(200, r)
        except ClaudeError as e:
            self._send(502, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            self._send(400, {"error": f"{type(e).__name__}: {e}"})

    def log_message(self, fmt, *args):
        sys.stderr.write("bridge: " + fmt % args + "\n")


if __name__ == "__main__":
    print(f"Claude Code bridge on http://{HOST}:{PORT}", flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
