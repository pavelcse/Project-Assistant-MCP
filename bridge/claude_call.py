"""Run one structured prompt through the Claude Code CLI (`claude -p`) on this machine's Claude login.

Used for development and evaluation work only (notes, evaluation questions, judging test runs): it uses the signed-in
Claude Code subscription, never an API key. ANTHROPIC_API_KEY (and similar) are removed from the child environment so
a key in the shell or .env can never be billed by accident.
"""

import json
import os
import subprocess

MODEL = os.environ.get("FIR_CLAUDE_MODEL", "claude-opus-5-5")
_STRIP = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX")


class ClaudeError(RuntimeError):
    pass


def call(system: str, prompt: str, schema: dict, effort: str = "medium", timeout: int = 900, model: str | None = None) -> dict:
    """Return {"output": <object matching schema>, "usage": {...}, "model": str, "ms": int}."""
    env = {k: v for k, v in os.environ.items() if k not in _STRIP}
    schema = {k: v for k, v in schema.items() if k != "$schema"}  # the CLI rejects the draft-2020-12 meta-schema reference
    cmd = [
        "claude", "-p",
        "--model", model or MODEL,
        "--effort", effort,
        "--output-format", "json",
        "--no-session-persistence",
        "--tools", "",
        "--system-prompt", system,
        "--json-schema", json.dumps(schema),
    ]
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, env=env, timeout=timeout, cwd="/tmp")
    except subprocess.TimeoutExpired as e:
        raise ClaudeError(f"timed out after {timeout}s") from e
    try:
        r = json.loads(p.stdout)
    except json.JSONDecodeError as e:
        raise ClaudeError(f"exit {p.returncode}: {(p.stderr or p.stdout)[:400]}") from e
    if r.get("is_error") or r.get("structured_output") is None:
        raise ClaudeError(f"{r.get('subtype')}: {str(r.get('result'))[:400]}")
    u = r.get("usage", {})
    return {
        "output": r["structured_output"],
        "model": next(iter(r.get("modelUsage", {}) or {MODEL: 0})),
        "ms": r.get("duration_ms", 0),
        "usage": {
            "input": u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0),
            "output": u.get("output_tokens", 0),
        },
    }
