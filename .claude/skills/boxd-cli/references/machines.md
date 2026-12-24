# boxd-cli reference (user-provided original, split verbatim)

## Machine lifecycle


```bash
boxd machine new                                    # Create machine, auto-named (~2s boot)
boxd machine new myvm                               # Create with a specific name
boxd machine new --vcpu 1 --memory 4G               # Pick a size: 1 vCPU/4G, 2/8G, 4/16G, or 8/32G (the only supported sizes, up to your org quota; omit for the default; naming one dimension picks its size). Fresh machines only - forks/snapshots keep their source's size
boxd machine new --auto-suspend-timeout=60          # Idle secs before standby (0 = disabled)
boxd machine resize myvm --vcpu 2 --memory 8G -y    # Change to another size (1 vCPU/4G, 2/8G, 4/16G, or 8/32G, up to your org quota). Running: requires -y and reboots to apply (open exec/SSH sessions drop); stopped: applies at next start, no -y needed. Resume/wake standby or hibernated machines first. Confirm with `machine get` (size / vcpu / memory_bytes)
boxd machine new --auto-hibernate-timeout=600       # Idle secs before cold hibernate (0 = disabled)
boxd machine new --auto-destroy-timeout=86400       # Secs after (re)start before the machine is destroyed, irreversibly (0 or omitted = disabled)
boxd machine new --delete-after=2h                  # Delete the machine 2h from now (wall-clock; fires even while it sleeps), or at a cron time: --delete-after="0 18 * * *" (UTC). Irreversible. See "Delete-after" below
boxd machine fork myvm                              # Fork a machine (live: disk + RAM + running processes). Default name: myvm-fork
boxd machine fork myvm --auto-suspend-timeout=60    # Fork also takes the timeout flags
boxd machine new --networks=net-a,net-b             # Networks the machine joins (also on fork; omit = the org default network)
boxd machine new --isolated                         # Sandbox: reachable only via a shared network (also on fork, one-way - can only ADD isolation)
boxd machine new --no-ssh                           # SSH off: nothing answers SSH for it (`machine connect`/`exec` still work). Also on fork and --from-snapshot, which otherwise keep the source's setting; --ssh turns it on there. See "SSH on or off" below
boxd machine new --os windows --no-rdp              # A Windows machine with RDP off (omit for your org's default, `manage defaults`). Also on fork and --from-snapshot, which otherwise keep the source's setting; --rdp turns it on there. See "RDP (Windows machines)" below
boxd machine networks myvm net-a,net-b              # Change a machine's networks later (--clear reverts to the org default)
boxd machine fork myvm myvm-exp                     # Fork with a specific name (also: machine new --fork myvm)
boxd machine fork shared-vm --shared                # Keep a fork of a shared machine shared (default: private)
boxd machine fork myvm --delete-after=0             # A fork gets a fresh copy of the source's delete-after timer; 0 = none, or pass another duration/cron
boxd machine new --from-snapshot my-workspace       # Create from a snapshot (restores memory+disk, fast)
boxd machine new --from-snapshot my-workspace@4     # Create from an older version the snapshot keeps (`snapshots versions my-workspace`)
boxd machine new --team eng                         # Borrow a team's default snapshot as the starting image (name or id). If --from-snapshot is also given, that wins. Doesn't associate the machine with the team.
boxd machine list                                   # List all machines (alias: ls)
boxd machine get myvm                               # Machine details (alias: info)
boxd machine remove myvm --confirm                  # Destroy. Requires --confirm (or -y). Cannot be undone. (alias: rm)
boxd machine rename myvm myvm2 --confirm             # Rename. Requires --confirm (-y): reboots (cold) unless stopped so the new hostname applies. URL/SSH follow immediately.
boxd machine new --label env=prod --label gpu=a100  # Label the machine (repeatable; also on --fork, --from-snapshot and machine fork). See "Labels" below
boxd machine list --label env=prod                  # Only machines with these labels (key=value or bare key; repeatable, ANDed)
boxd machine remove --label run=nightly -y          # Destroy every matching machine not shared with the org (lists them first). See "Labels" below
```

