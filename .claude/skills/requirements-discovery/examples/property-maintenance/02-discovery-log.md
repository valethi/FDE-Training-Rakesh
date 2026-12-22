# Discovery Log: Northgate Maintenance Requests

| Item | Value |
|---|---|
| Organisation / domain | Northgate Homes (fictional) / residential property |
| Started / last updated | 2026-12-01 / 2026-12-01 |
| Last answer recorded | T-17 |
| Current focus | Paused at the user's request |
| Next question | If a tenant says the work isn't fixed, what should happen? (Q-5) |

**Statuses:** Confirmed, Stated, Proposed, Open. Only Confirmed and Stated items may enter the requirement and rule tables. Disputed items go in Conflicts and undefined terms in Open questions.

## 1. Sources
| ID | Who or what | Role / authority | Date |
|---|---|---|---|
| T-1 to T-17 | Priya Nair | Operations Director, decision-maker | 2026-12-01 |
| DOC-1 | Email from Tom Alder | Lead coordinator | 2026-12-01 (supplied) |

## 2. Coverage
| Area | State | What is missing |
|---|---|---|
| Problem and objectives | Played back in part | Emergency response baseline (Q-1), meaning of "attended" (Q-11) |
| Stakeholders and roles | In progress | Coordinators, contractors and tenants not heard directly |
| Workflow | Played back | Tenant disputes (Q-5), refused approvals (Q-10) |
| Functional needs | Played back | |
| Business rules | In progress | Calendar or working days (Q-6), cost source (Q-4) |
| Data | In progress | Priority levels (Q-3) |
| Integrations | In progress | How PropBase can be reached (Q-2) |
| Non-functional needs | In progress | Availability target (Q-7); others not discussed (Q-9) |
| Constraints, assumptions, dependencies, risks | In progress | Budget |
| Scope and priorities | Played back | |

## 3. Problem and goals
**Problem:** Maintenance requests arrive by phone and email, are typed into a spreadsheet and get lost. Last quarter 63 of about 1,900 requests led to complaints that nobody followed up. (T-1, Stated)

| ID | Goal | Measure and target | Baseline | Source | Status |
|---|---|---|---|---|---|
| G-1 | Stop losing requests | Fewer than 10 no-follow-up complaints a quarter, six months after launch | 63 last quarter | T-1, T-2 | Stated |
| G-2 | Attend emergencies quickly | Emergency jobs attended within 4 hours, six months after launch | Unknown (Q-1) | T-2, T-5 | Stated |

## 4. Stakeholders
| ID | Name or group | Role | Responsibilities and interest | Decides on | Heard directly? | Source |
|---|---|---|---|---|---|---|
| SH-1 | Priya Nair | Operations Director | Approves jobs over £500; wants fewer complaints | Scope, rules, priorities | Yes | T-3, T-4 |
| SH-2 | Tom Alder | Lead coordinator | Leads triage; worried about jobs staying open | Not established | Email only | T-3, DOC-1 |
| SH-3 | Coordinators (4, led by Tom) | Coordinator | Triage, assign, chase, close | Emergency status | No | T-3, T-5, T-7 |
| SH-4 | Contractors (about 25) | Contractor | Carry out and evidence the work | None | No | T-3, T-8 |
| SH-5 | Tenants | Tenant | Report faults, confirm repairs | Whether work is finished | No | T-3, T-8 |
| SH-6 | IT | Technical owner | Availability target | Not established | No | T-14 |

## 5. Workflow
**Today:** 1. Tenant phones or emails. 2. Coordinator types it into a spreadsheet; requests get lost here. 3. Coordinator triages, assigns and chases. 4. Contractor does the work. 5. Coordinator closes the job when the contractor says it is done (DOC-1).

**Wanted:** 1. Tenant reports by browser, or a coordinator logs it. 2. Coordinator rejects with a reason, or sets a priority. 3. Coordinator assigns a contractor by trade. 4. A non-emergency job over £500 waits for approval. 5. Contractor does the work, adds a photo and marks it complete. 6. Tenant confirms, or 5 days pass, and the job closes.

**Exceptions:** Emergencies start without approval and are reviewed afterwards if over £500 (T-4).

