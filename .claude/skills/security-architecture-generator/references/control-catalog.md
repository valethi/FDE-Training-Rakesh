# Control catalog with framework mappings

A library of common security controls, each pre-mapped to NIST CSF 2.0, NIST SP 800-53 Rev. 5, ISO/IEC 27001:2022 Annex A and OWASP. Read the domains that apply at step 4 of the workflow. Pick the controls that mitigate the threats you found, tailor their wording to the system (name the actual component, data and rule), and copy the mappings into the security model. Add controls that are not in this list when the threats need them, using the framework summaries in section 11 to map them.

The mappings show the primary references, not every possible one. Cite at most about three per framework per control, so reviewers can check them.

## Contents
1. Identity and access management (IAM)
2. Data protection and cryptography (DATA)
3. Network and infrastructure (NET)
4. Application and API security (APP)
5. AI / LLM and agent security (AI)
6. Logging, monitoring and incident response (OPS)
7. Resilience and recovery (RES)
8. Secure SDLC and supply chain (SDLC)
9. Governance, privacy and third parties (GOV)
10. Pattern guidance: zero trust and defence in depth
11. Framework summaries for mapping new controls

## 1. Identity and access management (IAM)

| Catalog id | Control | NIST CSF 2.0 | 800-53r5 | ISO 27001:2022 | OWASP |
|---|---|---|---|---|---|
| IAM-01 | Centralised workforce identity provider with SSO (OIDC/SAML) and phishing-resistant MFA | PR.AA-01, PR.AA-03 | IA-2, IA-2(1), IA-5 | A.5.16, A.5.17, A.8.5 | A07:2021, ASVS V2 |
| IAM-02 | Customer identity (CIAM) with MFA or passkeys, breached-password checks, lockout/throttling | PR.AA-02, PR.AA-03 | IA-8, IA-5(1), AC-7 | A.5.17, A.8.5 | A07:2021, API2:2023, ASVS V2 |
| IAM-03 | Role- or attribute-based access control enforced server-side on every request, deny by default | PR.AA-05 | AC-3, AC-6 | A.5.15, A.8.3 | A01:2021, API5:2023, ASVS V4 |
| IAM-04 | Object-level authorisation: every record lookup checks ownership/assignment (panel, tenant, case) | PR.AA-05 | AC-3, AC-4 | A.8.3 | API1:2023, API3:2023, A01:2021 |
| IAM-05 | Workload identity for service-to-service calls (mTLS or signed short-lived tokens), no shared static keys | PR.AA-03, PR.AA-04 | IA-3, IA-9, SC-8 | A.5.16, A.8.5 | API2:2023, ASVS V9 |
| IAM-06 | Privileged access management: just-in-time elevation, break-glass accounts, session recording | PR.AA-05, DE.CM-03 | AC-2, AC-6(5), AC-6(9) | A.8.2, A.5.18 | A01:2021 |
| IAM-07 | Joiner-mover-leaver lifecycle and periodic access reviews | PR.AA-01, PR.AA-05 | AC-2, AC-2(3), PS-4 | A.5.18, A.6.5 | — |
| IAM-08 | Secure session management: short-lived tokens, rotation, revocation, secure cookie flags | PR.AA-04 | SC-23, AC-12 | A.8.5 | A07:2021, ASVS V3 |
| IAM-09 | Segregation of duties and maker-checker approval for high-impact actions | PR.AA-05 | AC-5, AC-3(2) | A.5.3, A.8.2 | API6:2023, ASVS V11 |
| IAM-10 | Delegated per-user OAuth for actions on external systems (act as the user, not a super-account) | PR.AA-05, PR.AA-04 | AC-6, IA-9 | A.5.15, A.8.5 | LLM06:2025, API10:2023 |

## 2. Data protection and cryptography (DATA)

