# HLSA diagram catalog: what to draw and where it comes from

Each diagram answers one question for one audience. Derive every element from the requirements document. The "Requirements source" column tells you which section of a `requirements-doc-generator` document (template sections 1–20) feeds that diagram. If the input uses a different structure, map by meaning.

## Contents
1. Core set (always produce)
2. Conditional diagrams (produce when the trigger applies)
3. Deriving architecture from requirements
4. Naming and consistency rules

## 1. Core set

| # | Page | Kind | Question it answers | Requirements source | Must show |
|---|---|---|---|---|---|
| 1 | System Context | graph | Who uses the system and what does it talk to? | §5 Stakeholders, §12 Integrations, §4 Scope | Every human role as `person`; the system as one `system` node; every external system from §12; out-of-scope systems (e.g. "ERP (future)") marked "(out of scope)" in the label or omitted |
| 2 | Container / Logical Architecture | graph | What are the deployable building blocks and how do they communicate? | §8 FR groupings, §10 flow, §12, §14 NFRs | Every FR group realised by at least one container; data stores; queues; AI/LLM calls as `ai`; sync vs async edges; a `boundary` group around the system |
| 3 | Main flow sequence | sequence | What happens, step by step, on the happy path? | §10 main flow, §8 FRs | Every main-flow step in order; approval gates as explicit messages; returns |
| 4 | Exception / recovery sequence | sequence | What happens when it fails? | §10 exception flows, NFR reliability rows, §16 risks | Retries, caps, fallbacks, escalation to humans, using `alt`/`opt`/`loop` fragments |
| 5 | Data Model | er | What are the core entities and relationships? | §11 Data Requirements | Every entity in §11 with its key attributes, PK/FK and cardinalities |
| 6 | Deployment View | graph | Where does each container run, and across which networks? | §6.2 constraints, §14 NFR availability/scalability, §12 | `cloud`/`network` groups; each container placed; managed services; external SaaS outside the network groups. Mark inferred hosting choices in the label, e.g. "(proposed)" |
| 7 | Security & Trust Boundaries | graph | Where are the trust boundaries, and how are identity, secrets and sensitive data protected? | §14 security/privacy/compliance NFRs, §9 business rules, §6.2 | `zone` groups (e.g. PHI zone, untrusted input); `security` nodes (IdP, vault, policy check, audit log); human approval gates; edges labelled with the auth mechanism |

## 2. Conditional diagrams

| Page | Kind | Add when | Source |
|---|---|---|---|
| Component view of the core container | graph | One container holds most of the logic (e.g. an orchestrator with several agents, or a pipeline with 4+ stages) | §8 FR groups for that container |
| Entity lifecycle (state machine) | state | §11 or §8 defines statuses (e.g. claim status, proposal status) | §11 validation rules, §8 |
| Agent / AI orchestration view | graph | The design has multiple LLM calls, agents, subagents, tools or MCP servers | §8, §10 |
| Additional sequences | sequence | There are distinct major flows (e.g. onboarding a new system, a batch mode, prompt release / change control) | §10 alternate flows, §8 |
| Integration view | graph | More than about 4 external systems, or integration is the main point of the system | §12 |

Aim for 7–10 pages. Fewer pages miss decisions; more pages usually duplicate each other.

## 3. Deriving architecture from requirements

1. **Capabilities to containers.** Group the FRs by their §8 sub-headings. Each sub-heading is a candidate container or component. Merge them when they share data and lifecycle, and split them when the NFRs differ (e.g. a latency-critical API vs a batch worker).
2. **Internal or external?** An entry in the integrations section is an `external_system` only if another team, vendor or client owns and operates it (EHR, payer portal, legacy claims system). If the requirements make it part of this system (audit log store, memory store, review UI, prompt registry), draw it as a container inside the boundary. Where ownership is unclear (e.g. a "manual work queue"), choose one, draw it consistently, and record the choice as an architecture decision. The checklist's "every external system" rule applies only to the external ones.
3. **Integrations to edges.** Each §12 INT row becomes at least one edge in the context and container views, with the direction and trigger preserved (`async` for events, polling and queues).
4. **Business rules to enforcement points.** Every "must never" rule (approval before payout, read-only access, no secrets in prompts) needs a visible enforcement element: a gate, a policy check, a read-only adapter, or a vault. Make it a node, not just a note.
5. **NFRs to architecture tactics.** Performance → cache, queue or batch; availability → retries, fallback queue, multi-AZ; auditability → append-only audit store; security → IdP, vault, encryption, network zones; cost → routing, caching, model tiering. Record each tactic in the HLSA doc's NFR table with the diagram that shows it.
6. **Humans in the loop.** Approvals, reviews and manual queues are first-class: they appear as a `person` plus a `ui` or `queue` node in the container view, and as explicit messages in sequences.
7. **AI components.** Show each distinct LLM role separately (router, extractor, worker, drafter) as an `ai` node with its purpose in the label and the model tier in `tech` if the requirements state one. Show what the AI is *not* allowed to do (e.g. no direct write path) through the absence of edges plus a gate node.
8. **Stated vs proposed.** The requirements say *what*. The HLSA adds *how*. Any technology, hosting or pattern the requirements do not mandate is a proposal: mark it "(proposed)" in `tech` or the label, and list it as an architecture decision with alternatives in the doc.

## 4. Naming and consistency rules
- Use the same node `id` and label for the same element on every page. Engineers will grep for it, and the traceability table refers to it.
- Use the requirement's own vocabulary (e.g. `needs_review`, "manual queue", "adjuster approval").
- Sequence participants use the container names from page 2.
- Every container in page 2 appears in the deployment view, and every external system in page 1 appears in page 2.
