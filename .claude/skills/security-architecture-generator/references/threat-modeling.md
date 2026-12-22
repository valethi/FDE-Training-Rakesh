# Threat modeling and risk method

The method follows NIST SP 800-30 Rev. 1 (risk assessment), uses STRIDE-per-element to identify threats, and uses OWASP lists as a checklist so that common web, API and LLM failures are not missed. Read this whole file at step 3 of the workflow.

## Contents
1. Build the model of the system
2. Identify threats: STRIDE per element
3. OWASP checklists
4. Abuse cases from business rules
5. Score the risk
6. Choose a treatment and score residual risk
7. Writing good threat entries

## 1. Build the model of the system

Before naming any threat, list four things. Take them from the HLSA if one exists, otherwise from the requirements.

- **Elements.** Every external entity (actors, external systems), process (services, agents, LLM calls), data store and data flow. Reuse the HLSA node ids and labels, so a threat's `element` can be found on a diagram.
- **Trust boundaries.** Each place where data or control passes between different levels of trust: internet → edge, user session → API, application → third-party API, application → LLM provider, LLM output → tool execution, workload → regulated data zone, corporate network → cloud, CI/CD → production. Every flow that crosses a boundary deserves threats.
- **Assets.** What an attacker wants or what must not break: regulated data (PHI, PCI, PII), credentials and keys, money-moving actions, decisions with legal effect, audit trails, models and prompts, availability of critical flows. Classify each: Restricted (regulated or catastrophic if disclosed), Confidential, Internal, Public.
- **Security requirements.** Every security, privacy, compliance and audit NFR, and every business rule of the form "must never", "only after approval", "only the owner", "within N days". These become controls or enforcement points, and are traced in the doc.

## 2. Identify threats: STRIDE per element

Apply only the STRIDE categories that fit each element type. This keeps the list focused.

| Element type | S | T | R | I | D | E |
|---|---|---|---|---|---|---|
| External entity (human, external system) | ✓ | | ✓ | | | |
| Process (service, agent, LLM call) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Data store | | ✓ | ✓ (logs) | ✓ | ✓ | |
| Data flow crossing a boundary | | ✓ | | ✓ | ✓ | |

Prompts for each category:
- **Spoofing (authentication).** Stolen or phished credentials, weak service-to-service auth, forged webhooks, impersonated external systems, unauthenticated internal APIs.
- **Tampering (integrity).** Changed requests or payloads, injected content (SQL, prompt, template), poisoned documents or training/RAG data, modified files in object storage, CI/CD pipeline tampering, unsigned artefacts.
- **Repudiation (accountability).** Approvals or decisions with no tamper-evident record, shared accounts, logs that can be edited by the actors they record, AI actions not attributable to a user.
- **Information disclosure (confidentiality).** Over-broad queries (BOLA/IDOR), PHI or PII in logs, prompts or model outputs, verbose errors, unencrypted transport or storage, data sent to an LLM provider without a data-processing agreement, system prompt leakage, cross-tenant leakage.
- **Denial of service (availability).** Unbounded requests, expensive LLM calls (cost DoS), queue flooding, dependency outage with no fallback, ransomware against stores and backups.
- **Elevation of privilege (authorization).** Missing function-level checks, over-privileged service accounts or agent tools, approval-gate bypass, an LLM that can call write tools directly, confused-deputy calls, container escape.

## 3. OWASP checklists

After STRIDE, walk the lists that apply and add a threat for each relevant item not yet covered. Record the OWASP id on the threat (`owasp` field).

**OWASP Top 10:2021** (web applications). Use these ids unless the user's organisation has adopted the 2025 edition, in which case use its ids and say so in the doc.
A01 Broken Access Control · A02 Cryptographic Failures · A03 Injection · A04 Insecure Design · A05 Security Misconfiguration · A06 Vulnerable and Outdated Components · A07 Identification and Authentication Failures · A08 Software and Data Integrity Failures · A09 Security Logging and Monitoring Failures · A10 Server-Side Request Forgery

**OWASP API Security Top 10:2023** (any system exposing or consuming APIs).
API1 Broken Object Level Authorization · API2 Broken Authentication · API3 Broken Object Property Level Authorization · API4 Unrestricted Resource Consumption · API5 Broken Function Level Authorization · API6 Unrestricted Access to Sensitive Business Flows · API7 Server Side Request Forgery · API8 Security Misconfiguration · API9 Improper Inventory Management · API10 Unsafe Consumption of APIs