| Catalog id | Control | NIST CSF 2.0 | 800-53r5 | ISO 27001:2022 | OWASP |
|---|---|---|---|---|---|
| DATA-01 | Data classification scheme and data inventory, labelled per store and flow | ID.AM-07, ID.AM-05 | RA-2, CM-12 | A.5.9, A.5.12, A.5.13 | — |
| DATA-02 | Encryption in transit, TLS 1.2+ (prefer 1.3) everywhere including internal hops | PR.DS-02 | SC-8, SC-8(1), SC-13 | A.8.24, A.5.14 | A02:2021, ASVS V9 |
| DATA-03 | Encryption at rest with customer-managed keys in a KMS/HSM, per-environment keys | PR.DS-01 | SC-28, SC-28(1), SC-12 | A.8.24 | A02:2021, ASVS V6 |
| DATA-04 | Secrets vault: no secrets in code, config or prompts; automatic rotation; workload-scoped access | PR.AA-01, PR.DS-01 | IA-5(7), SC-12, SC-28 | A.5.17, A.8.24 | A02:2021, A05:2021 |
| DATA-05 | Data minimisation, masking or tokenisation of regulated fields before they reach lower-trust components (logs, analytics, LLM) | PR.DS-01, PR.DS-10 | SC-28, PT-2, SI-12 | A.8.11, A.5.34 | LLM02:2025, ASVS V8 |
| DATA-06 | Data loss prevention on egress (email, storage sharing, LLM prompts) | PR.DS-02, DE.CM-09 | SC-7(10), AC-4 | A.8.12 | LLM02:2025 |
| DATA-07 | Retention and secure deletion schedule per data class | PR.DS-01, ID.AM-08 | SI-12, MP-6 | A.8.10, A.5.33 | ASVS V8 |
| DATA-08 | Tamper-evident (append-only, hash-chained or WORM) audit store for decisions and approvals | PR.PS-04, PR.DS-01 | AU-9, AU-9(3), AU-10 | A.8.15, A.5.33 | A09:2021 |
| DATA-09 | Malware scanning and content-type validation of uploaded files before processing | PR.PS-05, DE.CM-09 | SI-3, SI-10 | A.8.7 | ASVS V12 |

## 3. Network and infrastructure (NET)

| Catalog id | Control | NIST CSF 2.0 | 800-53r5 | ISO 27001:2022 | OWASP |
|---|---|---|---|---|---|
| NET-01 | Network segmentation: separate VPCs/subnets per tier and a dedicated zone for regulated data, default-deny security groups | PR.IR-01 | SC-7, SC-7(5), AC-4 | A.8.20, A.8.22 | A05:2021 |
| NET-02 | Edge protection: WAF, bot management, DDoS protection, TLS termination at a managed gateway | PR.IR-01, PR.IR-04 | SC-5, SC-7 | A.8.20, A.8.21 | A03:2021, API4:2023 |
| NET-03 | API gateway enforcing authentication, schema validation, rate limits and quotas | PR.AA-03, PR.IR-04 | AC-3, SC-5, SI-10 | A.8.20, A.8.26 | API4:2023, API8:2023, API9:2023 |
| NET-04 | Private connectivity to cloud services and third parties (private endpoints, no public data-store endpoints) | PR.IR-01 | SC-7, AC-4 | A.8.21, A.5.23 | A05:2021 |
| NET-05 | Egress allow-listing from workloads (blocks SSRF and exfiltration) | PR.IR-01 | SC-7(5), AC-4 | A.8.20, A.8.23 | A10:2021, API7:2023 |
| NET-06 | Hardened, immutable infrastructure from IaC with policy-as-code checks and drift detection | PR.PS-01 | CM-2, CM-6, CM-7 | A.8.9, A.8.32 | A05:2021, ASVS V14 |
| NET-07 | Container and workload hardening: minimal images, non-root, read-only file systems, runtime protection | PR.PS-01, PR.PS-05 | CM-7, SC-39, SI-4 | A.8.9, A.8.19 | A05:2021 |
| NET-08 | Endpoint protection and managed devices for privileged and support staff | PR.PS-05, DE.CM-09 | SI-3, CM-8 | A.8.1, A.8.7 | — |

## 4. Application and API security (APP)

