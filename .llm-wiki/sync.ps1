param(
    [Parameter(Position = 0)]
    [ValidateSet("status", "pull", "push", "init-remote")]
    [string]$Action = "status",

    [string]$Message = "",
    [string]$Url = "",
    [switch]$NoIndex
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VaultRoot = Split-Path -Parent $ScriptDir
$WikiPs1 = Join-Path $ScriptDir "wiki.ps1"

[Console]::InputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

function Assert-Git {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Error "git was not found in PATH. Please install Git for Windows first."
        exit 1
    }
}

function Ensure-GitIdentity {
    $name = (& git -C $VaultRoot config user.name 2>$null)
    $email = (& git -C $VaultRoot config user.email 2>$null)
    if (-not $name -or -not $email) {
        Write-Error "Git user.name or user.email is not configured. Run:`n  git config --global user.name `"YourName`"`n  git config --global user.email `"you@example.com`""
        exit 1
    }
}

function Has-Remote {
    $remotes = (& git -C $VaultRoot remote 2>$null)
    return ($remotes -contains "origin")
}

function Run-IndexIfEnabled {
    if (-not $NoIndex) {
        & $WikiPs1 index
    }
}

Assert-Git

switch ($Action) {
    "status" {
        if (-not (Test-Path (Join-Path $VaultRoot ".git"))) {
            Write-Host "[SYNC] Vault is not a Git repository yet."
            Write-Host "       Bind a private remote repo with:"
            Write-Host "       .\.llm-wiki\sync.ps1 init-remote -Url <YOUR_PRIVATE_GIT_REPO_URL>"
            exit 0
        }
        $branch = (& git -C $VaultRoot rev-parse --abbrev-ref HEAD 2>$null)
        $remoteUrl = (& git -C $VaultRoot remote get-url origin 2>$null)
        Write-Host "[SYNC] Vault   : $VaultRoot"
        Write-Host "[SYNC] Machine : $env:COMPUTERNAME"
        Write-Host "[SYNC] Branch  : $branch"
        Write-Host "[SYNC] Remote  : $(if ($remoteUrl) { $remoteUrl } else { '(none)' })"
        Write-Host ""
        & git -C $VaultRoot status --short
    }

    "init-remote" {
        if (-not $Url) {
            Write-Error "Please provide -Url <YOUR_PRIVATE_GIT_REPO_URL>"
            exit 1
        }
        Ensure-GitIdentity
        if (-not (Test-Path (Join-Path $VaultRoot ".git"))) {
            & git -C $VaultRoot init -b main
        }
        if (Has-Remote) {
            & git -C $VaultRoot remote set-url origin $Url
        } else {
            & git -C $VaultRoot remote add origin $Url
        }
        & git -C $VaultRoot add -A
        $staged = (& git -C $VaultRoot diff --cached --name-only)
        if ($staged) {
            $ts = Get-Date -Format "yyyy-MM-dd HH:mm"
            & git -C $VaultRoot commit -m "chore(wiki): initial sync from $env:COMPUTERNAME ($ts)"
        }
        Write-Host "[SYNC] Pushing main branch to origin ($Url)..."
        & git -C $VaultRoot push -u origin main
        Run-IndexIfEnabled
        Write-Host "[SYNC] Remote initialized and pushed successfully."
    }

    "pull" {
        if (-not (Test-Path (Join-Path $VaultRoot ".git"))) {
            Write-Warning "[SYNC] Vault is not initialized as a Git repo yet. Skipping remote pull."
            Run-IndexIfEnabled
            exit 0
        }
        if (-not (Has-Remote)) {
            Write-Warning "[SYNC] No Git remote 'origin' configured yet. Skipping remote pull."
            Run-IndexIfEnabled
            exit 0
        }
        Write-Host "[SYNC] Pulling latest changes from origin..."
        & git -C $VaultRoot pull --rebase --autostash
        if ($LASTEXITCODE -ne 0) {
            Write-Error "[SYNC] git pull --rebase encountered a conflict. Please resolve conflicts in $VaultRoot and run 'git rebase --continue'."
            exit $LASTEXITCODE
        }
        Run-IndexIfEnabled
        Write-Host "[SYNC] Pull & local reindex complete."
    }

    "push" {
        if (-not (Test-Path (Join-Path $VaultRoot ".git"))) {
            Write-Warning "[SYNC] Vault is not a Git repo yet. Run '.\.llm-wiki\sync.ps1 init-remote -Url <REPO_URL>' first."
            Run-IndexIfEnabled
            exit 0
        }
        Ensure-GitIdentity
        Run-IndexIfEnabled

        & git -C $VaultRoot add -A
        $staged = (& git -C $VaultRoot diff --cached --name-only)
        if ($staged) {
            if (-not $Message) {
                $ts = Get-Date -Format "yyyy-MM-dd HH:mm"
                $Message = "wiki($env:COMPUTERNAME): sync knowledge updates ($ts)"
            }
            & git -C $VaultRoot commit -m $Message
        } else {
            Write-Host "[SYNC] No local file changes to commit."
        }

        if (-not (Has-Remote)) {
            Write-Warning "[SYNC] Committed locally, but no remote 'origin' is configured yet."
            exit 0
        }

        Write-Host "[SYNC] Rebasing on latest origin before push..."
        & git -C $VaultRoot pull --rebase --autostash
        if ($LASTEXITCODE -ne 0) {
            Write-Error "[SYNC] Rebase conflict detected. Please resolve in $VaultRoot before pushing."
            exit $LASTEXITCODE
        }

        Write-Host "[SYNC] Pushing to origin..."
        & git -C $VaultRoot push
        Write-Host "[SYNC] Push complete."
    }
}
