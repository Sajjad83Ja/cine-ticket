#!/usr/bin/env python3
"""Deterministic progress tracker: state.json -> status text + dashboard.html.
Stdlib only. Usage:
  progress.py status
  progress.py update <track> <percent> "<stage>" <status> [mode] [agents]
  mode: subagent | agent-team ; agents: comma-separated names, e.g.
  progress.py update backend 50 "catalog API" active agent-team backend-dev,frontend-dev
  progress.py render
Tracks: requirements, design, backend, frontend, testing, security, deploy.
Status: todo | active | blocked | done
"""
import html, json, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "orchestrator" / "state.json"
DASH = ROOT / "dashboard.html"
WEIGHTS = {"requirements": 15, "design": 15, "backend": 20,
           "frontend": 20, "testing": 15, "security": 5, "deploy": 10}

def load():
    return json.loads(STATE.read_text(encoding="utf-8"))

def save(state):
    STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def overall(state):
    return round(sum(t["percent"] * WEIGHTS[k] for k, t in state["tracks"].items()) / 100, 1)

ICONS = {
 "requirements": '<path d="M6 3h9l5 5v13a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M9 12h6M9 16h6"/>',
 "design": '<circle cx="12" cy="12" r="9"/><circle cx="8.5" cy="10" r="1.4"/><circle cx="12" cy="7.5" r="1.4"/><circle cx="15.5" cy="10" r="1.4"/><path d="M12 21c4 0 3-3 6-3"/>',
 "backend": '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><circle cx="7" cy="7.5" r="1"/><circle cx="7" cy="16.5" r="1"/>',
 "frontend": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M7 6.5h.01M10 6.5h.01"/>',
 "testing": '<path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3"/><path d="M7.5 15h9"/>',
 "security": '<path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z"/><path d="M9 12l2 2 4-4"/>',
 "deploy": '<path d="M5 15c-1.5 1.2-2 5-2 5s3.8-.5 5-2"/><path d="M14 4c3-2 7-2 7-2s0 4-2 7l-7 7-5-5z"/><circle cx="15" cy="9" r="2"/>',
}
AGENTS = {"requirements":"researcher-requirements","design":"architect","backend":"backend-dev",
          "frontend":"frontend-dev","testing":"qa-tester","security":"security-reviewer","deploy":"deployer"}
