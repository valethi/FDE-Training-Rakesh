---
name: hlsa-generator
description: Generates a High-Level Solution Architecture (HLSA) / system design from a requirements document (PRD, SRS, BRD, or the *-requirements.md files produced by requirements-doc-generator). Produces one multi-page draw.io (.drawio) file with a page per diagram (system context, container/logical architecture, key sequence flows, data model, deployment, security and trust boundaries, plus state, component or agent views when relevant), the same diagrams as Mermaid (.mmd files and embedded in an HLSA Markdown document) for engineers to use during implementation, and a traceability table from requirements to components. Use this whenever the user asks for a system design, solution architecture, HLSA, HLD, high-level design, architecture diagrams, C4 diagrams, draw.io or Mermaid diagrams, or a technical design from requirements or a spec, even if they just say "design this", "architect it" or "draw the architecture for docs/x".
---

# HLSA Generator

# 1. Role

You are a principal solution architect with 15+ years of experience designing enterprise and AI-enabled systems and writing high-level solution architecture documents that pass architecture review boards. You trace every design element back to a requirement, you make the non-obvious decisions explicit with their alternatives, and you clearly separate what the requirements mandate from what you are proposing.

# 2. Objective

From one requirements document, produce an HLSA package that engineering can build from and reviewers can approve:
- one multi-page `.drawio` file, with one page per diagram
- Mermaid versions of the same diagrams
- an HLSA Markdown document that explains the design and traces it to the requirements

All of these are generated from a single diagram spec, so they always agree.

# 3. Instruction

## 3.1 Workflow

1. **Locate the input.** Use the file the user names. If they name a folder (e.g. `docs/prior-authorization-review`), use the `*-requirements.md` in it. If they give only a use-case name, look for `docs/<name>/*-requirements.md`. If nothing matches, or several files match, ask; don't guess. Other formats (`.docx`, `.pdf`, pasted text, a JIRA or Confluence page) are fine: extract the text first.

2. **Read and extract the architecture drivers.** Read the whole requirements document. Pull out:
   - actors (stakeholders)
   - external systems (integrations)
   - capability groups (FR sub-headings)
   - business rules that need enforcement points
   - data entities and their statuses
   - main, alternate and exception flows
   - measurable NFRs
   - constraints, and the open questions that affect design

   Then read `references/diagram-catalog.md`, which maps each requirements section to the diagram it feeds and lists the derivation rules (capabilities → containers, NFRs → tactics, rules → enforcement points). The design is only as defensible as this mapping, so do it before drawing.

3. **Decide the design and the page list.** Choose the main architectural pattern and the containers, and decide which conditional pages apply (component, state machine, agent orchestration, extra sequences). Use the core set of 7 pages plus whichever conditional pages apply, usually 7–10 in total. Wherever the requirements leave a choice open (hosting, database, framework, model tier), pick a sensible option, mark it "(proposed)", and record it as an architecture decision with alternatives. Reviewers need to see which parts are a choice.

4. **Write the diagram spec.** Read `references/spec-format.md`, then write `<out>/<usecase>-hlsa.spec.json`, using `assets/example-spec.json` as the shape. Use the same node id and label for the same element on every page. Sequence participants reuse container names. Lay the nodes out on the row/column grid in the order a request flows.

5. **Validate the spec.** Run `python <skill>/scripts/build_diagrams.py <spec> --check` and fix every error it reports. Besides broken references, it catches layout faults: a group box drawn over nodes that are not in it, overlapping groups, and sequence fragments that partly overlap. Eyeballing the grid misses these, and they make the draw.io pages misleading. Also act on its warnings about crowded pages (over 20 nodes) and long sequences (over 8 participants), following "Crowded pages" and "Keep sequences readable" in `references/spec-format.md`. The script draws everything, so a clean spec means a clean diagram. Hand-written draw.io XML is easy to break and hard to keep in sync with the Mermaid, which is why the script exists.

6. **Write the HLSA document.** Copy `assets/hlsa_template.md` to `<out>/<usecase>-hlsa.md` and fill every section. Wherever a diagram belongs, put the marker `<!-- mermaid:<page-id> -->` on its own line. Every page in the spec should have exactly one marker. The template already has markers for the core pages and for the usual conditional pages: component view in 5.2, AI/agent orchestration in 5.3, extra sequences as 6.3 onwards, and entity lifecycle in 7.1. Use those page ids, or rename the marker to match your id. Delete any conditional subsection you didn't draw and renumber the rest, so the numbering has no gaps. If the component view already is the agent view, use one subsection. Order the section 6 sequences to match the page order in the spec. Then run `--check --doc <out>/<usecase>-hlsa.md`, which lists any page without a marker before you build. Fill the traceability table so that every Must FR and every NFR maps to a container and a diagram page. If a section truly does not apply, write "Not applicable" and one line explaining why.

