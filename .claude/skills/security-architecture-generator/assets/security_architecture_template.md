# <Use case> – Security Architecture

| | |
|---|---|
| Version | 0.1 (draft for security review) |
| Date | <YYYY-MM-DD> |
| Status | Draft |
| Sources | <requirements doc path>, <HLSA doc path or "none"> |
| Frameworks | NIST CSF 2.0, NIST SP 800-53 Rev. 5, ISO/IEC 27001:2022 Annex A, OWASP Top 10:2021, OWASP API Security Top 10:2023, <OWASP Top 10 for LLM Applications 2025 if AI>, OWASP ASVS <level> |
| Companion files | `<usecase>-security.drawio`, `diagrams/*.mmd`, `<usecase>-threat-register.csv`, `<usecase>-control-register.csv`, `<usecase>.security-model.json`, `<usecase>-security.spec.json` |

## 1. Executive summary

<5–8 sentences: what the system does and why it is a target, the data classes involved, the overall security posture of the design, the count of threats by inherent and residual rating, the three most important controls, and the decisions or acceptances that need sign-off.>

<!-- table:top-risks -->

## 2. Scope, assumptions and inputs

- **In scope:** <components, environments, flows>
- **Out of scope:** <e.g. corporate IT, physical security inherited from the cloud provider>
- **Assumptions:** <each one labelled A-01, A-02…>
- **Shared responsibility:** <what the cloud, SaaS and LLM providers are responsible for>

## 3. Security requirements and drivers

| Ref | Driver | Source | Addressed by |
|---|---|---|---|
| <NFR-xxx / BR-xxx / regulation> | <requirement in a few words> | <section of the requirements> | <control ids> |

Regulatory context: <regulations that apply and why, e.g. HIPAA because the system processes PHI. Mark any that are inferred rather than stated as "(inferred, confirm)".>

## 4. Assets and data classification

Classification scheme: Restricted · Confidential · Internal · Public.

<!-- table:assets -->

## 5. Security architecture overview

Principles: zero trust (NIST SP 800-207), defence in depth, least privilege for humans, services and agents, secure by default, assume breach. <One paragraph on how they show up in this design.>

<!-- mermaid:sec-context -->

## 6. Trust boundaries and data flows

<Describe each trust boundary and what crosses it.>

<!-- mermaid:sec-dfd -->

## 7. Threat model

Method: STRIDE per element over the data flow diagram, cross-checked against <the OWASP lists used>, plus abuse cases from the business rules. Risk scored on a 5 × 5 likelihood × impact scale (NIST SP 800-30 style).

<!-- table:threats -->

## 8. Risk assessment

<!-- table:risk-heatmap -->

<Two or three sentences on the shape of the risk: where the Critical/High risks cluster and why.>

## 9. Security controls by domain

### 9.1 Identity and access management
<Design narrative: IdP, MFA, authorisation model, workload identity, privileged access.>

<!-- mermaid:sec-identity -->

<!-- mermaid:seq-authz -->

### 9.2 Data protection and cryptography
<Encryption, key management, secrets, minimisation and redaction, retention.>

<!-- mermaid:sec-data -->

### 9.3 Network and infrastructure
<Segmentation, edge protection, private connectivity, egress control, hardening.>

<!-- mermaid:sec-network -->

### 9.4 Application and API security
<Validation, business-rule enforcement, API protections, ASVS level.>

### 9.5 AI / LLM security
<Only if the system uses LLMs, RAG or agents; otherwise "Not applicable" and why. Guardrails, tool privileges, approval gates, prompt data handling, budgets.>

<!-- mermaid:sec-ai -->

### 9.6 Logging, monitoring and incident response

<!-- mermaid:sec-monitoring -->

### 9.7 Resilience and recovery

### 9.8 Secure SDLC and supply chain

### 9.9 Governance, privacy and third parties

### 9.10 Control register

<!-- table:controls -->

## 10. Framework alignment

The design is mapped to the frameworks below. Alignment is a design statement; certification or compliance requires an audit.

<!-- table:framework-coverage -->

## 11. Security decisions

| ID | Decision | Status | Alternatives considered | Rationale |
|---|---|---|---|---|
| SD-001 | <decision> | Mandated / Proposed | <alternatives> | <why> |

## 12. Residual risks and risk acceptance

<!-- table:residual-risks -->

## 13. Implementation priorities

| Priority | Controls | Why now |
|---|---|---|
| Before go-live | <control ids that mitigate Critical/High risks or are mandated> | |
| Within 90 days of go-live | <…> | |
| Continuous improvement | <…> | |

## 14. Open questions

| # | Question | Affects | Owner |
|---|---|---|---|
| Q-01 | | | |

## 15. Traceability

<!-- table:traceability -->

## Appendix A. Glossary
