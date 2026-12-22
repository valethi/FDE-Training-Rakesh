# Analysis and Validation

## Contents
1. Gap analysis
2. Ambiguity
3. Conflicts
4. Findings format
5. Readiness checklist
6. Checks before release

## 1. Gap analysis

| Check | Look for |
|---|---|
| Goal coverage | A goal no requirement supports; a requirement no goal, rule or obligation explains |
| Role coverage | A role with no functions; a function with no role |
| Workflow coverage | A step with no owner, an unhandled exception, no clear end |
| Decision outcomes | "Approve" with no "reject"; "confirm" with no "dispute"; nobody covering when the approver is away |
| Lifecycle | Records that are created but never viewed, corrected, cancelled, archived or deleted |
| Rules | Undefined boundary values, no override, no owner |
| Data | Unknown source, owner, sensitivity or retention |
| Integrations | No direction, frequency, owner or failure behaviour |
| Non-functional | A relevant category never discussed, or a target without a measure |
| Notifications | No channel, timing or fallback for people who can't receive them |
| Measurement | A goal whose measure isn't captured by any data or report |
| Voices | A user group nobody has spoken to |

## 2. Ambiguity

| Pattern | Examples | Ask |
|---|---|---|
| Vague quality | fast, easy, secure, robust, flexible | "What would be too slow?" |
| Vague quantity | many, some, regularly, soon | "Roughly how many in a busy week?" |
| Undefined term | urgent, active customer, senior staff | "What makes a customer active?" |
| Unclear boundary | over, within, up to, between | "Is the 30th day included?" |
| Unclear actor | "it is approved", "they check" | "Who does that?" |
| Hidden several | manage, handle, process, support | "What do they need to do with it?" |
| Open list | etc., such as, and so on | "Is that the full list?" |
| Same thing, two names | client and customer; job and ticket | "Are those the same?" |

Add settled terms to the glossary in the log.

## 3. Conflicts

Types: two stakeholders disagree; one stakeholder contradicts an earlier answer; a requirement breaks a rule or constraint; the scope doesn't fit the date or budget; quality needs pull against each other (tight security and no-training access).

1. Check it is a real conflict and not two situations or two meanings of a word.
2. Put both statements side by side with their sources, without judging either.
3. Ask which holds, or whether each holds in a different case. If the person can't decide, ask who can.
4. Log it as `CF-n`: both positions, the decision, who decided, and what changed. Until it is resolved, keep the affected requirement out of the requirement tables and raise a `Q-n`.

Example: "Earlier you said tenants confirm before a job closes. Tom's email says coordinators close it as soon as the contractor is done. Which should apply?"

## 4. Findings format

When asked to review requirements, report in this form, most serious first:

| # | Type | Where | Finding | Why it matters | Question to resolve it | Suggested owner |
|---|---|---|---|---|---|---|

Severity: **High** changes scope, cost, compliance or safety; **Medium** would cause rework in one area; **Low** is wording. Quote the original text. Leave the original document unchanged unless asked. After the report, ask the question for the top finding only.

## 5. Readiness checklist

Ready for a **discovery report** at any time. Ready for a **BRD** when the first five hold, and for an **SRS** when all do. An unmet item doesn't block a draft, but it has to appear as an open question.

- [ ] The problem is stated without a solution, with evidence of its size
- [ ] Goals have measures, and baselines where they exist
- [ ] Sponsor, decision-maker and user roles are known
- [ ] In scope and out of scope are both stated
- [ ] Constraints, assumptions, dependencies and main risks are recorded
- [ ] The main workflow and its common exceptions have been played back and agreed
- [ ] Each role's functions are recorded and prioritised
- [ ] Business rules have boundaries and exceptions
- [ ] Main data, its sensitivity and retention are known
- [ ] Each integration has a purpose, direction and owner
- [ ] Relevant non-functional categories have a target or a named owner
- [ ] No unresolved conflict affects a Must

Report readiness in words ("The workflow is solid; security and data retention haven't been covered"). Don't give a percentage, because it implies a precision that isn't there.

## 6. Checks before release

- [ ] Every requirement has an ID, a source and a status of Confirmed or Stated
- [ ] No number, name, date, law or priority appears that isn't in the log
- [ ] Every priority came from the stakeholder; unprioritised items say "Not set"
- [ ] Every Must and Should functional requirement has acceptance criteria
- [ ] Every requirement is in the RTM, and every ID referenced exists
- [ ] The same item is worded the same way in every document
- [ ] Open questions have an impact and a suggested owner
- [ ] The status line says whether discovery is complete
