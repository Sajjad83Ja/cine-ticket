---
name: build-site
description: Use for ANY request to build/create/make a website, web app, shop, news site, booking/ticket/sports/portfolio site — even a one-line topic with a brief description. Runs the full multi-agent workflow (questions, research, requirements, UML/OpenAPI, gates, Agent Team implementation, QA/security, dashboard, GitHub checkpoints, gated deploy) as built-in defaults; the user never needs to spell them out.
---

# build-site workflow
Defaults: every step below applies automatically to a short topic+brief
request. Never ask the user to specify workflow, gates, dashboard, GitHub,
or deploy behavior.
0. Preflight (deterministic): coordinator runs orchestrator/preflight.py
   (git/gh/python/node/boxd status, no secrets printed) and
   orchestrator/validate.py; hooks log subagents, render the dashboard, and
   block secret edits/destructive commands automatically.
1. Intake: coordinator restates the request; ask at most 5 clarifying questions
   (domain, users/scale, must-haves, stack, language/RTL). Wait for answers.
2. Research + requirements (researcher-requirements as a sequential specialist
   subagent): bounded browser-first research via Playwright MCP (max 3
   searches, 6 sources, 12 research tool calls; WebSearch/WebFetch fallback
   only) + reasoning -> docs/<project>/research-notes.md, requirements.md.
   Research notes are written incrementally. Watchdog: if the researcher is
   Blocked or makes no tool/file progress for about 5 minutes, stop it,
   inspect partial files, rerun once smaller, then use the UNVERIFIED
   fallback instead of waiting.
   GATE: human approves requirements and MVP cut line.
3. Design (architect as a sequential specialist subagent): architecture.md,
   Mermaid UML, data model, api/<project>/openapi.yaml, task-board.md,
   test-matrix.md. GATE: human approves architecture + frozen API contract.
4. Implementation — REAL AGENT TEAM (mandatory, not ordinary subagents):
   coordinator creates a Claude Code Agent Team and spawns named teammates
   backend-dev (owns apps/api) and frontend-dev (owns apps/web) from their
   custom agent definitions, with a shared task list and direct SendMessage
   communication between teammates. At most 2 active teammates (provider
   concurrency). Contract stays frozen; contract questions go teammate-to-
   teammate first, changes need architect + coordinator gate.
5. QA (qa-tester) then security (security-reviewer), sequentially as
   specialist subagents (teammates only if the team is still active and the
   max-2 rule is preserved).
6. Defect loop: defects as tasks -> owning teammate/agent fixes -> QA
   retests. Max 2 attempts per defect.
Fallback: if Agent Teams is unavailable or fails (after at most one respawn),
coordinator may implement with ordinary subagents, but must record the
fallback honestly in orchestrator/run-log.md, dashboard state, and the final
report; lead relays messages if direct SendMessage fails. Record execution
mode per stage (subagent | agent-team + names) via progress.py update.
Coordinator is the sole git/GitHub checkpoint owner; teammates never commit
or push.
7. Final report: what was built, test results, run commands, remaining risks.
8. Deploy (gated): only after QA + security pass, ask the user once for
   explicit deploy approval. If approved, delegate to the deployer agent
   (deploy + bundled boxd-cli skills; checkpoint/fork before risky deploy). Record live URL + deployed commit in state/dashboard/
   run log. If not approved, finish without deploying.
GitHub checkpoints (coordinator only, git-workflow skill): at run start verify
git/gh auth/remote and create branch build/<domain-slug>. After every stage:
update progress, render dashboard, then commit + push that stage with
`python orchestrator/checkpoint.py <NN-stage> "<message>" --paths <owned paths>`
(01 intake, 02 research+requirements, 03 architecture/UML/OpenAPI/task board,
04 backend, 05 frontend, 06 QA, 07 security, 08 defect fixes/retest,
09 final docs/dashboard, 10 deploy if approved). Parallel backend/frontend: checkpoint each track
separately when it finishes, adding only its folder. Secret scan fail-closed;
never force-push; push failure = local commit + pending_push, reported.
Domain-agnostic: shop, news, ticket booking, sports, booking, portfolio — same
workflow, only the research and requirements change.
