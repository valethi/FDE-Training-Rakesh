"""Validate an implementation plan's work items and generate its work-breakdown section.

Usage:
    python plan_tool.py <work-items.json> --out <work-breakdown.generated.md>
        [--requirements <req.md>] [--hlsa <hlsa.md>] [--security <security.md>] [--openapi <spec.yaml>]

The work-items JSON is the single source of truth for milestones, epics and
tasks (schema in references/work-items-spec.md). This script:

  1. Checks structure: unique IDs, known milestones/epics, every task has a
     size, a component or area, covers, and done_when.
  2. Checks dependencies: all exist, no cycles, and no task depends on a task
     in a later milestone.
  3. Checks coverage against the inputs: every Must FR and every NFR in the
     requirements, every C-nn in the HLSA, every SC-nn in the security
     architecture and every operationId in the OpenAPI spec is covered by a
     task, or listed in "deferred" with a reason.
  4. Writes a Markdown fragment: milestone table, one task table per epic,
     a Mermaid dependency graph grouped by milestone, the critical path, and
     a coverage summary. Paste it into the plan unchanged.

Exit code 1 if any check fails (the fragment is still written, to help fixing).
"""

import argparse
import json
import re
import sys
from pathlib import Path

SIZE_POINTS = {"XS": 1, "S": 2, "M": 3, "L": 5, "XL": 8}


def ids_from_requirements(text):
    must = re.findall(r"(?m)^\|\s*(FR-[A-Z]+-\d+)\s*\|[^\n]*\|\s*Must\s*\|", text)
    nfr = re.findall(r"(?m)^\|\s*(NFR-\d+)\s*\|", text)
    return sorted(set(must)), sorted(set(nfr))


def operation_ids(spec_text):
    try:
        import yaml
        doc = yaml.safe_load(spec_text)
        ops = []
        for item in (doc.get("paths") or {}).values():
            for m, op in item.items():
                if isinstance(op, dict) and op.get("operationId"):
                    ops.append(op["operationId"])
        return sorted(set(ops))
    except ImportError:
        return sorted(set(re.findall(r"operationId:\s*([A-Za-z0-9_]+)", spec_text)))


def expand(ids):
    """Expand ranges like FR-VAL-01..05 into individual IDs."""
    out = set()
    for i in ids:
        m = re.match(r"^(.*?-)(\d+)\.\.(?:\1)?(\d+)$", i)
        if m:
            prefix, a, b = m.group(1), m.group(2), m.group(3)
            for n in range(int(a), int(b) + 1):
                out.add(f"{prefix}{n:0{len(a)}d}")
        else:
            out.add(i)
    return out


