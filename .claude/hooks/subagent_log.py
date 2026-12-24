#!/usr/bin/env python3
"""SubagentStart/SubagentStop hook: append run-log line + re-render dashboard.
Logging must not depend on the model remembering. Fast, never fails session.
"""
import json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    event = data.get("hook_event_name") or "Subagent"
    agent = data.get("agent_type") or data.get("agent_name") or "unknown"
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    try:
        log = ROOT / "orchestrator" / "run-log.md"
        with log.open("a", encoding="utf-8") as f:
            f.write(f"- {ts} {event}: {agent}\n")
    except Exception:
        pass
    try:
        subprocess.run([sys.executable, str(ROOT / "orchestrator/progress.py"), "render"],
                       capture_output=True, timeout=10)
    except Exception:
        pass
    return 0

if __name__ == "__main__":
    sys.exit(main())