| Catalog id | Control | NIST CSF 2.0 | 800-53r5 | ISO 27001:2022 | OWASP |
|---|---|---|---|---|---|
| APP-01 | Input validation against schemas, parameterised queries and contextual output encoding | PR.PS-06 | SI-10, SI-15 | A.8.26, A.8.28 | A03:2021, ASVS V5 |
| APP-02 | Server-side enforcement of business rules and workflow state (no client-trusted state) | PR.PS-06, PR.AA-05 | AC-3, SI-10 | A.8.26, A.8.27 | A04:2021, API6:2023, ASVS V11 |
| APP-03 | Allow-list of response fields per role (no mass assignment or over-exposure) | PR.DS-10, PR.AA-05 | AC-3, AC-4 | A.8.3, A.8.26 | API3:2023, ASVS V13 |
| APP-04 | Safe error handling: generic messages to clients, detail only in protected logs | PR.PS-04 | SI-11 | A.8.26, A.8.15 | A05:2021, ASVS V7 |
| APP-05 | Validation and timeouts on responses from third-party APIs; treat them as untrusted | PR.PS-06, ID.RA-09 | SA-9, SI-10 | A.5.19, A.8.26 | API10:2023 |
| APP-06 | Idempotency keys and replay protection on money-moving or state-changing calls | PR.DS-10, PR.PS-06 | SC-23, SI-10 | A.8.26 | API6:2023, ASVS V11 |
| APP-07 | Signed and verified webhooks and inbound integrations | PR.AA-03, PR.DS-02 | SC-8, SI-7 | A.8.26, A.5.14 | A08:2021, API10:2023 |
| APP-08 | Security headers and browser protections (CSP, HSTS, frame-ancestors, SameSite) | PR.PS-01 | SC-8, CM-6 | A.8.26 | A05:2021, ASVS V14 |

## 5. AI / LLM and agent security (AI)

| Catalog id | Control | NIST CSF 2.0 | 800-53r5 | ISO 27001:2022 | OWASP |
|---|---|---|---|---|---|
| AI-01 | Treat all model inputs from documents, emails, web and tools as untrusted data: separate them from instructions, and screen for injection | PR.PS-06, DE.CM-09 | SI-10, SI-3 | A.8.26, A.8.28 | LLM01:2025 |
| AI-02 | Least-privilege tools: agents get read-only tools by default; write tools are narrow, parameter-validated and scoped to the case | PR.AA-05 | AC-6, AC-3 | A.8.2, A.8.3 | LLM06:2025 |
| AI-03 | Human-in-the-loop approval gate before any consequential action (payment, clinical order, external send), enforced outside the model | PR.AA-05, GV.RR | AC-3(2), AC-5 | A.5.3, A.8.27 | LLM06:2025, LLM09:2025 |
| AI-04 | Structured output validation: model output is parsed against a schema and business rules before use, never executed directly | PR.PS-06 | SI-10, SI-15 | A.8.26 | LLM05:2025 |
| AI-05 | Redaction or minimisation of sensitive data in prompts, plus provider agreements (no training on data, retention limits, region) | PR.DS-10, GV.SC | SA-9, PT-2, SC-28 | A.5.23, A.5.34, A.8.11 | LLM02:2025 |
| AI-06 | Retrieval access control: RAG and vector stores filter by the caller's entitlements; per-tenant indexes | PR.AA-05, PR.DS-01 | AC-3, AC-4 | A.8.3 | LLM08:2025 |
| AI-07 | Token, cost and rate budgets per request, user and workflow, with loop caps for agents | PR.IR-04 | SC-5, SC-6 | A.8.6 | LLM10:2025, API4:2023 |
| AI-08 | No secrets or authorisation logic in system prompts; assume prompts can leak | PR.DS-01, PR.PS-06 | SC-28, AC-3 | A.8.4, A.8.28 | LLM07:2025 |
| AI-09 | Model and prompt versioning, evaluation suites (accuracy, safety, bias) and change approval before release | PR.PS-06, ID.RA-09 | SA-11, CM-3 | A.8.29, A.8.32 | LLM04:2025, LLM09:2025 |
| AI-10 | Model and dependency provenance: approved model registry, pinned versions, verified sources | GV.SC, ID.RA-09 | SR-3, SR-11, SA-9 | A.5.21, A.5.23 | LLM03:2025 |
| AI-11 | Full trace logging of agent steps, tool calls and approvals, linked to the user and case | PR.PS-04, DE.CM-09 | AU-2, AU-12, AU-10 | A.8.15, A.8.16 | A09:2021, LLM06:2025 |

## 6. Logging, monitoring and incident response (OPS)