## 6. Requirements
| ID | Type | Requirement | Priority | Supports | Source | Status |
|---|---|---|---|---|---|---|
| BRQ-01 | Business | Hold every maintenance request in one shared record, however it was reported | Must | G-1 | T-1, T-12, T-17 | Confirmed |
| BRQ-02 | Business | Identify emergencies and send them to a contractor without waiting for approval | Must | G-2 | T-4, T-5, T-17 | Confirmed |
| BRQ-03 | Business | Control spending on expensive jobs | Must | Existing control | T-4, T-17 | Confirmed |
| BRQ-04 | Business | Keep tenants informed and close jobs only when the work is confirmed or the waiting time ends | Must | G-1 | T-8, T-13, T-17 | Confirmed |
| BRQ-05 | Business | See how quickly jobs are responded to | Should | G-2 | T-16, T-17 | Confirmed |
| FR-REQ-01 | Functional | The system shall allow a tenant to submit a maintenance request from a phone or computer browser. | Must | BRQ-01 | T-12, T-16, T-17 | Confirmed |
| FR-REQ-02 | Functional | The system shall allow a coordinator to submit a maintenance request on behalf of a tenant. | Must | BRQ-01 | T-12, T-16, T-17 | Confirmed |
| FR-REQ-03 | Functional | The system shall record the DR-01 details for each maintenance request. | Must | BRQ-01 | T-10, T-16 | Stated |
| FR-TRI-01 | Functional | The system shall allow a coordinator to set the priority of a request, including emergency. | Must | BRQ-02 | T-5, T-7, T-16, T-17 | Confirmed |
| FR-TRI-02 | Functional | When a coordinator classes a request as an emergency because it is unsafe, the system shall require a reason. | Must | BRQ-02 | T-6, T-16 | Stated |
| FR-TRI-03 | Functional | When a coordinator rejects a request as the tenant's responsibility, the system shall send the tenant the reason. | Must | BRQ-04 | T-7, T-16 | Stated |
| FR-ASG-01 | Functional | The system shall allow a coordinator to assign a request to a contractor chosen by trade. | Must | BRQ-02 | T-7, T-16, T-17 | Confirmed |
| FR-APR-01 | Functional | While a non-emergency job costing more than £500 has not been approved by the Operations Director, the system shall hold the job from starting. | Must | BRQ-03 | T-4, T-16, T-17 | Confirmed |
| FR-APR-02 | Functional | When an emergency job costs more than £500, the system shall list it for the Operations Director's review. | Must | BRQ-03 | T-4, T-16 | Stated |
| FR-CLS-01 | Functional | The system shall require at least one photo before a contractor can mark a job complete. | Must | BRQ-04 | T-8, T-16, T-17 | Confirmed |
| FR-CLS-02 | Functional | When a contractor marks a job complete, the system shall ask the tenant to confirm that the work is finished. | Must | BRQ-04 | T-8, T-9, T-16, T-17 | Confirmed |
| FR-CLS-03 | Functional | When the tenant confirms that the work is finished, the system shall close the job. | Must | BRQ-04 | T-8, T-9, T-16, T-17 | Confirmed |
| FR-CLS-04 | Functional | If the tenant has not replied within 5 days of the confirmation request, then the system shall close the job. | Must | BRQ-04 | T-8, T-9, T-16, T-17 | Confirmed |
| FR-CTR-01 | Functional | The system shall allow a contractor to sign in from a phone. | Must | BRQ-04 | T-17 | Stated |
| FR-NOT-01 | Functional | When a request is received, the system shall email the tenant. | Must | BRQ-04 | T-13, T-16, T-17 | Confirmed |
| FR-NOT-02 | Functional | When a request is assigned, the system shall email the tenant the date of the work. | Must | BRQ-04 | T-13, T-16, T-17 | Confirmed |
| FR-NOT-03 | Functional | When a job is marked complete, the system shall email the tenant that the work is finished. | Must | BRQ-04 | T-13, T-16, T-17 | Confirmed |
| FR-NOT-04 | Functional | The system shall send tenant updates by text message. | Could | BRQ-04 | T-13, T-16, T-17 | Confirmed |
| FR-RPT-01 | Functional | The system shall show a monthly dashboard of response times. | Should | BRQ-05 | T-16, T-17 | Confirmed |
| NFR-01 | Privacy | The system shall delete a tenant's personal data 2 years after the tenant leaves. | Not set | BR-06 | T-14 | Stated |

## 7. Business rules
| ID | Rule | Boundary and exceptions | Owner | Source | Status |
|---|---|---|---|---|---|
| BR-01 | A non-emergency job costing more than £500 needs the Operations Director's approval before work starts | Exactly £500 needs no approval ("over £500") | SH-1 | T-4, T-17 | Confirmed |
| BR-02 | An emergency job may start without approval; if it costs more than £500 the Operations Director reviews it afterwards | | SH-1 | T-4 | Stated |
| BR-03 | An emergency is no heating between 1 October and 31 March, a water leak, no power, or anything the coordinator judges unsafe | A judgement of "unsafe" needs a noted reason | SH-1 | T-5, T-6 | Stated |
| BR-04 | A request that is the tenant's responsibility is rejected and the tenant is told why | | SH-1 | T-7 | Stated |
| BR-05 | A completed job closes when the tenant confirms, or automatically after 5 days without a reply | Calendar or working days: Q-6. Tenant disagrees: Q-5 | SH-1 | T-8, T-9, T-17 | Confirmed |
| BR-06 | A tenant's personal data is deleted 2 years after they leave | | Not established | T-14 | Stated |

