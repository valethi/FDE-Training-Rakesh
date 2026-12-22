#!/usr/bin/env sh
# Local quality gate: lint, offline tests, docker build if Docker exists. No API calls.
set -e
cd "$(dirname "$0")/.."
PY=.venv/bin/python; [ -x "$PY" ] || PY=.venv/Scripts/python
"$PY" -m ruff check src tests scripts
"$PY" -m pytest
if command -v docker >/dev/null 2>&1; then docker build -t invoice-extraction-service:0.1.0 .; else echo "docker not found: skipping image build"; fi
