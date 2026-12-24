#!/usr/bin/env python3
"""Stage checkpoint: secret-scan, commit owned paths, push, record state.

Usage:
  checkpoint.py <NN-stage> "<commit message>" --paths <path> [path...]
  checkpoint.py --no-push <NN-stage> "<message>" --paths <path>...
Coordinator only. Never force-pushes. Push failure keeps the local commit,
marks pending_push in state, and exits 2 (honest report, retry next time).
Stdlib only.
"""
import json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "orchestrator" / "state.json"
LOG = ROOT / "orchestrator" / "run-log.md"

def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode != 0:
        print(f"git {' '.join(args)} failed:\n{r.stdout}{r.stderr}")
        sys.exit(1)
    return r

def load_state():
    return json.loads(STATE.read_text(encoding="utf-8"))

def save_state(state):
    STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def main(argv):
    no_push = "--no-push" in argv
    argv = [a for a in argv if a != "--no-push"]
    if len(argv) < 4 or "--paths" not in argv:
        print(__doc__); return 1
    stage, message = argv[0], argv[1]
    paths = argv[argv.index("--paths") + 1:]
    if not paths:
        print("no --paths given"); return 1

    git("add", "--", *paths)
    scan = subprocess.run([sys.executable, str(ROOT / "orchestrator" / "secret_scan.py"), "--staged"],
                          cwd=ROOT, capture_output=True, text=True)
    print(scan.stdout, end="")
    if scan.returncode != 0:
        print("Checkpoint aborted; staged files left staged for inspection.")
        return 1
    if not git("diff", "--cached", "--name-only").stdout.strip():
        print(f"[{stage}] nothing to commit; skipping checkpoint commit.")
        return 0
    git("commit", "-m", message)
    commit = git("rev-parse", "--short", "HEAD").stdout.strip()
    branch = git("branch", "--show-current").stdout.strip()
    remote = git("remote", "get-url", "origin", check=False).stdout.strip()

    pushed, pending = False, False
    if no_push:
        pending = True
        print(f"[{stage}] committed {commit} on {branch}; push skipped (--no-push), queued.")
    else:
        r = git("push", "-u", "origin", branch, check=False)
        if r.returncode == 0:
            pushed = True
            print(f"[{stage}] committed {commit} on {branch}; pushed to origin.")
        else:
            pending = True
            print(f"[{stage}] committed {commit} on {branch}; PUSH FAILED (kept local, "
                  f"pending_push=true). Retry at next checkpoint.\n{r.stdout}{r.stderr}")

    state = load_state()
    g = state.setdefault("git", {})
    g.update({"branch": branch, "remote": remote, "last_commit": commit,
              "last_stage": stage, "pending_push": pending,
              "updated": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    g.setdefault("checkpoints", []).append(
        {"stage": stage, "commit": commit, "message": message, "pushed": pushed})
    save_state(state)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"- {g['updated']} [{stage}] {commit} on {branch} "
                f"({'pushed' if pushed else 'local only'}): {message}\n")
    # Record the checkpoint metadata itself in a follow-up amend-free commit
    # only if state/log changed and user re-runs; keep history simple: stage
    # them for the next checkpoint.
    git("add", "--", "orchestrator/state.json", "orchestrator/run-log.md", check=False)
    return 2 if pending and not no_push else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
