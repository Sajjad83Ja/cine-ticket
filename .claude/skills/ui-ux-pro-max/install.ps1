# Fetch pinned ui-ux-pro-max skill (MIT) into this directory. Review before running.
$Commit = "ac914674f125a7db527ce23a5070269ba045ad3f"
$Tmp = Join-Path $env:TEMP "uiux-pro-max-install"
git clone --filter=blob:none --no-checkout https://github.com/nextlevelbuilder/ui-ux-pro-max-skill "$Tmp"
git -C "$Tmp" checkout $Commit -- .claude/skills/ui-ux-pro-max LICENSE
Copy-Item -Recurse -Force "$Tmp/.claude/skills/ui-ux-pro-max/*" $PSScriptRoot
Write-Host "Installed ui-ux-pro-max @ $Commit. Restart Claude Code."
