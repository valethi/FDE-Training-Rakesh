# Diagram spec format (input to `scripts/build_diagrams.py`)

One JSON file describes every diagram. The script turns it into a multi-page `.drawio` file (one page per entry in `pages`) and one Mermaid file per page. It can also inject the Mermaid into the security architecture Markdown doc. A complete working example is in `assets/example-spec.json`; copy its shape.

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
{ "title": "<Use case> – Security Architecture", "pages": [ { ...page... } ] }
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
**Node fields:** `id` (required; `[A-Za-z][A-Za-z0-9_]*`; not a Mermaid keyword like `end`, `graph`, `style` or `state`), `label`, `type`, `row`, `col` (required; numbers, and fractions like `1.5` are allowed), `group`, `tech` (shown as `[tech]` under the label), and optional `w`/`h` overrides.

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
- `fragments`: `alt`, `opt`, `loop`, `par`, `critical` or `break`, covering message indexes `start` to `end` (0-based, inclusive). `else[].at` is the first message of the else-branch. Nest fragments only when they are properly contained.
- `notes[].at`: the note is placed just before that message.
- Avoid `;` and `#` in message labels, because Mermaid treats them specially.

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
Nodes of type `start`, `state` and `end` with row/col; edges with optional `label` (the trigger or guard). Use one `start`, and any number of `end` nodes.

## 6. Layout tips
- The grid cell is about 230 × 150 px. Lay graph pages out left-to-right in the order a request flows: actors in col 0, entry points next, core services in the middle, data stores and external systems at the right or bottom.
- Nodes in the same group should sit in contiguous rows and columns. Otherwise the group box will swallow unrelated nodes.
- Two nodes cannot share the same (row, col); the validator rejects it.
- Keep a page to about 15 nodes. If it's bigger, split it (e.g. one component view per major container).
- Leave an empty column between groups that are connected by many edges, so the orthogonal edges have room.

## 7. Running the script
```bash
python <skill>/scripts/build_diagrams.py SPEC.json --check
python <skill>/scripts/build_diagrams.py SPEC.json \
    --drawio OUT/<usecase>-security.drawio --mermaid-dir OUT/diagrams --doc OUT/<usecase>-security-architecture.md
```
`--check` validates only. Errors name the page and the field, so fix the spec and re-run. Re-running is safe: the Mermaid blocks under `<!-- mermaid:ID -->` markers are refreshed, not duplicated, and the script warns about markers with no page and pages with no marker.

Optional syntax check, if Node.js is available (it downloads mermaid-cli once):
```bash
for f in OUT/diagrams/*.mmd; do npx -y @mermaid-js/mermaid-cli@11 -q -i "$f" -o "${f%.mmd}.svg" || echo "FAIL $f"; done
```
