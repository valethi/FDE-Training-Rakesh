#!/usr/bin/env python3
"""Validate a security model and build the threat/risk and control registers.

One security model JSON -> threat-register.csv + control-register.csv + Markdown
tables injected into the security architecture document, so the registers and
the document can never disagree.

Usage:
    python build_registers.py MODEL.json --check
    python build_registers.py MODEL.json --out-dir OUT [--doc DOC.md]

--doc replaces every block of the form
    <!-- table:ID -->            (optionally followed by an earlier generated block
    ...                            ending in <!-- /table:ID -->)
with a freshly generated table. Table ids: assets, threats, risk-heatmap,
top-risks, controls, framework-coverage, traceability, residual-risks.

Model format: see references/security-model-format.md. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

STRIDE = {"S": "Spoofing", "T": "Tampering", "R": "Repudiation",
          "I": "Information disclosure", "D": "Denial of service", "E": "Elevation of privilege"}
TREATMENTS = {"Mitigate", "Accept", "Transfer", "Avoid"}
CONTROL_TYPES = {"Preventive", "Detective", "Corrective", "Deterrent", "Recovery", "Compensating"}
STATUSES = {"Mandated", "Proposed", "Existing"}
CLASSES = ["Restricted", "Confidential", "Internal", "Public"]
CSF_FUNCTIONS = {"GV": "Govern", "ID": "Identify", "PR": "Protect", "DE": "Detect", "RS": "Respond", "RC": "Recover"}
ISO_THEMES = {"5": "Organizational (A.5)", "6": "People (A.6)", "7": "Physical (A.7)", "8": "Technological (A.8)"}

RE_CSF = re.compile(r"^(GV|ID|PR|DE|RS|RC)\.[A-Z]{2}(-\d{2})?$")
RE_800_53 = re.compile(r"^(AC|AT|AU|CA|CM|CP|IA|IR|MA|MP|PE|PL|PM|PS|PT|RA|SA|SC|SI|SR)-\d{1,2}(\(\d{1,2}\))?$")
RE_ISO = re.compile(r"^A\.(5\.(\d|[1-2]\d|3[0-7])|6\.[1-8]|7\.([1-9]|1[0-4])|8\.([1-9]|[1-2]\d|3[0-4]))$")
RE_OWASP = re.compile(r"^(A(0[1-9]|10):20(21|25)|API([1-9]|10):2023|LLM(0[1-9]|10):2025|ASVS[- ]?(V\d{1,2}(\.\d+)*|L[1-3])|MASVS-[A-Z]+|ASI\d{2}.*)$")


def rating(score: int) -> str:
    if score >= 20:
        return "Critical"
    if score >= 10:
        return "High"
    if score >= 5:
        return "Medium"
    return "Low"


# ----------------------------------------------------------------------------
# Validation
# ----------------------------------------------------------------------------
def validate(m: dict) -> tuple[list[str], list[str]]:
    errs, warns = [], []
    for key in ("title", "threats", "controls"):
        if key not in m:
            errs.append(f"top level: missing '{key}'")
    if errs:
        return errs, warns

    def uniq(items, kind):
        ids = [i.get("id") for i in items]
        for i, x in enumerate(items):
            if not x.get("id"):
                errs.append(f"{kind}[{i}]: missing id")
        for d, n in Counter(ids).items():
            if d and n > 1:
                errs.append(f"{kind}: duplicate id {d}")
        return set(i for i in ids if i)

    assets = m.get("assets", [])
    asset_ids = uniq(assets, "assets")
    threat_ids = uniq(m["threats"], "threats")
    control_ids = uniq(m["controls"], "controls")

    for a in assets:
        if a.get("classification") not in CLASSES:
            errs.append(f"asset {a.get('id')}: classification must be one of {CLASSES}")

    used_controls = set()
    for t in m["threats"]:
        tid = t.get("id")
        for f in ("title", "element", "stride", "likelihood", "impact", "treatment"):
            if f not in t:
                errs.append(f"threat {tid}: missing '{f}'")
        for s in t.get("stride", []):
            if s not in STRIDE:
                errs.append(f"threat {tid}: stride '{s}' not in {list(STRIDE)}")
        for f in ("likelihood", "impact", "residual_likelihood", "residual_impact"):
            v = t.get(f)
            if v is not None and (not isinstance(v, int) or not 1 <= v <= 5):
                errs.append(f"threat {tid}: {f} must be an integer 1-5")
        if t.get("treatment") and t["treatment"] not in TREATMENTS:
            errs.append(f"threat {tid}: treatment must be one of {sorted(TREATMENTS)}")
        for c in t.get("controls", []):
            if c not in control_ids:
                errs.append(f"threat {tid}: control {c} is not defined")
            used_controls.add(c)
        for a in t.get("assets", []):
            if a not in asset_ids:
                errs.append(f"threat {tid}: asset {a} is not defined")
        for o in t.get("owasp", []):
            if not RE_OWASP.match(o):
                warns.append(f"threat {tid}: OWASP ref '{o}' not in a recognised form (e.g. A01:2021, API1:2023, LLM01:2025, ASVS V4.1)")
        score = t.get("likelihood", 0) * t.get("impact", 0)
        if t.get("treatment") == "Mitigate" and not t.get("controls"):
            errs.append(f"threat {tid}: treatment Mitigate but no controls")
        if t.get("treatment") == "Accept" and score >= 10 and not t.get("rationale"):
            errs.append(f"threat {tid}: accepting a High/Critical risk needs a 'rationale' and an 'owner'")
        if t.get("treatment") in ("Accept", "Transfer") and not t.get("owner"):
            errs.append(f"threat {tid}: {t['treatment']} needs an 'owner' (a role)")
        if t.get("controls") and ("residual_likelihood" not in t or "residual_impact" not in t):
            warns.append(f"threat {tid}: has controls but no residual_likelihood/residual_impact")
        if ("residual_likelihood" in t and "residual_impact" in t and
                t["residual_likelihood"] * t["residual_impact"] > score):
            errs.append(f"threat {tid}: residual score is higher than inherent score")

    for c in m["controls"]:
        cid = c.get("id")
        for f in ("name", "type", "domain", "status"):
            if f not in c:
                errs.append(f"control {cid}: missing '{f}'")
        if c.get("type") and c["type"] not in CONTROL_TYPES:
            errs.append(f"control {cid}: type must be one of {sorted(CONTROL_TYPES)}")
        if c.get("status") and c["status"] not in STATUSES:
            errs.append(f"control {cid}: status must be one of {sorted(STATUSES)}")
        for field, rx, label in (("nist_csf", RE_CSF, "NIST CSF 2.0 (e.g. PR.AA-01 or PR.AA)"),
                                 ("nist_800_53", RE_800_53, "NIST SP 800-53r5 (e.g. AC-6, SC-7(5))"),
                                 ("iso27001", RE_ISO, "ISO 27001:2022 Annex A (A.5.1-A.5.37, A.6.1-8, A.7.1-14, A.8.1-34)")):
            vals = c.get(field, [])
            if not vals:
                errs.append(f"control {cid}: needs at least one {field} mapping")
            for v in vals:
                if not rx.match(v):
                    errs.append(f"control {cid}: {field} '{v}' is not a valid {label}")
        for o in c.get("owasp", []):
            if not RE_OWASP.match(o):
                warns.append(f"control {cid}: OWASP ref '{o}' not in a recognised form")
        if cid not in used_controls and not c.get("baseline"):
            warns.append(f"control {cid}: mitigates no threat; set \"baseline\": true if it is a deliberate baseline control")
    return errs, warns


# ----------------------------------------------------------------------------
# Derived data
# ----------------------------------------------------------------------------
def enrich(m: dict) -> None:
    for t in m["threats"]:
        t["score"] = t["likelihood"] * t["impact"]
        t["rating"] = rating(t["score"])
        if "residual_likelihood" in t and "residual_impact" in t:
            t["residual_score"] = t["residual_likelihood"] * t["residual_impact"]
            t["residual_rating"] = rating(t["residual_score"])
        else:
            t["residual_score"], t["residual_rating"] = t["score"], t["rating"]
    m["threats"].sort(key=lambda t: (-t["score"], t["id"]))
    by_control = defaultdict(list)
    for t in m["threats"]:
        for c in t.get("controls", []):
            by_control[c].append(t["id"])
    for c in m["controls"]:
        c["mitigates"] = sorted(by_control.get(c["id"], []))


def j(xs) -> str:
    return ", ".join(xs) if xs else "—"


def md_escape(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def md_table(headers, rows) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(md_escape(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def tables(m: dict) -> dict[str, str]:
    T = {}
    T["assets"] = md_table(
        ["ID", "Asset", "Classification", "Where it lives", "Regulation"],
        [[a["id"], a.get("name", ""), a["classification"], a.get("location", "—"), j(a.get("regulations", []))]
         for a in m.get("assets", [])]) if m.get("assets") else "_No assets defined._"

    T["threats"] = md_table(
        ["ID", "Threat", "Element", "STRIDE", "OWASP", "L", "I", "Score", "Rating", "Controls", "Residual", "Treatment"],
        [[t["id"], t["title"], t["element"], "".join(t["stride"]), j(t.get("owasp", [])), t["likelihood"], t["impact"],
          t["score"], t["rating"], j(t.get("controls", [])), f"{t['residual_score']} {t['residual_rating']}", t["treatment"]]
         for t in m["threats"]])

    grid = defaultdict(list)
    for t in m["threats"]:
        grid[(t["likelihood"], t["impact"])].append(t["id"])
    rows = []
    for li in range(5, 0, -1):
        rows.append([f"**L{li}**"] + [j(grid[(li, im)]) if grid[(li, im)] else "" for im in range(1, 6)])
    T["risk-heatmap"] = ("Inherent risk (likelihood × impact). Low 1–4 · Medium 5–9 · High 10–16 · Critical 20–25.\n\n"
                         + md_table(["Likelihood \\ Impact", "I1", "I2", "I3", "I4", "I5"], rows)
                         + "\n\n" + md_table(["Rating", "Inherent", "Residual"],
                                             [[r, sum(t["rating"] == r for t in m["threats"]),
                                               sum(t["residual_rating"] == r for t in m["threats"])]
                                              for r in ("Critical", "High", "Medium", "Low")]))

    top = [t for t in m["threats"] if t["score"] >= 10][:10] or m["threats"][:5]
    T["top-risks"] = md_table(["ID", "Risk", "Inherent", "Key controls", "Residual", "Owner"],
                              [[t["id"], t["title"], f"{t['score']} {t['rating']}", j(t.get("controls", [])),
                                f"{t['residual_score']} {t['residual_rating']}", t.get("owner", "—")] for t in top])

    T["controls"] = md_table(
        ["ID", "Control", "Domain", "Type", "Status", "NIST CSF 2.0", "NIST 800-53r5", "ISO 27001:2022", "OWASP", "Mitigates"],
        [[c["id"], c["name"], c["domain"], c["type"], c["status"], j(c.get("nist_csf", [])), j(c.get("nist_800_53", [])),
          j(c.get("iso27001", [])), j(c.get("owasp", [])), j(c["mitigates"]) if c["mitigates"] else "baseline"]
         for c in m["controls"]])

    csf = defaultdict(set)
    iso = defaultdict(set)
    for c in m["controls"]:
        for v in c.get("nist_csf", []):
            csf[v[:2]].add(c["id"])
        for v in c.get("iso27001", []):
            iso[v.split(".")[1]].add(c["id"])
    iso_refs = {k: sorted({x for c in m["controls"] for x in c.get("iso27001", []) if x.split(".")[1] == k},
                          key=lambda s: [int(p) for p in s[2:].split(".")]) for k in ISO_THEMES}
    owasp = sorted({o for x in m["threats"] + m["controls"] for o in x.get("owasp", [])})
    T["framework-coverage"] = (
        "**NIST CSF 2.0 functions**\n\n"
        + md_table(["Function", "Controls", "Count"], [[f"{k} {v}", j(sorted(csf[k])), len(csf[k])] for k, v in CSF_FUNCTIONS.items()])
        + "\n\n**ISO/IEC 27001:2022 Annex A themes**\n\n"
        + md_table(["Theme", "Annex A controls referenced", "Annex A count", "Our controls"],
                   [[v, j(iso_refs[k]), len(iso_refs[k]), j(sorted(iso[k]))] for k, v in ISO_THEMES.items()])
        + "\n\n**OWASP items addressed**: " + (j(owasp) if owasp else "none referenced"))
    gaps = [f"{k} {v}" for k, v in CSF_FUNCTIONS.items() if not csf[k]]
    if gaps:
        T["framework-coverage"] += "\n\n> Gap: no control maps to CSF function(s) " + ", ".join(gaps) + "."

    reqs = defaultdict(lambda: (set(), set()))
    for t in m["threats"]:
        for r in t.get("requirement_refs", []):
            reqs[r][0].add(t["id"])
    for c in m["controls"]:
        for r in c.get("requirement_refs", []):
            reqs[r][1].add(c["id"])
    pages = {c["id"]: c.get("diagram_pages", []) for c in m["controls"]}

    def req_key(r):
        mm = re.match(r"([A-Za-z-]+?)-?(\d+)$", r)
        return (mm.group(1), int(mm.group(2))) if mm else (r, 0)
    T["traceability"] = md_table(
        ["Requirement", "Threats", "Controls", "Diagram pages"],
        [[r, j(sorted(ts)), j(sorted(cs)), j(sorted({p for c in cs for p in pages.get(c, [])}))]
         for r, (ts, cs) in sorted(reqs.items(), key=lambda kv: req_key(kv[0]))]) if reqs else "_No requirement references recorded._"

    res = [t for t in m["threats"] if t["residual_score"] >= 5 or t["treatment"] in ("Accept", "Transfer")]
    T["residual-risks"] = md_table(
        ["ID", "Risk", "Residual", "Treatment", "Owner", "Rationale"],
        [[t["id"], t["title"], f"{t['residual_score']} {t['residual_rating']}", t["treatment"], t.get("owner", "—"),
          t.get("rationale", "—")] for t in res]) if res else "_No residual risks at Medium or above._"
    return T


def write_csvs(m: dict, out: Path, stem: str) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    tp, cp = out / f"{stem}-threat-register.csv", out / f"{stem}-control-register.csv"
    with tp.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "title", "description", "element", "assets", "stride", "owasp", "likelihood", "impact", "score",
                    "rating", "controls", "residual_likelihood", "residual_impact", "residual_score", "residual_rating",
                    "treatment", "owner", "rationale", "requirement_refs"])
        for t in m["threats"]:
            w.writerow([t["id"], t["title"], t.get("description", ""), t["element"], ";".join(t.get("assets", [])),
                        ";".join(STRIDE[s] for s in t["stride"]), ";".join(t.get("owasp", [])), t["likelihood"],
                        t["impact"], t["score"], t["rating"], ";".join(t.get("controls", [])),
                        t.get("residual_likelihood", ""), t.get("residual_impact", ""), t["residual_score"],
                        t["residual_rating"], t["treatment"], t.get("owner", ""), t.get("rationale", ""),
                        ";".join(t.get("requirement_refs", []))])
    with cp.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "description", "domain", "type", "status", "nist_csf", "nist_800_53", "iso27001",
                    "owasp", "mitigates", "owner", "requirement_refs", "diagram_pages"])
        for c in m["controls"]:
            w.writerow([c["id"], c["name"], c.get("description", ""), c["domain"], c["type"], c["status"],
                        ";".join(c.get("nist_csf", [])), ";".join(c.get("nist_800_53", [])),
                        ";".join(c.get("iso27001", [])), ";".join(c.get("owasp", [])), ";".join(c["mitigates"]),
                        c.get("owner", ""), ";".join(c.get("requirement_refs", [])), ";".join(c.get("diagram_pages", []))])
    return [tp, cp]


def inject_doc(doc: Path, T: dict[str, str]) -> tuple[list[str], list[str]]:
    text = doc.read_text(encoding="utf-8")
    pattern = re.compile(r"<!-- table:([a-z-]+) -->(?:.*?<!-- /table:\1 -->)?", re.S)
    missing = []

    def repl(mm):
        tid = mm.group(1)
        if tid not in T:
            missing.append(tid)
            return mm.group(0)
        return f"<!-- table:{tid} -->\n{T[tid]}\n<!-- /table:{tid} -->"

    found = set(pattern.findall(text))
    doc.write_text(pattern.sub(repl, text), encoding="utf-8")
    return missing, [k for k in T if k not in found]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model")
    ap.add_argument("--out-dir")
    ap.add_argument("--stem", help="file name prefix for the CSVs (default: model file name without .security-model.json)")
    ap.add_argument("--doc")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)

    path = Path(a.model)
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERROR: cannot read model: {e}", file=sys.stderr)
        return 2
    errs, warns = validate(m)
    for w in warns:
        print(f"  WARNING: {w}", file=sys.stderr)
    if errs:
        for e in errs:
            print(f"  ERROR: {e}", file=sys.stderr)
        print(f"{len(errs)} error(s); nothing written.", file=sys.stderr)
        return 1
    enrich(m)
    counts = Counter(t["rating"] for t in m["threats"])
    rcounts = Counter(t["residual_rating"] for t in m["threats"])
    print(f"OK: {len(m.get('assets', []))} assets, {len(m['threats'])} threats, {len(m['controls'])} controls. "
          f"Inherent C/H/M/L = {counts['Critical']}/{counts['High']}/{counts['Medium']}/{counts['Low']}; "
          f"residual = {rcounts['Critical']}/{rcounts['High']}/{rcounts['Medium']}/{rcounts['Low']}.")
    if a.check:
        return 0
    T = tables(m)
    if a.out_dir:
        stem = a.stem or re.sub(r"\.security-model$", "", path.stem)
        for p in write_csvs(m, Path(a.out_dir), stem):
            print(f"  wrote {p}")
    if a.doc:
        missing, unused = inject_doc(Path(a.doc), T)
        print(f"  injected tables into {a.doc}")
        if missing:
            print(f"  WARNING: markers with no table: {missing}", file=sys.stderr)
        if unused:
            print(f"  WARNING: tables with no marker in doc: {unused}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
