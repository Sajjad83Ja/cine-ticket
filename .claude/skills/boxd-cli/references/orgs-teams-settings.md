# boxd-cli reference (user-provided original, split verbatim)

## Organizations & sharing


If you're a member of an organization, you can switch your working context and share machines with the org. **The org pays for any machine created in its context; sharing it with the whole org is a separate, explicit step** — by default an org machine is private to you.

**Every account works in exactly one org at a time — the active context.** You always belong to at least your own org (created at signup); joining a team adds more. The active context is a **per-device** selection the CLI persists locally (`~/.config/boxd/active_org`) — it is *not* synced to the server, and the web console keeps its own separate selection, so switching in one place does not switch the others. Until you switch, it's your own org.

```bash
boxd auth                               # Show identity + the orgs you belong to (active one marked)
boxd auth switch myorg                  # Switch the active context (multi-word names need no quotes)
# (boxd auth login --continue SESSION completes a sign-in started in the web console - the console shows the exact command)
boxd machine new --shared               # Create a machine shared with the whole org
boxd machine share myvm                 # Share myvm with its org (visible to every member)
boxd machine unshare myvm               # Stop sharing: private to you again, org still pays
boxd manage billing                     # The active org's quota + usage (--open opens the Stripe portal; it only works when you have not switched to another org, other orgs' billing is managed in the console)
boxd manage usage                       # Admin only: each machine's time running/standby/hibernated and cost, last 28 days
boxd manage usage --since 7d            # --since takes 24h / 7d, a UTC date or time (2026-09-01, 2026-09-01T14:30Z) or unix seconds; --until likewise
boxd machine usage myvm                 # Admin only: one machine's usage and cost over its life (a deleted machine is found by name or id too; if several deleted machines shared the name, the error lists their ids)
boxd manage billing activity            # Admin only: what changed the balance, last 28 days, newest first: top-ups, credits, usage summed per day (--since/--until, --limit N, --all; --json lists every entry)
boxd manage size                        # The org's default machine size (any member)
boxd manage size set --vcpu 1 --memory 4G   # Admin only: what new machines get when no size is picked (1 vCPU/4G, 2/8G, 4/16G, or 8/32G)
boxd manage machine-limit               # The org's machine limit, machines in use, and any open request for more (any member)
boxd manage machine-limit request --max-vms 100 --message "CI runners"   # Owner only (login or their API key): ask for a higher limit; one open at a time, emailed when it changes
boxd manage backups                     # The org's default backup schedule (any member)
boxd manage backups set --period 24h --retention 30d   # Admin only: what new machines get unless the machine sets its own schedule
boxd manage backups clear               # Admin only: new machines get no schedule by default
boxd manage snapshots                   # How many versions of each snapshot the org keeps (any member)
boxd manage snapshots set --keep-versions 3   # Admin only: keep each snapshot's current version and the 2 before it (1 to 10). Lowering it deletes the older versions for good: it says how many and asks first (-y in scripts)
boxd manage snapshots clear             # Admin only: follow the platform's count again (the current version only, unless the cluster's operator changed it)
boxd manage defaults                    # The org's defaults for per-machine settings, same keys as `machine config` (any member)
boxd manage defaults set idle.ignore-outbound on   # Admin only: new machines start with it on, also set on the existing machines and snapshots you can manage (yours and shared ones)
boxd manage defaults set idle.ignore-outbound on --new-only   # Admin only: the same, but existing machines keep their own
boxd manage defaults clear idle.ignore-outbound   # Admin only: new machines follow the platform's setting again (off unless changed)
boxd manage defaults set bot-protection sleep_only   # Admin only: the bot protection new machines start with (on, sleep_only or off), also set on your existing machines (off ones stay off)
boxd manage defaults set bot-protection on --new-only   # Admin only: the same, but existing machines keep their own
boxd manage defaults clear bot-protection   # Admin only: new machines follow the platform's setting again
boxd manage defaults set rdp off            # Admin only: new Windows machines start with RDP off, also set on the existing ones you can manage (--new-only leaves those)
boxd auth org new "My Team"             # Create a new org. You become its owner+admin and active context switches to it
boxd auth org rename "New Name"         # Rename the active org (admin only)
boxd auth org members                   # List the active org's roster + pending invites with their email status (invites shown to admins only)
boxd auth org invite dev@example.com --role member   # Admin only: invite by email. Prints the accept link and says whether it was emailed; if not, share the link yourself
boxd auth org revoke-invite <token>     # Admin only: revoke a pending invite
boxd auth org remove-member <user_id> -y   # Admin only: remove a plain member (owners/admins: use boxd-ctl instead)
boxd auth org set-role <user_id> admin     # Admin only: promote a member to admin, or demote with `member`. Demoting another admin is owner-only; you can always demote yourself. Refused for the org owner
```

