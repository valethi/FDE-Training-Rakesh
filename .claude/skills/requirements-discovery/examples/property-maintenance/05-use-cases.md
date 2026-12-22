# Use Cases: Northgate Maintenance Requests

| Version | Date | Status | Author | Source |
|---|---|---|---|---|
| 0.1 | 2026-12-01 | Draft: discovery incomplete | Prepared with Claude for Northgate Homes | 02-discovery-log.md |

## 1. Index
| ID | Use case | Primary actor | Priority | Requirements |
|---|---|---|---|---|
| UC-01 | Report a fault | Tenant | Must | FR-REQ-01, FR-REQ-02, FR-REQ-03, FR-NOT-01, INT-01, DR-01 |
| UC-02 | Triage and assign a request | Coordinator | Must | FR-TRI-01, FR-TRI-02, FR-TRI-03, FR-ASG-01, FR-NOT-02 |
| UC-03 | Approve an expensive job | Operations Director | Must | FR-APR-01, FR-APR-02 |
| UC-04 | Complete and close a job | Contractor | Must | FR-CLS-01, FR-CLS-02, FR-CLS-03, FR-CLS-04, FR-CTR-01, FR-NOT-03 |

## 2. Use cases

### UC-01 Report a fault

| Field | Value |
|---|---|
| Goal | Get a fault on record |
| Primary actor | Tenant |
| Other actors | Coordinator, PropBase |
| Trigger | A tenant notices a fault |
| Before | The tenant's property and unit are known (Q-2) |
| After | The request is recorded and the tenant has been emailed |
| Priority | Must |
| Requirements and rules | FR-REQ-01, FR-REQ-02, FR-REQ-03, FR-NOT-01, INT-01, DR-01 |

**Main flow**
1. The tenant opens the service in a phone or computer browser.
2. The tenant describes the fault and adds photos.
3. The system records the request and the date received.
4. The system emails the tenant that it has been received.

**Alternative flows**
- **1a. The tenant phones:** 1. A coordinator enters the request for them. 2. Continues at step 3.

**Exception flows**
- **4a. The tenant has no email address:** Not decided: Q-8

### UC-02 Triage and assign a request

| Field | Value |
|---|---|
| Goal | Send the request to the right contractor |
| Primary actor | Coordinator |
| Other actors | Tenant, contractor |
| Trigger | A new request is recorded |
| Before | The request has not been triaged |
| After | A contractor is assigned and the tenant knows the date |
| Priority | Must |
| Requirements and rules | FR-TRI-01, FR-TRI-02, FR-TRI-03, FR-ASG-01, FR-NOT-02, BR-03, BR-04 |

**Main flow**
1. The coordinator checks that the fault is Northgate's to fix.
2. The coordinator sets the priority.
3. The coordinator assigns a contractor by trade.
4. The system emails the tenant the date of the work.

**Alternative flows**
- **1a. It is the tenant's responsibility:** 1. The coordinator rejects it with a reason. 2. The system sends the tenant the reason. Ends.
- **2a. It is an emergency under BR-03:** 1. The coordinator marks it as an emergency. 2. Continues at step 3; no approval is needed before work starts.
- **3a. A non-emergency job costs more than £500:** 1. The job is held; see UC-03.

**Exception flows**
- **2b. Marked unsafe without a reason:** The system asks for the reason before saving.

### UC-03 Approve an expensive job

| Field | Value |
|---|---|
| Goal | Control spending on jobs over £500 |
| Primary actor | Operations Director |
| Other actors | Coordinator |
| Trigger | A non-emergency job costs more than £500 |
| Before | The cost is recorded (Q-4) |
| After | The job can start |
| Priority | Must |
| Requirements and rules | FR-APR-01, FR-APR-02, BR-01, BR-02 |

**Main flow**
1. The system holds the job.
2. The Operations Director reviews the job and its cost.
3. The Operations Director approves it.
4. The system lets the job start.

**Alternative flows**
- **1a. It is an emergency:** 1. The job starts without approval. 2. The system lists it for review afterwards. Ends.

**Exception flows**
- **3a. Approval is refused:** Not decided: Q-10
- **2a. The Operations Director is away:** Not decided: Q-10

### UC-04 Complete and close a job

| Field | Value |
|---|---|
| Goal | Finish the job with proof and the tenant's agreement |
| Primary actor | Contractor |
| Other actors | Tenant |
| Trigger | The repair is done |
| Before | The job is assigned and allowed to start |
| After | The job is closed |
| Priority | Must |
| Requirements and rules | FR-CLS-01, FR-CLS-02, FR-CLS-03, FR-CLS-04, FR-CTR-01, FR-NOT-03, BR-05 |

**Main flow**
1. The contractor signs in from a phone.
2. The contractor adds a photo and marks the job complete.
3. The system emails the tenant that the work is finished and asks them to confirm.
4. The tenant confirms.
5. The system closes the job.

**Alternative flows**
- **4a. No reply within 5 days (Q-6):** 1. The system closes the job automatically. Ends.

**Exception flows**
- **2a. No photo:** The system refuses completion and asks for one.
- **4b. The tenant says it isn't fixed:** Not decided: Q-5

## 3. Open questions
| ID | Question | Use case and step |
|---|---|---|
| Q-2 | How can PropBase data be reached, how often does it change, and who looks after it? | UC-01, before |
| Q-4 | Who supplies a job's cost, and when? | UC-03, before |
| Q-5 | What happens if the tenant says the work isn't fixed? | UC-04, 4b |
| Q-6 | Are the 5 days calendar or working days? | UC-04, 4a |
| Q-8 | How are tenants without email kept informed and asked to confirm? | UC-01, 4a; UC-04, step 3 |
| Q-10 | What happens when approval is refused, or the Operations Director is away? | UC-03, 2a and 3a |
