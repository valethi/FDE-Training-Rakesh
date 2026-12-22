"""Command line: run-case, eval (regression set, N runs) and registry (status, add, release, promote, rollback, gate)."""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

from pa_review.config import SERVICE_ROOT, ConfigError, Settings
from pa_review.llm import LLM, ClaudeLLM
from pa_review.pipeline import IntakeError, Reviewer
from pa_review.registry import Registry, RegistryError
from pa_review.store import Store

DEFAULT_CASES = SERVICE_ROOT / "regression" / "cases"


def load_cases(folder: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(folder).glob("*.json"))]


def run_once(case: dict, settings: Settings, llm: LLM, registry: Registry, overrides: dict[str, str]) -> tuple[str, dict | None, float]:
    """Run one case on a fresh in-memory store. Returns (outcome or 'rejected' / 'error', case, seconds)."""
    with tempfile.TemporaryDirectory() as tmp:
        store = Store(Path(tmp) / "eval.db")
        started = time.perf_counter()
        try:
            result = Reviewer(settings, llm, store, registry).submit(
                case["submission"]["request"], case["submission"]["documents"], "eval", overrides)
        except IntakeError:
            return "rejected", None, time.perf_counter() - started
        seconds = time.perf_counter() - started
        if result["status"] == "error":
            return "error", result, seconds
        return result["recommendation"]["outcome"], result, seconds


def evaluate(cases: list[dict], settings: Settings, llm_factory, registry: Registry, runs: int, overrides: dict[str, str]) -> dict:
    """Pass = every run matches the label (G-002 agreement); consistent = every run gives the same answer (NFR-004)."""
    rows, latencies = [], {"clear_cut": [], "borderline": []}
    for case in cases:
        outcomes, borderline = [], None
        for _ in range(runs):
            outcome, result, seconds = run_once(case, settings, llm_factory(cases), registry, overrides)
            outcomes.append(outcome)
            if result and result.get("recommendation"):
                borderline = result["recommendation"]["borderline"]
                latencies["borderline" if borderline else "clear_cut"].append(seconds)
        label = case["expected"]["outcome"]
        rows.append({"case": case["id"], "expected": label, "outcomes": outcomes, "borderline": borderline,
                     "expected_borderline": case["expected"].get("borderline"),
                     "pass": all(o == label for o in outcomes), "consistent": len(set(outcomes)) == 1})

    def p95(v: list[float]) -> float | None:
        return round(sorted(v)[max(0, math.ceil(0.95 * len(v)) - 1)], 2) if v else None

    versions = {**registry.stable_versions(), **overrides}
    return {
        "prompt_versions": versions, "model": settings.model, "runs": runs, "cases": rows,
        "pass_rate": sum(r["pass"] for r in rows) / len(rows) if rows else 0.0,
        "consistency": sum(r["consistent"] for r in rows) / len(rows) if rows else 0.0,
        "latency_p95_seconds": {k: p95(v) for k, v in latencies.items()},
        "outcomes": dict(Counter(o for r in rows for o in r["outcomes"])),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pa-review", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    rc = sub.add_parser("run-case", help="Review one case file (makes Claude calls).")
    rc.add_argument("file", type=Path)
    ev = sub.add_parser("eval", help="Run the regression set N times and write results JSON.")
    ev.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    ev.add_argument("--runs", type=int, default=3)
    ev.add_argument("--use", action="append", default=[], help="name=version to evaluate a candidate prompt")
    ev.add_argument("--offline", action="store_true", help="Use the scripted fake model (no API calls)")
    ev.add_argument("--out", type=Path, default=Path("eval-results.json"))
    reg = sub.add_parser("registry", help="Prompt registry and release gate.")
    rsub = reg.add_subparsers(dest="action", required=True)
    rsub.add_parser("status")
    a = rsub.add_parser("add")
    a.add_argument("name")
    a.add_argument("version")
    a.add_argument("--author", required=True)
    r = rsub.add_parser("release")
    r.add_argument("name")
    r.add_argument("version")
    r.add_argument("--approver", required=True)
    r.add_argument("--results", type=Path, required=True)
    p = rsub.add_parser("promote")
    p.add_argument("name")
    p.add_argument("percent", type=int)
    p.add_argument("--actor", required=True)
    b = rsub.add_parser("rollback")
    b.add_argument("name")
    b.add_argument("--actor", required=True)
    g = rsub.add_parser("gate", help="CI check: exit 1 if eval results are below the thresholds")
    g.add_argument("--results", type=Path, required=True)
    args = ap.parse_args(argv)

    try:
        settings = Settings.from_env()
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    registry = Registry(settings.prompts_dir)

    if args.cmd == "registry":
        try:
            if args.action == "status":
                for name, e in registry.data["prompts"].items():
                    cand = f", candidate {e['candidate']} at {e['rollout_percent']}%" if e.get("candidate") else ""
                    print(f"{name:<18} stable {e['stable']}{cand}")
            elif args.action == "add":
                registry.add_version(args.name, args.version, args.author)
                print(f"Registered {args.name} {args.version} by {args.author}")
            elif args.action == "release":
                registry.release(args.name, args.version, args.approver, json.loads(args.results.read_text()),
                                 settings.gate_pass_threshold, settings.gate_consistency_threshold)
                print(f"Released {args.name} {args.version} as candidate at 5%")
            elif args.action == "promote":
                registry.promote(args.name, args.percent, args.actor)
                print(f"{args.name}: rollout {args.percent}%")
            elif args.action == "rollback":
                print(f"{args.name}: now serving {registry.rollback(args.name, args.actor)}")
            elif args.action == "gate":
                res = json.loads(args.results.read_text())
                ok = res["pass_rate"] >= settings.gate_pass_threshold and res["consistency"] >= settings.gate_consistency_threshold
                print(f"pass rate {res['pass_rate']:.0%}, consistency {res['consistency']:.0%}: {'PASS' if ok else 'BLOCKED'}")
                return 0 if ok else 1
        except RegistryError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        return 0

    if args.cmd == "run-case":
        case = json.loads(args.file.read_text(encoding="utf-8"))
        sub_ = case.get("submission", case)
        store = Store(settings.db_path)
        try:
            result = Reviewer(settings, ClaudeLLM(settings), store, registry).submit(sub_["request"], sub_["documents"], "cli")
        except IntakeError as exc:
            print(json.dumps({"error": exc.code, "detail": exc.detail, "missing": exc.missing}, indent=2))
            return 1
        print(json.dumps(result, indent=2))
        return 0

    overrides = dict(u.split("=", 1) for u in args.use)
    cases = load_cases(args.cases)
    if args.offline:
        from pa_review.fake import ScriptedLLM

        def factory(cs):
            return ScriptedLLM(cs)
    else:
        real = ClaudeLLM(settings)

        def factory(_cs):
            return real
    results = evaluate(cases, settings, factory, registry, args.runs, overrides)
    args.out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    for row in results["cases"]:
        print(f"{'PASS' if row['pass'] else 'FAIL'}  {row['case']:<32} expected {row['expected']:<8} got {row['outcomes']}")
    print(f"\npass rate {results['pass_rate']:.0%}, consistency {results['consistency']:.0%}, "
          f"p95 latency {results['latency_p95_seconds']} -> {args.out}")
    return 0 if results["pass_rate"] == 1.0 and results["consistency"] == 1.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
