# Diagram spec format (input to `scripts/build_diagrams.py`)

One JSON file describes every diagram. The script turns it into a multi-page `.drawio` file (one page per entry in `pages`) and one Mermaid file per page. It can also inject the Mermaid into the HLSA Markdown doc. A complete working example is in `assets/example-spec.json`; copy its shape.

## Contents
1. Top level
2. Graph pages (`kind: "graph"`): context, container, component, deployment, security
3. Sequence pages (`kind: "sequence"`)
4. ER pages (`kind: "er"`)
5. State pages (`kind: "state"`)
6. Layout tips
7. Running the script

## 1. Top level
```json
{ "title": "<Use case> – HLSA", "pages": [ { ...page... } ] }
```
Every page has:
- `id`: unique, `[A-Za-z0-9_-]`. It is used for the `.mmd` file name and the `<!-- mermaid:ID -->` doc marker.
- `name`: the page tab name in draw.io, e.g. `"2. Container View"`. Number pages so their order is obvious.
- `kind`: `graph` (default), `sequence`, `er` or `state`.
- `description` (optional): a subtitle shown under the page title in draw.io.

## 2. Graph pages
```json
{
  "id": "containers", "name": "2. Container View", "kind": "graph", "direction": "LR",
  "groups": [
    {"id": "platform", "label": "Claims Platform", "style": "boundary"},
    {"id": "agents", "label": "Complex path", "style": "layer", "parent": "platform"}
  ],
  "nodes": [
    {"id": "router", "label": "Router", "type": "ai", "tech": "Claude", "row": 0, "col": 1, "group": "platform"}
  ],
  "edges": [
    {"from": "router", "to": "orch", "label": "complex claims", "kind": "sync", "tech": "in-process"}
  ]
}
```
**Each page is standalone:** repeat a node's full definition (label, type, row, col) on every page it appears on, because nothing is inherited between pages.

**Same element on several pages:** keep the same `id` and label everywhere. The `type` may change with the level of the view. For example, Claude is an `external_system` on the context and deployment pages and an `ai` node on the container and agent pages. When a deployment or security page merges several containers into one runtime node, give the merged node its own id (e.g. `app_pods`) and list the containers it holds in the label, e.g. "App pods: router, orchestrator, workers". The merged node still counts as showing each of them. Sequence participants may use short ids (`Orch`), but their labels must match the container names.

**Node fields:** `id` (required; `[A-Za-z][A-Za-z0-9_]*`; not a Mermaid keyword like `end`, `graph`, `style` or `state`. The same applies to ER attribute names and state ids, so write `end_time`, not `end`), `label`, `type`, `row`, `col` (required; numbers, and fractions like `1.5` are allowed), `group`, `tech` (shown as `[tech]` under the label), and optional `w`/`h` overrides.

**Node types:**

| type | Use for | draw.io shape | Mermaid shape |
|---|---|---|---|
| `person` | Human actors / roles | stick figure | stadium `([ ])` |
| `system` | The system being designed (context view) | dark blue box | box |
| `external_system` | Systems outside your control | grey box | box |
| `service` | Containers, services, workers, agents | blue box | box |
| `ui` | Web/mobile/CLI front ends, review consoles | orange box | box |
| `ai` | LLM calls / model endpoints / agents where the LLM is the point | green hexagon | hexagon `{{ }}` |
| `datastore` | Databases, object stores, caches, logs at rest | cylinder | cylinder `[( )]` |
| `queue` | Queues, topics, work queues, manual queues | process box | subroutine `[[ ]]` |
| `security` | Vault, IdP, policy engine, WAF, gateways enforcing policy | red box | box |
| `decision` | Routing / gate decisions in flow-like views | diamond | rhombus `{ }` |
| `note` | Callouts (assumption, open question) | note | asymmetric `> ]` |
| `entity` | ER entities (only on `er` pages) | table box | (erDiagram) |
| `state`, `start`, `end` | State machines (only on `state` pages) | rounded / dots | `[*]` |

**Group styles:** `boundary` (system boundary, blue dashed), `zone` (trust zone or PHI/PCI boundary, red dashed), `cloud` (cloud account / region), `network` (VPC / subnet / on-prem DC), `layer` (logical tier, grey dashed). Groups may nest through `parent`. A group's box is computed automatically to wrap its nodes and child groups, so groups have no coordinates.

**Edge kinds:** `sync` (solid, request/response), `async` (dashed, events and queues), `data` (gold, bulk data flow or replication), `bidi` (two-way). Keep labels to a few words describing *what* flows; put the protocol in `tech`.

Graph pages draw a legend of the node types used; set `"legend": false` to hide it.

## 3. Sequence pages
```json
{
  "id": "seq-main", "name": "4. Sequence – Main flow", "kind": "sequence",
  "participants": [{"id": "Coord", "label": "Coordinator", "type": "person"}, {"id": "App", "label": "Coordinator app"}],
  "messages": [
    {"from": "Coord", "to": "App", "label": "Open discharge case"},
    {"from": "App", "to": "App", "label": "Check scope"},
    {"from": "App", "to": "Coord", "label": "Proposal", "kind": "return"}
  ],
  "fragments": [{"kind": "alt", "label": "approved", "start": 1, "end": 2, "else": [{"at": 2, "label": "rejected"}]}],
  "notes": [{"over": ["App"], "text": "audit-logged", "at": 1}],
  "autonumber": true
}
```
- Participant ids must be simple identifiers (they appear verbatim in Mermaid). `type` reuses the node colours (`person` draws an actor).
- Message `kind`: `sync` (solid, filled arrow), `async` (open arrow), `return` (dashed). A message from a participant to itself draws a self-loop.
- `fragments`: `alt`, `opt`, `loop`, `par`, `critical` or `break`, covering message indexes `start` to `end` (0-based, inclusive). `else[].at` is the first message of the next branch. It becomes `else` in Mermaid, or `and` for a `par`, so parallel branches are written the same way as alt branches. Fragments must be either disjoint or fully nested, and a nested fragment may not straddle an `else` boundary of its parent. The validator rejects both. To find indexes in a long sequence, number the messages in a comment while you write them.
- `notes[].at`: the note is placed just before that message.
- Avoid `;` and `#` in message labels, because Mermaid treats them specially.

