---
name: deploy
description: Deploy the finished website to the user's boxd.sh VM/domain after QA and security pass and the user explicitly approves deployment.
---

# Deploy (boxd.sh)

Gate — all required before starting:
1. QA passed (test matrix green or defects accepted by the user).
2. Security review passed (no open high/critical findings).
3. The user explicitly approved deployment in this run. Approval to build
   is not approval to deploy; ask once, after the final report.

## boxd-cli skill (bundled)
The user's own boxd skill is vendored at `.claude/skills/boxd-cli/`: a concise
deploy entry (preloaded) plus the full original split under `references/`.
Follow it for every boxd-specific step; read only the reference section you
need. Safety gates there override convenience: deploy approval covers only
the named machine/domain — never remove/destroy a machine, change billing,
share a machine, or create/revoke API keys without separate explicit user
approval. Prefer checkpoint/fork before a risky deploy. If the user approves
removing a machine, coordinator writes its exact name into
`orchestrator/.deploy-approved` first (the block_dangerous hook enforces it).

## Generic safe-deploy checklist (around the boxd skill's steps)
1. Preflight: working tree clean, deployed commit known, build passes
   locally, production build artifacts produced by the project's own build
   command. State the rollback plan (previous commit/release to restore)
   before touching the server.
2. Config: env vars set server-side only (boxd skill's mechanism or server
   env file with restricted permissions). Never commit `.env`, never print
   secret values in logs/reports/chat.
3. Data: back up the database before any migration; run migrations once,
   in order; verify row counts / a read query after.
4. Release: deploy the exact checkpointed commit; restart/reload the app
   process per the boxd skill; keep the previous release available for
   rollback until smoke tests pass.
5. Verify: health endpoint or homepage returns 200 over HTTPS on the real
   domain; smoke test the critical user journeys (home, one read flow, one
   write flow) on the live URL; check server logs for new errors.
6. Record: live URL, deployed commit hash, timestamp, smoke results go to
   the coordinator, who writes them into `orchestrator/state.json`
   (`deploy` object + deploy track 100%), re-renders the dashboard, appends
   to `orchestrator/run-log.md`, and makes GitHub checkpoint `10-deploy`.
7. Failure: if health/smoke fails, roll back to the previous release,
   verify it serves, then report what failed with log excerpts (secrets
   redacted). Max 2 deploy attempts, then escalate to the user.
