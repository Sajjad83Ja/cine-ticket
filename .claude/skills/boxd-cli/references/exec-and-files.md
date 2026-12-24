# boxd-cli reference (user-provided original, split verbatim)

## Running commands in a machine


```bash
boxd machine exec myvm -- ls /app                   # Run a command. -- separates machine from cmd
boxd machine exec myvm -- 'cd /app && npm start'    # Shell constructs (pipes, &&, redirects) work
boxd machine exec myvm -e API_KEY=xxx -- env        # Set env vars (repeatable: -e K1=V1 -e K2=V2)
boxd machine exec myvm --timeout 30 -- long-thing   # Kill after N seconds
boxd machine exec myvm --tty -- htop                # Allocate a pseudo-TTY (for interactive tools)
boxd machine exec myvm --json -- CMD                # Capture as {"output": "...", "exit_code": N}
```

The `--` separator is required. Wrap commands containing spaces or shell metacharacters in single quotes.

**Exit codes are forwarded.** If the remote command exits 42, `boxd machine exec` exits 42, with `--json` too (after printing the JSON). Safe to use in pipelines and scripts.

**Stdin IS forwarded** by `machine exec` whenever stdin is not a TTY, so pipes and
redirects work: `cat file | boxd machine exec NAME -- 'tee /path'`. EOF propagates,
which is what lets `claude -p`, `jq` and `tar -xf -` terminate instead of hanging.
`boxd machine cp - NAME:/path` remains the byte-exact upload primitive and is still
preferable for file transfer:

```bash
# Upload a file from stdin
printf 'hello\n' | boxd machine cp - myvm:/home/boxd/greeting
cat data.json | boxd machine cp - myvm:/home/boxd/data.json

# For root-owned destinations, upload to /tmp/ then sudo mv
cat /etc/something | boxd machine cp - myvm:/tmp/something
boxd machine exec myvm -- 'sudo mv /tmp/something /etc/something'
```

### Streaming output for long-running commands

`boxd machine exec` streams stdout live. The trap: when an agent invokes it via
the **foreground Bash tool**, output is buffered and hidden until the
command exits — so a 5-minute install shows nothing for 5 minutes, then
dumps everything at once. The terminal looks frozen.

**Rule**: any `machine exec` step that might take >10s should be invoked
with `run_in_background: true` on the Bash call, then poll its output
file with `Read` (or `Monitor`) to surface progress as the command runs.
Never block the foreground on a long exec.

**Don't pipe through `tail`/`grep`/`head` at the top level.** Streaming
relies on stdout flowing live; `cmd | tail -200` buffers everything
until the command exits. If you want a copy of the log, use `tee`:

```bash
# good: streams live AND saves a log
time npm install 2>&1 | tee /tmp/npm.log

# bad: silent until exit
time npm install 2>&1 | tail -200
```

For multi-step work (installs, builds, deploys), **don't bundle it all
into one exec**. Split into discrete steps so the user sees progress, failures
point at the failing step, and you can retry just that step.

### Passing env vars to commands

```bash
boxd machine exec NAME -e KEY=VALUE -- 'echo "$KEY"'          # single var
boxd machine exec NAME -e A=foo -e B=bar -- 'echo "$A $B"'     # repeatable
boxd machine exec NAME -e PHRASE="hello world" -- '...'       # values with spaces are fine
```

The CLI wraps the command in `env KEY=VAL sh -c '<cmd>'` so `$KEY`
expansion happens in a child shell that inherits the env. Values with shell
metacharacters are shell-quoted and end up as literal text in `$KEY`, never
executed.

### Cloning private GitHub repos

Use the `oauth2:$TOKEN@…` URL form. It works for every token type GitHub issues today, including `gho_` (what `gh auth token` returns):

```bash
git clone "https://oauth2:${GITHUB_TOKEN}@github.com/<owner>/<repo>.git"
```

Don't use the Bearer-header form — it **silently rejects `gho_` tokens**. Don't use `https://x-access-token:$TOKEN@…` either — that fails for `gho_` and `ghp_`.

## File transfer


```bash
boxd machine cp ./local.txt myvm:file               # Upload to /home/boxd/file
boxd machine cp ./config.yaml myvm:/tmp/config.yaml     # Absolute path (the user `boxd` must be able to write there; for /etc and other root-owned places see below)
boxd machine cp myvm:file ./local.txt               # Download from /home/boxd/file
boxd machine cp myvm:/var/log/app.log -             # Download to stdout (pipe-friendly)
echo "hello" | boxd machine cp - myvm:greeting      # Upload from stdin
boxd machine cp -r ./dir myvm:apps                  # Recursive: lands as /home/boxd/apps/dir/... (the directory goes INTO the destination)
boxd machine cp --mode 700 ./deploy.sh myvm:deploy.sh  # Set the uploaded file's mode explicitly
```

