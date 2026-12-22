# Business Requirements Document: Northgate Maintenance Requests

| Version | Date | Status | Author | Source |
|---|---|---|---|---|
| 0.1 | 2026-12-01 | Draft: discovery incomplete | Prepared with Claude for Northgate Homes | 02-discovery-log.md |

## 1. Executive summary
Northgate loses track of tenants' maintenance requests. Last quarter, 63 of about 1,900 requests led to complaints that nobody had followed up. Northgate wants every request held in one shared record, emergencies attended within 4 hours, and jobs closed only when the tenant confirms the work or has had 5 days to reply. The aim is fewer than 10 such complaints a quarter.

The service must be live before 1 October 2027. The budget has not been approved, and 11 questions are open, 7 of them high impact.

## 2. Background and problem
Tenants phone or email. Four coordinators type requests into a spreadsheet, assign about 25 outside contractors and chase the work. Requests get lost along the way. Response times for emergencies are not known today (Q-1).

## 3. Business goals
| ID | Goal | Measure and target | Baseline | Target date | Source |
|---|---|---|---|---|---|
| G-1 | Stop losing requests | Fewer than 10 no-follow-up complaints a quarter | 63 last quarter | Six months after launch | T-1, T-2 |
| G-2 | Attend emergencies quickly | Emergency jobs attended within 4 hours (Q-11) | Unknown (Q-1) | Six months after launch | T-2, T-5 |

## 4. Scope
**In scope**
- Reporting by tenants, or by coordinators on their behalf
- Triage, assignment, approval and closure
- Email updates to tenants, and text messages if time allows
- Contractor access from a phone
- Monthly response-time dashboard, which should follow

**Out of scope**
- Contractor ratings: not this time (T-16)
- Contractor invoices and the finance system: left out for now (T-11)

## 5. Stakeholders
| ID | Stakeholder | Role | Responsibilities | Decision authority |
|---|---|---|---|---|
| SH-1 | Priya Nair | Operations Director | Approves jobs over £500 | Scope, rules, priorities |
| SH-2 | Tom Alder | Lead coordinator | Leads the coordinators | Not established |
| SH-3 | Coordinators (4, led by Tom Alder) | Coordinator | Triage, assign, chase, close | Emergency status |
| SH-4 | Contractors (about 25) | Contractor | Carry out and evidence the work | None |
| SH-5 | Tenants | Tenant | Report faults, confirm repairs | Whether work is finished |
| SH-6 | IT | Technical owner | Availability target | Not established |

## 6. Business process
**Current:** 1. Tenant phones or emails. 2. Coordinator types it into a spreadsheet. 3. Coordinator triages, assigns and chases. 4. Contractor does the work. 5. Coordinator closes the job when the contractor says it is done.

**Future:** 1. Tenant reports by browser, or a coordinator logs it. 2. Coordinator rejects with a reason, or sets a priority. 3. Coordinator assigns by trade. 4. Non-emergency jobs over £500 wait for approval. 5. Contractor finishes with a photo. 6. Tenant confirms, or 5 days pass, and the job closes.

## 7. Business requirements
| ID | The business needs to ... | Supports | Priority | Source | Status |
|---|---|---|---|---|---|
| BRQ-01 | Hold every maintenance request in one shared record, however it was reported | G-1 | Must | T-1, T-12, T-17 | Confirmed |
| BRQ-02 | Identify emergencies and send them to a contractor without waiting for approval | G-2 | Must | T-4, T-5, T-17 | Confirmed |
| BRQ-03 | Control spending on expensive jobs | Existing control | Must | T-4, T-17 | Confirmed |
| BRQ-04 | Keep tenants informed and close jobs only when the work is confirmed or the waiting time ends | G-1 | Must | T-8, T-13, T-17 | Confirmed |
| BRQ-05 | See how quickly jobs are responded to | G-2 | Should | T-16, T-17 | Confirmed |

## 8. Business rules
| ID | Rule | Exceptions | Owner | Source |
|---|---|---|---|---|
| BR-01 | A non-emergency job costing more than £500 needs the Operations Director's approval before work starts | Exactly £500 needs no approval ("over £500") | Priya Nair | T-4, T-17 |
| BR-02 | An emergency job may start without approval; if it costs more than £500 the Operations Director reviews it afterwards | - | Priya Nair | T-4 |
| BR-03 | An emergency is no heating between 1 October and 31 March, a water leak, no power, or anything the coordinator judges unsafe | A judgement of "unsafe" needs a noted reason | Priya Nair | T-5, T-6 |
| BR-04 | A request that is the tenant's responsibility is rejected and the tenant is told why | - | Priya Nair | T-7 |
| BR-05 | A completed job closes when the tenant confirms, or automatically after 5 days without a reply | Calendar or working days: Q-6. Tenant disagrees: Q-5 | Priya Nair | T-8, T-9, T-17 |
| BR-06 | A tenant's personal data is deleted 2 years after they leave | - | Not established | T-14 |

## 9. Benefits and costs
The expected benefit is in section 3. Costs and financial benefits: not discussed; the budget is not yet approved (D-2).

## 10. Constraints, assumptions and dependencies
| ID | Type | Description | Impact | Owner |
|---|---|---|---|---|
| C-1 | Constraint | Live before 1 October 2027, the start of the heating season | Fixes the scope of the first release | Priya Nair |
| C-2 | Constraint | Tenants must not have to install an app | Browser access for tenants | Priya Nair |
| A-1 | Assumption | Every tenant has an email address and reads it | Tenants without email would miss updates and confirmation requests (Q-8) | Tom Alder |
| D-1 | Dependency | Access to PropBase data | Without it, tenants and units would have to be entered by hand | Not established |
| D-2 | Dependency | Budget approval | Work cannot be committed | Priya Nair |

## 11. Risks
| ID | Risk | Likelihood | Impact | Response | Owner |
|---|---|---|---|---|---|
| R-1 | Late budget approval threatens the 1 October 2027 date | Not assessed | The service would miss the heating season | Not agreed | Priya Nair |
| R-2 | Coordinators may keep closing jobs early, as they do now | Not assessed | BR-05 would not be followed | Priya Nair will talk to Tom Alder (T-9) | Priya Nair |

## 12. Open questions
| ID | Question | Impact | Suggested owner |
|---|---|---|---|
| Q-1 | How quickly are emergencies attended today? | Medium | Tom Alder |
| Q-2 | How can PropBase data be reached, how often does it change, and who looks after it? | High | IT |
| Q-3 | Which priority levels exist besides emergency? | Medium | Tom Alder |
| Q-4 | Who supplies a job's cost, and when? | High | Priya Nair |
| Q-5 | What happens if the tenant says the work isn't fixed? | High | Priya Nair |
| Q-6 | Are the 5 days calendar or working days? | Medium | Priya Nair |
| Q-7 | What availability is needed, especially at night? | High | IT |
| Q-8 | How are tenants without email kept informed and asked to confirm? | High | Tom Alder |
| Q-9 | What is needed for security and sign-in, performance, accessibility and growth? | High | Priya Nair, IT |
| Q-10 | What happens when approval is refused, or the Operations Director is away? | High | Priya Nair |
| Q-11 | What counts as "attended", and when do the 4 hours start? | Medium | Priya Nair |

## 13. Glossary
| Term | Meaning |
|---|---|
| Emergency | A job that meets BR-03. "Urgent" means the same |
| Coordinator | Northgate staff member who triages and assigns requests |
| Contractor | Outside worker who carries out repairs |

## 14. Approval
| Name | Role | Decision | Date |
|---|---|---|---|
| | | | |