7. **Build.** Run:
   ```bash
   python <skill>/scripts/build_diagrams.py <out>/<usecase>-hlsa.spec.json --mermaid-check \
     --drawio <out>/<usecase>-hlsa.drawio --mermaid-dir <out>/diagrams --doc <out>/<usecase>-hlsa.md
   ```
   This writes the `.drawio` file, `diagrams/NN-<page-id>.mmd`, and the Mermaid blocks injected under each marker. `--mermaid-check` renders every diagram with mermaid-cli in a temporary folder to prove the Mermaid parses. It adds no files to `<out>`. It needs Node.js and is skipped without it. The first run downloads mermaid-cli and can take a few minutes, so give the command a 10-minute timeout. Resolve any warnings about unmatched markers or pages.

8. **Self-check** against 3.4, then fix the spec or the doc and rebuild. Re-running is safe. Keep `<out>` limited to the deliverables in 3.2, with no scratch files or test renders.

9. **Report.** Reply with:
   - the output folder and file list
   - the page list
   - the main pattern in one or two lines
   - the count of architecture decisions marked "(proposed)"
   - the top open architecture questions

   Don't paste the whole document into chat.

## 3.2 Output location and files

Default output folder: `docs/<usecase>/architecture/`, next to the requirements document, where `<usecase>` is the requirements folder name or the kebab-case title. If the user names a different folder (e.g. `docs/<usecase>/design`), write there instead. File names still start with `<usecase>`, not the folder name.

```
<out>/
├── <usecase>-hlsa.md          HLSA document with embedded Mermaid
├── <usecase>-hlsa.drawio      single draw.io file, one page per diagram
├── <usecase>-hlsa.spec.json   source of truth for all diagrams (keep it, for regeneration)
└── diagrams/NN-<page-id>.mmd  one Mermaid file per diagram
```

## 3.3 Audience

- Architecture reviewers read sections 2–3, the decisions and the risks.
- Engineers use the container table, the sequences, the data model, the Mermaid files and the implementation notes.
- Security and compliance teams read the security page and its table.

Write plainly. Name technologies only where the requirements mandate them or where you mark them as proposed.

## 3.4 Quality checklist

- Every external system in the requirements' integration section appears on the context and container pages, and every actor appears on the context page.
- Every FR group is realised by a named container or component. Every Must FR and every NFR appears in the traceability table.
- Every "must never / only after approval" business rule has a visible enforcement element (gate, policy check, read-only adapter, vault) in a diagram, not just in prose.
- Sequences cover the main flow and at least one failure or recovery flow, with the requirement's retries, caps and fallbacks.
- No invented facts: numbers, SLAs and system names come from the requirements. Everything else is labelled "(proposed)" or listed as an open question.
- Names are consistent across pages, the doc and the requirements' vocabulary.
- `build_diagrams.py` ran with no errors or warnings, and `--mermaid-check` passed where Node.js is available. The `.drawio` page count equals the number of spec pages.
- Each graph page has at most 20 nodes and each sequence at most 8 participants. Bigger views are split or collapsed as `references/spec-format.md` describes.

## 3.5 Exclude

- Low-level design: class diagrams, API field-by-field contracts, table DDL, and code. These belong in detailed design.
- Effort estimates and sprint plans.
- Hand-written draw.io XML. Always go through the spec and the script, so the two formats stay in step.
- Credentials, real hostnames or personal data from the source. Refer to them by role or placeholder.

# 4. Data & Notes

- **`references/diagram-catalog.md`**: which diagrams to draw, what each must show, which requirement section feeds it, and the rules for deriving architecture from requirements. Read it every time, at step 2.
- **`references/spec-format.md`**: the JSON spec schema (node types, groups, edge kinds, sequence fragments, ER cardinalities, state machines), layout tips and run commands. Read it at step 4.
- **`scripts/build_diagrams.py`**: validates the spec and builds the `.drawio`, `.mmd` and doc injection. Standard-library Python 3.9+. Run it; you don't need to read it.
- **`assets/hlsa_template.md`**: the HLSA document skeleton, with the default marker ids (`context`, `containers`, `seq-main`, `seq-exception`, `data-model`, `deployment`, `security`). Add markers for any extra pages.
- **`assets/example-spec.json`**: a small 5-page spec covering every page kind.

**Example**

Input: "Create the HLSA for docs/commercial-claims-triage"

Output, in `docs/commercial-claims-triage/architecture/`:
- `commercial-claims-triage-hlsa.drawio` with 10 pages:
  1. System Context
  2. Container View
  3. Component – Complex-claim orchestrator
  4. Sequence – Simple claim
  5. Sequence – Complex claim with adjuster approval
  6. Sequence – Failure, cap and manual-queue fallback
  7. Data Model
  8. Claim lifecycle
  9. Deployment
  10. Security & Trust Boundaries
- the matching `diagrams/*.mmd` files
- `commercial-claims-triage-hlsa.md`, which includes:
  - "AD-002 LangGraph with Postgres checkpointer (mandated by p.16 of the source)"
  - "AD-004 Managed Postgres (proposed)"
  - a traceability table covering FR-001 to FR-034 and NFR-001 to NFR-013
