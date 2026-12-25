# Third-party components

Imported ready-made skills/MCP configs, vetted 2026-12-22/24. Vendored files
keep their upstream license file in the skill folder; local modifications are
marked "Local addendum/guardrails (this project, not upstream)".

| Component | Source | Commit/version | License | Status | Used by |
|---|---|---|---|---|---|
| frontend-design | github.com/anthropics/skills | 719bc4d | Apache-2.0 | **Vendored** + local RTL/budget addendum | frontend-dev |
| gsap-core | github.com/greensock/gsap-skills | aed9cfd | MIT | **Vendored** | frontend-dev |
| webapp-testing | github.com/anthropics/skills | 719bc4d | Apache-2.0 | **Vendored**, with_server.py locally corrected (log draining + process-tree kill) | qa-tester |
| skill-creator (light) | github.com/anthropics/skills | 719bc4d | Apache-2.0 | **Vendored light**: SKILL.md + quick_validate.py only, no eval loop by default | coordinator |
| ui-ux-pro-max | github.com/nextlevelbuilder/ui-ux-pro-max-skill | ac91467 | MIT | **Install-script** (pinned, ~4 MB upstream, not vendored); optional gated design-system pass | frontend-dev only |
| animate, review-animations (Emil Kowalski) | github.com/emilkowalski/skills | 82d613b | MIT | **Vendored**, gated post-implementation | frontend-dev |
| ponytail (lite) | github.com/DietrichGebert/ponytail | c018488 | MIT | **Vendored**, lite level only, implementation agents only | backend-dev, frontend-dev |
| boxd-cli | User-provided (Sajjad's own skill from a real boxd.sh deployment, uploaded 2026-12-24) | original 913 lines / ~90 KB | User's own | **Vendored split**: concise deploy entry SKILL.md + full original verbatim under references/ (progressive disclosure) | deployer |
| Playwright MCP | github.com/microsoft/playwright-mcp | @playwright/mcp@0.0.87 | Apache-2.0 | **Config example** (.mcp.json.example): --isolated --headless, unsafe/evaluate tools denied in .claude/settings.json | qa-tester |
| Context7 MCP | github.com/upstash/context7 | @upstash/context7-mcp@4.9.14 | MIT | **Config example**; API key only via env, never in repo | frontend/backend (docs) |
| mcp-for-blender | github.com/ahujasid/mcp-for-blender | unpinned, disabled | GPL-3.0-or-later | **Optional gated**: 3d-specialist agent disabled by default, config example disabled, safe mode + telemetry off, procedural/Poly Haven only | 3d-specialist |
| Cloudflare security-audit-skill | github.com/cloudflare/security-audit-skill | ff8913c reviewed | MIT | **Not vendored** (~2 MB, full audit = 120-150 agents); guidance pattern only in local security-review skill | security-reviewer |
| GSAP + Lenis libraries | gsap.com / github.com/darkroomengineering/lenis | per project | GSAP standard license / MIT | Installed per generated project via npm | frontend-dev |
| Vazirmatn font | github.com/rastikerdar/vazirmatn | per project | OFL | Per generated project | frontend-dev |
| Markazi Text font | github.com/BornaIz/markazitext (via @fontsource/markazi-text 6.0.0) | 6.0.0 | OFL-1.1 | Self-hosted in `apps/web/public/fonts/markazi/` with OFL.txt (hero Persian display type) | frontend-dev |

Rejected (would replace or bloat the graded system): gstack, agency-agents,
claude-mem, Webild, Google Flow, Anime.js (duplicates GSAP), Hallmark alongside
frontend-design (only as replacement), Awwwards/Dribbble/MotionSites as code
sources (inspiration only, assets belong to their creators).
