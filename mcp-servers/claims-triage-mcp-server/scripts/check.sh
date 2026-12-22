#!/usr/bin/env sh
# Local quality gate: lint, tests, evaluation, and docker build when Docker is available.
set -e
cd "$(dirname "$0")/.."
PY=.venv/bin/python; [ -x "$PY" ] || PY=.venv/Scripts/python
"$PY" -m ruff check src tests
"$PY" -m pytest
"$PY" evaluation/run.py
if command -v docker >/dev/null 2>&1; then docker build -t claims-triage-mcp-server:0.1.0 .; else echo "docker not found: skipping image build"; fi
