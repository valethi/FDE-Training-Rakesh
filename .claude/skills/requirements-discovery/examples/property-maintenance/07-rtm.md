# Requirements Traceability Matrix: Northgate Maintenance Requests

| Version | Date | Status | Author | Source |
|---|---|---|---|---|
| 0.1 | 2026-12-01 | Draft: discovery incomplete | Prepared with Claude for Northgate Homes | 02-discovery-log.md |

## 1. Matrix
| Requirement | Summary | Priority | Goal | Business req. | Rule | Story | Use case | Source | Acceptance criteria | Design | Test | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FR-REQ-01 | Tenant submits by browser | Must | G-1 | BRQ-01 | - | US-01 | UC-01 | T-12, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-REQ-02 | Coordinator submits for tenant | Must | G-1 | BRQ-01 | - | US-02 | UC-01 | T-12, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-REQ-03 | Record request details | Must | G-1 | BRQ-01 | - | US-01, US-02 | UC-01 | T-10, T-16 | SRS 3 | Not yet | Not yet | Stated |
| FR-TRI-01 | Set priority | Must | G-2 | BRQ-02 | BR-03 | US-03 | UC-02 | T-5, T-7, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-TRI-02 | Reason for unsafe | Must | G-2 | BRQ-02 | BR-03 | US-03 | UC-02 | T-6, T-16 | SRS 3 | Not yet | Not yet | Stated |
| FR-TRI-03 | Send rejection reason | Must | G-1 | BRQ-04 | BR-04 | US-04 | UC-02 | T-7, T-16 | SRS 3 | Not yet | Not yet | Stated |
| FR-ASG-01 | Assign by trade | Must | G-2 | BRQ-02 | - | US-05 | UC-02 | T-7, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-APR-01 | Hold until approved | Must | None (control) | BRQ-03 | BR-01 | US-06 | UC-03 | T-4, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-APR-02 | List emergencies for review | Must | None (control) | BRQ-03 | BR-02 | US-06 | UC-03 | T-4, T-16 | SRS 3 | Not yet | Not yet | Stated |
| FR-CLS-01 | Photo before completion | Must | G-1 | BRQ-04 | - | US-07 | UC-04 | T-8, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-CLS-02 | Ask tenant to confirm | Must | G-1 | BRQ-04 | BR-05 | US-08 | UC-04 | T-8, T-9, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-CLS-03 | Close on confirmation | Must | G-1 | BRQ-04 | BR-05 | US-08 | UC-04 | T-8, T-9, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-CLS-04 | Close after 5 days | Must | G-1 | BRQ-04 | BR-05 | US-08 | UC-04 | T-8, T-9, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-CTR-01 | Contractor phone sign-in | Must | G-1 | BRQ-04 | - | US-07 | UC-04 | T-17 | SRS 3 | Not yet | Not yet | Stated |
| FR-NOT-01 | Email: received | Must | G-1 | BRQ-04 | - | US-09 | UC-01 | T-13, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-NOT-02 | Email: assigned | Must | G-1 | BRQ-04 | - | US-09 | UC-02 | T-13, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-NOT-03 | Email: finished | Must | G-1 | BRQ-04 | - | US-09 | UC-04 | T-13, T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| FR-NOT-04 | Text updates | Could | G-1 | BRQ-04 | - | US-11 | - | T-13, T-16, T-17 | None (Could) | Not yet | Not yet | Confirmed |
| FR-RPT-01 | Response-time dashboard | Should | G-2 | BRQ-05 | - | US-10 | - | T-16, T-17 | SRS 3 | Not yet | Not yet | Confirmed |
| NFR-01 | Delete personal data | Not set | None (policy) | - | BR-06 | - | - | T-14 | Not yet | Not yet | Not yet | Stated |
| DR-01 | Request details | Not set | G-1 | BRQ-01 | BR-06 | US-01, US-02 | UC-01 | T-10, T-14 | Through FR-REQ-03 | Not yet | Not yet | Stated |
| INT-01 | PropBase data | Not set | G-1 | BRQ-01 | - | - | UC-01 | T-11 | Not yet: Q-2 | Not yet | Not yet | Stated |

## 2. Coverage check
| Check | Result |
|---|---|
| Goals with no requirement | None |
| Requirements with no goal | FR-APR-01, FR-APR-02 (existing spending control); NFR-01 (data policy) |
| Business rules no requirement applies | None |
| Must and Should functional requirements with no acceptance criteria | None |
| Requirements affected by an open question | FR-TRI-01: Q-3; FR-APR-01: Q-4, Q-10; FR-APR-02: Q-4; FR-CLS-02: Q-8; FR-CLS-03: Q-5; FR-CLS-04: Q-6; FR-CTR-01: Q-9; FR-NOT-01, FR-NOT-02, FR-NOT-03: Q-8; FR-RPT-01: Q-11; INT-01: Q-2 |
| Requirements still Stated, not Confirmed | FR-REQ-03, FR-TRI-02, FR-TRI-03, FR-APR-02, FR-CTR-01, NFR-01, DR-01, INT-01 |

## 3. Changes
| Date | Requirement | Change | Reason and source | Items affected |
|---|---|---|---|---|
| 2026-12-01 | FR-CTR-01 | Added at playback | T-17 | US-07, UC-04 |
