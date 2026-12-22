# Discovery Playbook

What to learn in each area, questions that uncover it, and signals to follow. Rephrase questions in the stakeholder's words and ask them one at a time.

## Contents
1. Problem and objectives
2. Stakeholders and roles
3. Workflow
4. Functional needs
5. Business rules
6. Data
7. Integrations
8. Non-functional needs
9. Constraints, assumptions, dependencies and risks
10. Scope and priorities
11. Follow-up techniques
12. Difficult situations
13. Preparing an interview or workshop

The usual order is 1, 2, 3, then 4 to 7 as the workflow reveals them, then 8 to 10. Leave the order whenever an answer opens something more important.

## 1. Problem and objectives

**Learn:** what is wrong today, who feels it, how big it is, why now, and what measurable change would count as success.

- What is happening today that made you want to change this?
- Can you tell me about the last time it went wrong?
- What does it cost you, in time, money, customers or risk?
- Why now, rather than a year ago or next year?
- If this works, what will be different six months after launch?
- How would you measure that, and what is the figure today?
- What happens if you do nothing?

**Follow when you hear:** a solution ("we need an app"): ask what it would let them do. A goal with no number: ask how they'd know. A number with no baseline: ask for today's figure and log it if unknown.

**Enough when:** you can state the problem without mentioning a solution, and each goal has a measure or an open question for one.

## 2. Stakeholders and roles

**Learn:** sponsor and decision-maker, each user role with its responsibilities, people affected who don't use the system, and who hasn't been heard.

- Who is involved from the moment this starts to the moment it is finished?
- Who makes the final call if two people want different things?
- What is each of them responsible for?
- Who should be able to see or do something that others must not?
- Who would be unhappy if this changed?
- Who knows how this really works day to day, and can we check with them?
- Are there outside parties: customers, suppliers, regulators, auditors?

**Follow when you hear:** a new role in passing, or "they" with no name. Someone describing work they don't do: note who should confirm.

**Enough when:** each role has a responsibility, and the decision-maker is known.

## 3. Workflow

**Learn:** the trigger, steps, hand-offs, decisions, exceptions and end point, first as it is now and then as it should be.

- Walk me through the last one, from start to finish.
- What sets it off?
- What happens next, and who does it?
- Where does it wait or get stuck?
- What do people do when the normal way doesn't work?
- How do you know it is finished?
- Which of these steps should disappear, and which must stay?

**Follow when you hear:** "usually", "normally" or "it depends". The exception is where missing requirements hide. Spreadsheets, sticky notes and side emails show where the current system fails.

**Enough when:** you can narrate the main path and its most common exceptions, and the stakeholder agrees.

## 4. Functional needs

**Learn:** what each role must be able to do, what the system must do by itself, and what happens on failure.

- What does [role] need to be able to do at this step?
- What should happen automatically?
- Who needs to be told, when, and how?
- What if the information is wrong or missing?
- Can it be changed or cancelled afterwards, and by whom?
- What do people need to search for or report on, and what do they decide with it?

**Follow when you hear:** a noun like "dashboard", "portal" or "notifications": ask what decision or action it supports. "Manage" hides several needs: create, view, change, remove, approve.

**Enough when:** each workflow step is covered by a function, or deliberately stays manual.

## 5. Business rules

**Learn:** policies, limits, calculations, eligibility, approvals and deadlines, who owns each, and how exceptions work.

- What decides whether this is allowed?
- Is there a limit or threshold, and what happens exactly at it?
- How is that worked out? Could you go through one example with real figures?
- Who can override it, and is a reason recorded?
- Is that a law, a policy or a habit?
- How often does the rule change?

**Follow when you hear:** "over £500" (is £500 itself included?), "within 5 days" (calendar or working, and from when?), "senior staff" (which roles?).

**Enough when:** two people applying the rule to the same case would get the same result.

## 6. Data

**Learn:** the main things recorded, who owns them, their quality, sensitivity, volume, retention and history to bring across.

- What do you need to know about each [item]?
- Where does that information live today, and which copy do people trust?
- Is any of it personal, financial, medical or confidential?
- How long must you keep it, and when must it be deleted?
- Roughly how many of these are there in a normal month, and in the busiest one?
- Does existing data need to come across?
- Do you need to see who changed what, and when?

