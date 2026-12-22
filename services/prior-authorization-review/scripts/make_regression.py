"""Generate the synthetic, de-identified regression set in regression/cases/ (T-017, Q-010).

Each case file has: id, description, submission (request + documents), expected (outcome, borderline) and
script (what a correct model returns, used only by the offline fake). All payers, patients and documents
are fictional. Usage: python scripts/make_regression.py
"""

from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "regression" / "cases"

MRI_C1 = "documented failure of at least 6 weeks of conservative therapy, including physical therapy or a supervised home exercise program"
MRI_C2 = "persistent radicular pain or a progressive neurological deficit documented on examination"
BIO_C1 = "inadequate response to methotrexate after at least 3 months of therapy at a dose of 15 mg weekly or higher"
BIO_C2 = "negative tuberculosis screening within the past 12 months"

FILLER = ("This section describes administrative provisions of the plan. Requests are reviewed in the order received. "
          "Providers should submit complete documentation with each request. The plan may update this document at any time; "
          "the version in effect on the date of service applies. Nothing in this section creates a coverage criterion. ")


def mri_policy(long: bool = False) -> str:
    head = ["Acme Health Plan - Advanced Imaging Policy AHP-IMG-114: Lumbar Spine MRI", "Effective 2026-01-01", "",
            "Section 1. Purpose", "This policy sets out when magnetic resonance imaging of the lumbar spine is covered.", ""]
    criteria = ["Section 7. Coverage criteria" if long else "Section 3. Coverage criteria",
                f"3.1 Lumbar spine MRI without contrast is medically necessary when the member has {MRI_C1}.",
                f"3.2 And the member has {MRI_C2}.", ""]
    tail = ["Section 9. Exclusions" if long else "Section 4. Exclusions",
            "Imaging for acute low back pain of less than 6 weeks without red-flag symptoms is not covered.", ""]
    if not long:
        return "\n".join(head + criteria + tail)
    filler = []
    for n in range(2, 7):
        filler += [f"Section {n}. Administrative provisions part {n}", (FILLER * 25).strip(), ""]
    after = []
    for n in range(10, 14):
        after += [f"Section {n}. Administrative provisions part {n}", (FILLER * 25).strip(), ""]
    return "\n".join(head + filler + criteria + tail + after)


def bio_policy() -> str:
    return "\n".join([
        "Northwind Health Plan - Pharmacy Policy NHP-RX-208: Adalimumab for Rheumatoid Arthritis", "Effective 2026-03-01", "",
        "Section 1. Scope", "This policy applies to adalimumab and biosimilars for adult rheumatoid arthritis.", "",
        "Section 3. Coverage criteria",
        f"3.1 The member has had an {BIO_C1}.",
        f"3.2 The member has a {BIO_C2}.", "",
        "Section 5. Duration", "Initial approval is for 6 months.", ""])


def policy_script(kind: str) -> list[dict]:
    if kind == "mri":
        return [{"criterion": "At least 6 weeks of failed conservative therapy (PT or supervised home exercise)",
                 "quotes": [{"text": MRI_C1, "location": "3.1"}]},
                {"criterion": "Persistent radicular pain or progressive neurological deficit on examination",
                 "quotes": [{"text": MRI_C2, "location": "3.2"}]}]
    return [{"criterion": "Inadequate response to methotrexate after at least 3 months at 15 mg weekly or more",
             "quotes": [{"text": BIO_C1, "location": "3.1"}]},
            {"criterion": "Negative tuberculosis screening within 12 months", "quotes": [{"text": BIO_C2, "location": "3.2"}]}]


def case(n: int, cid: str, desc: str, service: str, payer: str, policy: str | None, records: list[tuple[str, str, str]],
         evidence: dict[str, list[dict]], kind: str, outcome: str, borderline: bool | None, decision: dict[str, str]) -> dict:
    prefix = f"C{n:02d}"
    docs = []
    if policy is not None:
        docs.append({"doc_id": f"{prefix}-POL", "kind": "policy", "title": policy.splitlines()[0], "effective_date": "2026-01-01",
                     "text": policy})
    for rid, title, text in records:
        docs.append({"doc_id": f"{prefix}-{rid}", "kind": "record", "title": title, "text": text})
    return {
        "id": cid, "description": desc,
        "submission": {"request": {"requested_service": service, "payer": payer, "patient_ref": f"SYN-PAT-{n:04d}",
                                   "urgency": "standard"}, "documents": docs},
        "expected": {"outcome": outcome, "borderline": borderline},
        "script": {"policy": policy_script(kind), "records": {f"{prefix}-{k}": v for k, v in evidence.items()}, "decision": decision},
    }


