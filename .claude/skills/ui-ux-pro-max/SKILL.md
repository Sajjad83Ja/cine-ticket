---
name: ui-ux-pro-max
description: OPTIONAL gated design-system pass (upstream ui-ux-pro-max, MIT). Only when coordinator explicitly enables it; not installed by default.
---

# ui-ux-pro-max (optional, gated)
Upstream skill is ~4 MB with its style/color/font database, so it is not
vendored. To install the pinned version into this folder, run
`install.ps1` (Windows) or `install.sh` from this directory, then restart
Claude Code. Rules: frontend-dev only, one design-system pass per project,
output summarized to <= 1 page, frontend-design remains the authority.
