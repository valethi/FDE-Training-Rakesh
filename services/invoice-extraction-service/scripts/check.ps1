# Local quality gate: lint, offline tests, docker build if Docker exists. No API calls.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$py = ".venv\Scripts\python.exe"
& $py -m ruff check src tests scripts; if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $py -m pytest; if ($LASTEXITCODE) { exit $LASTEXITCODE }
if (Get-Command docker -ErrorAction SilentlyContinue) { docker build -t invoice-extraction-service:0.1.0 . } else { "docker not found: skipping image build" }
