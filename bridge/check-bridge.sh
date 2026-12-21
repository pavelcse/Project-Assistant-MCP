#!/usr/bin/env bash
# Check a running bridge: health, then one tiny AI call through your Claude login.
#   ./check-bridge.sh                      http://127.0.0.1:8791
#   ./check-bridge.sh http://127.0.0.1:8800
set -euo pipefail
URL="${1:-http://127.0.0.1:${FIR_CLAUDE_BRIDGE_PORT:-8791}}"
echo "health: $(curl -fsS "$URL/health")"
echo "test call (takes a few seconds)..."
curl -fsS -X POST "$URL/generate" -H 'Content-Type: application/json' -d '{
  "system": "Reply with JSON only.",
  "prompt": "Say hello in Bangla.",
  "schema": {"type": "object", "properties": {"reply": {"type": "string"}}, "required": ["reply"], "additionalProperties": false},
  "effort": "low",
  "model": "claude-haiku-5-5"
}'
echo
