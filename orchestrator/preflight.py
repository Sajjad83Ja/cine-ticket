#!/usr/bin/env python3
"""Deterministic preflight: environment status, no model judgment, no secrets.
Stdlib only, Windows-friendly. Usage: preflight.py [--json]
Checks git/gh/python/node/boxd presence and auth state. Never prints token,
key, or credential values; auth commands' output is discarded, only ok/fail.
"""
import json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def run(cmd, timeout=6):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           stdin=subprocess.DEVNULL, cwd=str(ROOT))
        return r.returncode, (r.stdout or "").strip()
    except Exception:
        return None, ""

def version(cmd):
    if not shutil.which(cmd[0]):
        return None
    rc, out = run(cmd)
    return out.splitlines()[0][:60] if rc == 0 and out else None

def check():
    s = {}
    s["python"] = sys.version.split()[0]
    s["git"] = version(["git", "--version"])
    s["node"] = version(["node", "--version"])
    s["gh"] = version(["gh", "--version"])
    s["gh_auth"] = None
    if s["gh"]:
        rc, _ = run(["gh", "auth", "status"])  # output discarded on purpose
        s["gh_auth"] = (rc == 0)
    s["boxd"] = version(["boxd", "--version"]) or ("present" if shutil.which("boxd") else None)
    s["boxd_auth"] = None
    if shutil.which("boxd"):
        rc, _ = run(["boxd", "auth"], timeout=8)  # identity output discarded
        s["boxd_auth"] = (rc == 0)
    rc, branch = run(["git", "branch", "--show-current"])
    s["branch"] = branch or None
    rc, remotes = run(["git", "remote"])
    s["git_remotes"] = remotes.split() if rc == 0 and remotes else []
    try:
        state = json.loads((ROOT / "orchestrator/state.json").read_text(encoding="utf-8"))
        s["project"] = state.get("project")
        s["pending_push"] = bool((state.get("git") or {}).get("pending_push"))
        s["deploy_approved"] = bool((state.get("deploy") or {}).get("approved"))
        s["deploy_url"] = (state.get("deploy") or {}).get("url")
    except Exception:
        s["project"] = None
    return s

def main(argv):
    s = check()
    if "--json" in argv:
        print(json.dumps(s, indent=2)); return 0
    def yn(v): return "yes" if v else ("no" if v is False else "n/a")
    print(f"python {s['python']} | git {s['git'] or 'MISSING'} | node {s['node'] or 'missing'}")
    print(f"gh {s['gh'] or 'MISSING'} auth={yn(s['gh_auth'])} | boxd {s['boxd'] or 'missing'} auth={yn(s['boxd_auth'])}")
    print(f"branch={s['branch']} remotes={s['git_remotes'] or 'none'} project={s.get('project')}")
    print(f"pending_push={s.get('pending_push')} deploy_approved={s.get('deploy_approved')} deploy_url={s.get('deploy_url')}")
    if s["gh"] and s["gh_auth"] is False:
        print("ACTION: user runs `gh auth login` (never send tokens in chat)")
    if shutil.which("boxd") and s["boxd_auth"] is False:
        print("ACTION: user runs `boxd auth login` before deploy")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
