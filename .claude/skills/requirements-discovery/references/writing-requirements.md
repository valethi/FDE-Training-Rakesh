# Writing Requirements

## Contents
1. Levels of requirement
2. Wording
3. User stories
4. Acceptance criteria
5. MoSCoW
6. Non-functional requirements
7. From conversation to requirement

## 1. Levels of requirement

| Level | Answers | Example | Lives in |
|---|---|---|---|
| Goal `G` | What outcome is wanted? | Cut lost requests to fewer than 10 a quarter | BRD |
| Business requirement `BRQ` | What must the business be able to do? | Hold every request in one shared record | BRD |
| User story `US` | Who needs what, and why? | As a tenant, I want to report a fault from my phone ... | Stories, SRS |
| Functional requirement `FR` | What must the system do? | The system shall allow a tenant to submit ... | SRS |
| Business rule `BR` | What policy holds with or without a system? | Jobs over £500 need approval | BRD, SRS |
| Non-functional `NFR` | How well must it do it? | Available 24 hours a day at an agreed level | SRS |

A rule is a policy; the functional requirement is how the system applies it. Keep both and link them.

## 2. Wording

| Situation | Pattern |
|---|---|
| Always true | The system shall [response]. |
| Event | When [trigger], the system shall [response]. |
| State | While [state], the system shall [response]. |
| Unwanted event | If [condition], then the system shall [response]. |
| Optional feature | Where [feature is present], the system shall [response]. |

Each statement covers one behaviour, can be passed or failed by a test, uses glossary terms, and says what is needed rather than how to build it.

| Weak | Better | What had to be asked |
|---|---|---|
| The system should handle returns quickly. | When a return is approved, the system shall issue the refund within 2 working days. | "How long is acceptable?" |
| Managers can manage rotas. | Separate requirements for creating, publishing and changing a rota | "What do managers do with a rota?" |
| Use a SQL database for orders. | A constraint, if mandated; otherwise drop it | "Is that a company standard?" |

The better version is only available after the answer. Without it, log the question.

## 3. User stories

> As a [role], I want [capability], so that [benefit].

- Use a real role from the log, not "user".
- The benefit has to come from the conversation. If you don't know it, ask.
- Split a story that covers several outcomes, roles or rules.
- Link each story to its requirements, and give it the priority the stakeholder set.

## 4. Acceptance criteria

```
Given [starting situation]
When [one action or event]
Then [observable result]
```

Cover the normal case, plus the refusals, boundaries and failures that were discussed. Use agreed values. One "When" per criterion. Describe results someone can see, not internal steps.

When a value is missing, say so in place: "Then the job closes after 5 days (calendar or working days: Q-6)". An exception that nobody has discussed is an open question, not an invented criterion.

## 5. MoSCoW

| Priority | Test |
|---|---|
| Must | Without it the release can't go live, or would be unlawful, unsafe or pointless |
| Should | Important and expected, but there is a tolerable workaround |
| Could | Wanted if it costs little; first to be dropped |
| Won't (this time) | Discussed and agreed not to be in this release |

Priorities belong to the stakeholder. You can recommend and challenge, and unprioritised items stay "Not set". If nearly everything is a Must, say that the list gives no room to protect the date, and ask what they would drop first. Record Won't items so they aren't raised again as new.

## 6. Non-functional requirements

State the quality, the measure, the target and the conditions: "95% of searches return within 2 seconds with 200 people signed in." Every part has to come from a stakeholder, a standard they named, or an option they accepted.

If only the need is known, write it in the open questions with the consequence: "Availability target not set. Emergencies are reported at night, so out-of-hours outages matter. Owner: IT."

## 7. From conversation to requirement

> "Anything over five hundred has to come to me first, unless it's an emergency. I'll look at those after."

- `BR-01` A non-emergency job costing more than £500 needs the Operations Director's approval before work starts.
- `BR-02` An emergency job may start without approval; if it costs more than £500 the Operations Director reviews it afterwards.
- `FR-APR-01` While a non-emergency job costing more than £500 has not been approved by the Operations Director, the system shall hold the job from starting.
- `Q` Who supplies the cost, and when? What happens if approval is refused, or the Director is away?

One sentence gave two rules, one requirement and two questions. Expect this ratio.