**Several independent scenarios in one sequence** (e.g. "failures and recovery"): give each scenario its own `opt` fragment (`"label": "carrier API down"`), and don't chain them as `alt` + `else`. An `else` branch runs to the fragment's `end`, so every message after the else marker reads as part of that branch. Use `alt`/`else` only for true either-or outcomes of the same step, such as approve vs reject. Messages that happen in every case go outside all fragments.

**Keep sequences readable:** at most 8 participants. Leave out participants that only pass a call through (they belong in the container view) and merge infrastructure such as logging into a note. If a flow needs more, split it into two pages (e.g. "intake to recommendation" and "approval to write-back"). The script warns above 8.

## 4. ER pages
```json
{
  "id": "data-model", "name": "6. Data Model", "kind": "er",
  "nodes": [{"id": "Claim", "row": 0, "col": 0, "attributes": [{"name": "claim_id", "type": "string", "key": "PK"}, "status string"]}],
  "edges": [{"from": "Claim", "to": "Approval", "cardinality": "||--o{", "label": "has"}]
}
```
- Entity `id` is the entity name, PascalCase with no spaces. An attribute is either `{"name","type","key"}` (key ∈ PK, FK, UK) or the shorthand string `"name type"`.
- `cardinality` uses Mermaid ER tokens: left end `||` `|o` `}|` `}o`, middle `--` (identifying) or `..` (non-identifying), right end `||` `o|` `|{` `o{`. The script maps these to draw.io crow's-foot arrows.

## 5. State pages
Nodes of type `start`, `state` and `end` with row/col; edges with optional `label` (the trigger or guard). Use one `start`, and any number of `end` nodes. Self-transitions are allowed. If the requirements define no status list, the states you draw are a proposal: add "(proposed)" to the page `description` and record the status set as an architecture decision or open question.

## 6. Layout tips
- The grid cell is about 230 × 150 px. Lay graph pages out left-to-right in the order a request flows: actors in col 0, entry points next, core services in the middle, data stores and external systems at the right or bottom.
- A group's box is the bounding box of its members, so every grid cell inside that rectangle belongs to the group. Keep a group's members in a contiguous block of rows and columns, and put non-members outside it. The validator rejects a group box that covers a foreign node, and two unrelated groups that overlap. Fix it by moving the stray node to a row or column beyond the group, never by nudging it with a fraction.
- Two nodes cannot share the same (row, col); the validator rejects it.
- Leave an empty row or column between groups that are connected by many edges, so the orthogonal edges have room.
- Nested groups add padding at each level (about 25 px on each side, plus 28 px for the label at the top), so a three-level stack such as cloud > VPC > subnet spreads roughly a third of a column beyond its outermost members. Keep the column (and the row) next to a deep stack empty, or the validator will report that the group covers the neighbouring node. Rows and columns may be fractional (e.g. 1.5) but not negative.

**Crowded pages.** A page with more than 20 nodes is hard to read, and the script warns above 20. Requiring every actor, store and external system pushes container and deployment views past that. Reduce it like this, in this order:
1. **Container view:** collapse the external systems into one `external_system` node per category (e.g. "EHR A / EHR B", "Scheduling ×3"). Move the security infrastructure (IdP, vault, policy engine) to the security page, and show it on the container page as a single node such as "Security services" if it's needed at all.
2. **Split by concern:** keep the core runtime on the container page and add a component page for the busiest container (e.g. "Component – Orchestrator") or for the AI/agent part.
3. **Deployment view:** show runtime units grouped by environment or zone, not every logical component. Containers that run together become one node, e.g. "App pods: router, orchestrator, workers".

Never drop an element that the quality checklist requires (an actor, an external system, an enforcement point). Collapse it into a grouped node instead.

## 7. Running the script
```bash
python <skill>/scripts/build_diagrams.py SPEC.json --check
python <skill>/scripts/build_diagrams.py SPEC.json --mermaid-check \
    --drawio OUT/<usecase>-hlsa.drawio --mermaid-dir OUT/diagrams --doc OUT/<usecase>-hlsa.md
```
- `--check` validates the spec and the layout (references, ids, overlapping groups, sequence fragments) and writes nothing. Add `--doc HLSA.md` to also report pages without a marker and markers without a page. Errors name the page and the element, so fix the spec and re-run. Warnings (crowded pages, long sequences) don't stop the build, but deal with them before you finish.
- `--mermaid-check` renders every diagram with mermaid-cli in a temporary folder, so nothing extra lands in OUT. It needs Node.js and downloads mermaid-cli once, so the first run can take a few minutes. Run it with a long timeout (10 minutes) or in the background. All diagrams render in one batch; only when that fails does the check go one by one to name the failing page. Without Node it prints "skipped" and carries on.
- Re-running is safe: the Mermaid blocks under `<!-- mermaid:ID -->` markers are refreshed, not duplicated, and the script warns about markers with no page and pages with no marker.
