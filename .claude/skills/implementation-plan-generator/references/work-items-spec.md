# Work Items Spec (`plan/work-items.json`)

The work items are the single source of truth for milestones, epics and tasks. `scripts/plan_tool.py` validates them against the input documents and generates the work-breakdown section of the plan. Change the JSON and regenerate; never edit the generated tables by hand.

```bash
python <skill-dir>/scripts/plan_tool.py <out>/work-items.json --out <out>/work-breakdown.generated.md \
  --requirements <req.md> --hlsa <hlsa.md> --security <security.md> --openapi <openapi.yaml>
```

## Top level

```json
{
  "milestones": [ <milestone>, ... ],
  "epics": [ <epic>, ... ],
  "tasks": [ <task>, ... ],
  "deferred": [ {"id": "FR-OPT-03", "reason": "Phase 3, not planned in this iteration"} ]
}
```

## Milestone

| Field | Required | Meaning |
|-------|----------|---------|
| `id` | yes | `M0`, `M1`, … in delivery order. A task may depend only on tasks in the same or an earlier milestone |
| `name` | yes | Short name, e.g. "Walking skeleton" |
| `phase` | no | The requirements' release phase (MVP, Phase 2, …) |
| `exit_criteria` | yes | What must be demonstrably true to close the milestone, citing acceptance criteria |

## Epic

| Field | Required | Meaning |
|-------|----------|---------|
| `id` | yes | `E01`, `E02`, … |
| `name` | yes | A capability or workstream, e.g. "Extraction and retry" |
| `goal` | no | One sentence |

## Task

| Field | Required | Meaning |
|-------|----------|---------|
| `id` | yes | `T-001`, `T-002`, … (stable once shared) |
| `title` | yes | Imperative, specific: "Implement magic-byte file type detection" |
| `epic` | yes | Epic ID |
| `milestone` | yes | Milestone ID |
| `components` | yes | HLSA component IDs (`C-03`) or an area name for cross-cutting work (`repo`, `ci`, `infra`) |
| `covers` | yes | IDs this task implements or verifies: FR-, NFR-, US-, BR-, SC-, operationIds, ADR-. Ranges like `FR-VAL-01..05` are expanded |
| `depends_on` | no | Task IDs that must be done first |
| `size` | yes | `XS`, `S`, `M`, `L`, `XL` (see the sizing scale in the writing guide) |
| `done_when` | yes | A verifiable condition: a passing test, a command's output, a reviewed artefact |

Coverage rules: every Must FR and every NFR in the requirements, every `C-nn` in the HLSA, every `SC-nn` in the security architecture and every `operationId` in the OpenAPI spec must appear in some task's `covers` or `components`, or in `deferred` with a reason. Should/Could FRs are covered when the plan includes them; otherwise defer them with the phase that will pick them up.

## Example

```json
{
  "milestones": [
    {"id": "M0", "name": "Foundations", "phase": "MVP", "exit_criteria": "Repo, CI and config load pass on Windows, macOS, Linux"},
    {"id": "M1", "name": "Walking skeleton", "phase": "MVP", "exit_criteria": "One PDF goes end to end to valid/ with a cost line"}
  ],
  "epics": [{"id": "E01", "name": "Foundations", "goal": "A repository anyone can clone, test and run"}],
  "tasks": [
    {"id": "T-001", "title": "Create package skeleton and pinned dependencies", "epic": "E01", "milestone": "M0",
     "components": ["repo"], "covers": ["NFR-16"], "size": "S", "done_when": "pip install -e . and pytest pass in CI on 3 OSes"},
    {"id": "T-002", "title": "Implement typed config loader with bounds", "epic": "E01", "milestone": "M0",
     "components": ["C-02"], "covers": ["NFR-13", "FR-EXT-09", "SC-25"], "depends_on": ["T-001"], "size": "M",
     "done_when": "Out-of-bounds tolerance is rejected at start-up (unit test)"}
  ],
  "deferred": []
}
```