## Regions


Machines, snapshots and disks live in one region. Your account, orgs, keys, env vars and billing live in the home region and work everywhere with one login. Home is always enabled; boxd enables other regions for an org on request. Outside a federation (one region) this section changes nothing.

```bash
boxd manage regions                     # The regions and the active org's state in each (enabled, requested, available)
boxd manage regions request nyc         # Admin only: ask boxd to enable a region for the org
boxd manage regions default nyc         # Admin only: where new machines and disks go (`none` clears it)
boxd machine new web --region nyc       # Create in a region; machine, snapshot and disk commands take --region
boxd machine connect web.nyc            # <name>.<region>: the machine web in nyc, as with --region nyc
BOXD_REGION=nyc boxd machine list       # Or set it for a shell; `boxd config set region nyc` keeps it
boxd machine list --region all          # Every enabled region in one table, with a REGION column (--json: one array, each row with its "region")
boxd manage domain set preview-nyc.mysaas.com --region nyc -y   # The org's wildcard domain in nyc: each region has its own
boxd manage domain get --region all     # The org's wildcard domain in every region
boxd teams set-default-snapshot myteam base.nyc   # A team's default snapshot in nyc: each region has its own
ssh web.nyc.boxd                        # SSH to a machine in nyc (home's machines stay `<vm>.boxd`)
```

The machine limit applies in each region: the org may have that many machines in every region it has, and `manage machine-limit` shows each region's count.

An org's wildcard domain covers its machines in one region, and each region can have its own, delegated to that region's nameservers (`manage domain set` prints them). One region's domain can't be the same as, inside or around another region's: use names side by side, such as `preview.mysaas.com` and `preview-nyc.mysaas.com`.

Without `--region`, a command uses `BOXD_REGION`, else `boxd config set region`, else the org's default region, else the closest of the org's regions. A name that ends in one of the org's enabled regions (`web.nyc`, `base.nyc`) means that machine, snapshot or disk in that region; with a `--region` that names another region, the command fails. Two machines with the same name in two regions: `web` is the one in the current region, `web.nyc` the one in nyc. A list notes what the org has elsewhere ("3 more in nyc"). A name the current region does not have is looked up in the others: the error names the region and repeats your command with `--region` set. The `~/.ssh/config` sync adds `<vm>.<region>.boxd` for the machines in the org's other regions, each with that region's address, port and host key.

## Teams


A team is an org-scoped sub-group of members, with an optional default snapshot new team machines boot from.

```bash
boxd teams new "Engineering"            # Create a team in the active org (org admin/owner only)
boxd teams list                         # Teams you can see: every team for an org admin/owner, else just your own
boxd teams get myteam                   # Roster + default snapshot
boxd teams add-member myteam <user_id>  # Team-admin only; user must already be an org member
boxd teams remove-member myteam <user_id>
boxd teams set-role myteam <user_id> admin
boxd teams set-default-snapshot myteam my-snapshot   # Must be a SHARED snapshot: one saved from a shared machine (`machine share <vm>`, then `snapshots save <vm> <name>`)
boxd teams set-default-snapshot myteam --clear        # Clear the default
boxd teams destroy myteam -y
```

With several regions, a team is the same everywhere but its default snapshot is per region, like snapshots: `teams list`, `teams get` and `teams set-default-snapshot` act in the current region (`--region`, or a snapshot name such as `base.nyc`), and `teams list --region all` shows every region's default.

Credits-billed orgs (the default for new signups) don't have a Stripe subscription — `boxd manage billing` instead shows the current balance in the org's billing currency (`Credits: €X.YZ` or `Credits: $X.YZ`; `--json` carries `currency`, `balance_micro` and `accruing_micro`). Top up from the web console; the first top-up is doubled, and auto top-up (switched on when a payment method is added; change or disable it under Billing) recharges the org's configured amount (20 by default) once the balance drops below the low-balance threshold (2.50 by default), in that same currency.

Usage costs (`manage usage`, `machine usage`) are estimates at the org's current rates; `manage billing activity` is what was actually charged (one `usage_charge` per 15 minutes for the whole org, plus top-ups and credits). Both are for org owners and admins, and work with an API key issued for the org, but not from inside a machine (there, `boxd machine usage` shows that machine only). Metering lags by up to ~25 minutes: `complete` is `true` on a machine once all its usage in the window is in (it was deleted and has settled, or the window is in the past), and on the org once every machine is. The text output says `(estimated)` until then. To record what a machine cost after deleting it, wait for `complete`.

