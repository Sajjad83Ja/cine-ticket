#!/usr/bin/env python3
"""PreToolUse hook: block edits to secrets/credentials/.git. Exit 2 = block.
Deterministic guardrail; the model cannot talk its way past it.
"""
import json, re, sys
from pathlib import PurePosixPath

BLOCKED_NAME = re.compile(r"(?i)^(\.env(\..*)?|id_rsa.*|id_ed25519.*|.*\.pem|.*\.key|credentials.*|.*secret.*)$")
ALLOWED = {".env.example", ".env.sample", ".env.template"}

def blocked_reason(path):
    if not path:
        return None
    p = str(path).replace("\\", "/")
    parts = [x for x in p.split("/") if x not in ("", ".")]
    name = parts[-1] if parts else ""
    if ".git" in parts:
        return "editing inside .git/ is blocked"
    if name.lower() in ALLOWED:
        return None
    if BLOCKED_NAME.match(name):
        return f"editing credential/secret file '{name}' is blocked; use env config on the server"
    if any(x.lower() in ("secrets", ".ssh", ".aws", ".gnupg") for x in parts[:-1]):
        return "editing inside a secrets directory is blocked"
    return None

def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    ti = data.get("tool_input") or {}
    path = ti.get("file_path") or ti.get("path") or ti.get("notebook_path")
    reason = blocked_reason(path)
    if reason:
        print(reason, file=sys.stderr); return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