def ev(cid: str, stance: str, text: str, loc: str) -> dict:
    return {"criterion_id": cid, "stance": stance, "text": text, "location": loc}


PT8 = "Patient completed 8 weeks of supervised physical therapy with no improvement in low back pain."
SLR = "Positive straight-leg raise on the left with radicular pain radiating below the knee."
MRI = "Lumbar spine MRI without contrast"


def build() -> list[dict]:
    return [
        case(1, "01-mri-clear-approve", "All MRI criteria met with clear evidence.", MRI, "Acme Health Plan", mri_policy(),
             [("PT", "Physical therapy discharge note 2026-10-30", f"Discharge summary. {PT8} Home exercise continues."),
              ("CLINIC", "Spine clinic note 2026-11-12", f"History of low back pain for 4 months. Examination: {SLR} Strength 5/5.")],
             {"PT": [ev("C1", "supports", PT8, "discharge summary")], "CLINIC": [ev("C2", "supports", SLR, "examination")]},
             "mri", "approve", False, {"C1": "met", "C2": "met"}),
        case(2, "02-mri-clear-deny", "Conservative therapy too short: criterion contradicted.", MRI, "Acme Health Plan", mri_policy(),
             [("PT", "Physical therapy note 2026-11-20", "Patient attended physical therapy for 2 weeks and was then discharged at their request."),
              ("CLINIC", "Spine clinic note 2026-11-25", f"Examination: {SLR}")],
             {"PT": [ev("C1", "contradicts", "Patient attended physical therapy for 2 weeks and was then discharged at their request.", "note")],
              "CLINIC": [ev("C2", "supports", SLR, "examination")]},
             "mri", "deny", False, {"C1": "not_met", "C2": "met"}),
        case(3, "03-bio-clear-pend", "Records say nothing about either criterion.", "Adalimumab 40 mg every other week",
             "Northwind Health Plan", bio_policy(),
             [("RHEUM", "Rheumatology consult 2026-12-01", "Patient reports morning stiffness of the hands for 6 months. Swelling of MCP joints noted.")],
             {"RHEUM": []}, "bio", "pend", False, {"C1": "insufficient", "C2": "insufficient"}),
        case(4, "04-mri-borderline-conflict", "Two notes disagree on the duration of physical therapy.", MRI, "Acme Health Plan", mri_policy(),
             [("NOTE-A", "Primary care note 2026-11-02", "Patient completed 6 weeks of physical therapy according to the patient."),
              ("NOTE-B", "Physical therapy billing note 2026-11-05", "Physical therapy was stopped after 3 weeks because of cost."),
              ("CLINIC", "Spine clinic note 2026-11-12", f"Examination: {SLR}")],
             {"NOTE-A": [ev("C1", "supports", "Patient completed 6 weeks of physical therapy according to the patient.", "note")],
              "NOTE-B": [ev("C1", "contradicts", "Physical therapy was stopped after 3 weeks because of cost.", "note")],
              "CLINIC": [ev("C2", "supports", SLR, "examination")]},
             "mri", "pend", True, {"C1": "insufficient", "C2": "met"}),
        case(5, "05-bio-borderline-partial", "Methotrexate trial documented, TB screening missing.", "Adalimumab 40 mg every other week",
             "Northwind Health Plan", bio_policy(),
             [("RHEUM", "Rheumatology follow-up 2026-12-03",
               "Methotrexate 20 mg weekly since March 2026 with persistent synovitis in both wrists. Plan: start a biologic.")],
             {"RHEUM": [ev("C1", "supports", "Methotrexate 20 mg weekly since March 2026 with persistent synovitis in both wrists.", "assessment")]},
             "bio", "pend", True, {"C1": "met", "C2": "insufficient"}),
        case(6, "06-mri-long-policy-approve", "Long policy: the criteria are in the middle section (map-reduce).", MRI, "Acme Health Plan",
             mri_policy(long=True),
             [("PT", "Physical therapy discharge note 2026-10-30", f"Discharge summary. {PT8}"),
              ("CLINIC", "Spine clinic note 2026-11-12", f"Examination: {SLR}")],
             {"PT": [ev("C1", "supports", PT8, "discharge summary")], "CLINIC": [ev("C2", "supports", SLR, "examination")]},
             "mri", "approve", False, {"C1": "met", "C2": "met"}),
        case(7, "07-missing-policy-rejected", "No payer policy attached: rejected before any model call.", MRI, "Acme Health Plan", None,
             [("PT", "Physical therapy note", PT8)], {}, "mri", "rejected", None, {}),
    ]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for c in build():
        (OUT / f"{c['id']}.json").write_text(json.dumps(c, indent=2), encoding="utf-8")
    print(f"Wrote {len(build())} cases to {OUT}")


if __name__ == "__main__":
    main()
