<#
.SYNOPSIS
    Everyday commands. Usage: .\scripts\dev.ps1 <setup|test|lint|run|docker|eval>
#>
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('setup', 'test', 'lint', 'run', 'docker', 'eval')]
    [string]$Task
)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$py = Join-Path '.venv' 'Scripts\python.exe'

switch ($Task) {
    'setup' {
        python -m venv .venv
        & $py -m pip install --upgrade pip
        & $py -m pip install -e ".[dev]"
        Write-Host "Done. OCR extras: $py -m pip install -e `".[ocr]`""
    }
    'test'   { & $py -m pytest }
    'lint'   { & $py -m ruff check . }
    'run'    { & $py -m streamlit run app/main.py }
    'eval'   { & $py -m evaluation.run_eval }
    'docker' { docker compose up --build }
}
