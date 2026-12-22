#!/usr/bin/env sh
# Local quality gate: lint, offline tests, offline eval, docker build if Docker exists. No API calls.
set -e
cd "$(dirname "$0")/.."
PY=.venv/bin/python; [ -x "$PY" ] || PY=.venv/Scripts/python
"$PY" -m ruff check src tests scripts
"$PY" -m pytest
"$PY" -m pa_review.cli eval --offline --runs 3 --out "${TMPDIR:-/tmp}/pa-eval-offline.json"
if command -v docker >/dev/null 2>&1; then docker build -t prior-authorization-review:0.1.0 .; else echo "docker not found: skipping image build"; fi