| Catalog id | Control | NIST CSF 2.0 | 800-53r5 | ISO 27001:2022 | OWASP |
|---|---|---|---|---|---|
| OPS-01 | Centralised security logging of auth, access to regulated data, admin actions and approvals, with synchronised clocks and no sensitive values in logs | PR.PS-04 | AU-2, AU-3, AU-8, AU-12 | A.8.15, A.8.17 | A09:2021, ASVS V7 |
| OPS-02 | SIEM with detection use cases (credential stuffing, anomalous data access, privilege changes, agent anomalies) and alerting | DE.CM-01, DE.CM-09, DE.AE-02, DE.AE-03 | SI-4, AU-6 | A.8.16, A.5.25 | A09:2021 |
| OPS-03 | Incident response plan and runbooks, including breach notification timelines for the applicable regulations | RS.MA-01, RS.CO-02 | IR-4, IR-6, IR-8 | A.5.24, A.5.26, A.6.8 | — |
| OPS-04 | Vulnerability management: continuous scanning of code, images, hosts and cloud config, with fix SLAs by severity | ID.RA-01, PR.PS-02 | RA-5, SI-2 | A.8.8 | A06:2021 |
| OPS-05 | Penetration testing and threat-model review before go-live and after major change | ID.RA-01, ID.IM | CA-8, RA-3 | A.8.29, A.5.7 | A04:2021 |
| OPS-06 | Kill switch and containment: disable an integration, agent or tool quickly without a deploy | RS.MI-01 | IR-4, CM-7 | A.5.26, A.5.29 | LLM06:2025 |
| OPS-07 | Forensic readiness: log retention, evidence preservation and chain of custody | RS.AN-03 | AU-11, IR-4 | A.5.28, A.8.15 | — |

## 7. Resilience and recovery (RES)

| Catalog id | Control | NIST CSF 2.0 | 800-53r5 | ISO 27001:2022 | OWASP |
|---|---|---|---|---|---|
| RES-01 | Immutable, isolated backups (separate account, object lock) with restore tests | PR.DS-11, RC.RP-03 | CP-9, CP-9(8), CP-10 | A.8.13 | — |
| RES-02 | Multi-AZ redundancy and defined RTO/RPO for critical flows | PR.IR-03 | CP-2, CP-7, SC-36 | A.8.14, A.5.30 | — |
| RES-03 | Graceful degradation: fallback to a manual queue when a dependency or model is unavailable | PR.IR-03 | CP-2, SC-5 | A.5.29, A.5.30 | LLM10:2025 |
| RES-04 | Business continuity and DR plan, exercised at least yearly | RC.RP-01, GV.OC | CP-2, CP-4 | A.5.29, A.5.30 | — |

## 8. Secure SDLC and supply chain (SDLC)

| Catalog id | Control | NIST CSF 2.0 | 800-53r5 | ISO 27001:2022 | OWASP |
|---|---|---|---|---|---|
| SDLC-01 | Secure development lifecycle aligned with NIST SP 800-218 (SSDF): threat modelling, secure coding standards, peer review | PR.PS-06 | SA-8, SA-15, SA-11 | A.8.25, A.8.27, A.8.28 | A04:2021, ASVS V1 |
| SDLC-02 | SAST, DAST, secret scanning and dependency (SCA) scanning in CI with blocking thresholds | PR.PS-06, ID.RA-01 | SA-11, RA-5 | A.8.28, A.8.29 | A06:2021 |
| SDLC-03 | SBOM, signed artefacts and provenance verification in the deployment pipeline | ID.RA-09, GV.SC | SR-4, SR-11, SI-7 | A.5.21, A.8.32 | A08:2021 |
| SDLC-04 | Protected CI/CD: least-privilege pipeline identities, branch protection, two-person review for production | PR.PS-06, PR.AA-05 | CM-3, CM-5, AC-5 | A.8.4, A.8.32 | A08:2021 |
| SDLC-05 | Separate dev, test and prod environments; no production regulated data in lower environments | PR.PS-01, PR.DS-01 | CM-4, SA-3 | A.8.31, A.8.33 | — |

## 9. Governance, privacy and third parties (GOV)

