<#
.SYNOPSIS
  Install the game-protocol-bot skill into each agent's skills directory.

.DESCRIPTION
  Copies SKILL.md, references/, assets/ and scripts/ into
  <skills-dir>/game-protocol-bot/ for every target skills directory.

.EXAMPLE
  ./install.ps1
  Installs into ~/.dsh/skills, ~/.claude/skills and ~/.codex/skills

.EXAMPLE
  ./install.ps1 -DryRun
  Prints the target paths without writing anything

.EXAMPLE
  ./install.ps1 -Dest "D:/proj/.claude/skills"
  Installs into a custom skills directory (repeatable)
#>
[CmdletBinding()]
param(
    [string[]]$Dest,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'

$skillName = 'game-protocol-bot'
$sourceDir = $PSScriptRoot
$items = @('SKILL.md', 'references', 'assets', 'scripts')

if (-not $Dest -or $Dest.Count -eq 0) {
    $Dest = @(
        (Join-Path $HOME '.dsh/skills'),
        (Join-Path $HOME '.claude/skills'),
        (Join-Path $HOME '.codex/skills')
    )
}

foreach ($dir in $Dest) {
    $target = Join-Path $dir $skillName
    if ($DryRun) {
        Write-Host "[dry-run] would install: $target"
        continue
    }
    New-Item -ItemType Directory -Force -Path $target | Out-Null
    foreach ($item in $items) {
        $from = Join-Path $sourceDir $item
        if (Test-Path $from) {
            Copy-Item $from (Join-Path $target $item) -Recurse -Force
        }
    }
    Write-Host "[ok] installed: $target"
}

if (-not $DryRun) {
    Write-Host ''
    Write-Host 'Done. Restart the agent session to pick up the skill.'
}
