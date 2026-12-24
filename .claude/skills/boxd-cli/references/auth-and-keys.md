# boxd-cli reference (user-provided original, split verbatim)

## Command shape


The surface is a nested tree. Top-level groups:

- **`machine`** (alias `m`) — everything about machines: create, list, inspect, run, connect, copy, publish ports, custom domains, networks, checkpoints, backups, resize, share, state control, remove, rename, per-machine settings, coding agent sessions (`machine agent`).
- **`snapshots`** (alias `snap`) — save machine state and spin up fast copies.
- **`disks`** — standalone storage you attach to a machine, then move to another one later.
- **`teams`** — org-scoped sub-groups of members, each with an optional default snapshot.
- **`auth`** — identity, orgs (create, rename, roster, invites), sign-in, API keys.
- **`manage`** — billing (plan, balance, activity), usage and cost, integrations, the org's wildcard domain, the org's default machine size, and the org's default backup schedule.
- **`env`** — environment variables and secrets injected into your machines.
- **`config`** — CLI settings (api-url, client-utils).
- **`feedback`** — report a boxd call that should have worked.
- **`docs` / `completions` / `version`** (`--version` / `-V` print the same), and **`upgrade`** (alias `update`): prints the command that installs the latest CLI over this one.

`remove` is the canonical delete verb everywhere, with `rm` as the alias. Common aliases: `m` (machine), `snap` (snapshots), `ls` (list), `ssh` (connect), `info` (get), `rm` (remove). `connect`, `new`, `list`/`ls` and `agent` also exist at the top level (`boxd connect <vm>`, `boxd new`, `boxd ls`, `boxd agent ...`); `fork` lives under `machine` (`boxd machine fork <vm>`).

## Working with boxd: use what it already has


Before you build something yourself — a rollback script, a tunnel, a config file holding a credential, a reminder to clean up — check whether boxd already does it. It usually does, and its version is safer and survives the session: a boxd machine is a whole persistent computer with a URL, it can be copied with its memory, saved and restored, put to sleep, given secrets (bound to the hosts they are for, so it only holds a placeholder), and told when to delete itself. Users describe outcomes, not commands, so translate what they want into these features, and say which one you used and why.

A few examples of the rule:

- **Changing a machine you can't easily rebuild** (an upgrade, a migration, an experiment): take a checkpoint first (`machine checkpoint save`), or `machine fork` it and work on the copy, so the original stays as it was.
- **A credential a machine needs** (an API key, a database password, a token): `env set NAME --secret`, plus `--domains <host>` when you know where it is sent, so the machine only holds a placeholder. Not a file you write, and never the value typed on a command line. In an org, add `--scope private` for the user's own machines: there the default scope is `shared`, which only machines shared with the org receive.
- **A copy for someone else, or several attempts in parallel**: `machine fork` (memory and running processes included); for many copies of a prepared setup, `snapshots save` once and `machine new --from-snapshot` each time.
- **An app someone should open in a browser**: the machine's own HTTPS URL, with `machine proxy` pointing at the app's port, rather than a tunnel or a web server you set up.
- **Paying only while it's used**: `machine hibernate`, or the idle timeouts in `machine config`; `remove` deletes the disk and everything on it.
- **A machine that should not outlive a task**: `--delete-after` on `machine new` (or `machine config set <vm> delete-after`), rather than counting on someone to remember.

When nothing in boxd fits, build it yourself, but look first: `boxd <command> --help` and the sections below.

## Interactive mode vs. scripts


boxd behaves differently depending on whether it's attached to a terminal:

- **In a terminal**, missing required arguments open a **picker or prompt** instead of erroring (e.g. `boxd machine remove` lists your machines to choose from), and **destructive actions ask for y/N confirmation** instead of requiring `-y`. Running bare `boxd` in a terminal drops into an **interactive REPL** (`boxd (org)>`) where you type the same commands without the `boxd` prefix (`machine ls`, `connect`, …) with full tab-completion; per-line `--org`/`--token`/`--api-url` are rejected there (they're fixed for the session).
- **In a pipe / script / CI** (or with `--json`), there are **no prompts** — a missing required arg is a clean error and destructive commands require `-y/--confirm`. **Agents should always pass every argument explicitly and use `--json`.** Never rely on a prompt in automation.
- **`-y/--confirm` exists only where boxd destroys, overwrites or reboots something:** `machine remove`/`rename`/`resize`, `snapshots remove`, `disks remove`, `machine checkpoint remove`/`restore`, `machine backup remove`/`restore`, `teams destroy`, `auth org remove-member`, `machine domain add` and `manage domain set`. Everything else takes no `-y`, including removes that only ask in a terminal (`env remove`, `auth keys remove`, `machine stop`/`reboot`): in a script they just run, and an added `-y` is a usage error.
- **Check a flag before you use it.** Flags differ between commands that look alike, so when you aren't sure a command takes a flag, run `boxd <command> --help` first rather than guessing. On a usage error (`unexpected argument`), read that command's `--help` and retry; don't try variations.

## Install


```bash
curl -fsSL https://boxd.sh/downloads/install.sh | sh
```

On Windows, in PowerShell (not cmd):

```powershell
irm https://boxd.sh/downloads/install.ps1 | iex
```

Installs to `~/.local/bin/boxd` (`~\.local\bin\boxd.exe` on Windows). Supports macOS (arm64), Linux (x86_64, arm64) and Windows (x86_64). No sudo or administrator needed. For a non-interactive install with everything, pass `--yes` (`curl … | sh -s -- --yes`), or on Windows `& ([scriptblock]::Create((irm https://boxd.sh/downloads/install.ps1))) -Yes`.

## Auth


```bash
boxd auth login                        # Browser-based device auth (one-time)
boxd auth logout                       # Remove stored credentials
boxd auth                              # Show your identity + the orgs you belong to
```

Credentials are cached locally after `login`. Any command that needs auth will auto-start the login flow if no credentials are found. For non-interactive use (CI, scripts), pass a token:

```bash
boxd --token=TOKEN <command>           # Explicit flag (hidden global)
BOXD_TOKEN=TOKEN boxd <command>        # Env var (same effect)
```

## API keys


Long-lived API keys for CI, scripts, and agent integrations. Created on-demand; the raw value is shown only once at creation time.

```bash
boxd auth keys create NAME                            # mint a new key, raw value to stdout
boxd auth keys create NAME --expires-in-secs=86400    # with expiry
boxd auth keys create NAME --org myorg                # fence the key to a specific org
boxd auth keys create NAME --kind org                 # userless service credential (org admin only)
boxd auth keys list                                   # id, name, prefix, org, kind, created by, last used, expires (alias: ls)
boxd auth keys remove NAME_OR_ID                      # revoke by key name or id (alias: rm)
```

Every key is fenced to ONE org — it never grants account-wide access. Without `--org`, the key is fenced to your active org context. `--kind member` (the default) acts as you within that org; `--kind org` is a userless service credential limited to the org's SHARED machines (requires org admin). An org key keeps working after the person who made it leaves the org, so every admin of the org sees the org's `--kind org` keys in `keys list` and can `keys remove` them; a member key stays visible to its maker only.

`keys create` writes the raw `bxd_...` value to stdout; the warning + id + expiry go to stderr. To put it straight into a GitHub secret:

```bash
KEY=$(boxd auth keys create "gh-actions deploy owner/repo")
gh secret set BOXD_API_KEY --repo owner/repo --body "$KEY"
```

### Key JSON schemas

- `auth keys create --json` → `{"id": str, "api_key": str, "expires_at": int}` (`expires_at: 0` = no expiry)
- `auth keys list --json` → `[{"id", "name", "prefix", "org", "kind", "created_by", "last_used", "expires"}, ...]` (`created_by` is `"you"` for your own keys)

## Machine tokens


A short-lived token that acts on a few machines only: for code you don't fully trust (eval workers, agents) that should run commands and move files on its assigned machine and nothing else.

```bash
boxd machine token MACHINE [MACHINE...]               # token to stdout, valid 1 hour
boxd machine token MACHINE --expires-in 2h            # 3600, 90m, 2h, ... at most 24h
BOXD_TOKEN=$(boxd machine token eval-1) python run_eval.py
```

With the token, the CLI or the SDKs (`token=` / `BOXD_TOKEN`) can run commands, copy files, start, stop and resize those machines and change their settings. They can't delete them, create or fork machines, change networks, egress or secrets, see other machines, or manage the account. The machines must be in one org. The token is pinned to the machines' ids, so renaming a machine keeps it working. A token minted with an API key never outlives that key, and removing the key ends every token minted with it. A command or file transfer still running when the token expires is ended.

The API enforces this. A command the token runs inside a machine has what any process in that machine has: on a machine that is not isolated, that includes the machine's own boxd access, which reaches the rest of the org. For code you don't trust, use isolated machines (`boxd machine new --isolated`).

- `machine token --json` → `{"token": str, "id": str, "expires_at": int, "machine_ids": [str]}`

## Global flags


- `--json` — machine-readable JSON output instead of text (only visible global flag besides `--help`)
- `--api-url=URL` / `BOXD_API_URL` — override API server (hidden; persist with `boxd config set api-url`). Each API server keeps its own login and org selection: run `boxd auth login` once per server; signing in to one doesn't sign you out of another
- `--token=X` / `BOXD_TOKEN` — auth token, overrides stored credentials (hidden global)
- `--org=NAME` — run in a specific org context (hidden global; persist with `boxd auth switch`)
- `--region=ID` / `BOXD_REGION` — the region for machine, snapshot and disk commands and the org's wildcard domain (`manage domain`); `--region all` lists every region, and only lists take it (see Regions)