def mm(t):
    return str(t).replace('"', "#quot;").replace("<", "&lt;").replace(">", "&gt;")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--out", required=True)
    ap.add_argument("--requirements")
    ap.add_argument("--hlsa")
    ap.add_argument("--security")
    ap.add_argument("--openapi")
    a = ap.parse_args()

    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    milestones = plan.get("milestones", [])
    epics = plan.get("epics", [])
    tasks = plan.get("tasks", [])
    deferred = {d["id"]: d.get("reason", "") for d in plan.get("deferred", [])}
    results = []

    def check(name, ok, detail):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")

    # 1. structure
    mids = [m["id"] for m in milestones]
    eids = [e["id"] for e in epics]
    tids = [t["id"] for t in tasks]
    morder = {m: i for i, m in enumerate(mids)}
    issues = []
    for label, ids in (("milestone", mids), ("epic", eids), ("task", tids)):
        d = sorted({i for i in ids if ids.count(i) > 1})
        if d:
            issues.append(f"duplicate {label} ids {d}")
    for t in tasks:
        tid = t.get("id", "?")
        if t.get("milestone") not in morder:
            issues.append(f"{tid}: unknown milestone {t.get('milestone')}")
        if t.get("epic") not in eids:
            issues.append(f"{tid}: unknown epic {t.get('epic')}")
        if t.get("size") not in SIZE_POINTS:
            issues.append(f"{tid}: size {t.get('size')!r} not in {list(SIZE_POINTS)}")
        if not t.get("components"):
            issues.append(f"{tid}: no components")
        if not t.get("covers"):
            issues.append(f"{tid}: no covers")
        if not t.get("done_when"):
            issues.append(f"{tid}: no done_when")
    check("1 structure", not issues, f"{len(milestones)} milestones, {len(epics)} epics, {len(tasks)} tasks; issues: {issues or 'none'}")

    # 2. dependencies
    tmap = {t["id"]: t for t in tasks}
    dep_issues = []
    for t in tasks:
        for d in t.get("depends_on", []):
            if d not in tmap:
                dep_issues.append(f"{t['id']} -> unknown {d}")
            elif morder.get(tmap[d].get("milestone"), 0) > morder.get(t.get("milestone"), 0):
                dep_issues.append(f"{t['id']} ({t['milestone']}) depends on later {d} ({tmap[d]['milestone']})")
    state, order, cycle = {}, [], []

    def visit(n, stack):
        if state.get(n) == 1:
            cycle.append(" -> ".join(stack + [n]))
            return
        if state.get(n) == 2 or n not in tmap:
            return
        state[n] = 1
        for d in tmap[n].get("depends_on", []):
            visit(d, stack + [n])
        state[n] = 2
        order.append(n)

    for t in tasks:
        visit(t["id"], [])
    if cycle:
        dep_issues.append(f"cycle: {cycle[0]}")
    check("2 dependencies", not dep_issues, f"issues: {dep_issues or 'none'}")

    # 3. coverage
    covered = set()
    for t in tasks:
        covered |= expand(t.get("covers", []))
        covered |= set(t.get("components", []))
    wanted = {}
    if a.requirements:
        must, nfr = ids_from_requirements(Path(a.requirements).read_text(encoding="utf-8"))
        wanted["Must FRs"] = must
        wanted["NFRs"] = nfr
    if a.hlsa:
        wanted["HLSA components"] = sorted(set(re.findall(r"\bC-\d{2}\b", Path(a.hlsa).read_text(encoding="utf-8"))))
    if a.security:
        sec = Path(a.security).read_text(encoding="utf-8")
        wanted["Security controls"] = sorted(set(re.findall(r"(?m)^\|\s*(SC-\d+)\s*\|", sec)))
    if a.openapi:
        wanted["API operations"] = operation_ids(Path(a.openapi).read_text(encoding="utf-8"))
    cov_rows = []
    for kind, ids in wanted.items():
        miss = [i for i in ids if i not in covered and i not in deferred]
        dfr = [i for i in ids if i not in covered and i in deferred]
        cov_rows.append((kind, len(ids), len(ids) - len(miss) - len(dfr), dfr, miss))
        check(f"3 coverage: {kind}", not miss, f"{len(ids)} items; deferred: {dfr or 'none'}; uncovered: {miss or 'none'}")
    if not wanted:
        print("SKIP  3 coverage: no input documents given")

    # critical path by size points (longest path through the DAG)
    best = {}
    for n in order:
        t = tmap[n]
        pts = SIZE_POINTS.get(t.get("size"), 0)
        prev = max((best[d] for d in t.get("depends_on", []) if d in best), key=lambda x: x[0], default=(0, []))
        best[n] = (prev[0] + pts, prev[1] + [n])
    crit = max(best.values(), key=lambda x: x[0], default=(0, []))

    # 4. fragment
    L = ["<!-- Generated by plan_tool.py from work-items.json. Do not edit by hand: change the JSON and regenerate. -->", ""]
    L += ["### Milestones", "", "| ID | Milestone | Phase | Exit criteria | Tasks | Size points |", "|----|-----------|-------|---------------|-------|-------------|"]
    for m in milestones:
        mt = [t for t in tasks if t.get("milestone") == m["id"]]
        L.append(f"| {m['id']} | {m['name']} | {m.get('phase', '')} | {m.get('exit_criteria', '')} | {len(mt)} | {sum(SIZE_POINTS.get(t.get('size'), 0) for t in mt)} |")
    L.append("")
    for e in epics:
        et = [t for t in tasks if t.get("epic") == e["id"]]
        L += [f"### {e['id']} {e['name']}", "", e.get("goal", ""), "",
              "| ID | Task | Milestone | Components | Covers | Depends on | Size | Done when |",
              "|----|------|-----------|------------|--------|------------|------|-----------|"]
        for t in et:
            L.append("| {id} | {title} | {ms} | {comp} | {cov} | {dep} | {size} | {done} |".format(
                id=t["id"], title=t.get("title", ""), ms=t.get("milestone", ""),
                comp=", ".join(t.get("components", [])), cov=", ".join(t.get("covers", [])),
                dep=", ".join(t.get("depends_on", [])) or "—", size=t.get("size", ""),
                done=t.get("done_when", "").replace("|", "\\|")))
        L.append("")
    L += ["### Dependency Graph", "", "```mermaid", "flowchart LR"]
    crit_set = set(crit[1])
    for m in milestones:
        L.append(f'  subgraph {re.sub(r"[^A-Za-z0-9_]", "_", m["id"])}["{mm(m["id"] + " " + m["name"])}"]')
        for t in tasks:
            if t.get("milestone") == m["id"]:
                L.append(f'    {t["id"].replace("-", "_")}["{mm(t["id"] + " " + t.get("title", ""))}"]')
        L.append("  end")
    for t in tasks:
        for d in t.get("depends_on", []):
            if d in tmap:
                L.append(f'  {d.replace("-", "_")} --> {t["id"].replace("-", "_")}')
    if crit_set:
        L.append("  classDef critical fill:#f8cecc,stroke:#b85450,stroke-width:2px")
        L.append(f'  class {",".join(i.replace("-", "_") for i in crit[1])} critical')
    L += ["```", "", f"**Critical path** ({crit[0]} size points, highlighted red): " + " → ".join(crit[1]), ""]
    if cov_rows:
        L += ["### Coverage", "", "| Input items | Total | Covered by tasks | Deferred | Uncovered |", "|-------------|-------|------------------|----------|-----------|"]
        for kind, n, c, dfr, miss in cov_rows:
            L.append(f"| {kind} | {n} | {c} | {', '.join(dfr) or '—'} | {', '.join(miss) or '—'} |")
        L.append("")
    if deferred:
        L += ["**Deferred items**", ""] + [f"- {k}: {v}" for k, v in deferred.items()] + [""]
    Path(a.out).write_text("\n".join(L), encoding="utf-8")
    print(f"wrote {a.out}")

    print(f"\n{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
