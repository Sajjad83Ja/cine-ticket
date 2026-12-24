#!/usr/bin/env python3
"""Corrected local version of Anthropic webapp-testing with_server.py.

Fixes vs upstream: server stdout/stderr go to log files instead of an
undrained PIPE (which can deadlock a chatty server), and cleanup kills the
whole process tree (taskkill /T on Windows, process group on POSIX) so child
processes like npm do not survive and keep the port.
Usage: with_server.py --server "npm run dev" --port 5173 -- python test.py
"""
import argparse, os, signal, socket, subprocess, sys, tempfile, time
from pathlib import Path

def ready(port, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection(("localhost", port), timeout=1):
                return True
        except OSError:
            time.sleep(0.5)
    return False

def kill_tree(p):
    if p.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                       capture_output=True)
    else:
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            p.terminate()
    try:
        p.wait(timeout=5)
    except subprocess.TimeoutExpired:
        p.kill()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", action="append", required=True)
    ap.add_argument("--port", action="append", type=int, required=True)
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("command", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    cmd = a.command[1:] if a.command[:1] == ["--"] else a.command
    if len(a.server) != len(a.port) or not cmd:
        ap.error("--server/--port counts must match and a command is required")
    procs, logs = [], []
    try:
        for i, (srv, port) in enumerate(zip(a.server, a.port)):
            log = open(Path(tempfile.gettempdir()) / f"with_server_{port}.log", "wb")
            logs.append(log)
            kw = {} if os.name == "nt" else {"start_new_session": True}
            procs.append(subprocess.Popen(srv, shell=True, stdout=log,
                                          stderr=subprocess.STDOUT, **kw))
            if not ready(port, a.timeout):
                print(f"server on port {port} not ready; see log", file=sys.stderr)
                return 1
        return subprocess.run(cmd).returncode
    finally:
        for p in procs:
            kill_tree(p)
        for log in logs:
            log.close()

if __name__ == "__main__":
    raise SystemExit(main())
