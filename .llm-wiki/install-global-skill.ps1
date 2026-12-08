param(
    [string]$MachineName = $env:COMPUTERNAME
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VaultRoot = Split-Path -Parent $ScriptDir

$GeminiConfigRoot = Join-Path $env:USERPROFILE ".gemini\config"
$GlobalSkillSrc = Join-Path $ScriptDir "global-skills\obsidian-wiki-capture"
$GlobalSkillDst = Join-Path $GeminiConfigRoot "skills\obsidian-wiki-capture"
$PointerFile = Join-Path $GeminiConfigRoot "llm-wiki.json"

New-Item -ItemType Directory -Force -Path $GlobalSkillDst | Out-Null

Copy-Item -Path (Join-Path $GlobalSkillSrc "SKILL.md") -Destination (Join-Path $GlobalSkillDst "SKILL.md") -Force

$meta = [ordered]@{
    vault_path   = $VaultRoot
    machine_name = $MachineName
    installed_at = (Get-Date -Format "yyyy-MM-ddTHH:mm:ss")
}
$jsonText = $meta | ConvertTo-Json -Depth 4
[System.IO.File]::WriteAllText($PointerFile, $jsonText + "`n", (New-Object System.Text.UTF8Encoding($false)))

Write-Host "[OK] Registered local Obsidian LLM Wiki pointer:"
Write-Host "     Config : $PointerFile"
Write-Host "     Vault  : $VaultRoot"
Write-Host "     Machine: $MachineName"
Write-Host "[OK] Installed Antigravity Global Skill:"
Write-Host "     Skill  : $GlobalSkillDst\SKILL.md"
Write-Host ""
Write-Host "You can now archive knowledge to your shared Obsidian Wiki from ANY project in Antigravity!"