`boxd m ...` is the short alias for `boxd machine ...`. All commands accept `--json`.

Every create path (`new`, `--fork`, `--from-snapshot`) prints the boot/start time and a source (`standalone`, `fork/<origin>`, or `snapshot/<name>`). A boot of `starting` means the machine wasn't ready yet when the command returned (common when creating several at once); poll `machine get NAME --json` for `status: running`.

A fork inherits its source's automations **paused**, so a schedule or webhook is not handled twice. So does a machine created from a snapshot (`--from-snapshot`, or a plain `new --team` that uses the team's default snapshot): the snapshot captures the source's automations when it's saved, and every machine created from it starts them paused. `machine fork`, `machine new` and `snapshots save` say how many; inside the new machine, `run jobs` lists them and `run restart <ID>` starts one there.

### Labels

Labels are `key=value` metadata for grouping and finding machines: tag what a machine is for, then list or clean up by tag.

```bash
boxd machine label list myvm                        # Show a machine's labels
boxd machine label set myvm env prod                # Add a label or change its value ("" for an empty value)
boxd machine label remove myvm owner team           # Remove labels by key (a missing key is fine)
boxd machine label clear myvm                       # Remove every label
boxd machine list --label env=prod --label gpu      # key=value matches the value, a bare key matches any value; every term must match
boxd machine remove --label run=nightly             # Lists the matches + count, then asks (terminal only)
boxd machine remove --label run=nightly -y          # Required in scripts / with --json
boxd machine remove --label env=dev --include-shared -y  # Also remove matching machines shared with the org (they may be teammates')
```

- **Rules.** Keys are 1–63 characters of lowercase `a-z`, `0-9`, `.`, `_`, `/`, `-`, starting and ending with a letter or digit (uppercase is refused, not lowercased). Keys starting with `boxd/` are reserved for the platform. Values are up to 256 characters with no control characters or invisible formatting characters (bidi controls, zero-width characters), and may be empty (`key=`). At most 64 labels per machine.
- **Forks and restores inherit labels.** `machine fork`, `machine new --fork` and `machine new --from-snapshot` copy the source's labels (a snapshot keeps the labels its source had when saved); `--label` flags are merged over them key by key.
- **Bulk remove** never runs on an empty selector. Machines shared with the org match too, but they may be teammates', so they are listed and skipped unless you pass `--include-shared`. It keeps going past a machine that fails to remove and exits non-zero if any did. `--json` → `{"matched": [...], "skipped": [...], "removed": [...], "failed": [{"name","error"}, ...]}` (`skipped` = shared matches left alone).
- **Where they show.** `machine get` has a `labels` row. `machine list` adds a LABELS column (the first two, then `+N`) once any machine has labels. In `--json`, `labels` is an object (`{"env":"prod"}`) on `machine list`, `machine get`, and every `machine label` command (`{"name","labels"}`, the labels after the change).

### State control

Three categories of state transition, all `boxd machine <verb> <machine>`:

```bash
boxd machine start myvm       # start a stopped machine
boxd machine stop myvm        # stop (disk persists; running processes are lost)

boxd machine reboot myvm      # cold reboot (disk persists; running processes are lost)

boxd machine pause myvm       # standby (warm; sub-millisecond resume, preserves memory)
boxd machine resume myvm      # resume a paused machine

boxd machine hibernate myvm   # cold snapshot to disk now (frees host RAM)
boxd machine wake myvm        # wake a hibernated machine
```