A machine is born into the org you created it in and never moves between orgs — `share`/`unshare` flip its visibility within that org.

In an org context, `machine new` creates a machine **billed to the org but private to you**; `--shared` makes it visible to the whole org from birth. `machine list` shows a `sharing` column (`shared`/`private`).

When a user asks to **"make a machine public"**, they almost always mean **share it with their whole organization** (`machine share`) — not expose it to the internet (the `*.boxd.sh` URL is already public). It's about which org members can reach the machine.

**Who can do what:**
- **Share / unshare** a machine: the machine's **owner** only.
- **Connect** to a shared machine: any member of the org. A private machine is reachable only by its **owner**.
- **Invite / remove members**: org admin, via `auth org invite` / `auth org remove-member` (owner/admin removal is operator-only — `boxd-ctl`). **Change an existing member's role**: org admin, via `auth org set-role` (demoting another admin: owner only). **Raise the org quota**: operator only, not a `boxd` CLI command. (The org's *default machine size* within the quota IS CLI-settable: `manage size set`, admin only.) The org's owner can *ask* for a higher machine limit: `manage machine-limit request --max-vms N [--message "why"]`; another can't be sent until the limit changes, and the owner is emailed when it does.

**Sharing a machine wipes its in-VM agent logins.** The moment a machine becomes shared (or is moved back out), boxd deletes the agent credentials inside it — `~/.claude/.credentials.json`, `~/.codex/auth.json`, `~/.gemini/antigravity-cli/antigravity-oauth-token`, `~/.local/share/opencode/auth.json` — so an owner's personal login isn't left readable to other members. The machine's GitHub token switches to the org's GitHub App token. An agent **running inside** a machine you share is **logged out immediately** — don't share out from under an agent mid-task.

**Forking a shared machine gives you a private fork.** By default `machine new --fork <shared-vm>` creates a fork **private to you** — the org keeps paying but only you can reach it, so your own agent logins work again. Its env vars follow: the fork's login profile is rewritten with your `private` vars and the org's `all` ones, without the `shared`-scoped ones. Processes that were already running when you forked keep the environment they started with. Pass `--shared` to keep the fork visible to the whole org.

## Integrations


Connect an account once and it is available on your machines. OAuth runs as a device flow with no localhost callback, so it works from any terminal:

```bash
boxd manage integrations                                    # List integrations + connection status
boxd manage integrations connect claude                     # Sign in Claude Code on your private machines
boxd manage integrations connect codex                      # Sign in Codex on your private machines
boxd manage integrations connect antigravity                # Sign in Antigravity (`agy`) on your private machines
boxd manage integrations connect git                        # Sign in with GitHub: git and gh work on your machines
boxd manage integrations connect github                     # The GitHub account that automations and `run` act as
boxd manage integrations connect linear                     # Any other toolkit: linear, slack, notion, ...
boxd manage integrations connect linear --scope billing     # Share it with the whole org, under a name
boxd manage integrations disconnect linear                  # Remove your own connection
boxd manage integrations disconnect linear --scope billing  # Remove a shared one
```

`claude`, `codex` and `antigravity` (`agy`) sign your coding agents in once per org: every private machine you have there is then signed in, and boxd keeps the login fresh. `connect codex` shows a one-time code to enter in the browser. `connect claude` and `connect antigravity` ask you to paste back a code shown after authorizing; without a terminal they print the URL, and `--code '<code>'` finishes it. `boxd agent harnesses <vm>` shows whether a machine gets your sign-in (shared and isolated machines never do: give them an API key as a secret). The same works inside a machine with its own `boxd`, for that machine's org.

`git` and `github` are two separate integrations. `git` is your GitHub sign-in for `git` and the `gh` CLI on your private machines. `github` is the account that automations and the `run` CLI act as. Connect both if you want both.

Press Tab after `connect` to complete the names (`boxd completions --install` sets that up). `connect` with no name lets you pick from the list.

`connect` opens the URL in your browser (and prints it), then waits until you authorize. The credential is exchanged and stored server-side, so the CLI never sees the OAuth secret. To replace a toolkit connection, disconnect it first.

Integrations are fenced to one org and never cross an org boundary. Your own connection serves your private (unshared) machines and your automations in the active org. A toolkit connected with `--scope <name>` is shared with the whole org, and automations pick it by that name. Git on shared machines comes from the org's GitHub App installation, which an admin installs from the console's Integrations page.