An upload keeps the local file's mode, so an executable script stays executable
on the machine (recursive copies keep each file's mode via tar). `--mode <octal>`
overrides it for a single-file upload; an upload from stdin has no local mode and
gets the machine's default (644) unless `--mode` is given.

Path rules on the remote side (after `:`):
- Absolute (`/etc/...`) → used as-is
- Tilde (`~/file` or `~`) → expands to `/home/boxd/...`
- Relative (`file`, `subdir/file`) → prefixed with `/home/boxd/`
- Recursive (`-r`): the source directory is copied **into** the destination, keeping its name, whether or not the destination exists and with or without a trailing slash: `cp -r ./site myvm:www` gives `/home/boxd/www/site/...`. To get the contents straight into `~/site`, copy to the parent: `cp -r ./site myvm:~`.
- Root-owned places (`/etc`, `/opt`, `/usr/local`): the copy runs as the user `boxd` and gets "Permission denied". Upload to `/tmp`, then move it with sudo: `boxd machine cp ./app.conf myvm:/tmp/app.conf && boxd machine exec myvm -- 'sudo mv /tmp/app.conf /etc/app.conf'`.

Max file size: 1 GiB per `cp` on the in-VM path. The laptop CLI streams both directions (uploads above 1 MiB, downloads always) with no byte cap. You cannot copy directly between two machines — download to local first, then upload.

## Connecting interactively


```bash
boxd machine connect myvm                           # Interactive shell in the machine (PTY over the API)
boxd machine ssh myvm                                # `ssh` is the alias for connect
ssh myvm.boxd                                        # Or SSH directly via the ~/.ssh/config alias
```

`machine connect` opens an interactive shell directly (it needs a real terminal; for automation use `machine exec`). The CLI keeps a `<vm>.boxd` host alias (with the per-machine port) in `~/.ssh/config` in sync automatically on every `list`/`new`/`fork`/`remove`/`rename` (and `auth login`; the background service also keeps it fresh) — so `ssh myvm.boxd` and SSH-aware editors (Cursor, VS Code, Zed) work with no extra step.

**SSH on or off.** A new machine has SSH on. `boxd machine config set myvm ssh off` (or `--no-ssh` on `new`) turns it off: nothing answers SSH for the machine, on its public address or your org's network, and the SSH sessions open to it are closed. `machine connect`, `machine exec` and the console's terminal don't use SSH and keep working. The port stays the machine's, so `ssh on` brings back the same address and the `~/.ssh/config` entry needs no change. A fork or snapshot restore keeps the source's setting unless `--ssh` / `--no-ssh` is given. `boxd machine get myvm` shows `ssh: off` while it is off. It can't be changed from inside the machine.

**RDP (Windows machines).** A Windows machine is reached over RDP on a port of its own, as a Linux one is over SSH, signing in as `Administrator`. boxd never stores that password and never shows it in connection details: `machine rdp` says whether one was set, and `machine rdp reset-password` makes a new one, sets it in the machine and prints it once (the only command that prints a password; the one before stops working). `boxd machine config set mywin rdp off` (or `--no-rdp` on `new`) closes the port and the RDP connections open to it; the port stays the machine's. It can't be changed from inside a machine.

```bash
boxd machine rdp mywin                               # Address (host:port), user, RDP on/off, whether a password is set
boxd machine rdp mywin --rdp-file mywin.rdp          # Also write a .rdp file for an RDP client: the address and the user, never a password
boxd machine rdp reset-password mywin                # New Administrator password, printed once; store it, boxd doesn't keep it
```

A Windows machine also takes `machine connect` (PowerShell), `machine exec` (the command runs as PowerShell; `--env` sets `$env:` variables, `--timeout` is kept by the CLI) and `machine cp` (relative paths start in `C:\Users\Administrator`, `mywin:C:\path` names an absolute one, no `--mode`). Its fork is a copy of its disk booted as a new machine (about a minute, no memory or running programs), and its checkpoints hold the disk only (a restore boots it cold). No desktop or computer use.

## Driving a machine's desktop (computer use)


Screenshots, mouse and keyboard on a machine's desktop (the one the console's
Desktop view shows), for agents and scripts. The desktop starts on demand.

```bash
boxd machine computer myvm screenshot -o screen.png      # --format jpeg|webp, --max-width/--max-height, --crop X,Y,W,H
boxd machine computer myvm click 640 400                 # --button right, --double, --triple, --modifiers ctrl+shift
boxd machine computer myvm type "hello world"            # `-` reads the text from stdin
boxd machine computer myvm key ctrl+l                     # Return, alt+Tab, ctrl+shift+t ...; --repeat N, --hold-ms MS
boxd machine computer myvm scroll 640 400 --down 5        # wheel clicks; --up/--left/--right
boxd machine computer myvm drag 100 100 400 300           # through more points: X Y X Y ...
boxd machine computer myvm move 10 10                     # also mouse-down, mouse-up, wait MS, cursor
boxd machine computer myvm click 640 400 --screenshot after.png --delay 500
boxd machine computer myvm cursor --json                  # {"screen": {...}, "cursor": {...}}
boxd machine computer myvm screen-size 1280x800           # hold the screen at this size; --release lets go
```

Coordinates are screen pixels from the top left. A desktop nobody has opened is
1280x800; while someone watches it in the console, the screen is the size of
their window. Every screenshot and `--json` report the current size; scale
coordinates read off a scaled-down screenshot back up before clicking.

An agent should hold the screen with `screen-size` so that someone opening the
Desktop view doesn't resize it mid-run: viewers then see it scaled to fit. It
lasts until `--release` or the desktop restarts, and the viewer can release it
too. The Python and TypeScript SDKs have the same calls plus adapters for
Claude's computer use tool and OpenAI's computer-use model, which hold the
screen at 1280x800 until you call `release`.
