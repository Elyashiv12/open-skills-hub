param(
    [string]$SourceSkillPath = "",
    [string]$ClaudeSkillsRoot = ""
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $SourceSkillPath) {
    $SourceSkillPath = Join-Path $repoRoot "skills\reddit-problem-discovery"
}
if (-not (Test-Path $SourceSkillPath)) {
    throw "Source skill path not found: $SourceSkillPath"
}

if (-not $ClaudeSkillsRoot) {
    $ClaudeSkillsRoot = Join-Path $env:USERPROFILE ".claude\skills"
}

$targetPath = Join-Path $ClaudeSkillsRoot "reddit-problem-discovery"
New-Item -ItemType Directory -Path $ClaudeSkillsRoot -Force | Out-Null

if (Test-Path $targetPath) {
    Remove-Item -LiteralPath $targetPath -Recurse -Force
}

Copy-Item -Path $SourceSkillPath -Destination $targetPath -Recurse -Force
Write-Host "Installed to $targetPath"
Write-Host "Restart Claude Code session to load the updated skill."
