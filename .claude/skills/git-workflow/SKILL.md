---
name: git-workflow
description: GitHub stage checkpoints — coordinator commits and pushes after every build stage so progress is visible in repo history.
---

# GitHub stage checkpoints (coordinator only)

Only the coordinator runs git/gh commands. Specialist agents never commit,
push, branch, or change git config — this avoids parallel git conflicts.
Never force-push. Never commit secrets. Commit messages are English.
Run git/gh setup commands ONE per Bash call. Never chain branch creation,
repo creation, remote checks, or pushes with `&&`; chained public-repo
creation can be blocked by auto-mode safety classifiers and hides which step
failed. If a single command is blocked, stop and ask the user to approve
that exact command; do not silently skip GitHub setup and continue for a
long stage without recording pending GitHub setup in state/run log.

## Run start (before intake questions are answered)
Use `python orchestrator/preflight.py` for status. Do not invent chained
git/gh inspection pipelines.
1. If preflight shows a remote and the user supplied the repository URL,
   GitHub setup is already done: do not create a repo and do not re-inspect
   with shell pipelines. Create/switch the run branch with one command.
2. Not a git repo: `git init`, ensure the strong `.gitignore` exists
   (`.env*` except `.env.example`, keys, `node_modules/`, build output,
   `.playwright-mcp/`, caches, local DBs).
3. `gh` not authenticated: STOP and tell the user to run `gh auth login`
   once themselves. Never ask for a token in chat.
4. No GitHub remote: ask the user to create the empty repository manually
   and provide its URL, then add it with one `git remote add origin <url>`
   command. Do not use `gh repo create` unless the user explicitly asks;
   auto-mode classifiers often block public-repo creation.
5. Create/switch to the run branch: `git switch -c build/<domain-slug>`
   (e.g. `build/online-shop`). Use `main` only if the user explicitly
   chooses it. If the branch exists, switch to it and report its state.
6. Record branch + remote URL in `orchestrator/state.json` (`git` object)
   via the checkpoint helper; render the dashboard.

## Checkpoint after every stage
Update progress state + render `dashboard.html` FIRST, then checkpoint so
the dashboard in history matches the stage. Use the helper (it secret-scans
staged files, commits only the paths you list, pushes, and records the
commit hash in state + run log):

```bash
python orchestrator/checkpoint.py <NN-stage> "<message>" --paths <owned paths...>
# example:
python orchestrator/checkpoint.py 02-research "docs(shop): research and requirements" \
  --paths docs/online-shop orchestrator/state.json dashboard.html
```

Checkpoints (conventional English messages):
| # | Stage | Example message |
|---|---|---|
| 01 | intake/questions | `docs(shop): intake and clarifying answers` |
| 02 | research + requirements | `docs(shop): research and requirements` |
| 03 | architecture/UML/OpenAPI/task board | `docs(shop): architecture, UML and API contract` |
| 04 | backend | `feat(api): backend MVP` |
| 05 | frontend | `feat(web): frontend MVP` |
| 06 | QA tests | `test: QA suite and results` |
| 07 | security review | `docs(security): security review` |
| 08 | defect fixes + retest | `fix: defect fixes and retest` |
| 09 | final docs + dashboard | `docs: final report and dashboard` |
| 10 | deploy to boxd.sh (only if user approved) | `docs(deploy): live at <url> @ <commit>` |

Rules:
- `git add` only the stage's owned paths + `orchestrator/state.json` +
  `dashboard.html`. Never `git add -A` blindly.
- Backend/frontend in parallel (max 2): coordinator checkpoints each track
  separately when that track finishes, adding only that track's folder.
- Secret scan is fail-closed: if `orchestrator/secret_scan.py` flags a
  staged file (`.env`, key/token patterns, private keys), do not commit;
  remove/ignore the file, rotate anything real that was exposed, report.
- Nothing to commit at a checkpoint: say so, record it, move on — never
  make empty commits unless the user asks.

## Push failures / offline
If push fails (offline, auth, rejected): keep the local commit, set
`pending_push` in state, report honestly which checkpoints are local-only,
and retry `git push` at the next checkpoint. Never force-push to fix a
rejection; pull/rebase only with user approval.

## Finish
Push the branch. Open a PR with `gh pr create` ONLY if the user approves.
Otherwise report branch, remote URL, last commit hash, and the compare URL
(`https://github.com/<owner>/<repo>/compare/main...build/<domain-slug>`)
when derivable from the remote.

Note: checkpoint.py records hash/branch in state + run-log after committing
and stages them; they are included in the next checkpoint. After the last
checkpoint (10-deploy if deployed, else 09), run one last checkpoint
`final-record` with paths
`orchestrator/state.json orchestrator/run-log.md dashboard.html` so the final
record is also committed and pushed.
