# Software Requirements Specification: Northgate Maintenance Requests

| Version | Date | Status | Author | Source |
|---|---|---|---|---|
| 0.1 | 2026-12-01 | Draft: discovery incomplete | Prepared with Claude for Northgate Homes | 02-discovery-log.md |

## 1. Introduction
### 1.1 Purpose and audience
Specifies what the maintenance request system must do, for the people who will build, test and buy it.
### 1.2 Scope
The first release covers reporting, triage, assignment, approval, closure and tenant emails, with contractor access from a phone. See section 8 for exclusions.
### 1.3 Definitions
| Term | Meaning |
|---|---|
| Emergency | A job that meets BR-03. "Urgent" means the same |
| Coordinator | Northgate staff member who triages and assigns requests |
| Contractor | Outside worker who carries out repairs |

## 2. Overview
### 2.1 Context
Replaces a shared spreadsheet. Tenants, coordinators, contractors and the Operations Director use the system. Property, unit and tenant details are held in PropBase.
### 2.2 User roles
| Role | Responsibilities | Access and restrictions |
|---|---|---|
| Tenant | Reports faults, confirms repairs | Not discussed: Q-9 |
| Coordinator (4) | Logs, triages, rejects and assigns requests | Not discussed: Q-9 |
| Contractor (about 25) | Completes jobs with a photo | Not discussed: Q-9 |
| Operations Director | Approves and reviews jobs over £500 | Only this role approves |
### 2.3 Operating environment
Tenants use phone or computer browsers; contractors use phones. Requests arrive around the clock, and serious leaks tend to come at night.
### 2.4 Constraints, assumptions and dependencies
| ID | Type | Description |
|---|---|---|
| C-1 | Constraint | Live before 1 October 2027, the start of the heating season |
| C-2 | Constraint | Tenants must not have to install an app |
| A-1 | Assumption | Every tenant has an email address and reads it |
| D-1 | Dependency | Access to PropBase data |
| D-2 | Dependency | Budget approval |

## 3. Functional requirements

### 3.1 Reporting requests (REQ)
| ID | Requirement | Priority | Rule | Source | Status |
|---|---|---|---|---|---|
| FR-REQ-01 | The system shall allow a tenant to submit a maintenance request from a phone or computer browser. | Must | - | T-12, T-16, T-17 | Confirmed |
| FR-REQ-02 | The system shall allow a coordinator to submit a maintenance request on behalf of a tenant. | Must | - | T-12, T-16, T-17 | Confirmed |
| FR-REQ-03 | The system shall record the DR-01 details for each maintenance request. | Must | - | T-10, T-16 | Stated |

**Acceptance criteria**

*FR-REQ-01*
- Given a tenant using a phone browser, when they submit a request, then the request is recorded without installing an app.
- Given a tenant using a computer browser, when they submit a request, then the request is recorded.

*FR-REQ-02*
- Given a tenant has phoned, when a coordinator submits the request for them, then it is recorded against that tenant's property and unit.

*FR-REQ-03*
- Given a request has been submitted, when a coordinator opens it, then it shows the DR-01 details known so far and the date it was received.

### 3.2 Triage (TRI)
| ID | Requirement | Priority | Rule | Source | Status |
|---|---|---|---|---|---|
| FR-TRI-01 | The system shall allow a coordinator to set the priority of a request, including emergency. | Must | BR-03 | T-5, T-7, T-16, T-17 | Confirmed |
| FR-TRI-02 | When a coordinator classes a request as an emergency because it is unsafe, the system shall require a reason. | Must | BR-03 | T-6, T-16 | Stated |
| FR-TRI-03 | When a coordinator rejects a request as the tenant's responsibility, the system shall send the tenant the reason. | Must | BR-04 | T-7, T-16 | Stated |

**Acceptance criteria**

*FR-TRI-01*
- Given a new request about a water leak, when the coordinator sets its priority to emergency, then the request is shown as an emergency.
- Other priority levels: Q-3.

*FR-TRI-02*
- Given a coordinator marks a request as an emergency because it is unsafe, when they save it without a reason, then it is not saved and a reason is requested.

*FR-TRI-03*
- Given a request that is the tenant's responsibility, when the coordinator rejects it with a reason, then the tenant is sent that reason.

### 3.3 Assignment (ASG)
| ID | Requirement | Priority | Rule | Source | Status |
|---|---|---|---|---|---|
| FR-ASG-01 | The system shall allow a coordinator to assign a request to a contractor chosen by trade. | Must | - | T-7, T-16, T-17 | Confirmed |

**Acceptance criteria**

*FR-ASG-01*
- Given an accepted request that needs a plumber, when the coordinator looks for a contractor, then they can choose from contractors in that trade and assign one.

### 3.4 Approval (APR)
| ID | Requirement | Priority | Rule | Source | Status |
|---|---|---|---|---|---|
| FR-APR-01 | While a non-emergency job costing more than £500 has not been approved by the Operations Director, the system shall hold the job from starting. | Must | BR-01 | T-4, T-16, T-17 | Confirmed |
| FR-APR-02 | When an emergency job costs more than £500, the system shall list it for the Operations Director's review. | Must | BR-02 | T-4, T-16 | Stated |

**Acceptance criteria**

*FR-APR-01*
- Given a non-emergency job costing £501, when it has not been approved, then it is held from starting.
- Given a non-emergency job costing £500, when it is assigned, then no approval is needed.
- Given a held job, when the Operations Director approves it, then it can start.
- Refused approvals and absence: Q-10. Source of the cost: Q-4.

*FR-APR-02*
- Given an emergency job costing £501, when it is assigned, then it can start at once and is listed for the Operations Director's review.