## 8. Data and integrations
| ID | Data item or system | Details (contents, sensitivity, retention / direction, frequency, failure) | Owner | Source | Status |
|---|---|---|---|---|---|
| DR-01 | Maintenance request | Property, unit, tenant contact details, description, photos, category, priority, assigned contractor, cost, date of every step. Contains personal data; see BR-06 | Not established | T-10, T-14 | Stated |
| INT-01 | PropBase | Holds properties, units and tenants. Access, direction and frequency: Q-2 | Not established | T-11 | Stated |

## 9. Scope
- **In:** reporting, triage, assignment, approval, closure, tenant emails (T-16); contractor phone sign-in (T-17); response-time dashboard as a Should; text messages as a Could (T-16)
- **Out:** contractor ratings (T-16); contractor invoices and the finance system (T-11)

## 10. Constraints, assumptions, dependencies, risks
| ID | Description | Impact | Owner | Source | Status |
|---|---|---|---|---|---|
| C-1 | Live before 1 October 2027, the start of the heating season | Fixes the scope of the first release | SH-1 | T-15 | Stated |
| C-2 | Tenants must not have to install an app | Browser access for tenants | SH-1 | T-12 | Stated |
| A-1 | Every tenant has an email address and reads it | Tenants without email would miss updates and confirmation requests (Q-8) | SH-2 | T-13 | Open |
| D-1 | Access to PropBase data | Without it, tenants and units would have to be entered by hand | Not established | T-11 | Open |
| D-2 | Budget approval | Work cannot be committed | SH-1 | T-15 | Open |
| R-1 | Late budget approval threatens the 1 October 2027 date | The service would miss the heating season | SH-1 | T-15 | Open |
| R-2 | Coordinators may keep closing jobs early, as they do now | BR-05 would not be followed | SH-1 | DOC-1, T-9 | Open |

## 11. Conflicts and decisions
| ID | Position 1 (source) | Position 2 (source) | Decision | Decided by | Affects |
|---|---|---|---|---|---|
| CF-1 | Jobs close when the tenant confirms, or after 5 days (T-8) | Jobs close as soon as the contractor is done (DOC-1) | Position 1 | Priya Nair, T-9 | BR-05, FR-CLS-02, FR-CLS-03, FR-CLS-04 |

## 12. Open questions
| ID | Question | Why it matters | Impact | Suggested owner | State |
|---|---|---|---|---|---|
| Q-1 | How quickly are emergencies attended today? | G-2 has no baseline | Medium | SH-2 | Open |
| Q-2 | How can PropBase data be reached, how often does it change, and who looks after it? | Shapes how tenants and units are identified | High | SH-6 | Open |
| Q-3 | Which priority levels exist besides emergency? | Needed for triage and reporting | Medium | SH-2 | Open |
| Q-4 | Who supplies a job's cost, and when? | The £500 rule can't work without it | High | SH-1 | Open |
| Q-5 | What happens if the tenant says the work isn't fixed? | The closure process is incomplete | High | SH-1 | Open |
| Q-6 | Are the 5 days calendar or working days? | Changes when jobs close | Medium | SH-1 | Open |
| Q-7 | What availability is needed, especially at night? | Emergencies are reported at night | High | SH-6 | Open |
| Q-8 | How are tenants without email kept informed and asked to confirm? | Some tenants always phone | High | SH-2 | Open |
| Q-9 | What is needed for security and sign-in, performance, accessibility and growth? | Not yet discussed | High | SH-1, SH-6 | Open |
| Q-10 | What happens when approval is refused, or the Operations Director is away? | Jobs could wait indefinitely | High | SH-1 | Open |
| Q-11 | What counts as "attended", and when do the 4 hours start? | G-2 can't be measured without it | Medium | SH-1 | Open |

## 13. Proposed, not accepted
| Idea | Why suggested | Asked in | Answer |
|---|---|---|---|
| Installed tenant app | User's opening request | Before T-12 | Withdrawn by the user in T-12 in favour of a browser |

## 14. Glossary
| Term | Agreed meaning | Source |
|---|---|---|
| Emergency | A job that meets BR-03. "Urgent" means the same | T-5 |
| Coordinator | Northgate staff member who triages and assigns requests | T-3 |
| Contractor | Outside worker who carries out repairs | T-3 |

## 15. Change history
| Date | ID | Change | Reason and source |
|---|---|---|---|
| 2026-12-01 | C-2 | "App" replaced by browser access | T-12 |
| 2026-12-01 | FR-CTR-01 | Added at playback | T-17 |