**OWASP Top 10 for LLM Applications 2025** (any system with an LLM, RAG or agent).
LLM01 Prompt Injection (direct and indirect, e.g. instructions hidden in an uploaded document or email) · LLM02 Sensitive Information Disclosure · LLM03 Supply Chain · LLM04 Data and Model Poisoning · LLM05 Improper Output Handling · LLM06 Excessive Agency · LLM07 System Prompt Leakage · LLM08 Vector and Embedding Weaknesses · LLM09 Misinformation · LLM10 Unbounded Consumption

**OWASP ASVS** sets the verification level for application controls: L1 for low-risk apps, L2 as the default for apps handling sensitive data, L3 for high-value or safety-critical apps. State the target level in the doc. Reference chapters as `ASVS V<n>` (4.0.3 numbering: V1 Architecture, V2 Authentication, V3 Session, V4 Access Control, V5 Validation and Encoding, V6 Stored Cryptography, V7 Error Handling and Logging, V8 Data Protection, V9 Communication, V10 Malicious Code, V11 Business Logic, V12 Files and Resources, V13 API, V14 Configuration). If the organisation uses ASVS 5.0, use its chapter numbers and say so.

For AI systems, also consider the NIST AI RMF (AI 100-1) functions Govern, Map, Measure, Manage when writing the governance controls for model risk, evaluation and human oversight.

## 4. Abuse cases from business rules

Each enforcement-type business rule gives at least one abuse case: "an attacker or a manipulated AI makes the system do X without Y". Examples: payout without adjuster approval; clinical order placed without clinician sign-off; invoice posted to ERP for a vendor not in the master; a coordinator reading a patient outside their panel. Write each as a threat (usually E or T) on the element that enforces the rule, and make sure a control puts a visible enforcement point on a diagram.

## 5. Score the risk

Use a 5 × 5 scale, consistent with NIST SP 800-30 semi-quantitative scoring. Score the *inherent* risk first, assuming none of the controls you are about to propose exist (but counting controls the requirements say already exist).

| Score | Likelihood | Impact |
|---|---|---|
| 1 | Rare: needs insider access plus multiple failures | Negligible: no data exposure, minutes of degradation |
| 2 | Unlikely: needs skilled attacker and specific conditions | Minor: internal data, small number of records, short outage |
| 3 | Possible: known technique, some preconditions | Moderate: confidential data, a few customers affected, hours of outage, minor regulatory notice |
| 4 | Likely: commodity technique, exposed attack surface | Major: regulated data for many people, wrong financial or clinical decisions, reportable breach |
| 5 | Almost certain: automated or already observed in this sector | Severe: mass regulated-data breach, safety harm, large fraud, loss of licence |

Risk = likelihood × impact. Ratings: **Low 1–4, Medium 5–9, High 10–16, Critical 20–25.** The script computes these; don't compute them by hand.

Calibrate: internet-exposed + commodity technique → likelihood 4. Regulated data at scale or money movement → impact ≥ 4. Internal-only, authenticated, low-value → likelihood ≤ 2. Write a short justification in the threat `description` when a score is 5 or 1 on either axis.

## 6. Choose a treatment and score residual risk

- **Mitigate**: add controls (the default). Then score residual likelihood and impact assuming those controls work. Controls usually lower likelihood; only containment controls (encryption, segmentation, backups, tokenisation) lower impact.
- **Accept**: only with a named owner role and a rationale. High or Critical acceptance needs an explicit sign-off note.
- **Transfer**: insurance or contractual (e.g. a SaaS provider's responsibility under a shared-responsibility model). Name the owner and the contract or agreement.
- **Avoid**: remove the feature or data flow (e.g. do not send PHI to the LLM at all).

Target: no Critical residual risk; any High residual risk is listed in the residual-risk section with an owner.

## 7. Writing good threat entries

- Title as "actor + action + asset + consequence": "Attacker injects instructions into an uploaded claim document so the triage agent routes a fraudulent claim to auto-approve".
- One threat per distinct attack path. Merge duplicates found by both STRIDE and OWASP and keep both references.
- Aim for 15–35 threats for a typical system. Fewer usually means boundaries were skipped; many more usually means duplicates.
- Keep it defensive. Describe what could happen and how it is prevented. Don't write exploit code, payloads or step-by-step attack instructions.
