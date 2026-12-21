#!/usr/bin/env bash
# Start the Claude Code bridge (foreground). Ctrl+C stops it.
#   ./start-bridge.sh               listens on 127.0.0.1:8791
#   FIR_CLAUDE_BRIDGE_PORT=8800 ./start-bridge.sh
set -euo pipefail
cd "$(dirname "$0")"
command -v claude >/dev/null || { echo "Claude Code CLI not found. Install it first: https://code.claude.com/docs" >&2; exit 1; }
command -v python3 >/dev/null || { echo "python3 not found." >&2; exit 1; }
exec python3 bridge.py