| Catalog id | Control | NIST CSF 2.0 | 800-53r5 | ISO 27001:2022 | OWASP |
|---|---|---|---|---|---|
| GOV-01 | Information security policy and risk register owned by named roles | GV.PO-01, GV.RM, GV.RR-02 | PL-1, PM-9, RA-3 | A.5.1, A.5.2 | — |
| GOV-02 | Regulatory and contractual requirements register (e.g. HIPAA, GDPR, PCI DSS, SOX) mapped to controls | GV.OC-03 | PM-9, PT-1 | A.5.31, A.5.34 | — |
| GOV-03 | Third-party and SaaS risk assessment, security clauses and data-processing agreements | GV.SC | SA-9, SR-6 | A.5.19, A.5.20, A.5.21, A.5.23 | API10:2023 |
| GOV-04 | Privacy by design: lawful basis, purpose limitation, consent and data-subject request handling | GV.OC-03, PR.DS-10 | PT-2, PT-3, PT-5 | A.5.34 | — |
| GOV-05 | Security awareness and role-based training, including approvers and AI reviewers | PR.AT-01, PR.AT-02 | AT-2, AT-3 | A.6.3 | — |
| GOV-06 | Asset and API inventory (services, endpoints, models, data stores) kept current | ID.AM-01, ID.AM-02, ID.AM-04 | CM-8, PM-5 | A.5.9 | API9:2023 |

## 10. Pattern guidance: zero trust and defence in depth

- **Zero trust (NIST SP 800-207).** No implicit trust from network location. Every request is authenticated and authorised by a policy decision point using identity, device and context. Show the policy enforcement points (gateway, service mesh, policy engine) on the identity and network diagrams.
- **Defence in depth.** For each Critical or High threat, aim for at least two controls from different layers (e.g. preventive at the gateway plus detective in the SIEM), so a single failure doesn't expose the asset.
- **Least privilege and least functionality.** Apply to humans, services, pipelines and AI agents alike.
- **Secure by default.** Deny by default, encryption on by default, private by default.
- **Assume breach.** Segmentation, short-lived credentials, immutable backups and tamper-evident logs limit the blast radius and make recovery and investigation possible.

## 11. Framework summaries for mapping new controls

**NIST CSF 2.0** functions and categories. Cite at category (`PR.AA`) or subcategory (`PR.AA-05`) level.
- GV Govern: GV.OC organisational context, GV.RM risk management strategy, GV.RR roles and responsibilities, GV.PO policy, GV.OV oversight, GV.SC cybersecurity supply chain risk management
- ID Identify: ID.AM asset management, ID.RA risk assessment, ID.IM improvement
- PR Protect: PR.AA identity management, authentication and access control; PR.AT awareness and training; PR.DS data security (DS-01 at rest, DS-02 in transit, DS-10 in use, DS-11 backups); PR.PS platform security (PS-01 configuration, PS-02 software maintenance, PS-04 logging, PS-05 unauthorised software, PS-06 secure development); PR.IR technology infrastructure resilience
- DE Detect: DE.CM continuous monitoring, DE.AE adverse event analysis
- RS Respond: RS.MA incident management, RS.AN analysis, RS.CO reporting and communication, RS.MI mitigation
- RC Recover: RC.RP recovery plan execution, RC.CO recovery communication

**NIST SP 800-53 Rev. 5** families: AC access control, AT awareness and training, AU audit and accountability, CA assessment and authorisation, CM configuration management, CP contingency planning, IA identification and authentication, IR incident response, MA maintenance, MP media protection, PE physical and environmental, PL planning, PM program management, PS personnel security, PT PII processing and transparency, RA risk assessment, SA system and services acquisition, SC system and communications protection, SI system and information integrity, SR supply chain risk management.

**ISO/IEC 27001:2022 Annex A**: 93 controls in four themes. A.5 Organizational (A.5.1–A.5.37), A.6 People (A.6.1–A.6.8), A.7 Physical (A.7.1–A.7.14), A.8 Technological (A.8.1–A.8.34). Frequently used ones not already in the tables: A.5.7 threat intelligence, A.5.8 information security in project management, A.5.10 acceptable use, A.5.22 monitoring of supplier services, A.5.35 independent review, A.5.36 compliance with policies, A.6.1 screening, A.6.6 confidentiality agreements, A.7.1–A.7.14 physical controls (usually inherited from the cloud provider, say so rather than map them), A.8.6 capacity management, A.8.18 privileged utility programs, A.8.30 outsourced development, A.8.34 protection during audit testing.

Wording rule for the document: say the architecture is "aligned with" or "mapped to" a framework. Certification and compliance are outcomes of an audit, not of a design document.