**Enough when:** main records, sensitivity and retention are known or logged as open.

## 7. Integrations

**Learn:** each connected system, what passes in which direction, how often, who owns it, and what happens when it is unavailable.

- Which other systems does this work touch today?
- What needs to pass between them, and in which direction?
- How up to date does it have to be?
- Who looks after that system?
- What should people do if that system is unavailable?

**Enough when:** each integration has a purpose, a direction and an owner, or an open question. Protocols and API design come later.

## 8. Non-functional needs

Ask about consequences, then turn the answer into a measurable target with the stakeholder. Ask only about categories that matter here, and log the rest as not discussed.

| Category | Plain-language question |
|---|---|
| Availability | When would it hurt most if this was down, and how long could you cope? |
| Recovery | If something failed, how much recent work could you afford to re-enter? |
| Performance | Which moment must never keep someone waiting, and how long is too long? |
| Capacity | How many people use it at the busiest time, and how might that grow? |
| Security | What is the worst thing someone could do with access they shouldn't have? |
| Privacy | Whose personal information is involved, and what have you promised them? |
| Compliance | Which laws, standards or audits apply to this work? |
| Accessibility | Who might struggle to use it, and do you have an accessibility standard to meet? |
| Usability | How much training can people realistically be given? |
| Compatibility | Which devices, and in what conditions: outdoors, poor signal, gloves on? |
| Localisation | Which languages, currencies and time zones? |
| Support | Who gets the call when it goes wrong, and during which hours? |
| Audit | What would you have to prove afterwards, and to whom? |

"I can't give a number" is a normal answer. Record the consequence they described and log the target as open, with an owner.

## 9. Constraints, assumptions, dependencies and risks

- Is there a date this must meet, and what drives it?
- Is there a budget, and has it been approved?
- Is there anything we must use, or must not?
- What has to be in place before this can start or go live?
- What are you taking for granted here that nobody has checked?
- What worries you most about this project?
- Has something like this been tried before, and what happened?

Tell them apart: a **constraint** is a fixed limit; an **assumption** is believed but unverified; a **dependency** is something needed from someone else; a **risk** might happen and would hurt.

## 10. Scope and priorities

- If only half of this could be ready on the date, what could you not go live without?
- What would you do by hand for a while if you had to?
- What have people asked for that you don't want in this release?
- Where does this stop and another system or team take over?

Test each Must: "If this were missing on day one, would you still launch?" If yes, it is probably a Should. The stakeholder decides.

## 11. Follow-up techniques

| Technique | Use it when | Example |
|---|---|---|
| Recent example | The answer is general | "Can you take me through the last one?" |
| Why ladder | A solution is presented as a need | "What would that let you do?" |
| Boundary | There is a limit or threshold | "What happens at exactly 30 days?" |
| Exception | You hear "usually" | "And when it doesn't go that way?" |
| Contrast | Terms blur together | "How is an urgent job different from an emergency?" |
| Magnitude | Importance is unclear | "How often does that happen?" |
| Restate | A key rule was given | "So a refund over 60 days old is always refused. Is that right?" |

Stop following a thread when the next answer wouldn't change what gets built.

## 12. Difficult situations

| Situation | Response |
|---|---|
| Very short answers | Ask for one concrete example, or offer options |
| A long answer covering many topics | Record all of it, reflect the main point, ask about the most important loose end |
| "Just make it like [product]" | Ask which part of it solves their problem |
| "Everything is a must" | Ask what they would drop to hit the date |
| Repeated "I don't know" | Ask who would know, log it, move to an area they do know |
| Impatience | Say how many important questions remain, or offer a draft with the gaps marked |
| A question back to you | Answer briefly, labelled as your view, then return to one question |
| Off-topic detail | Log it if useful, then steer back |
| Two stakeholders disagree | Record both positions and find out who decides |

## 13. Preparing an interview or workshop

Produce a guide with: the purpose, who should attend and why, what is already known, eight to twelve questions for a one-hour interview ordered from open to specific, likely follow-ups, and decisions needed by the end. Tailor questions to each participant's role. Mark the three that matter most in case time runs short.
