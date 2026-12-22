#!/usr/bin/env sh
# Local quality gate: build, typecheck, unit + contract + smoke tests, evaluation, and docker build if Docker exists.
set -e
cd "$(dirname "$0")/.."
npm run build
npm run typecheck
npm test
npm run eval
if command -v docker >/dev/null 2>&1; then docker build -t care-coordination-mcp-server:0.1.0 .; else echo "docker not found: skipping image build"; fi
