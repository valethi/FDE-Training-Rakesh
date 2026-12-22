# User Stories: Northgate Maintenance Requests

| Version | Date | Status | Author | Source |
|---|---|---|---|---|
| 0.1 | 2026-12-01 | Draft: discovery incomplete | Prepared with Claude for Northgate Homes | 02-discovery-log.md |

## 1. Index
| ID | Story title | Role | Priority | Requirements | Status |
|---|---|---|---|---|---|
| US-01 | Report a fault online | Tenant | Must | FR-REQ-01, FR-REQ-03 | Stated |
| US-02 | Log a request for a tenant | Coordinator | Must | FR-REQ-02, FR-REQ-03 | Stated |
| US-03 | Set priority | Coordinator | Must | FR-TRI-01, FR-TRI-02 | Stated |
| US-04 | Reject a request | Coordinator | Must | FR-TRI-03 | Stated |
| US-05 | Assign by trade | Coordinator | Must | FR-ASG-01 | Confirmed |
| US-06 | Control expensive jobs | Operations Director | Must | FR-APR-01, FR-APR-02 | Stated |
| US-07 | Complete a job | Contractor | Must | FR-CLS-01, FR-CTR-01 | Stated |
| US-08 | Confirm the repair | Tenant | Must | FR-CLS-02, FR-CLS-03, FR-CLS-04 | Confirmed |
| US-09 | Follow progress | Tenant | Must | FR-NOT-01, FR-NOT-02, FR-NOT-03 | Confirmed |
| US-10 | See response times | Operations Director | Should | FR-RPT-01 | Confirmed |
| US-11 | Get text updates | Tenant | Could | FR-NOT-04 | Confirmed |

A story is Stated when any of its requirements is still Stated.

## 2. Stories

### US-01 Report a fault online
> As a tenant, I want to report a fault from my phone or computer browser, so that I can report it without installing anything.

- **Priority:** Must
- **Requirements:** FR-REQ-01, FR-REQ-03
- **Source:** T-12

**Acceptance criteria**
1. Given a tenant using a phone browser, when they submit a request, then the request is recorded without installing an app.
2. Given a tenant using a computer browser, when they submit a request, then the request is recorded.
3. Given a request has been submitted, when a coordinator opens it, then it shows the DR-01 details known so far and the date it was received.

**Open questions:** None

### US-02 Log a request for a tenant
> As a coordinator, I want to log a request on behalf of a tenant who phones, so that their request is held with all the others.

- **Priority:** Must
- **Requirements:** FR-REQ-02, FR-REQ-03
- **Source:** T-12

**Acceptance criteria**
1. Given a tenant has phoned, when a coordinator submits the request for them, then it is recorded against that tenant's property and unit.
2. Given a request has been submitted, when a coordinator opens it, then it shows the DR-01 details known so far and the date it was received.

**Open questions:** None

### US-03 Set priority
> As a coordinator, I want to set a request's priority and mark emergencies, so that emergencies go ahead without waiting for approval.

- **Priority:** Must
- **Requirements:** FR-TRI-01, FR-TRI-02
- **Source:** T-4, T-5, T-6

**Acceptance criteria**
1. Given a new request about a water leak, when the coordinator sets its priority to emergency, then the request is shown as an emergency.
2. Given a coordinator marks a request as an emergency because it is unsafe, when they save it without a reason, then it is not saved and a reason is requested.

**Open questions:** Q-3

### US-04 Reject a request
> As a coordinator, I want to reject a request that is the tenant's responsibility, so that the tenant knows why we won't fix it.

- **Priority:** Must
- **Requirements:** FR-TRI-03
- **Source:** T-7

**Acceptance criteria**
1. Given a request that is the tenant's responsibility, when the coordinator rejects it with a reason, then the tenant is sent that reason.

**Open questions:** None

### US-05 Assign by trade
> As a coordinator, I want to assign a request to a contractor by trade, so that the right person does the work.

- **Priority:** Must
- **Requirements:** FR-ASG-01
- **Source:** T-7

**Acceptance criteria**
1. Given an accepted request that needs a plumber, when the coordinator looks for a contractor, then they can choose from contractors in that trade and assign one.

**Open questions:** None

### US-06 Control expensive jobs
> As an Operations Director, I want to approve non-emergency jobs over £500 before they start and review emergencies afterwards, so that spending is controlled without delaying emergencies.

- **Priority:** Must
- **Requirements:** FR-APR-01, FR-APR-02
- **Source:** T-4

**Acceptance criteria**
1. Given a non-emergency job costing £501, when it has not been approved, then it is held from starting.
2. Given a non-emergency job costing £500, when it is assigned, then no approval is needed.
3. Given a held job, when the Operations Director approves it, then it can start.
4. Given an emergency job costing £501, when it is assigned, then it can start at once and is listed for the Operations Director's review.

**Open questions:** Q-4, Q-10

### US-07 Complete a job
> As a contractor, I want to sign in from my phone, add a photo and mark a job complete, so that the tenant can be asked to confirm it.

- **Priority:** Must
- **Requirements:** FR-CLS-01, FR-CTR-01
- **Source:** T-8, T-17

**Acceptance criteria**
1. Given a job with no photo, when the contractor tries to mark it complete, then it is refused and a photo is requested.
2. Given a job with one photo, when the contractor marks it complete, then it is recorded as complete.
3. Given a contractor using a phone, when they sign in, then they can mark a job complete. Sign-in method: Q-9.

**Open questions:** Q-9

### US-08 Confirm the repair
> As a tenant, I want to confirm that the work is finished, so that my job isn't closed before it is done.

- **Priority:** Must
- **Requirements:** FR-CLS-02, FR-CLS-03, FR-CLS-04
- **Source:** T-8, T-9

**Acceptance criteria**
1. Given an open job, when the contractor marks it complete, then the tenant is asked to confirm and the job stays open.
2. Given a tenant has been asked to confirm, when they confirm, then the job closes.
3. Given a tenant was asked to confirm and has not replied, when 5 days have passed, then the job closes automatically (calendar or working days: Q-6).

**Open questions:** Q-5, Q-6, Q-8

### US-09 Follow progress
> As a tenant, I want to get an email when my request is received, assigned and finished, so that I know it is being followed up.

- **Priority:** Must
- **Requirements:** FR-NOT-01, FR-NOT-02, FR-NOT-03
- **Source:** T-1, T-13

**Acceptance criteria**
1. Given a tenant with an email address, when their request is received, then they are sent an email saying so.
2. Given a request with an agreed date, when it is assigned, then the tenant is emailed that date.
3. Given a tenant with an email address, when the contractor marks the job complete, then the tenant is emailed that the work is finished.

**Open questions:** None

### US-10 See response times
> As an Operations Director, I want to see response times each month, so that I know whether emergencies are attended within 4 hours.

- **Priority:** Should
- **Requirements:** FR-RPT-01
- **Source:** T-2, T-16

**Acceptance criteria**
1. Given jobs were attended last month, when the Operations Director opens the dashboard for that month, then it shows their response times. How response time is measured: Q-11.

**Open questions:** Q-11

### US-11 Get text updates
> As a tenant, I want to get updates by text message, so that I know it is being followed up.

- **Priority:** Could
- **Requirements:** FR-NOT-04
- **Source:** T-1, T-13

**Acceptance criteria:** not written; this is a Could.

**Open questions:** None

## 3. Won't have this time
| Item | Reason | Source |
|---|---|---|
| Contractor ratings | "Not this time" | T-16 |
