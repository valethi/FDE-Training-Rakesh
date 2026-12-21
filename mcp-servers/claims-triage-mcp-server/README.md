# Claims Triage MCP Server

An MCP server that gives AI assistants governed access to claims data for triage: 8 tools, 3 resources and the `triage_claim` prompt. It runs over **stdio** (Claude Desktop / Claude Code) or **Streamable HTTP** in a **local Docker container**.

This is a training build on synthetic mock data (SQLite). Design documents are in `docs/claims-triage-mcp-server/` at the repository root: requirements, HLSA, OpenAPI spec and implementation plan.

| Capability | What it does |
|---|---|
| `get_claim`, `get_policy`, `check_coverage`, `find_similar_claims`, `get_claimant_history`, `extract_claim_document` | Read-only triage data, with a source on every finding |
| `route_claim`, `add_adjuster_note` | Writes in two steps: **preview → confirm token → commit** |
| `claims://queues`, `claims://fraud-indicators`, `policy://{number}` | Read-only context |
| `triage_claim` prompt | Standard 5-section triage report with a confirmed routing step |

The server never approves, denies or pays a claim. SSN/tax ID and bank account numbers are masked to the last 4 characters. Users see only their own lines of business.

## Prerequisites
- Python 3.12+ (venv path), and/or
- Docker Desktop (container path)

## Run with Docker (Streamable HTTP)
```bash
docker compose up --build -d
curl http://localhost:8000/health          # {"status":"ok",...}
```
The MCP endpoint is `http://localhost:8000/mcp`. Every request needs an `X-API-Key` header. The port is published on `127.0.0.1` only, and mock data persists in the `claims-data` volume. Stop with `docker compose down`, or `docker compose down -v` to also reset the data.

### Dev API keys (fictional, local use only)
| Key | User | Role | Lines of business |
|---|---|---|---|
| `dev-key-adjuster-property` | u-adj-prop | adjuster | property |
| `dev-key-adjuster-marine` | u-adj-mar | adjuster | marine |
| `dev-key-senior-adjuster` | u-sadj-all | senior_adjuster | all |
| `dev-key-readonly-property` | u-ro-prop | read_only | property |
| `dev-key-triage-agent` | u-agent-triage | senior_adjuster | all |

`config/api-keys.dev.json` stores only SHA-256 hashes. To use your own keys, run `claims-triage-mcp hash-key <key>`, write a keys file in the same format and mount it at `/app/config/api-keys.json` (see `docker-compose.yml`). **Never use the dev keys outside your machine.**

### Connect Claude Code to the container
```bash
claude mcp add --transport http claims-triage http://localhost:8000/mcp --header "X-API-Key: dev-key-adjuster-property"
```

## Run locally with stdio (Claude Desktop / Claude Code)
```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"        # Windows; use .venv/bin/pip on macOS/Linux
.venv/Scripts/claims-triage-mcp seed          # optional: the server also seeds on first start
```
Claude Desktop (`claude_desktop_config.json`):
```json
{
  "mcpServers": {
    "claims-triage": {
      "command": "<repo>/mcp-servers/claims-triage-mcp-server/.venv/Scripts/claims-triage-mcp.exe",
      "args": ["serve", "--transport", "stdio"],
      "env": {
        "CLAIMS_MCP_DATA_DIR": "<repo>/mcp-servers/claims-triage-mcp-server/data",
        "CLAIMS_MCP_API_KEYS_FILE": "<repo>/mcp-servers/claims-triage-mcp-server/config/api-keys.dev.json",
        "CLAIMS_MCP_LOCAL_USER": "u-adj-prop"
      }
    }
  }
}
```
Claude Code: `claude mcp add claims-triage -- <path-to>/claims-triage-mcp.exe serve --transport stdio`. Over stdio the identity is `CLAIMS_MCP_LOCAL_USER`.

Try it: *"Use the triage_claim prompt for CLM-20931."*

## Configuration
All settings are `CLAIMS_MCP_*` environment variables. See `.env.example` for the full list and defaults: token lifetime 5 min, policy cache 15 min, rate limit 60/min per key, response cap 25,000 characters, upstream timeout 5 s, audit retention 90 days. Requests that send an `Origin` header are rejected unless the origin is listed in `CLAIMS_MCP_ALLOWED_ORIGINS`.

## Test and check
```bash
.venv/Scripts/python -m pytest              # unit, MCP-client, HTTP, PII-scan and timeout tests
.venv/Scripts/ruff check src tests
.venv/Scripts/python evaluation/run.py      # 10-question evaluation → reports/evaluation-results.json
python perf/load_test.py --url http://localhost:8000/mcp --clients 10 --requests 30   # p95 < 2 s
```
`scripts/check.ps1` (Windows) and `scripts/check.sh` run lint, tests and, if Docker is present, `docker build`.

For the load test against the container, raise the per-key rate limit first (`CLAIMS_MCP_RATE_LIMIT_PER_MIN=10000 docker compose up -d`), because one key sends all the requests.

## Mock data
`claims-triage-mcp seed` creates 50 claims, 20 policies, 25 claimants, 6 queues, 6 fraud indicators and 5 PDFs, all synthetic. `data/manifest.json` lists the planted cases:
- duplicate pairs: CLM-20931/CLM-20932 and CLM-20935/CLM-20936
- coverage gaps: CLM-20940 (expired), CLM-20941 (excluded peril) and CLM-20942 (missing loss type)
- an invoice containing prompt-injection text (DOC-5010)
- an image-only scan (DOC-5011)

## More
- `docs/tool-catalogue.md`: every tool's arguments, result and an example
- `docs/threat-model.md`: threats and controls for this server
- HTTP contract: `docs/claims-triage-mcp-server/api/claims-triage-mcp-server-openapi.yaml` (repository root)