CSS = """
*{box-sizing:border-box}body{margin:0;font-family:system-ui,Segoe UI,Roboto,sans-serif;color:#eef2ff;min-height:100vh;
background:radial-gradient(900px 500px at 15% -10%,#4338ca55,transparent),radial-gradient(800px 500px at 90% 0,#0ea5e955,transparent),linear-gradient(160deg,#070b1a,#0b1026 55%,#120a2e);background-attachment:fixed}
.wrap{max-width:1080px;margin:0 auto;padding:2.2rem 1.2rem 3rem}
.glass{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);border-radius:20px;backdrop-filter:blur(14px);box-shadow:0 18px 50px rgba(0,0,0,.45)}
.hero{display:flex;gap:2rem;align-items:center;padding:1.8rem;flex-wrap:wrap}
h1{margin:.2rem 0;font-size:clamp(1.5rem,4vw,2.4rem)} .sub{color:#a5b4fc;letter-spacing:.14em;text-transform:uppercase;font-size:.75rem}
.meta{color:#c7d2fe;font-size:.9rem}.ring{position:relative;width:170px;height:170px;flex:none}
.ring svg{transform:rotate(-90deg)}.ring .val{position:absolute;inset:0;display:grid;place-items:center;font-size:2rem;font-weight:800}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:1rem;margin-top:1rem}
.card{padding:1.2rem;transition:transform .25s}.card:hover{transform:translateY(-3px)}
.card h2{margin:0;font-size:1.05rem;text-transform:capitalize;display:flex;align-items:center;gap:.55rem}
.card h2 svg{width:22px;height:22px;stroke:#a5b4fc;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.agent{color:#94a3b8;font-size:.8rem;margin:.25rem 0 .8rem}
.bar{height:12px;background:rgba(255,255,255,.12);border-radius:99px;overflow:hidden}
.fill{height:100%;border-radius:99px;background:linear-gradient(90deg,#6366f1,#22d3ee);box-shadow:0 0 14px #22d3ee88;animation:grow 1s ease both}
@keyframes grow{from{width:0}}
.row{display:flex;justify-content:space-between;align-items:center;margin-top:.7rem;gap:.5rem;flex-wrap:wrap}
.pill{font-size:.72rem;font-weight:700;padding:.22rem .6rem;border-radius:99px;letter-spacing:.06em;text-transform:uppercase}
.done{background:#14532d;color:#86efac}.active{background:#1e3a8a;color:#93c5fd}.blocked{background:#713f12;color:#fcd34d}.todo{background:#334155;color:#cbd5e1}
.stage{color:#e0e7ff;font-size:.88rem}.upd{color:#94a3b8;font-size:.75rem}
.pct{font-weight:800;font-size:1.15rem}.sample{border:1px dashed #f59e0b;color:#fcd34d;border-radius:12px;padding:.6rem 1rem;margin-bottom:1rem}
@media(max-width:560px){.hero{justify-content:center;text-align:center}}
"""
def render(state, out=None, sample=False):
    ov = overall(state)
    circ = 2 * 3.14159 * 74
    cards = ""
    for name, t in state["tracks"].items():
        cards += f"""<section class="card glass" aria-label="{name} — {t['percent']}%">
<h2><svg viewBox="0 0 24 24">{ICONS.get(name,'')}</svg>{html.escape(name)}<span class="pct" style="margin-left:auto">{t['percent']}%</span></h2>
<div class="agent">{AGENTS.get(name,'')}{(' · ' + html.escape(t['mode']) + ((' (' + html.escape(t['agents']) + ')') if t.get('agents') else '')) if t.get('mode') else ''}</div>
<div class="bar"><div class="fill" style="width:{t['percent']}%"></div></div>
<div class="row"><span class="stage">{html.escape(t['stage'])}</span>
<span class="pill {html.escape(t['status'])}">{html.escape(t['status'])}</span></div>
<div class="upd">Updated: {html.escape(t['updated'] or '-')}</div></section>"""
    banner = '<div class="sample">SAMPLE PREVIEW — illustrative data, not real progress.</div>' if sample else ''
    g = state.get("git") or {}
    gitline = ""
    if g.get("branch"):
        gitline = (f"<br>GitHub: {html.escape(g['branch'])}"
                   + (f" @ {html.escape(g['last_commit'])}" if g.get("last_commit") else "")
                   + (f" — last checkpoint {html.escape(g['last_stage'])}" if g.get("last_stage") else "")
                   + (" — push pending" if g.get("pending_push") else ""))
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Build progress — {html.escape(state['project'])}</title><style>{CSS}</style></head>
<body><div class="wrap">{banner}
<header class="hero glass" aria-label="Overall — {ov}%">
<div class="ring"><svg width="170" height="170" viewBox="0 0 170 170">
<circle cx="85" cy="85" r="74" fill="none" stroke="rgba(255,255,255,.12)" stroke-width="13"/>
<circle cx="85" cy="85" r="74" fill="none" stroke="url(#g)" stroke-width="13" stroke-linecap="round"
 stroke-dasharray="{circ:.1f}" stroke-dashoffset="{circ*(1-ov/100):.1f}"/>
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#6366f1"/><stop offset="1" stop-color="#22d3ee"/></linearGradient></defs></svg>
<div class="val">{ov}%</div></div>
<div><div class="sub">Multi-Agent Website Builder</div>
<h1>{html.escape(state['project'])}</h1>
<p class="meta">Overall progress across requirements, design, backend, frontend, testing, security and deploy.<br>
Auto-refreshes every 10 seconds.{gitline} Generated by orchestrator/progress.py — fully offline, no CDN.</p></div>
</header><main class="grid">{cards}</main></div>
<script>setTimeout(()=>location.reload(),10000)</script>
</body></html>"""
    target = out or DASH
    target.write_text(doc, encoding="utf-8")
    return target

def main(argv):
    if not argv or argv[0] == "status":
        s = load()
        print(f"Project: {s['project']}  Overall: {overall(s)}%")
        g = s.get("git") or {}
        if g.get("branch"):
            print(f"Git: {g['branch']} @ {g.get('last_commit')} stage={g.get('last_stage')} pending_push={g.get('pending_push')}")
        for k, t in s["tracks"].items():
            mode = f" mode={t['mode']}" + (f" agents={t['agents']}" if t.get('agents') else "") if t.get('mode') else ""
            print(f"  {k:<14} {t['percent']:>5}%  [{t['status']}] {t['stage']}{mode}")
        return 0
    if argv[0] == "update" and len(argv) in (5, 6, 7):
        _, track, pct, stage, status = argv[:5]
        mode = argv[5] if len(argv) >= 6 else None
        agents = argv[6] if len(argv) == 7 else None
        if mode is not None and mode not in ("subagent", "agent-team"):
            print(f"unknown mode: {mode} (subagent|agent-team)"); return 2
        s = load()
        if track not in s["tracks"]:
            print(f"unknown track: {track}"); return 2
        pct = max(0, min(100, int(pct)))
        prev = s["tracks"][track]
        s["tracks"][track] = {"percent": pct, "stage": stage, "status": status,
                              "mode": mode if mode is not None else prev.get("mode"),
                              "agents": agents if agents is not None else prev.get("agents"),
                              "updated": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        save(s); render(s)
        print(f"{track} -> {pct}% ({status}); overall {overall(s)}%; dashboard rendered")
        return 0
    if argv[0] == "preview":
        s = {"project": "Sample: Persian online shop", "tracks": {
            "requirements": {"percent": 100, "stage": "approved", "status": "done", "mode": "subagent", "agents": "researcher-requirements", "updated": "sample"},
            "design": {"percent": 100, "stage": "contract frozen", "status": "done", "mode": "subagent", "agents": "architect", "updated": "sample"},
            "backend": {"percent": 70, "stage": "catalog + cart API", "status": "active", "mode": "agent-team", "agents": "backend-dev,frontend-dev", "updated": "sample"},
            "frontend": {"percent": 55, "stage": "RTL storefront + GSAP hero", "status": "active", "mode": "agent-team", "agents": "backend-dev,frontend-dev", "updated": "sample"},
            "testing": {"percent": 20, "stage": "test matrix ready", "status": "active", "mode": "subagent", "agents": "qa-tester", "updated": "sample"},
            "security": {"percent": 0, "stage": "waiting for QA", "status": "todo", "updated": None},
            "deploy": {"percent": 0, "stage": "awaiting approval (boxd.sh)", "status": "todo", "updated": None}}}
        print(f"preview: {render(s, ROOT / 'dashboard-preview.html', sample=True)}"); return 0
    if argv[0] == "render":
        print(f"dashboard: {render(load())}"); return 0
    print(__doc__); return 2

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
