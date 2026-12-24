# boxd-cli reference (user-provided original, split verbatim)

## Delegating work to in-VM agents


### Coding agent sessions: `boxd agent`

`boxd agent` (same as `boxd machine agent`) runs Claude Code, Codex or Antigravity in a machine as a **session**: one conversation with one agent. Each message runs as a **turn**, one at a time, and everything a turn does (the reply as it is written, tool calls and their results, the plan, token usage, how it ended) comes back as **events** numbered by `seq`. The agent runs in the machine and keeps working when the CLI exits or the connection drops; `watch --after SEQ` catches up from the last event seen. Prefer this to `claude -p` over `exec` for anything long or that you want to follow.

```bash
boxd agent harnesses myvm                                   # what myvm can run: claude-code, codex, antigravity (with versions and the --effort levels each takes)
boxd agent run myvm claude-code "Summarize the open issues" --json   # one task start to finish: {reply, reason, error, usage, session_id, harness, model, effort}; exit 0 only when `done`; the session is closed after unless --keep, once any commands the agent left running in the background are done (`closes_when_done` and `background` in the JSON)
SESSION=$(boxd agent start myvm claude-code --cwd /home/boxd/app --json | jq -r .id)   # also --model, --effort, --instructions, -e KEY=VALUE
boxd agent send myvm $SESSION "Build a Flask API on port 8000" --watch   # follow the turn; exit 0 when it ends `done`, 1 otherwise
boxd agent send myvm $SESSION "also add tests" --now        # into the running turn; without --now it queues as a turn of its own
boxd agent send myvm $SESSION "Add a /health endpoint" --timeout 900 --max-steps 100   # limits for the turn it starts
cat task.md | boxd agent send myvm $SESSION -               # the message from stdin
boxd agent watch myvm $SESSION --after 42 --json            # events after seq 42, one JSON object per line, then follow (--no-follow returns)
boxd agent interrupt myvm $SESSION                          # stop the running turn (--clear-queue drops the waiting messages too; --turn N stops only turn N, running or still waiting)
boxd agent get myvm $SESSION --json                         # state (idle/running/closed/failed), turn, queued, last_seq, effort, error
boxd agent list myvm --all                                  # every session, closed and failed ones too (alias: ls)
boxd agent close myvm $SESSION                              # end it; its events stay readable (--when-done: only once its work is done, background commands included)
boxd agent runs [myvm] --since 24h --json                   # finished turns, newest first, from the run history (30 days, deleted machines too), with their agent, model and effort: never wakes a machine
```

- **Run `--watch` and `watch` in the background** (`run_in_background: true`), like any long `exec`: they stream for as long as the turn runs. Stopping them stops the view, never the agent.
- **The machine stays awake while a turn runs**, even with no network traffic, so no idle-timer change is needed for a session. A stop or reboot ends the running turn as `interrupted`; the session stays, and its next message continues the conversation.
- **Right after `machine new`** (or a start), the machine's coding agent service takes a few seconds to come up. The agent verbs wait for it, up to 30 s (a line on stderr says so, not with `--json`), so `boxd new` followed at once by `boxd agent run` works.
- **The agent acts without approvals**, as the machine's user. It gets the machine's env vars and secrets as they are at `start`, plus `-e`. For a key, set `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` with `env set ... --secret --domains api.anthropic.com` (or `api.openai.com`, `generativelanguage.googleapis.com`) so the machine only holds a placeholder; without a key the agent uses the Claude / ChatGPT / Google login boxd serves into the user's private machines. Shared and isolated machines have no such login: give them the key, with `--scope shared` for a shared machine and `--scope private` for an isolated one, since a secret set in the other scope never reaches the machine.
- **`--effort LEVEL`** (on `start` and `run`) sets how hard the agent thinks: Claude Code and Antigravity take `low`, `medium`, `high`, `xhigh` or `max`, Codex `minimal`, `low`, `medium`, `high` or `xhigh` (a model may take fewer). `harnesses` lists them; leave it out for the agent's own default (shown as `-`).
- `--max-steps` counts model calls for Claude Code and tool calls for Codex and Antigravity. Sessions belong to the machine: anyone who can exec into it can read and drive them. Isolated machines work from the laptop. OpenCode can't run as a session yet.
- **For one task with its answer back** (a script, an automation, another agent delegating), use `run`: the reply goes to stdout and the progress to stderr, and Ctrl-C stops the turn. Use `start`/`send`/`watch` to follow or steer a longer piece of work.
- The SDKs have the same calls as `boxd.machines.agents` (`run` too); docs: https://docs.boxd.sh/guides/agents

### `claude -p` through exec

Start Claude Code inside a machine non-interactively. Capture the session ID for follow-ups.

> Always redirect stdin with `< /dev/null` when launching `claude -p` via `machine exec`. Otherwise Claude waits 3s for stdin context and prints a warning before proceeding.

```bash
# Start a task — capture session ID
RESULT=$(boxd machine exec myvm -- 'claude -p --output-format json "Build a Flask API on port 8000" --dangerously-skip-permissions < /dev/null 2>/dev/null')
SESSION_ID=$(echo "$RESULT" | jq -r .session_id)

# Follow up on the same session (preserves conversation context)
boxd machine exec myvm -- "claude -p --resume $SESSION_ID \"Add a /health endpoint\" --dangerously-skip-permissions < /dev/null"

# User can resume interactively
ssh myvm.boxd
claude --resume <session_id>
```

