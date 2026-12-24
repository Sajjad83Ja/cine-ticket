# Multi-Agent Website Builder — shared rules (keep tiny)

- SHORT PROMPT CONTRACT: the user gives ONLY a site topic + brief description
  (e.g. "/build-site Build a Persian RTL online shop", or the same in plain
  language). Everything else in this file and the build-site skill is a
  default that applies automatically — never ask the user to restate the
  workflow, gates, dashboard, GitHub checkpoints, or deploy steps.

- Internal language: English only — prompts, agent instructions, comments, logs, docs.
  Generated sites may show Persian RTL text; never read Persian content files back
  into context. Verify them with scripts/tests instead.
- Context budget: design for 200K. Coordinator sees summaries + state only.
  Each specialist gets a small task packet (requirement excerpt, contract, owned
  files, acceptance criteria). Long logs stay on disk; pass summaries.
  Credit guard: one specialist at a time outside implementation; do not reread
  the whole repo or preload unrelated skills; stop at every approval gate and
  report stage, files changed, and next step before continuing. A retry after
  a blocked stage needs a smaller packet, never the same packet again.
- Execution modes: requirements/research and architecture run as sequential
  specialist subagents (they depend on each other). Implementation, after the
  API contract is frozen AND the human approves, MUST use a real Claude Code
  Agent Team: coordinator (lead) spawns named teammates backend-dev and
  frontend-dev from their custom agent definitions, with a shared task list,
  direct SendMessage communication, and separate ownership (apps/api vs
  apps/web). At most 2 active teammates (provider concurrency limit).
- QA and security run sequentially as specialist subagents after implementation
  (or as teammates only if the team is still active and the max-2 rule holds).
  Defects go back to the owning teammate/agent; QA retests.
- Agent Teams fallback: only if Agent Teams is unavailable or fails may the
  coordinator fall back to ordinary subagents. Record the fallback honestly in
  orchestrator/run-log.md, the dashboard state, and the final report. Respawn
  a failed teammate at most once; if direct messaging fails, the lead relays.
- Record execution mode per stage (subagent | agent-team + teammate names) in
  state via progress.py update; the dashboard shows it per track.
- File ownership: an agent edits only its owned paths. Contract changes need the
  architect + coordinator approval gate.
- Approval gates: requirements and API contract need human approval before coding.
- Research is browser-first and bounded: Playwright MCP, max 3 searches / 6
  sources / 12 research tool calls, notes written incrementally;
  WebSearch/WebFetch are fallback only. Watchdog: a Blocked specialist with
  no tool/file progress for about 5 minutes is stopped, partial files are
  inspected, the stage is rerun once smaller, then the documented fallback
  is used. Never wait silently and burn credits.
- Defect loop: QA/security report defects as tasks; owner fixes; QA retests.
  Max 2 repair attempts per defect, then escalate to the human.
- Progress: update orchestrator/state.json via orchestrator/progress.py after each
  stage and re-render dashboard.html. Never depend on Agent Teams task hooks.
- Output budgets: requirements <= 300 lines, architecture <= 400 lines,
  OpenAPI only endpoints the MVP needs. Always state the MVP cut line.
- GitHub checkpoints: coordinator only runs git/gh (specialists never commit
  or push). Branch build/<domain-slug>; commit + push after every stage via
  orchestrator/checkpoint.py (secret scan fail-closed, owned paths only,
  never force-push, never commit .env/secrets). See git-workflow skill.
- Deploy: after QA + security pass and the final report, ask once for explicit
  deploy approval; only then delegate to the deployer agent (boxd.sh, deploy
  skill). No approval = no deploy. Checkpoint 10-deploy records URL + commit.
- Deterministic work goes to scripts/hooks, not model memory: preflight
  (orchestrator/preflight.py) at run start, validate.py before checkpoints,
  progress/checkpoint/secret-scan scripts for state and GitHub, and hooks in
  .claude/settings.json (SessionStart state summary, PreToolUse blocks on
  secret files and destructive commands, SubagentStart/Stop run-log +
  dashboard render). Model judgment is for requirements, design, code, QA.
  Do not use dynamic workflows (paid/API) as a dependency on this route.
