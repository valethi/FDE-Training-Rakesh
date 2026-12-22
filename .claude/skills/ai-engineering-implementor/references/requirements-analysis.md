# Requirements Analysis

## Contents
1. Extract
2. Check
3. Decide what to ask
4. Trace

## 1. Extract

| From | Take |
|---|---|
| BRD | Goals, scope, business rules, constraints |
| SRS | Functional and non-functional requirements, interfaces, data |
| User stories | Role, capability, benefit |
| Acceptance criteria | The behaviours that decide whether it is finished |
| Open questions section | Matters nobody has decided. Don't implement these as if they were settled |

Note the document's status. A draft, or a requirement marked as proposed, isn't approved: confirm before building it. When documents disagree, ask which one governs instead of picking the newer.

For each item, write one line: the ID, the behaviour in your own words, the part of the system it touches, and how it could be tested. If you can't say how to test it, it isn't clear enough yet.

## 2. Check

| Area | Questions the requirement should answer |
|---|---|
| Actor | Who may do it? Who must not? On whose records? |
| Input | Which values are valid? What happens at the exact limit? |
| Refusal | What happens when it is rejected, declined or fails? |
| State | From which states is it allowed? Can it be undone or repeated? |
| Concurrency | What if two people do it at once? |
| Existing data | How do records created before the change behave? |
| Notification | Who is told, how, and what if it can't be delivered? |
| History | Must it be recorded who did what, and when? |
| Privacy | Is personal data involved, and for how long is it kept? |
| Quality | Are speed, volume and availability stated as numbers? |

Also compare requirements with each other and with rules already in the code.

## 3. Decide what to ask

Ask if different answers would lead to different behaviour a user, auditor or customer would notice. Don't ask what the code, the documents or an established convention already answers.

A good question states the gap, the realistic options, your recommendation if you have one, and what depends on it:

> FR-APR-01 holds jobs over £500 until approved, but doesn't say what happens when approval is refused. Should the job (a) end, with a new one raised if needed, or (b) go back to the coordinator to change? This decides the status values and the refusal screen. I'd suggest (a) because it is simpler and keeps a clean record.

Record each answer next to the requirement, so the reason for the code can be found later.

## 4. Trace

| Requirement | Criterion | Implemented in | Test or check | Result |
|---|---|---|---|---|

Fill the last three columns as you build. A criterion with an empty test column isn't finished. Code that no requirement, answer or technical need explains is probably scope creep.

Put requirement IDs in test names or descriptions if the project does so. In code, a comment should explain the rule, not just cite an ID.
