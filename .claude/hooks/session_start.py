#!/usr/bin/env python3
"""SessionStart hook: print compact state summary into context. Never fails."""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def main():
    try:
        st = json.loads((ROOT / "orchestrator/state.json").read_text(encoding="utf-8"))
        tracks = ", ".join(f"{k} {v.get('percent',0)}% ({v.get('status')})"
                           for k, v in (st.get("tracks") or {}).items())
        git = st.get("git") or {}; dep = st.get("deploy") or {}
        print(f"[state] project={st.get('project')} | {tracks}")
        print(f"[state] branch={git.get('branch')} last_stage={git.get('last_stage')} "
              f"pending_push={git.get('pending_push')} deploy_approved={dep.get('approved')} "
              f"deploy_url={dep.get('url')}")
    except Exception:
        print("[state] no readable orchestrator/state.json yet")
    try:
        r = subprocess.run([sys.executable, str(ROOT / "orchestrator/preflight.py")],
                           capture_output=True, text=True, timeout=15)
        if r.stdout.strip():
            print("[preflight]\n" + r.stdout.strip())
    except Exception:
        pass
    return 0

if __name__ == "__main__":
    sys.exit(main())
