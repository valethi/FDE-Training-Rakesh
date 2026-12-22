# Security diagram catalog

Which security views to draw, what each must show, and where the content comes from. Read it at step 5 of the workflow, together with `spec-format.md` for the JSON syntax.

## 1. Core pages (always draw)

| # | Page id | Name | Kind | Question it answers | Must show |
|---|---|---|---|---|---|
| 1 | `sec-context` | Security Context & Trust Boundaries | graph | Who and what interacts with the system, and where does trust change? | Every actor and external system from the HLSA context view; `zone` groups for each trust level (internet/untrusted, DMZ/edge, application, regulated data zone, third-party/LLM provider); edges labelled with what crosses the boundary and its auth mechanism in `tech` |
| 2 | `sec-dfd` | Data Flow Diagram with Threats | graph | Where can each threat happen? | Processes, stores and flows from the container view; trust boundaries as `zone` groups; every edge or node that carries a High or Critical threat has the threat ids in its label or a `note` node (e.g. "TH-003, TH-007") |
| 3 | `sec-identity` | Identity & Access Architecture | graph | How are humans, services and agents authenticated and authorised? | IdP/CIAM, MFA, API gateway, policy decision/enforcement points, workload identity, vault, delegated OAuth, approval gate; edges labelled with token types (OIDC, mTLS, short-lived JWT) |
| 4 | `sec-data` | Data Protection & Classification | graph | Where does sensitive data live and move, and how is it protected? | Each data store and flow carrying Restricted/Confidential data, its classification in the label, KMS/HSM, vault, tokenisation or redaction step before lower-trust components, backup store |
| 5 | `sec-network` | Network & Deployment Security | graph | How is the runtime segmented and protected? | `cloud` and `network` groups (account, VPC, subnets), WAF/DDoS edge, gateway, private endpoints, egress control, security groups as boundaries, CI/CD path into production |
| 6 | `sec-monitoring` | Security Monitoring & Incident Response | graph | How are attacks detected and handled? | Log sources (gateway, IdP, apps, agents, cloud audit), central log store, SIEM, SOC/on-call `person`, kill switch, ticketing/notification, tamper-evident audit store |
| 7 | `seq-authz` | Sequence – Authentication & authorisation | sequence | What exactly happens on a protected request? | User → front end → IdP → gateway → service → policy check → data, including the deny path (`alt` fragment) and audit logging |

## 2. Conditional pages (add when they apply)

| Page id | Name | Kind | Add when |
|---|---|---|---|
| `sec-ai` | AI / LLM Guardrails | graph | The system uses LLMs, RAG or agents. Show input screening, prompt assembly with redaction, model endpoint (provider zone), output schema validation, tool proxy with allow-list, human approval gate, token budget, trace log. Show missing write paths explicitly. |
| `seq-approval` | Sequence – High-impact action with approval | sequence | A business rule requires approval, maker-checker or human-in-the-loop. Show the agent or user proposing, the gate, the approver, the write, and the rejection path. |
| `seq-incident` | Sequence – Incident detection & containment | sequence | The system holds regulated data or moves money. Show detection, triage, containment (kill switch, credential revocation), notification and recovery. |
| `sec-supply-chain` | Secure Delivery Pipeline | graph | The requirements mention CI/CD, third-party models, or many dependencies. Show repo, CI with SAST/SCA/secret scanning, artefact signing, registry, admission policy, deploy. |
| `sec-tenancy` | Tenant Isolation | graph | The system is multi-tenant. Show the isolation layer for identity, data, keys and compute. |

Usually 7–10 pages in total. Keep each page to about 15 nodes.

## 3. Rules

1. **Reuse the HLSA vocabulary.** If an HLSA spec (`*-hlsa.spec.json`) exists, reuse its node ids and labels for the same components, so engineers can cross-reference. Add security components (WAF, IdP, vault, KMS, SIEM, policy engine, gate) as `security` nodes.
2. **Make enforcement visible.** Every control that enforces a business rule or an AI restriction appears as a node (gate, policy check, proxy, vault) on at least one page, and that page id goes in the control's `diagram_pages` in the security model.
3. **Use `zone` groups for trust boundaries.** Label each with its trust level and data class, e.g. "Regulated data zone (PHI, Restricted)". Nest zones with `parent` where one sits inside another.
4. **Label edges with what crosses, put protocols in `tech`.** For example label "claim + attachments", tech "HTTPS, mTLS".
5. **Stated vs proposed.** Use the requirement's technology names where they are mandated. Anything else is proposed: add "(proposed)" in `tech`, and record it as a security decision.
6. **Absent edges are a design statement.** If the AI must never write to a system directly, draw no edge from the AI node to that system; route it through the gate node.
