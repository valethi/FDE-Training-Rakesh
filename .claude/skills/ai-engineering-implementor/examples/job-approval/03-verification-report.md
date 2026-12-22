# Verification Report: Job approval

| Date | Version checked | Result |
|---|---|---|
| 2026-12-01 | Uncommitted working copy | All met |

## 1. Acceptance criteria
| Criterion | Implemented in | Test or check | Result |
|---|---|---|---|
| AC-1 Held job can't start | `app/domain.py`, `app/service.py` | `test_ac1_held_job_cannot_start` | Passed |
| AC-2 Exactly £500 starts | `app/domain.py` | `test_ac2_job_at_the_limit_starts_without_approval` | Passed |
| AC-3 Emergency starts and is listed | `app/service.py`, `app/repository.py` | `test_ac3_emergency_starts_at_once_and_is_listed_for_review` | Passed |
| AC-4 Approved job starts, decision recorded | `app/service.py` | `test_ac4_approved_job_can_start_and_decision_is_recorded` | Passed |
| AC-5 Coordinator can't approve | `app/service.py` | `test_ac5_coordinator_cannot_decide_or_see_the_review_list` | Passed |
| AC-6 Refusal needs a reason and is final (Q1) | `app/service.py`, `002_job_approval.sql` | `test_ac6_refusal_needs_a_reason_and_is_final` | Passed |
| Q2 Existing jobs are held | `002_job_approval.sql` | `test_existing_unstarted_jobs_over_the_limit_become_held` | Passed |

## 2. Checks run
| Check | Command | Result |
|---|---|---|
| Unit and API tests | `python -m unittest` | 14 passed |
| Web page | In a headless browser: list, approve, refuse, permission error | Worked |
| Lint, format, types | - | Not run: the project has none configured |

**Failing before this change:** None

## 3. Security review
| Area | What was checked | Finding |
|---|---|---|
| Permission | Coordinator calling all three new endpoints | Refused, and nothing changed |
| Identity | No token, unknown token, expired token | Refused |
| Input | Wrong types, negative cost, unknown fields, blank reason | Refused |
| Injection and script | Queries take parameters, and the page inserts text only | None |
| Races | Approve and refuse at the same moment | One wins, one decision stored |

## 4. Not verified
- Screen reader use, and browsers other than the one used.
- How long the migration takes on the production table.

## 5. Decisions still needed
| # | Decision | Current behaviour | Where to change it |
|---|---|---|---|
| 1 | Does an emergency leave the review list once it has been reviewed? | It stays listed | `Repository.emergencies_over_limit` |
