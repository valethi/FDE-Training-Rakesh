"""p95 latency check for the read tools at N concurrent clients (NFR-001, NFR-014).

Usage:
    python perf/load_test.py --url http://localhost:8000/mcp --key dev-key-senior-adjuster \
        --clients 10 --requests 30
Exits 1 if any read tool's p95 is at or above the target (default 2.0 s).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from itertools import cycle

import httpx

CALLS = [
    ("get_claim", {"claim_id": "CLM-20931"}),
    ("get_policy", {"policy_number": "POL-P00001"}),
    ("check_coverage", {"claim_id": "CLM-20940"}),
    ("find_similar_claims", {"claim_id": "CLM-20931"}),
    ("get_claimant_history", {"claimant_id": "CLMT-1007", "years": 5}),
    ("extract_claim_document", {"document_id": "DOC-5001"}),
]
HEADERS = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}


async def worker(client: httpx.AsyncClient, url: str, key: str, n: int, offset: int,
                 timings: dict[str, list[float]], errors: list[str]) -> None:
    calls = cycle(CALLS[offset % len(CALLS):] + CALLS[:offset % len(CALLS)])
    for i in range(n):
        name, args = next(calls)
        body = {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": args}}
        started = time.perf_counter()
        r = await client.post(url, content=json.dumps(body), headers={**HEADERS, "X-API-Key": key})
        timings.setdefault(name, []).append(time.perf_counter() - started)
        if r.status_code != 200 or r.json().get("result", {}).get("isError"):
            errors.append(f"{name}: HTTP {r.status_code} {r.text[:120]}")


def p95(values: list[float]) -> float:
    return statistics.quantiles(values, n=20, method="inclusive")[18] if len(values) > 1 else values[0]


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000/mcp")
    ap.add_argument("--key", default="dev-key-senior-adjuster")
    ap.add_argument("--clients", type=int, default=10)
    ap.add_argument("--requests", type=int, default=30, help="requests per client")
    ap.add_argument("--target", type=float, default=2.0)
    a = ap.parse_args()
    timings: dict[str, list[float]] = {}
    errors: list[str] = []
    async with httpx.AsyncClient(timeout=30) as client:
        await asyncio.gather(*(worker(client, a.url, a.key, a.requests, i, timings, errors) for i in range(a.clients)))
    ok = not errors
    print(f"{a.clients} concurrent clients x {a.requests} requests")
    print(f"{'tool':<26}{'n':>5}{'p50 ms':>10}{'p95 ms':>10}")
    for name, vals in timings.items():
        p = p95(vals)
        ok &= p < a.target
        print(f"{name:<26}{len(vals):>5}{statistics.median(vals) * 1000:>10.1f}{p * 1000:>10.1f}")
    for e in errors[:5]:
        print("ERROR", e)
    print("PASS" if ok else "FAIL", f"(target p95 < {a.target} s)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
