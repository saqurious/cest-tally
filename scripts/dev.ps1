<#
.SYNOPSIS
    Everyday commands. Usage: .\scripts\dev.ps1 <setup|check|test|lint|run|docker|eval>
#>
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('setup', 'check', 'test', 'lint', 'run', 'docker', 'eval')]
    [string]$Task
)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

switch ($Task) {
    'setup'  { uv sync }
    'check'  { uv run python -m cest_tally.models.connector }
    'test'   { uv run pytest }
    'lint'   { uv run ruff check . }
    'run'    { uv run streamlit run app/main.py --server.address=localhost }
    'eval'   { uv run python -m evaluation.run_eval }
    'docker' { docker compose up --build }
}
