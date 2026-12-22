# Implementation Brief: Job approval

| Date | Status | Sources |
|---|---|---|
| 2026-12-01 | Agreed by Priya Nair | 01-requirements.md, existing code |

## 1. Summary
Non-emergency jobs over £500 are held until the Operations Director approves or refuses them. The job's status carries the hold, so "start" has one simple rule: only a ready job can start.

## 2. Requirements in scope
| ID | Behaviour | Affects | How it will be tested |
|---|---|---|---|
| FR-APR-01 | Hold until approved | Rules, start, database | AC-1, AC-2 unit and API |
| FR-APR-02 | List costly emergencies | New endpoint | AC-3 API |
| FR-APR-03 | Record the decision | New table | AC-4 API and database |

**Out of scope:** notifications, changing a job's cost.

## 3. Questions and answers
These were asked together before any code was written, because each one changes the design.

| # | Question | Options and effect | Answer | Answered by |
|---|---|---|---|---|
| Q1 | What happens when approval is refused? | (a) The job ends. (b) It returns to the coordinator to change. Decides the statuses and whether cost can be edited | (a), and a reason is required | Priya Nair |
| Q2 | What about existing jobs over £500 that haven't started? | (a) Hold them too. (b) Let them go ahead. Decides the migration | (a) | Priya Nair |

Q1 became **AC-6**: a refusal needs a reason, and a refused job can't start or be approved.

One question didn't block the work and is reported at the end: does a reviewed emergency leave the list?

## 4. Current state
Python service with four layers: `domain`, `service`, `repository`, `http`. Roles are checked in the service. SQL migrations are numbered files. All existing tests passed before the change.

## 5. Impact
| Existing item | Used by | Change | Risk and safeguard |
|---|---|---|---|
| `Status` | Service, web page | Two new values | The page prints any status as text |
| `JobService.create` | HTTP layer | First status now depends on cost | Jobs at or under the limit behave as before (AC-2) |
| `JobService.start` | HTTP layer | None needed: it already requires `ready` | AC-1 proves the hold |
| `jobs` table | Repository | Waiting jobs over the limit are updated | Migration test with rows made before the change |

## 6. Design
**Structure:** the limit and the decision to hold live in `domain.py`. Nothing else knows the £500 figure except the one-off migration.

**Data:** `approval_decisions`, with the job as primary key, so a job can only be decided once. Amounts are whole pence.

**Interfaces:**
| Method and path | Purpose | Who may use it | Errors |
|---|---|---|---|
| `POST /api/jobs/{id}/approval` | Approve | Operations Director | 403, 404, 409 |
| `POST /api/jobs/{id}/refusal` | Refuse, with a reason | Operations Director | 400, 403, 404, 409 |
| `GET /api/jobs/for-review` | Emergencies over the limit | Operations Director | 403 |

**Rules and states:** `awaiting_approval` becomes `ready` or `refused`. `ready` becomes `started`. Anything else is a conflict.

**Failure behaviour:** two decisions at once are settled by a conditional update. The first wins and the second gets 409. Status and decision are saved in one transaction.

**Security:** the person deciding comes from the session, never the request. Unknown fields are refused, so nobody can send their own `status`.

**Technology choices:** none new.

## 7. Plan
| Slice | Delivers | Requirements | Depends on | Finished when |
|---|---|---|---|---|
| 1 | Hold and approve, from database to API | FR-APR-01, FR-APR-03 | - | AC-1, AC-2, AC-4, AC-5 pass |
| 2 | Refusal | Q1 | 1 | AC-6 passes |
| 3 | Existing jobs | Q2 | 1 | Migration test passes |
| 4 | Review list | FR-APR-02 | - | AC-3 passes |
| 5 | Buttons on the page | All | 1, 2 | Approve and refuse work in a browser |

## 8. Risks
| Risk | Effect | Response |
|---|---|---|
| Held jobs surprise coordinators on release day | Delayed repairs | Count the affected jobs beforehand and tell the coordinators |
