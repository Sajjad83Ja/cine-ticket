---
name: boxd-cli
description: Deploy and manage the user's boxd.sh machines with the external boxd CLI. Use for the deploy stage: auth check, machine list/create/fork, copy/run, publish port/domain, env/secrets, health check and rollback. Concise entry; full original reference is split under references/ and loaded only when needed.
---

# boxd CLI — deploy entry (concise)

User-provided skill, vendored 2026-12-24 and split for progressive
disclosure: this file is all the deployer preloads. The full original
(913 lines, ~90 KB) lives verbatim under `references/`; read ONLY the
section you need, never the whole set:
- `references/auth-and-keys.md` — install, auth, API keys, machine tokens, flags
- `references/machines.md` — lifecycle, snapshots, checkpoints, disks, backups
- `references/exec-and-files.md` — exec, cp, connect/SSH, computer use
- `references/publishing-and-env.md` — proxy ports, custom domains, env/secrets
- `references/orgs-teams-settings.md` — orgs/sharing, regions, teams, settings
- `references/agents-and-workflows.md` — in-VM agents, workflows, debug, env notes

boxd machines are full Linux computers in the cloud (~2s boot), each live at
`https://<name>.boxd.sh` with automatic HTTPS. This is the EXTERNAL CLI (runs
on the user's machine); `boxd <cmd> --help` is authoritative for syntax.
Agents always pass every argument explicitly and use `--json`; never rely on
interactive prompts. Check `--help` before guessing a flag.

## Safety gates (this project, override convenience)
- Deploy approval covers ONLY deploying to the named machine/domain.
- NEVER without separate explicit user approval: remove/destroy a machine,
  change billing/plan, share a machine or change org/team membership, create
  or revoke API keys, set delete-after/auto-destroy, restore a backup or
  checkpoint over a live machine.
- Before a risky deploy to an existing machine, take a checkpoint
  (`boxd machine checkpoint save <vm> before-deploy-<date>`) or fork it and
  deploy to the fork first. State the rollback path before starting.
- Secrets: use `boxd env set NAME --secret` (value by reference `"$VAR"` or
  CLI prompt, never typed literally, never in chat/commits/logs). Add
  `--domains <host>` when the destination host is known; in an org add
  `--scope private` for the user's own machines. Never print secret values;
  `env list` shows sealed secrets as `(sealed)` — keep it that way.

## Auth check
```bash
boxd --version
boxd auth            # identity + orgs; if not signed in, user runs: boxd auth login
```
Never ask for tokens in chat. If auth fails, stop and tell the user to run
`boxd auth login` themselves.

## Machines: list / create / fork
```bash
boxd machine list --json
boxd machine get <vm> --json          # status, url, size, domains
boxd machine new <name> --json        # only if user approved a NEW machine
boxd machine fork <vm> <vm>-experiment --json   # safe copy incl. memory/processes
boxd machine checkpoint save <vm> before-deploy  # in-place save point
```
Poll `machine get --json` until `status: running` if boot says `starting`.
Sizes: 1 vCPU/4G, 2/8G, 4/16G, 8/32G (resize reboots; approval needed).

## Copy and run
```bash
boxd machine cp -r ./apps <vm>:~                 # lands as /home/boxd/apps (folder INTO dest)
boxd machine cp ./file <vm>:/tmp/file             # root-owned dest: /tmp then sudo mv via exec
boxd machine exec <vm> -- 'cd /home/boxd/app && <cmd>'
boxd machine exec <vm> --json -- <cmd>            # {"output": ..., "exit_code": N}
```
`--` separator is required; quote shell constructs. Exit codes forward.
Long steps (>10s): split into discrete exec calls, stream with `tee` to a
log, never pipe through tail/grep at top level. Prefer deploying the exact
checkpointed git commit (clone/pull on the machine) over copying a dirty tree;
for private GitHub repos use the `oauth2:$TOKEN@` URL form (see
references/exec-and-files.md) with the token from env, never printed.

## Publish port / domain
```bash
boxd machine proxy set-port --vm <vm> --port <app-port>   # https://<vm>.boxd.sh -> port
boxd machine proxy add api --vm <vm> --port 3001          # api.<vm>.boxd.sh
boxd machine proxy list --vm <vm>
boxd machine domain add app.example.com --vm <vm> --confirm  # only after DNS records exist; approval needed
```

## Env and secrets
```bash
boxd env set APP_ENV production                       # cleartext, readable back
boxd env set SOME_KEY "$SOME_KEY" --secret --domains api.example.com
boxd env push <vm> --file .env --dest ~/app/.env      # one machine, chmod 600
boxd env list                                         # secrets show (sealed)
```
Restart the app after setting vars; they inject at process/shell start.

## Deploy a web app (workflow)
1. Confirm gate: QA + security passed, user approved deploy to THIS machine/domain.
2. `boxd auth`, `boxd machine get <vm> --json`; checkpoint or fork first.
3. Ship the exact commit (git pull/clone on machine, or `machine cp -r`).
4. Install deps and build in discrete exec steps; set env/secrets as above.
5. Run under a process manager / nohup with logs; `proxy set-port` to app port.
6. Health: HTTPS 200 on the real URL + smoke critical journeys + log check
   (`machine exec <vm> -- 'curl -s http://localhost:<port>'`, journalctl).
7. Report live URL + deployed commit + smoke results to coordinator.
Rollback: restore the checkpoint, or redeploy previous commit and restart;
verify it serves before reporting. Max 2 deploy attempts, then escalate.
Debug a crashed service: get -> journalctl -> `ss -tlnp` -> curl localhost ->
`proxy list` (details in references/agents-and-workflows.md).
