"""Command line: `run` a folder of invoices, or `eval` it against expected.json (FR-004, FR-028, NFR-005)."""

from __future__ import annotations

import argparse
import json
import math
import sys
from decimal import Decimal
from pathlib import Path

import anthropic

from invoice_extractor.claude_client import LLM, ClaudeClient
from invoice_extractor.config import ConfigError, PriceTable, Settings
from invoice_extractor.cost import format_summary, summarise
from invoice_extractor.extractor import Extractor, Outcome
from invoice_extractor.logging_setup import configure_logging, redact
from invoice_extractor.outputs import RunWriter


def invoice_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith("."))


def run_folder(folder: Path, settings: Settings, llm: LLM, prices: PriceTable, writer: RunWriter,
               out=sys.stdout) -> list[Outcome]:
    extractor = Extractor(settings, llm, prices, writer)
    outcomes: list[Outcome] = []
    for path in invoice_files(folder):
        try:
            outcome = extractor.extract(path.name, path.read_bytes())
        except Exception as exc:  # one bad file never stops the run (NFR-005)
            record = {"status": "needs_review", "source_file": path.name, "reason": "api_error", "attempts": 0,
                      "errors": [{"attempt": 0, "messages": [redact(f"unexpected error: {exc}")]}], "request_id": None,
                      "raw_response": None, "usage": {"model": settings.model, "input_tokens": 0, "output_tokens": 0,
                                                      "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0,
                                                      "cost": "0.000000"}}
            writer.needs_review(record)
            outcome = Outcome(record)
        outcomes.append(outcome)
        r = outcome.record
        detail = r.get("reason", "")
        print(f"{path.name:<34} {r['status']:<13} {detail:<18} attempts={r.get('attempts', 0)}  "
              f"cost=${r['usage']['cost']}  {outcome.seconds:.1f}s", file=out)
    summary = summarise([o.record for o in outcomes], [u for o in outcomes for u in o.usage_records])
    writer.summary(summary)
    print(format_summary(summary), file=out)
    print(f"\nOutputs: {writer.dir}", file=out)
    return outcomes


def _num_equal(a: object, b: object) -> bool:
    if a is None or b is None:
        return a is b
    try:
        return Decimal(str(a)) == Decimal(str(b))
    except ArithmeticError:
        return str(a) == str(b)


def compare(outcomes: list[Outcome], expected: list[dict]) -> list[dict]:
    """Check outcome and every expected field per file (AC-022.1)."""
    by_file = {o.record["source_file"]: o.record for o in outcomes}
    rows = []
    for exp in expected:
        got = by_file.get(exp["file"])
        problems: list[str] = []
        if got is None:
            problems.append("not processed")
        elif got["status"] != exp["outcome"]:
            problems.append(f"outcome {got['status']} (expected {exp['outcome']})")
        elif exp["outcome"] == "valid":
            inv = got["invoice"]
            for key, want in exp["fields"].items():
                have = inv.get(key)
                if key == "line_items":
                    if len(have) != len(want) or any(not _num_equal(h["amount"], w["amount"]) for h, w in zip(have, want, strict=False)):
                        problems.append("line_items differ")
                elif key in ("subtotal", "tax", "total"):
                    if not _num_equal(have, want):
                        problems.append(f"{key} {have} != {want}")
                elif have != want:
                    problems.append(f"{key} {have!r} != {want!r}")
        rows.append({"file": exp["file"], "expected": exp["outcome"], "pass": not problems, "problems": problems})
    return rows


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)]  # nearest-rank p95


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="invoice-extract", description="Extract and validate supplier invoices with Claude.")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Process every invoice file in a folder.")
    run.add_argument("folder", type=Path)
    run.add_argument("--out", type=Path, help="Output base folder (default INVOICE_OUTPUT_DIR or ./out).")
    ev = sub.add_parser("eval", help="Run a folder and compare with expected.json (costs API calls).")
    ev.add_argument("folder", type=Path)
    ev.add_argument("--expected", type=Path, required=True)
    ev.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    configure_logging("WARNING")
    try:
        settings = Settings.from_env()
        prices = PriceTable.load(settings.prices_file)
        prices.require(settings.model)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    if not args.folder.is_dir():
        print(f"{args.folder} is not a folder.", file=sys.stderr)
        return 2

    try:
        client = ClaudeClient(settings)
    except anthropic.AnthropicError as exc:
        print(f"Claude client error: {redact(str(exc))}\nSet ANTHROPIC_API_KEY (or sign in with `ant auth login`).", file=sys.stderr)
        return 2
    writer = RunWriter(args.out or settings.output_dir)
    print(f"Model {settings.model}, effort {settings.effort}, TOL {settings.tol}\n")
    outcomes = run_folder(args.folder, settings, client, prices, writer)
    if args.command == "run":
        return 0

    expected = json.loads(args.expected.read_text(encoding="utf-8"))["invoices"]
    rows = compare(outcomes, expected)
    usage = [u for o in outcomes for u in o.usage_records]
    cache_reads_after_first = sum(u["cache_read_tokens"] for u in usage[1:])
    report = {
        "passed": sum(r["pass"] for r in rows), "total": len(rows), "rows": rows,
        "latency_p95_seconds": _p95([o.seconds for o in outcomes]),
        "cache_read_tokens_after_first_call": cache_reads_after_first,
    }
    (writer.dir / "eval.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("\nEvaluation")
    for r in rows:
        print(f"  {'PASS' if r['pass'] else 'FAIL'}  {r['file']:<34} {'; '.join(r['problems'])}")
    print(f"  {report['passed']}/{report['total']} passed; latency p95 {report['latency_p95_seconds']:.1f}s; "
          f"cache-read tokens after the first call: {cache_reads_after_first}")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
