param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$CliArgs
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VaultRoot = Split-Path -Parent $ScriptDir
$CliScript = Join-Path $ScriptDir "wiki_cli.py"

[Console]::InputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

if (Get-Command uv -ErrorAction SilentlyContinue) {
    & uv run --no-project --python 3.12 python $CliScript --vault $VaultRoot @CliArgs
    exit $LASTEXITCODE
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python $CliScript --vault $VaultRoot @CliArgs
    exit $LASTEXITCODE
} else {
    Write-Error "Neither 'uv' nor 'python' was found in PATH. Please install uv (https://docs.astral.sh/uv/) or Python 3.11+."
    exit 1
}
