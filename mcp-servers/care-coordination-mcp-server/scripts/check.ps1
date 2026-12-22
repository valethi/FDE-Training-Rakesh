# Local quality gate: build, typecheck, unit + contract + smoke tests, evaluation, and docker build if Docker exists.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
foreach ($step in @("build", "typecheck", "test", "eval")) { npm run $step; if ($LASTEXITCODE) { exit $LASTEXITCODE } }
if (Get-Command docker -ErrorAction SilentlyContinue) { docker build -t care-coordination-mcp-server:0.1.0 . } else { "docker not found: skipping image build" }
