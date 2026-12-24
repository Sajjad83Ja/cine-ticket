# boxd-cli reference (user-provided original, split verbatim)

## Publishing ports


Every machine is live at `https://name.boxd.sh`, forwarding to its default port. Publish more ports as HTTPS subdomains or raw TCP/UDP forwards — all under `machine proxy`.

```bash
boxd machine proxy list                             # All published ports for your machines (alias: ls)
boxd machine proxy list --vm myvm                   # Filter by machine
boxd machine proxy add api --vm myvm --port 3001    # HTTPS subdomain: api.myvm.boxd.sh → 3001
boxd machine proxy add --vm myvm --port 5432 --raw          # Raw TCP forward on an allocated public port
boxd machine proxy add --vm myvm --port 5432 --raw --udp    # UDP instead (add --tcp --udp for both). Max 3 raw ports/machine
boxd machine proxy set-port --vm myvm --port 3000   # Change the default proxy target port
boxd machine proxy set-port --vm myvm --port auto   # Auto-detect listening port (80, 443, 8080, 8000, 3000, 5000, 5173)
boxd machine proxy set-port api --vm myvm --port 4000       # Change a named proxy's port
boxd machine proxy remove api --vm myvm             # Remove a subdomain proxy (alias: rm)
boxd machine proxy remove 5432 --vm myvm            # Remove a raw forward by its machine port
```

`proxy add` for a subdomain waits until its HTTPS URL answers: up to 90 s for a machine's first subdomain, which needs a new certificate, and up to 10 s for later ones, which share it. When the org has an active wildcard domain (`manage domain`), it also prints and waits for the URL under that domain. `--no-wait` returns at once; `--json` reports `"ready": true|false` (`null` with `--no-wait`) and `"org_domain"` (`null` without a wildcard domain).

`--port auto` is only valid for the **default** proxy (omit the name). `proxy list` shows both subdomain proxies (`kind` = `default`/`web`) and raw forwards (`kind` = `tcp`, `udp`, or `udp + tcp`) in one table.

- `machine proxy list --json` → `[{"name","kind","address","port"}, ...]`

## Custom domains


Point your own domain at a machine, or give the whole org a wildcard domain.

```bash
boxd machine domain add app.example.com --vm myvm --confirm   # -y also works
boxd machine domain list                                      # alias: ls
boxd machine domain remove app.example.com                    # alias: rm

boxd manage domain set preview.mysaas.com --confirm   # org-wide, admin only — covers <machine>.preview.mysaas.com
boxd manage domain get                                 # any member can read
boxd manage domain clear                               # admin only
```

Both print the DNS records to add (an A record at the machine's public IP
and a wildcard CNAME at `<machine>.boxd.sh` for `machine domain`, or the NS
records to delegate to boxd's nameservers for `manage domain`; for a whole
domain such as `mysaas.com`, `manage domain` says to set its nameservers at the
registrar instead) and require
`-y/--confirm` in scripts (interactive terminals get a "press Enter once
you've added them" prompt instead, not a y/N question — there's nothing to
answer no to) — verification starts the moment the command runs, so only
pass it once the records/delegation are actually in place. Checking before
they exist risks a
public DNS resolver caching the "not found" answer, delaying verification
after you do set them. A background check then verifies DNS and issues
certs automatically, then flips `status` to `active`. `machine domain
list`/`manage domain get` show `status` and `last_error`.

## Environment variables & secrets


Persist values into your machines without baking them into images or passing `-e` on every call. Plain vars are cleartext and readable back; `--secret` seals a value at rest (write-only). Both are injected for you — into `machine exec` commands and your SSH/interactive shells (and login shells, via `/etc/profile.d/boxd-env.sh`).

