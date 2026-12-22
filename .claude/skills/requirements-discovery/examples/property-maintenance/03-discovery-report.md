# Discovery Report: Northgate Maintenance Requests

| Version | Date | Status | Author | Source |
|---|---|---|---|---|
| 0.1 | 2026-12-01 | Draft: discovery incomplete | Prepared with Claude for Northgate Homes | 02-discovery-log.md |

## 1. Summary
Northgate's maintenance requests arrive by phone and email, go into a spreadsheet and get lost: 63 of about 1,900 last quarter ended in a complaint that nobody followed up. Success means fewer than 10 such complaints a quarter and emergencies attended within 4 hours. The first release would cover the whole path from report to confirmed repair, with email updates. It must be live before 1 October 2027.

The main process is agreed with the Operations Director. Coordinators, contractors and tenants have not been interviewed. Seven high-impact questions remain, mainly about exceptions, PropBase, availability and security. **Needed now:** budget approval, and answers to those questions before a supplier is asked to commit.

## 2. How discovery was done
One interview with Priya Nair, Operations Director (17 answers), and one email from Tom Alder, lead coordinator. The other coordinators, contractors, tenants and IT have not been heard.

## 3. Problem and objectives
Requests are lost between the tenant's first contact and the repair.

| Goal | Target | Baseline |
|---|---|---|
| G-1 Stop losing requests | Fewer than 10 no-follow-up complaints a quarter | 63 last quarter |
| G-2 Attend emergencies quickly | Within 4 hours | Unknown (Q-1) |

## 4. People and responsibilities
| Stakeholder | Role | Needs or concerns | Heard directly? |
|---|---|---|---|
| Priya Nair | Operations Director | Fewer complaints, control of jobs over £500 | Yes |
| Tom Alder | Lead coordinator | Jobs piling up while waiting for tenants | Email only |
| Coordinators (4, led by Tom Alder) | Triage and assign | Not heard | No |
| Contractors (about 25) | Carry out repairs | Not heard | No |
| Tenants | Report and confirm | Not heard; some older tenants prefer to phone | No |
| IT | Technical owner | Not heard | No |

## 5. How it works today, and what should change
**Today:** phone or email, spreadsheet, triage, assignment, chasing, and closure on the contractor's word.

**Wanted:** browser or coordinator entry, one shared record, triage, approval where needed, completion with a photo, and closure when the tenant confirms or 5 days pass.

## 6. Key findings
- **An app isn't needed.** The opening request was for an app. Tenants need a browser and a phone route instead (C-2, FR-REQ-01, FR-REQ-02).
- **Emergencies now have a definition** (BR-03), so coordinators can apply it consistently.
- **Spending control has an emergency exception** (BR-01, BR-02), but nobody has said where the cost figure comes from (Q-4).
- **Closing jobs changes most.** Coordinators will no longer close on the contractor's word (BR-05).
- **Email may not reach everyone** (A-1, Q-8).

## 7. Scope and priorities
| Must | Should | Could | Won't this time |
|---|---|---|---|
| Reporting, triage, assignment, approval, closure, emails, contractor phone sign-in | Monthly response-time dashboard | Text messages | Contractor ratings |

The finance system is also out of scope.

## 8. Conflicts and decisions
| ID | Issue | Outcome | Decided by |
|---|---|---|---|
| CF-1 | Close on the contractor's word, or wait for the tenant? | Wait for the tenant, up to 5 days | Priya Nair |

## 9. Constraints, assumptions, dependencies and risks
| ID | Description | Impact | Owner |
|---|---|---|---|
| C-1 | Live before 1 October 2027, the start of the heating season | Fixes the scope of the first release | Priya Nair |
| C-2 | Tenants must not have to install an app | Browser access for tenants | Priya Nair |
| A-1 | Every tenant has an email address and reads it | Tenants without email would miss updates and confirmation requests (Q-8) | Tom Alder |
| D-1 | Access to PropBase data | Without it, tenants and units would have to be entered by hand | Not established |
| D-2 | Budget approval | Work cannot be committed | Priya Nair |
| R-1 | Late budget approval threatens the 1 October 2027 date | The service would miss the heating season | Priya Nair |
| R-2 | Coordinators may keep closing jobs early, as they do now | BR-05 would not be followed | Priya Nair |

## 10. Gaps and open questions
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

## 11. Readiness
The problem, main workflow and priorities are solid. Exceptions are thin: disputes, refused approvals and absence are undecided. Security, performance and accessibility have not been discussed. The BRD is ready for review with its gaps marked. The SRS shouldn't be used for a fixed price until the high-impact questions are answered.

## 12. Recommended next steps
These are the analyst's recommendations, not requirements.
1. Priya Nair: answer Q-4, Q-5 and Q-10, and seek budget approval.
2. IT: answer Q-2 and Q-7, and join a session on Q-9.
3. Tom Alder: answer Q-1, Q-3 and Q-8.
4. Interview a coordinator, a contractor and a tenant who prefers to phone.
