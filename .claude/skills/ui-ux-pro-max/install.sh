#!/usr/bin/env bash
# Fetch pinned ui-ux-pro-max skill (MIT) into this directory. Review before running.
set -euo pipefail
COMMIT=ac914674f125a7db527ce23a5070269ba045ad3f
TMP=$(mktemp -d)
git clone --filter=blob:none --no-checkout https://github.com/nextlevelbuilder/ui-ux-pro-max-skill "$TMP/repo"
git -C "$TMP/repo" checkout "$COMMIT" -- .claude/skills/ui-ux-pro-max LICENSE
cp -r "$TMP/repo/.claude/skills/ui-ux-pro-max/." "$(dirname "$0")/"
cp "$TMP/repo/LICENSE" "$(dirname "$0")/LICENSE" 2>/dev/null || true
echo "Installed ui-ux-pro-max @ $COMMIT. Restart Claude Code."