```bash
boxd env set API_BASE https://api.example.com       # create or update a cleartext var
boxd env set OPENAI_KEY sk-... --secret             # create or rotate a sealed secret (never readable back)
boxd env list                                       # NAME / VALUE / SCOPE — secrets show (sealed) (alias: ls)
boxd env remove API_BASE                             # delete (alias: rm; --scope disambiguates in an org context)
boxd env scope OPENAI_KEY shared --from private      # move a secret to another org scope (value preserved)
```

- **plain vs secret.** A plain var is stored and shown in cleartext (`env list` prints the value). A `--secret` var is sealed at rest and **write-only** — there is no command to read it back, and `env list` only shows `(sealed)`. Both inject the same real value into the machine; use `--secret` when you don't want the value sitting in cleartext.
- **Precedence.** A per-command `machine exec -e KEY=VAL` overrides a stored var of the same name. A plain var and a secret can't share the same name **and** scope — last write wins.
- **Scope.** `--scope all|shared|private` only matters after you switch to another org (see Organizations below) and picks which of that org's machines receive the var: `shared` (default) → machines shared with the org, `private` → your private org-billed machines, `all` → both. When you have not switched (your own org, the default context) a var is yours (private), and `--scope shared` or `--scope all` is refused: name the org with `--org <org>` or run `boxd auth switch <org>` first. `env scope` takes the new scope as a positional plus an optional `--from <old-scope>` (defaults to the scope `env list` shows for it; needed only when the name is in more than one).
- **In an org, pick the scope for the machine you mean.** The default there is `shared`, so a secret set for the user's own (private) machine reaches nothing until it has `--scope private`; `env list` shows each var's scope. Check what the machine sees with `boxd machine exec <vm> -- printenv NAME` (a host-bound secret shows its `bxds_…` placeholder). Variables are injected when a command or shell starts, so run the app's command again (or restart its service) after setting one.
- **Host-bound secrets (`--domains`).** `boxd env set STRIPE_API_KEY "$STRIPE_API_KEY" --secret --domains api.stripe.com` (plus `--scope private` in an org, for your own machines) binds the secret to the hosts it may be sent to (repeatable or comma-separated; `*.example.com` works). The machine only ever gets a placeholder (`bxds_…`); boxd substitutes the real value into HTTPS requests to those hosts (URL, headers, body) and scrubs it from their responses, so code on the machine, or anything that reads its environment, never holds the key. Use it for any API key whose host you know. `--replace-in headers` (any of `url`, `headers`, `body`; default all three) limits where in those requests the value is replaced, so it can't be written into a request body the host would publish; in the other parts the placeholder is sent as it is. Setting the value again without `--domains` or `--replace-in` keeps them; `--no-domains` removes both. Only for `--secret`.
- **Keep the value off the command line.** Pass it by reference (`"$STRIPE_API_KEY"`) or let the CLI prompt for it (omit VALUE in a terminal), never typed out: a literal ends up in shell history and in logs.
- **Names** must be valid POSIX env identifiers; the `BOXD_*` prefix is reserved.
- `env list --json` → `[{"name","value","scope","domains","replace_in"}, ...]` (`value` is `(sealed)` for secrets; `domains` is empty for an unbound one; `replace_in` is empty unless it is fewer than all three parts).

### Push a local .env file to a machine

`boxd env set` manages **account-wide** vars injected into every machine. To put a literal **.env file** on **one** machine (e.g. the `.env` your app reads from its repo dir), use `env push`. It targets any **existing** machine (make one first with `boxd machine new`):

```bash
boxd env push myvm --file .env --dest ~/myapp/.env  # upload + chmod 600
boxd env push myvm                                  # defaults: --file .env, --dest ~/.env
boxd env push myvm --file .env.production --dest ~/myapp/.env.production
```

- `--dest` defaults to `~/<basename of --file>`; accepts `~`/relative (under `/home/boxd`) or absolute; parent dirs created automatically.
- `--mode` (default `600`) sets the file mode after upload.
- Refuses files with zero `KEY=VALUE` lines unless `--force`.
- `--json` prints `{"vm","dest","vars","bytes","mode"}`.