On a machine, the same toolkit connections are made with `run auth <toolkit>` and listed with `run list`.

**How the token reaches the machine, and the isolation trade-off.** On a normal machine the connected credentials are delivered through the in-VM metadata endpoint and short-lived on-disk caches (`/run/boxd/*-token`, owner-readable, 5-minute TTL) — so *any code you run in that machine* can use them, including code you don't trust. `boxd machine new --isolated` opts out entirely: an isolated machine has **no metadata endpoint, no in-VM `boxd` CLI, and no integration tokens**. Use `--isolated` whenever the machine runs untrusted code.

## Per-machine settings


Auto-suspend and auto-hibernate timeouts live under `machine config` (backups.period/backups.retention live there too — see "Backups" above).

```bash
boxd machine config list myvm                       # Show all settings for a machine
boxd machine config get myvm auto-suspend.timeout   # Read one setting
boxd machine config set myvm auto-suspend.timeout 0     # Disable auto-suspend
boxd machine config set myvm auto-suspend.timeout 300   # 5 min
boxd machine config set myvm auto-hibernate.timeout 600 # Cold hibernate after 10 min idle
boxd machine config get myvm bot-protection             # Which mode the machine has: on, sleep_only or off
boxd machine config set myvm bot-protection on          # Browser check on every request, running or asleep
boxd machine config set myvm bot-protection sleep_only  # Browser check only when a request would wake it
boxd machine config set myvm bot-protection off         # No browser check at all
boxd machine config set myvm delete-after 2h            # Delete it 2h from now; setting it again replaces the timer
boxd machine config set myvm delete-after "0 18 * * *"  # ...or at the next 18:00 UTC (a cron expression)
boxd machine config set myvm delete-after off           # No timer
boxd machine config set myvm ssh off                    # Nothing answers SSH for it; open SSH sessions close (`ssh on` reverses it)
boxd machine config set mywin rdp off                   # A Windows machine: nothing answers on its RDP port; open RDP connections close (`rdp on` reverses it)
```

**Bot protection** has three values. `on`: every HTTPS request to `myvm.<domain>` or `www.myvm.<domain>` must first pass a quick browser check, whether the machine is running or asleep, so crawlers can neither wake it nor keep it awake. `sleep_only`: only a request that would wake a suspended or hibernated machine is checked; while it runs, everything goes straight through. `off`: no check. Non-browser clients (webhooks, API callers, `curl`) can't pass the check, so with `on` they don't reach the machine on those two hostnames: give them a named proxy (`api.myvm.<domain>`) or a custom domain, which are never checked, or use `sleep_only`. Forks and snapshots keep the setting. Don't assume which value a machine has: read it with `machine config get`. An org admin can choose what new machines in the org start with: `boxd manage defaults set bot-protection <value>`. It also changes the existing machines they can manage (their own and the org's shared ones), except machines whose bot protection is off; add `--new-only` to leave existing machines as they are.

You can also set both at creation: `boxd machine new --auto-suspend-timeout=SECS --auto-hibernate-timeout=SECS`. Auto-hibernate defaults to **4 hours** of idle (a fresh machine shows `auto-hibernate: 14400s`); auto-suspend is **off** by default (a fresh machine shows `auto-suspend: off`); a fork inherits its source's setting.

### Auto-suspend (standby) and auto-hibernate

A machine goes to standby or hibernates after its timeout passes with no network traffic in either direction, so a process that calls out every few minutes keeps it awake. CPU work, disk work and local timers don't count, and the machine's own DNS, NTP and DHCP traffic is ignored. With `idle.ignore-outbound` on, only connections opened to the machine count. A hibernated machine wakes only on a new connection through boxd (HTTPS or SSH, including over the org's tailnet, or `boxd machine exec`), not on a raw exposed port and not on its own cron jobs. `boxd machine get myvm` shows the timeouts; 0 (shown as `off`) means it never sleeps.

Machines go into **standby** after N seconds of no TCP/UDP traffic in either direction; outbound traffic (polling, downloads, API calls) resets the idle clock just as inbound does, and the same clock drives auto-hibernate. It is off by default (a fresh machine shows `auto-suspend: off`), and a fork inherits its source's setting; set it per machine at creation with `--auto-suspend-timeout` or later with `machine config set`, and check the effective value with `boxd machine get`. Standby machines consume zero CPU/memory but their disk and IP are preserved. Wake-up from standby is sub-millisecond and fires on the first inbound packet (SSH, HTTP, even a TCP SYN). A hibernated machine has no process left to see a packet: besides the connections above, `boxd machine wake` and a `run` schedule coming due wake it, and a direct connection from another machine over the private network does not. For a background worker that only talks outbound and should sleep between jobs, `machine config set <vm> idle.ignore-outbound on` (or `--idle-ignore-outbound` on `new` / `fork`) makes only connections opened *to* the machine (SSH, HTTPS, another machine) reset the clock and wake it from standby, for auto-suspend and auto-hibernate alike; it applies to a running machine at once, survives fork and snapshot restore, and shows in `boxd machine get` as `idle-ignore-outbound`. An org admin can make it the default for new machines with `manage defaults set idle.ignore-outbound on`, which also sets it on the existing machines and snapshots that admin can manage (their own and shared ones, never another member's private machine); `--new-only` leaves existing machines as they are. With an org default on, `--idle-ignore-outbound=off` on `new` keeps one machine out of it.