### 3.5 Completion and closure (CLS)
| ID | Requirement | Priority | Rule | Source | Status |
|---|---|---|---|---|---|
| FR-CLS-01 | The system shall require at least one photo before a contractor can mark a job complete. | Must | - | T-8, T-16, T-17 | Confirmed |
| FR-CLS-02 | When a contractor marks a job complete, the system shall ask the tenant to confirm that the work is finished. | Must | BR-05 | T-8, T-9, T-16, T-17 | Confirmed |
| FR-CLS-03 | When the tenant confirms that the work is finished, the system shall close the job. | Must | BR-05 | T-8, T-9, T-16, T-17 | Confirmed |
| FR-CLS-04 | If the tenant has not replied within 5 days of the confirmation request, then the system shall close the job. | Must | BR-05 | T-8, T-9, T-16, T-17 | Confirmed |

**Acceptance criteria**

*FR-CLS-01*
- Given a job with no photo, when the contractor tries to mark it complete, then it is refused and a photo is requested.
- Given a job with one photo, when the contractor marks it complete, then it is recorded as complete.

*FR-CLS-02*
- Given an open job, when the contractor marks it complete, then the tenant is asked to confirm and the job stays open.
- Tenants without email: Q-8.

*FR-CLS-03*
- Given a tenant has been asked to confirm, when they confirm, then the job closes.
- If the tenant says the work isn't fixed: Q-5.

*FR-CLS-04*
- Given a tenant was asked to confirm and has not replied, when 5 days have passed, then the job closes automatically (calendar or working days: Q-6).

### 3.6 Contractor access (CTR)
| ID | Requirement | Priority | Rule | Source | Status |
|---|---|---|---|---|---|
| FR-CTR-01 | The system shall allow a contractor to sign in from a phone. | Must | - | T-17 | Stated |

**Acceptance criteria**

*FR-CTR-01*
- Given a contractor using a phone, when they sign in, then they can mark a job complete. Sign-in method: Q-9.

### 3.7 Tenant updates (NOT)
| ID | Requirement | Priority | Rule | Source | Status |
|---|---|---|---|---|---|
| FR-NOT-01 | When a request is received, the system shall email the tenant. | Must | - | T-13, T-16, T-17 | Confirmed |
| FR-NOT-02 | When a request is assigned, the system shall email the tenant the date of the work. | Must | - | T-13, T-16, T-17 | Confirmed |
| FR-NOT-03 | When a job is marked complete, the system shall email the tenant that the work is finished. | Must | - | T-13, T-16, T-17 | Confirmed |
| FR-NOT-04 | The system shall send tenant updates by text message. | Could | - | T-13, T-16, T-17 | Confirmed |

**Acceptance criteria**

*FR-NOT-01*
- Given a tenant with an email address, when their request is received, then they are sent an email saying so.

*FR-NOT-02*
- Given a request with an agreed date, when it is assigned, then the tenant is emailed that date.

*FR-NOT-03*
- Given a tenant with an email address, when the contractor marks the job complete, then the tenant is emailed that the work is finished.

### 3.8 Reporting on performance (RPT)
| ID | Requirement | Priority | Rule | Source | Status |
|---|---|---|---|---|---|
| FR-RPT-01 | The system shall show a monthly dashboard of response times. | Should | - | T-16, T-17 | Confirmed |

**Acceptance criteria**

*FR-RPT-01*
- Given jobs were attended last month, when the Operations Director opens the dashboard for that month, then it shows their response times. How response time is measured: Q-11.

## 4. Business rules
| ID | Rule | Applied by |
|---|---|---|
| BR-01 | A non-emergency job costing more than £500 needs the Operations Director's approval before work starts | FR-APR-01 |
| BR-02 | An emergency job may start without approval; if it costs more than £500 the Operations Director reviews it afterwards | FR-APR-02 |
| BR-03 | An emergency is no heating between 1 October and 31 March, a water leak, no power, or anything the coordinator judges unsafe | FR-TRI-01, FR-TRI-02 |
| BR-04 | A request that is the tenant's responsibility is rejected and the tenant is told why | FR-TRI-03 |
| BR-05 | A completed job closes when the tenant confirms, or automatically after 5 days without a reply | FR-CLS-02, FR-CLS-03, FR-CLS-04 |
| BR-06 | A tenant's personal data is deleted 2 years after they leave | NFR-01 |

## 5. Data requirements
| ID | Data | Contents | Sensitivity | Retention | Source |
|---|---|---|---|---|---|
| DR-01 | Maintenance request | Property, unit, tenant contact details, description, photos, category, priority, assigned contractor, cost, date of every step | Contains personal data | Personal data deleted 2 years after the tenant leaves (BR-06) | T-10, T-14 |

## 6. External interfaces
| ID | System | Purpose | Direction | Frequency | If unavailable | Owner |
|---|---|---|---|---|---|---|
| INT-01 | PropBase | Holds properties, units and tenants | Q-2 | Q-2 | Not discussed: Q-2 | Q-2 |

## 7. Non-functional requirements
| ID | Category | Requirement, with measure and conditions | Priority | Source | Status |
|---|---|---|---|---|---|
| NFR-01 | Privacy | The system shall delete a tenant's personal data 2 years after the tenant leaves. | Not set | T-14 | Stated |

**Categories without an agreed target**
| Category | What is known | Question |
|---|---|---|
| Availability | Tenants report around the clock; outages at night would hurt most | Q-7 |
| Security, performance, accessibility, growth | Not discussed. About 1,900 requests last quarter; some older tenants prefer to phone | Q-9 |

## 8. Out of scope for this release
| Item | Reason | Source |
|---|---|---|
| Contractor ratings | "Not this time" | T-16 |
| Contractor invoices and the finance system | Left out for now | T-11 |

## 9. Open questions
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

## 10. Traceability
See 07-rtm.md.