- **start / stop / reboot** — lifecycle. Cold: kills the VMM process. Disk persists; running processes and in-memory state are lost. ~2s to come back.
- **pause / resume** — warm standby. Freezes the VMM, keeps memory + running processes + open sockets. Resume is sub-millisecond. Status becomes `standby`. Same mechanism as auto-suspend, user-triggered.
- **hibernate / wake** — cold snapshot to disk, freeing host RAM. A hibernated machine wakes only on a new connection through boxd (HTTPS or SSH, including over the org's tailnet, or `boxd machine exec`), not on a raw exposed port and not on its own cron jobs.

Use `pause` for cost savings without losing state. For a cold kernel/config restart, `stop` then `start`.

### JSON response schemas

- `machine new --json` → `{"name","id","url","source","boot","paused_automations"}` (`paused_automations`: how many automations a machine from a snapshot started with paused, `0` otherwise; see above)
- `machine fork --json` → the same, with `"paused_automations"` counting the source's automations the fork inherited paused
- `machine list --json` → `[{"name","status","size","url","source","sharing","ttl","vcpu","memory_bytes","delete_at_ms"}, ...]` (`size` is the compact label, e.g. `2x8G`; use `vcpu`/`memory_bytes`. `ttl` is the delete-after time left, `-` for none; `delete_at_ms` its deadline in unix ms, `0` for none)
- `machine get --json` → `{"name","id","status","size","url","ssh","ssh_disabled","source","public_ip","auto_suspend","auto_hibernate","delete_after","sharing","domains","networks","isolated","egress","vcpu","memory_bytes"}` (`size` is the label, `vcpu`/`memory_bytes` the numbers; `delete_after` is e.g. `in 1h 59m (…)` or `off`; `ssh` is the ssh command, or `off` when `ssh_disabled` is true; `rdp` is `null` except on a Windows machine: `{"host","port","user","enabled","password_set"}`)
- `machine rdp <vm> --json` → `{"name","host","port","user","enabled","password_set","rdp_file"}` (`rdp_file`: the file `--rdp-file` wrote, else `null`); `machine rdp reset-password <vm> --json` → `{"password","user"}`
- `machine start|stop|hibernate|wake --json` → `{"name","status"}`
- `machine pause --json` → `{"name","status":"standby","suspend_us": int}`
- `machine resume --json` → `{"name","status":"running","resume_us": int}`
- `machine remove --json` → `{"name","status":"destroyed"}`
- `machine resize --json` → `{"name","vcpu","memory_bytes","rebooted"}`
- `manage size --json` → `{"vcpu","memory_bytes","ceiling_vcpu","ceiling_memory_bytes"}`
- `manage backups --json` → `{"enabled","period_secs","retention_secs"}`
- `manage snapshots --json` → `{"set","keep","platform_keep","max_keep"}` (`set` false = the org has no setting of its own and `keep` is the platform's count); `manage snapshots set|clear --json` → the same plus `"versions_deleted"`
- `manage machine-limit --json` → `{"org_id","org_name","max_vms","vm_count","is_owner","requested_at","requested_max_vms","regions"}` (`requested_at` 0 = no request open; `regions` with several regions: `[{"region","vm_count"}]`, each region's count, since the limit applies in each region; `vm_count` is home's); `manage machine-limit request --json` → `{"requested_at","requested_max_vms"}`
- `manage defaults --json` → `{"idle.ignore-outbound": true|false|null, "bot-protection": "on"|"sleep_only"|"off"|null, "rdp": true|false|null}` (`null` = the org has no default for that key); `manage defaults get <key> --json` → `{"key","value"}`; `manage defaults set <key> <value> --json` → `{"key","value","applied_existing","machines_changed","snapshots_changed","machines_skipped"}`, and for `bot-protection` also `"machines_off"`
- `manage usage --json` → `{"org_id","org","period_start","period_end","currency","rates":{"vcpu_hour_micro","ram_gib_hour_micro","disk_gib_hour_micro"},"total_cost_micro","complete","vms":[{"vm_id","name","owner","owner_name","sharing","status","vcpu","memory_bytes","disk_bytes","running_seconds","standby_seconds","hibernated_seconds","stopped_seconds","vcpu_hours","ram_gib_hours","disk_gib_hours","cost_micro","complete"}, ...]}` (money in micro-units of `currency`, times in unix seconds; `*_hours` are in the rates' units, so cost is roughly hours x rate)
- `machine usage <vm> --json` → one `vms` entry from `manage usage`, plus `"period_start","period_end","currency","rates"`
- `manage billing activity --json` → `{"currency","balance_micro","entries":[{"entry_id","kind","amount_micro","created_at"}, ...],"more"}` (`amount_micro` is signed: charges negative)

`status` values: `running`, `stopped`, `standby`, `hibernated`, `destroying`, `destroyed`, `failed` (plus transitional `starting`/`hibernating`/`rebooting` from the state verbs). `list` and `get` normalize the raw `suspended` state to `standby`. `source` is `standalone`, `fork/<name>`, or `snapshot/<name>:<version>`. `sharing` is `shared` or `private`.

## Snapshots


A snapshot captures a running machine's memory + disk at a moment in time, replicated across a few workers. Create a machine from it near-instantly with `machine new --from-snapshot`.

```bash
boxd snapshots save myvm my-workspace               # Save memory+disk as a named snapshot (machine keeps running)
boxd snapshots list                                 # name, version, status, storage, size, used (alias: ls)
boxd snapshots list --storage archived              # Only those whose storage is this: local, archiving, archived, unarchiving
boxd snapshots remove my-workspace -y               # Delete a snapshot and its replicas (alias: rm)
boxd snapshots unarchive my-workspace               # Restore an archived snapshot from object storage (returns at once)
boxd snapshots versions my-workspace                # The versions the snapshot keeps, newest first: version, current, status, storage, size, saved
boxd snapshots save myvm my-workspace --staged      # Save a version without making it current: machines keep starting from the current one
boxd snapshots promote my-workspace@5               # Make a version current: a staged one, or an older one to go back to (alias: rollback)
boxd snap save myvm my-workspace                    # `snap` is the short alias
```

Re-saving an existing name captures a new version (latest wins). How many older versions are kept is the org's setting (`manage snapshots`; the current one alone unless it is raised). `snapshots versions <name>` lists the ones kept, and `machine new --from-snapshot <name>@<version>` creates from one of them that is `ready` and `local`; a version that is no longer kept is "not found". The current version is the one `--from-snapshot <name>` uses. `snapshots save ... --staged` saves a version beside it without changing it (the snapshot must already have a version; the list shows it as `staged`), so it can be tried with `--from-snapshot <name>@<version>` first, and `snapshots promote <name>@<version>` makes any `ready`, `local` version current: a staged one, or an older one to go back to. After going back, the newer versions stay as staged ones and can be promoted again. A snapshot keeps as many staged versions as the org keeps versions: one more replaces the oldest staged one. `snapshots save` names the version it captures; `snapshots list` shows the version machines are created from, so the new one appears there once its capture is ready (`-` until a first save is, `v0` in `--json`). `used` counts the machines created from the snapshot.

`storage` is `local` for a snapshot on disk. Your boxd operator can move a snapshot to object storage to free disk: it then shows as `archiving`, `archived` or `unarchiving`, and machines can't be created from it until it shows as `local` again. `snapshots unarchive <name>` brings an archived one back. It returns at once: `storage` is `unarchiving` while the restore runs and `local` when it is done; if it goes back to `archived` the restore failed, and running the command again retries it. `machine new --from-snapshot` on an archived snapshot starts the same restore and fails with a message that says so: run it again once the snapshot is `local`. On a snapshot that is `archiving`, `snapshots unarchive` cancels the upload and the snapshot stays `local`. `snapshots save` over an archived snapshot's name needs no restore: the new version is saved to local disk and the snapshot is `local` again.

Snapshots are fenced to the org context that created them — they never cross an org boundary. `snapshots list` shows the active context's snapshots; switch with `boxd auth switch` to see another org's.

- `snapshots list --json` → `[{"name","version","status","storage","archived","size","used"}, ...]`
- `snapshots versions <name> --json` → `[{"version","current","status","staged","storage","size","created_at"}, ...]` (`version` as `v4`; `current` true for the one a create without a version uses; `status` `ready` or `saving`; `staged` true for a ready version above the current one; `created_at` epoch milliseconds)
- `snapshots promote <name>@<version> --json` → `{"snapshot_id","name","version","previous_version","changed"}` (`changed` false when it was the current version already)
- `snapshots unarchive <name> --json` → the snapshot's list row plus `"message"`: `{"name","version","status","storage","archived","size","used","message"}` (`storage` is `unarchiving` when a restore runs, `local` when there was nothing to restore)

## Checkpoints


A checkpoint captures a running machine's memory + disk at a moment in time, held on the machine's own worker and restorable **in place** (the machine reboots into that exact state, same name/URL/ports). Unlike snapshots they are per-machine, not replicated, and never become a reusable image — they live and die with the machine. Use them as quick "save points" before a risky change.

```bash
boxd machine checkpoint save myvm before-migration   # Capture memory+disk (machine keeps running)
boxd machine checkpoint ls myvm                       # name, status, size, created, available (alias for list)
boxd machine checkpoint restore myvm before-migration # Reboot the machine into the checkpoint (-y to skip confirm)
boxd machine checkpoint remove myvm before-migration  # Delete a checkpoint (-y to skip confirm; alias: rm)
```

## Disks


A disk is standalone storage: created independently of any machine, attached to one machine at a time, and outlives whatever it's attached to (unlike a machine's own boot disk). Move it to a different machine later without losing what's on it.

```bash
boxd disks new mydisk --size 10G                    # Create a disk (alias: create); attach it once `disks list` shows it ready
boxd disks list                                     # id, name, size, status, attached to (alias: ls)
boxd disks attach mydisk myvm --mount-path /mnt/data  # Attach to a machine (--read-only for ro); it shows at the machine's next start (`machine reboot myvm` if it runs)
boxd disks detach mydisk myvm                       # Detach (contents are kept); the machine must be stopped first (`machine stop myvm`)
boxd disks remove mydisk -y                         # Delete — must be detached from every machine first (alias: rm)
```

- `disks list --json` → `[{"id","name","size","status","attached_to"}, ...]`

Up to 10 checkpoints per machine. `available: no` means the checkpoint's worker is no longer the machine's worker (e.g. after a migration) — it can't be restored until they line up again.

- `machine checkpoint ls <vm> --json` → `[{"name","status","size","created","available"}, ...]`

## Backups (disaster recovery)


Off by default for the *schedule*, but you can always back up on demand. A backup uploads a machine's disk to object storage; restoring is a **full, destructive disk rewrite** (the machine cold-boots into the restored disk; unlike checkpoints, memory/running state is not restored).

```bash
boxd machine backup now myvm                              # Back up the disk right now, no schedule needed
boxd machine config set myvm backups.period 24h          # Enable a schedule: back up every 24h (also accepts e.g. 12h, 7d)
boxd machine config set myvm backups.retention 30d        # Keep backups for 30 days (default 7d if unset)
boxd machine config set myvm backups.period off           # Disable the schedule
boxd machine backup ls myvm                               # id, status, size, dedup, created, expires
boxd machine backup remove myvm <backup-id>               # Delete one backup (-y to skip confirm; alias: rm)
boxd machine backup restore myvm <backup-id>              # Overwrite the machine's disk with a backup (-y to skip confirm)
```

An on-demand backup uses the schedule's retention if there is one, else the org default, else 7 days.

A backup with no disk changes since the last one records a cheap "dedup" pointer instead of re-uploading; its `dedup` column names the backup it points at. You can't delete a backup another one still points at: delete the newer one first.

- `machine backup ls <vm> --json` → `[{"id","status","size","dedup","created","expires"}, ...]` (humanized strings; `dedup` names the backup a pointer-backup points at, else empty)
