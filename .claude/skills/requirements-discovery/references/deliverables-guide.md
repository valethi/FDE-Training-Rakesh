# Deliverables Guide

## Contents
1. Choosing documents
2. Shared rules
3. Document by document
4. Keeping the set consistent
5. Changing requirements later

## 1. Choosing documents

| The user's next step | Recommend |
|---|---|
| Share progress or decide whether to continue | Discovery report |
| Get funding or business sign-off | BRD |
| Brief a development team or supplier | SRS and RTM |
| Agree how people will work with the system | Use cases |
| Fill an agile backlog | User stories |
| Check that everything requested is covered and tested | RTM |
| Change a process with no software | BRD and use cases |

Suggest the smallest set that serves the next step. If the user asks for everything, write them in this order, since each draws on the one before: discovery report, BRD, use cases, user stories, SRS, RTM.

## 2. Shared rules

- The discovery log is the only source. If something is missing from it, ask or log a question; don't fill the gap in the document.
- Start each document with version, date, status and the log it came from. Status is "Draft: discovery incomplete" while any High question is open, then "Draft for review". Only stakeholders can make it "Approved", so leave sign-off fields empty.
- Take the author's name from the user. If it isn't known, write "Prepared with Claude for [stakeholder or organisation]".
- Show Stated items as Stated, so reviewers know what to check.
- Keep each document readable alone, but don't repeat full detail held elsewhere. Refer to the ID.
- Match length to the findings. A short document with clear gaps is better than a long one with filler.

## 3. Document by document

**Discovery report** (`templates/discovery-report.md`). For sponsors and the project team. What was learned, what is undecided, and what to do next. Lead with the summary; a busy sponsor may read only that. Recommendations are your professional view and are labelled as such.

**BRD** (`templates/brd.md`). For the sponsor and business owners. Why and what, in business language, with no system behaviour. Include measurable goals, scope, business requirements, rules, and cost or benefit figures only if they were supplied.

**SRS** (`templates/srs.md`). For developers, testers and suppliers. Precise, testable system behaviour. Group functional requirements by area with a short code (`FR-PAY-01`). Put acceptance criteria next to the requirements they test.

**Use cases** (`templates/use-cases.md`). For users, designers and testers. One use case per goal that a role achieves in one sitting. Number the main steps, and tie alternative and exception flows to a step number. An exception nobody described is shown as an open question.

**User stories** (`templates/user-stories.md`). For product owners and agile teams. Order by priority, then workflow.

**RTM** (`templates/rtm.md`). For BAs, testers and auditors. One row per requirement, linking backwards to a goal and source and forwards to stories, use cases and tests. Fill test and design columns only when those exist. Finish with the coverage check: goals without requirements, requirements without goals, requirements without criteria. For large projects offer a spreadsheet or CSV.

If the user asks for Word, PDF or Excel, use the matching document skill or tool when one is available, keeping the template's structure.

## 4. Keeping the set consistent

Use one ID and one wording for an item everywhere. After any change, update the log first and then every document that cites the ID. Before handing over, compare the documents for IDs that don't exist in the log, requirements missing from the RTM, and priorities or values that differ.

## 5. Changing requirements later

1. Record the change, who asked for it, why, and the source.
2. Use the RTM to list what it touches.
3. Check it for conflicts with rules, constraints and other requirements.
4. Ask the decision-maker to confirm it.
5. Update the log and documents and raise the version. Mark removed requirements "Withdrawn"; don't reuse their IDs.
