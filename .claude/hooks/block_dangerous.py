#!/usr/bin/env python3
"""PreToolUse Bash hook: block destructive commands. Exit 2 = block.
boxd machine remove/destroy is allowed ONLY when orchestrator/.deploy-approved
exists and contains that exact machine name (written after explicit approval).
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MARKER = ROOT / "orchestrator" / ".deploy-approved"

def approved_machine():
    try:
        return MARKER.read_text(encoding="utf-8").strip() or None
    except Exception:
        return None

def blocked_reason(cmd, approved=None):
    if not cmd:
        return None
    c = " " + re.sub(r"\s+", " ", str(cmd)).strip() + " "
    if re.search(r"\bgit\s+push\b[^|;&]*(--force\b|--force-with-lease\b|\s-f\b|\s\+[^\s]+:)", c):
        return "force-push is blocked (never rewrite pushed history)"
    if re.search(r"\bgit\s+reset\s+--hard\b", c):
        return "git reset --hard is blocked; use a checkpoint commit instead"
    if re.search(r"\brm\s+(-[a-z]*r[a-z]*f|-[a-z]*f[a-z]*r)\b", c):
        return "recursive force delete (rm -rf) is blocked; delete specific files or ask the user"
    if re.search(r"\bRemove-Item\b[^|;&]*-Recurse[^|;&]*-Force|\bRemove-Item\b[^|;&]*-Force[^|;&]*-Recurse", c, re.I):
        return "recursive force delete (Remove-Item -Recurse -Force) is blocked"
    m = re.search(r"\bboxd\s+(?:machine|m)\s+(?:remove|rm|destroy)\s+(?:--self\b|([A-Za-z0-9._-]+))", c)
    if m:
        name = m.group(1)
        if name and approved and name == approved:
            return None
        return ("boxd machine remove/destroy is blocked: needs explicit user approval "
                "recorded as the machine name in orchestrator/.deploy-approved")
    if re.search(r"\bboxd\s+auth\s+keys\s+(create|remove|rm)\b", c):
        return "creating/revoking boxd API keys needs separate explicit user approval"
    return None

def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    cmd = (data.get("tool_input") or {}).get("command")
    reason = blocked_reason(cmd, approved_machine())
    if reason:
        print(reason, file=sys.stderr); return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