Session data persists on the machine's disk across reboots and standby.

### Multi-machine parallel delegation

```bash
boxd machine new task-1 --json
boxd machine new task-2 --json
boxd machine new task-3 --json

# Fan out
boxd machine exec task-1 -- 'claude -p --output-format json "Build auth service" --dangerously-skip-permissions < /dev/null' &
boxd machine exec task-2 -- 'claude -p --output-format json "Build payments API" --dangerously-skip-permissions < /dev/null' &
boxd machine exec task-3 -- 'claude -p --output-format json "Build dashboard" --dangerously-skip-permissions < /dev/null' &
wait

# Each machine is live at https://task-N.boxd.sh
```

## Common workflows


### Deploy a web app

```bash
boxd machine new myapp --json
boxd machine cp -r ./myproject myapp:~                # lands as /home/boxd/myproject (cp -r puts the folder INTO the destination)
boxd machine exec myapp -- 'cd /home/boxd/myproject && pip install -r requirements.txt'
boxd machine exec myapp -- 'cd /home/boxd/myproject && nohup python app.py >/tmp/app.log 2>&1 &'
boxd machine proxy set-port --vm myapp --port 8000
# Live at https://myapp.boxd.sh
```

### Fork for safe experimentation

```bash
boxd machine new myapp-experiment --fork myapp --json
boxd machine exec myapp-experiment -- 'cd /home/boxd/myproject && git checkout feature-branch'
# Test at https://myapp-experiment.boxd.sh
# Keep it or: boxd machine remove myapp-experiment -y
```

### Throwaway machines: delete when the task is done

For fork → run → delete pipelines, give the machine a delete-after timer as a safety net, then have the job delete its own machine as its last step. Self-delete runs **inside** the machine with the in-VM CLI (`boxd machine remove --self`, which always asks y/N, so a script answers it explicitly), or the SDKs' `machines.delete_self(confirm="<its name>")`. From the laptop there is no "self": deleting is `boxd machine remove <vm> -y`.

```bash
boxd machine fork base job-42 --delete-after 2h --auto-suspend-timeout 0 --json   # safety net; 0 keeps a long batch job awake if the source had auto-suspend on
boxd machine cp ./job.sh job-42:/home/boxd/job.sh
boxd machine exec job-42 -- 'chmod +x /home/boxd/job.sh && nohup /home/boxd/job.sh > /home/boxd/job.log 2>&1 &'
# job.sh ends with:  <ship results out> && echo y | boxd machine remove --self
```

`remove --self` returns before the machine shuts down (~2s later), so it can be the script's last line; ship results out (`boxd machine cp` to another machine, git, an upload) **before** it, since the disk goes with the machine. If the job hangs or dies first, the delete-after timer still deletes the machine. Self-delete is refused on machines shared with the org.

### Debug a crashed service

```bash
boxd machine get myapp                              # Is it running or standby?
boxd machine exec myapp -- 'sudo journalctl -u myapp --since "10 min ago"'
boxd machine exec myapp -- 'ss -tlnp | grep 8000'   # Anything listening?
boxd machine exec myapp -- 'curl -s http://localhost:8000'  # Test locally inside the machine
boxd machine proxy list --vm myapp                  # Is the proxy pointed at the right port?
```

## When a call should have worked


If a `boxd` call fails and you believe the call was reasonable (a flag you expected, a value you expected it to accept, an error that doesn't say what to do instead), report it, then carry on with whatever works:

```bash
boxd feedback "asked for 3 vCPUs, expected the nearest size" --error "no machine size has 3 vCPU" -- machine new --vcpu 3
```

The failing command goes after `--`; only its subcommand and flag names are sent, never their values, so tokens, keys and arguments stay on your computer. The CLI version, OS, architecture and your agent's name go with it, and your account if you are signed in (no login is needed). The report reaches whoever runs the cluster the CLI talks to: boxd on boxd.sh, the cluster's operators when it is self-hosted. `--dry-run` prints exactly what would be sent. Nothing is ever sent without the command.

## Shell completions


Tab-completes commands, flags, and your machine/snapshot/org/proxy/key names (fetched live, so `boxd machine connect <TAB>` lists your machines). Set up automatically for zsh/bash/fish by the installer and on `boxd auth login`; to set up manually:

```bash
boxd completions --install        # auto-detects your shell, idempotent
boxd completions zsh              # or: print the raw script yourself
```

## Environment notes


Machines run Ubuntu 24.04. Pre-installed: Docker (no sudo), Python 3 (with uv, pipx), Node.js 24 (via nvm; `node`/`npm`/`npx` are symlinked into `/usr/local/bin` so they also resolve under `machine exec`), Go, git, curl, jq, ripgrep, gh, ffmpeg, headless Chrome, nginx (on port 8000, disabled), Claude Code (`claude`), Codex (`codex`), Antigravity (`agy`). Per-machine: the size picked at create - 1 vCPU / 4 GB, 2 vCPU / 8 GB, 4 vCPU / 16 GB, or 8 vCPU / 32 GB (fixed for the machine's life; `machine resize` changes it) - plus 100 GB copy-on-write disk. Max 100 machines per org by default (every org has its own cap, including the one created at signup; brand-new orgs without a payment method are capped at 2 until one is added).

## References


- Full docs: https://docs.boxd.sh
- Complete agent reference: https://docs.boxd.sh/llms-full.txt
