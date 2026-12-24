# Multi-Agent Website Builder

A reusable Claude Code system that builds different kinds of websites (shop,
news, ticket booking, sports, ...) from one high-level request. The system is
the product; each generated site is a test of it.

## Architecture
- **coordinator** — intake, max 5 clarifying questions, delegation, gates, state.
- **researcher-requirements** — web research (WebSearch/WebFetch, cited sources)
  + reasoning -> requirements with acceptance criteria and an MVP cut line.
- **architect** — architecture, Mermaid UML, data model, frozen OpenAPI contract,
  task board with file ownership, test matrix.
- **backend-dev / frontend-dev** — implementation runs as a real Claude Code
  Agent Team (enabled in .claude/settings.json): coordinator spawns named
  teammates backend-dev (apps/api) and frontend-dev (apps/web) from their
  custom definitions, shared task list, direct SendMessage between teammates,
  at most 2 active teammates, only after the contract is frozen + approved.
  Research/requirements and architecture are sequential specialist subagents.
- **qa-tester**, then **security-reviewer** — sequential subagents (teammates
  only if the team is still active within the max-2 rule); defects become
  tasks for the owning teammate/agent, QA retests, max 2 attempts per defect.
- Fallback: ordinary subagents for implementation only if Agent Teams is
  unavailable/fails (one respawn max, lead relays messages); the fallback is
  recorded in run log, dashboard, and final report. Dashboard shows execution
  mode (subagent vs agent-team + teammate names) per track.
- **deployer** — after QA+security pass and your explicit approval, deploys
  to your boxd.sh VM/domain (deploy skill + bundled boxd-cli skill: concise
  entry preloaded, full original split under references/ for progressive
  disclosure). Checkpoint/fork before risky deploys; machine removal,
  billing, sharing, and API keys need separate explicit approval.
- **orchestrator/progress.py** — stdlib Python; state.json -> overall + per-track
  progress bars in dashboard.html. No dependency on Agent Teams hooks.

## Deterministic scripts & hooks
Repetitive work is code, not model memory (Claude Code hooks run shell
commands deterministically at lifecycle points; skills bundle scripts whose
output, not code, enters context):
- `orchestrator/preflight.py` — git/gh/python/node/boxd presence+auth, branch,
  pending push/deploy status. Never prints secret values.
- `orchestrator/validate.py` — agent/skill frontmatter, JSON, state, OpenAPI
  structure; nonzero exit with concise errors. Run before checkpoints.
- Hooks in `.claude/settings.json`: SessionStart prints state+preflight;
  PreToolUse blocks edits to .env/secrets/.git and destructive commands
  (force-push, reset --hard, rm -rf, boxd machine remove without an approval
  marker); SubagentStart/Stop append run-log lines and re-render dashboard.
- Hook commands use `python` with ${CLAUDE_PROJECT_DIR} paths. On Windows, if
  `python` is not on PATH, replace `python` with `py -3` in settings.json.
- Dynamic workflows are NOT used: they need paid/API access and must not be
  a dependency on the DeepSeek/9Router route.

## Context isolation
Each agent preloads only its role skills via frontmatter `skills:` and has a
restricted tool list (UI skills only in frontend-dev, research tools only in
researcher, testing only in QA, security only in security-reviewer). Shared
CLAUDE.md stays tiny. Design budget: 200K context, small task packets,
summaries between agents, long logs on disk.

## Language rule
Internal prompts/docs/comments/logs are English. Generated sites may show
Persian RTL text; agents never read Persian content files back into context.

## Run
1. Open this folder in Claude Code.
2. Give ONLY a topic + brief description, e.g.
   `/build-site Build a Persian RTL online shop`
   (plain language works too: "Build me a Persian RTL online shop").
   Questions, research, requirements, UML/OpenAPI, approval gates, Agent
   Team implementation, QA/security, dashboard updates, and GitHub stage
   checkpoints are built-in defaults — do not spell them out.
3. Answer the coordinator's clarifying questions; approve the two gates.
4. Watch progress: open dashboard.html (re-rendered after each stage), or
   `python orchestrator/progress.py status`.
5. After the final report the coordinator asks once about deploying to
   boxd.sh; approve only if you want it live.

## Tests
`python -m unittest discover tests`

## Imported ready-made components
Real imports live in .claude/skills/ (frontend-design, gsap-core,
webapp-testing with corrected server helper, skill-creator light, Emil
animate/review-animations, Ponytail lite), each with upstream license and
marked local guardrails. ui-ux-pro-max is an optional gated install script
(pinned commit). MCP servers are in .mcp.json.example (Playwright isolated +
pinned, Context7, Blender disabled/gated). Full table: THIRD_PARTY.md.
Skill isolation is enforced by agent frontmatter + restricted tools.

## Dashboard
dashboard.html is a polished offline glassmorphism dashboard (progress ring,
per-track cards, status pills, auto-refresh 10s), rendered by
`python orchestrator/progress.py render`. `progress.py preview` writes
dashboard-preview.html with clearly labeled sample data.

## GitHub stage checkpoints
The coordinator (only) commits + pushes after every stage, so the test
project's progress is visible in repo history: 01 intake, 02 research +
requirements, 03 architecture/UML/OpenAPI/task board, 04 backend,
05 frontend, 06 QA, 07 security, 08 defect fixes/retest, 09 final docs,
10 deploy (only if you approved deployment).
Setup once: `gh auth login`. On first run, if there is no GitHub remote,
the coordinator asks for repo name + visibility (private by default)
before `gh repo create`. Work happens on branch `build/<domain-slug>`
(main only if you explicitly choose it). Each checkpoint secret-scans
staged files (fail-closed), adds only that stage's owned paths +
state/dashboard, and pushes; never force-push, never commit `.env`/secrets.
Offline: commits queue locally with `pending_push` in state and are pushed
at the next successful checkpoint; `--no-push` on checkpoint.py disables
pushing deliberately. A PR is opened only with your approval. Details:
`.claude/skills/git-workflow/SKILL.md`.
