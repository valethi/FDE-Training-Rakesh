# Local quality gate: lint, tests, evaluation, and docker build when Docker is available.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$py = ".venv\Scripts\python.exe"
& $py -m ruff check src tests; if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $py -m pytest; if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $py evaluation\run.py; if ($LASTEXITCODE) { exit $LASTEXITCODE }
if (Get-Command docker -ErrorAction SilentlyContinue) { docker build -t claims-triage-mcp-server:0.1.0 . } else { "docker not found: skipping image build" }
