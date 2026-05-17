param(
    [string]$SourceSkillPath = "",
    [string]$CodexSkillsRoot = ""
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $SourceSkillPath) {
    $SourceSkillPath = Join-Path $repoRoot "skills\reddit-problem-discovery"
}
if (-not (Test-Path $SourceSkillPath)) {
    throw "Source skill path not found: $SourceSkillPath"
}

if (-not $CodexSkillsRoot) {
    $CodexSkillsRoot = Join-Path $env:USERPROFILE ".codex\skills"
}

$targetPath = Join-Path $CodexSkillsRoot "reddit-problem-discovery"
New-Item -ItemType Directory -Path $CodexSkillsRoot -Force | Out-Null

if (Test-Path $targetPath) {
    Remove-Item -LiteralPath $targetPath -Recurse -Force
}

Copy-Item -Path $SourceSkillPath -Destination $targetPath -Recurse -Force
Write-Host "Installed to $targetPath"
Write-Host "Restart Codex app/session to load the updated skill."