**The trap:** CPU-only work without network activity (training runs, encodes, batch jobs, cron without network I/O) looks idle and gets suspended or hibernated mid-work. Clocks freeze while the machine sleeps, so its cron jobs and systemd timers do not fire and do not wake it (`run` schedules do). If a machine needs to keep running, set `auto-suspend.timeout` and `auto-hibernate.timeout` to `0` (above) and verify with `boxd machine get myvm` (shows `auto-suspend: 300s` or `off`, and the same for `auto-hibernate`).

### Auto-destroy

`--auto-destroy-timeout=SECS` (create/fork only, no `machine config set` equivalent) permanently destroys the machine N seconds after it (re)starts running — the timer resets on every restart/wake (from standby or hibernate), it does not track idleness the way auto-suspend/auto-hibernate do. Unlike suspend/hibernate this is **not reversible**. 0 or omitting it disables auto-destroy (the default). Check the effective value with `boxd machine get myvm` (shows `auto-destroy: 86400s` or `off`).

### Delete-after

A **delete-after timer** permanently deletes a machine at a wall-clock deadline, enforced by the platform, so it fires whatever state the machine is in, standby and hibernated included. Prefer it over auto-destroy for throwaway machines: auto-destroy counts from each (re)start and resets on every wake, while a delete-after deadline is fixed until you change it.

- Set it at creation (`--delete-after` on `new` / `fork`) or any time with `machine config set <vm> delete-after <value>`. The value is a duration (`3600`, `90m`, `2h`, `1h30m`, `7d`) or a cron expression whose next match (UTC) is the deadline (`"0 18 * * *"`, `@daily`; anything with a space or starting with `@` is cron). A cron timer fires once, at that match.
- Setting it again **replaces** the timer, so a job can keep extending its own lease; `off` or `0` clears it.
- A **fork** gets a fresh copy of its source's timer, counted from the moment of the fork (a cron timer: its next match after the fork). Pass `--delete-after` on the fork to override it, `0` for none. A snapshot restore starts with none.
- `machine get` shows `delete-after: in 1h 59m (2026-10-05T14:00:00Z)` (plus `cron "…"` if set by cron), and `machine list` has a `TTL` column. Deletion happens within ~15s of the deadline.
- Only set or shorten a timer when the user asked for the machine to go away: deletion is permanent, disk included.

## CLI settings


`boxd config` persists laptop-side CLI settings.

```bash
boxd config list                        # api-url, region, client-utils.enable, daemon.enable, telemetry.enable
boxd config set region nyc              # The region machine commands use when --region and BOXD_REGION are not given
boxd config get api-url                 # Read one
boxd config set api-url https://boxd.sh # Persist the API server (flag/env still override)
boxd config set client-utils.enable true    # Enable the clipboard/files/browser bridge for this device
boxd config set client-utils.enable false   # ...and disable the bridge (daemon keeps running in thin mode)
boxd config set daemon.enable false     # Stop + remove the background service entirely
boxd config set telemetry.enable false  # Stop sending usage data (DO_NOT_TRACK=1 also turns it off)
```

A small per-user background service keeps `~/.ssh/config` machine aliases fresh (thin mode - on by default). `client-utils.enable` additionally lets tools inside your machines reach this device (clipboard, files, browser); turning it off drops that bridge but keeps the thin service. `daemon.enable false` removes the service entirely. The CLI sends usage data (the commands run, never their arguments or output, how long they take and how they fail) to the cluster it talks to; `telemetry.enable false`, `BOXD_TELEMETRY=0` or `DO_NOT_TRACK=1` turns it off.
