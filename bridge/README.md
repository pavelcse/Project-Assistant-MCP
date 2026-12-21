# Bridge (development only)

A small local HTTP server that lets `llm_client.py` get answers from Claude Code on your own computer
(your signed-in Claude login, no API key). The code comes from the course materials (FIR Claude Code bridge).
It is not part of the MCP server itself.

Start (keep it running, Ctrl+C stops it):

```bash
./bridge/start-bridge.sh      # listens on http://127.0.0.1:8791
```

Check (in another terminal):

```bash
./bridge/check-bridge.sh      # should print health: {"ok": true} and a short JSON reply
```

Safety: the bridge has **no password**. Keep it on `127.0.0.1`. Never set `FIR_CLAUDE_BRIDGE_HOST` to `0.0.0.0`.
Each call runs `claude -p` with tools turned off, in `/tmp`, so the model cannot read or change your files.
