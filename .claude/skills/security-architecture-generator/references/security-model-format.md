# Security model format (input to `scripts/build_registers.py`)

One JSON file holds the assets, threats and controls. The script validates it, computes risk scores and ratings, writes the two CSV registers and injects Markdown tables into the document. A complete example is `assets/example-security-model.json`; copy its shape.

## Top level
```json
{ "title": "<Use case> – Security Model", "assets": [...], "threats": [...], "controls": [...] }
```

## Assets
```json
{"id": "AS-01", "name": "Claim records with claimant PII", "classification": "Restricted",
 "location": "claims_db", "regulations": ["GLBA", "state insurance privacy"]}
```
`classification`: `Restricted`, `Confidential`, `Internal` or `Public`. `location` is a diagram node id or a short description.

## Threats
```json
{"id": "TH-001", "title": "Indirect prompt injection in an uploaded document steers the triage agent",
 "description": "Why it matters and how likely; justify any 1 or 5 score.",
 "element": "triage_agent", "assets": ["AS-01"], "stride": ["T", "E"], "owasp": ["LLM01:2025"],
 "likelihood": 4, "impact": 4, "controls": ["SC-07", "SC-08"],
 "residual_likelihood": 2, "residual_impact": 3, "treatment": "Mitigate", "owner": "Claims platform lead",
 "requirement_refs": ["NFR-007", "BR-003"]}
```
- Required: `id`, `title`, `element`, `stride`, `likelihood`, `impact`, `treatment`.
- `stride`: any of `S T R I D E`.
- `likelihood`, `impact`, `residual_*`: integers 1–5 (see `threat-modeling.md` §5). Residual must not be higher than inherent.
- `treatment`: `Mitigate` (needs `controls`), `Accept` (needs `owner`, and `rationale` when inherent score ≥ 10), `Transfer` (needs `owner`), or `Avoid`.
- `owasp` forms: `A01:2021`, `API1:2023`, `LLM01:2025`, `ASVS V4` or `ASVS L2`.

## Controls
```json
{"id": "SC-07", "name": "Untrusted-content isolation and injection screening for agent inputs",
 "description": "What it does in this system, naming the component.",
 "domain": "AI", "type": "Preventive", "status": "Proposed",
 "nist_csf": ["PR.PS-06"], "nist_800_53": ["SI-10"], "iso27001": ["A.8.26"], "owasp": ["LLM01:2025"],
 "owner": "Claims platform lead", "requirement_refs": ["NFR-007"], "diagram_pages": ["sec-ai", "sec-dfd"]}
```
- Required: `id`, `name`, `domain`, `type`, `status`, and at least one each of `nist_csf`, `nist_800_53`, `iso27001`.
- `domain`: use the catalog domains (IAM, DATA, NET, APP, AI, OPS, RES, SDLC, GOV).
- `type`: `Preventive`, `Detective`, `Corrective`, `Deterrent`, `Recovery` or `Compensating`.
- `status`: `Mandated` (the requirements demand it), `Existing` (the requirements say it already exists) or `Proposed` (your recommendation).
- `diagram_pages`: page ids from the diagram spec where the control is visible. These feed the traceability table.
- A control that mitigates no threat triggers a warning unless it has `"baseline": true`.

## Tables injected into the document
Put each marker on its own line in the doc. The script fills it and wraps it in `<!-- /table:ID -->`, so re-running refreshes it.

| Marker | Content |
|---|---|
| `<!-- table:assets -->` | Asset inventory with classification |
| `<!-- table:threats -->` | Full threat register, sorted by inherent score |
| `<!-- table:risk-heatmap -->` | 5×5 heat map of threat ids, plus inherent vs residual counts |
| `<!-- table:top-risks -->` | High and Critical risks with controls and owners |
| `<!-- table:controls -->` | Control register with all framework mappings |
| `<!-- table:framework-coverage -->` | Controls per NIST CSF function and ISO theme, OWASP items covered, and gaps |
| `<!-- table:traceability -->` | Requirement → threats → controls → diagram pages |
| `<!-- table:residual-risks -->` | Residual Medium+ risks and accepted/transferred risks |

## Commands
```bash
python <skill>/scripts/build_registers.py MODEL.json --check
python <skill>/scripts/build_registers.py MODEL.json --out-dir OUT --doc OUT/<usecase>-security-architecture.md
```
`--check` validates and prints the risk counts. Errors name the threat or control and the field, so fix the model and re-run.
