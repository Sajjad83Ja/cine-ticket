#!/usr/bin/env python3
"""Deterministic validation of agents/skills/JSON/OpenAPI/state. Stdlib only.
Usage: validate.py [root]  -> exit 0 ok, 1 with concise error list.
No model judgment: same input, same result, every run.
"""
import json, re, sys
from pathlib import Path

def frontmatter(text):
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end < 0:
        return None
    fm = {}
    for line in text[3:end].splitlines():
        m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if m:
            fm[m.group(1)] = m.group(2).strip()
    return fm

def validate(root):
    root = Path(root); errors = []
    for kind in ("agents", "skills"):
        base = root / ".claude" / kind
        files = sorted(base.glob("*.md")) if kind == "agents" else sorted(base.glob("*/SKILL.md"))
        for f in files:
            fm = frontmatter(f.read_text(encoding="utf-8", errors="replace"))
            if fm is None:
                errors.append(f"{f.relative_to(root)}: missing frontmatter"); continue
            for req in ("name", "description"):
                if not fm.get(req):
                    errors.append(f"{f.relative_to(root)}: frontmatter missing '{req}'")
            if kind == "skills" and fm.get("name") and fm["name"] != f.parent.name:
                errors.append(f"{f.relative_to(root)}: name '{fm['name']}' != folder '{f.parent.name}'")
    for jf in [root/".claude/settings.json", root/"orchestrator/state.json", root/".mcp.json.example"]:
        if jf.exists():
            try: json.loads(jf.read_text(encoding="utf-8"))
            except Exception as e: errors.append(f"{jf.relative_to(root)}: invalid JSON ({e})")
    state_f = root / "orchestrator/state.json"
    if state_f.exists():
        try:
            st = json.loads(state_f.read_text(encoding="utf-8"))
            for track, t in (st.get("tracks") or {}).items():
                p = t.get("percent")
                if not isinstance(p, (int, float)) or not 0 <= p <= 100:
                    errors.append(f"state.json: track {track} percent invalid: {p!r}")
                if t.get("status") not in ("todo", "active", "blocked", "done"):
                    errors.append(f"state.json: track {track} status invalid: {t.get('status')!r}")
        except Exception:
            pass  # already reported as invalid JSON
    for oa in list(root.glob("api/*/openapi.y*ml")) + list(root.glob("templates/openapi.y*ml")):
        text = oa.read_text(encoding="utf-8", errors="replace")
        if not re.search(r"(?m)^openapi:\s*3\.", text):
            errors.append(f"{oa.relative_to(root)}: missing 'openapi: 3.x'")
        if not re.search(r"(?m)^paths:", text):
            errors.append(f"{oa.relative_to(root)}: missing 'paths:'")
        if "\t" in text:
            errors.append(f"{oa.relative_to(root)}: tabs in YAML")
    return errors

def main(argv):
    root = Path(argv[0]) if argv else Path(__file__).resolve().parent.parent
    errors = validate(root)
    if errors:
        print("VALIDATION FAILED:"); [print(" -", e) for e in errors]; return 1
    print("validation ok: agents, skills, JSON, state, OpenAPI structure")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
