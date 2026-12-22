# Requirements Discovery

A Claude skill that works like an experienced Business Analyst. It interviews you one question at a time, records what you say with its source, finds gaps and contradictions, and writes requirements documents from what was actually agreed. It isn't tied to any industry or type of project.

## Install

Copy the `requirements-discovery` folder to one of these places:

| Where | Path |
|---|---|
| One project in Claude Code, shared through git | `<repo>/.claude/skills/requirements-discovery/` |
| All your projects in Claude Code | `~/.claude/skills/requirements-discovery/` |
| Claude apps | Upload the ZIP in the skills settings |

There is nothing else to install. The skill is Markdown only.

## Use

Describe the situation and Claude should pick the skill up. In Claude Code you can also type `/requirements-discovery`.

| You want to | Say something like |
|---|---|
| Explore an idea | "I think we need a booking system but I'm not sure what it should do. Interview me." |
| Start from notes | "Here are my workshop notes. What's missing?" |
| Check requirements | "Review these requirements for gaps and conflicts." |
| Prepare a meeting | "Prepare questions for my interview with the finance manager." |
| Get documents | "Wrap up and write the BRD and RTM." |
| Continue later | "Carry on with the returns project discovery." |

During the interview you can answer "I don't know", say "skip", or say "wrap up".

## What you get

Discovery log, discovery report, BRD, SRS, RTM, use cases, and user stories with Given-When-Then criteria. Where Claude can write files, they are saved in `docs/discovery/<project>/`.

## How it behaves

- **One question at a time**, chosen from your last answer.
- **Nothing invented.** Each requirement is Confirmed or Stated and has a source. Suggestions and unknowns go into open questions.
- **Conflicts are shown to you**, not settled for you.
- **Drafts are possible at any time**, with the gaps marked.

If you would rather have a complete document at once, with gaps filled by labelled assumptions, use a document generator instead.

## Contents

```
requirements-discovery/
├── SKILL.md        Behaviour and workflow
├── README.md       This file
├── references/     Question playbook, sector prompts, analysis, writing and document guides
├── templates/      Discovery log and six document templates
└── examples/       Questioning examples and one complete worked project
```

Claude reads `SKILL.md` when the skill starts and opens the other files only when it needs them.

## Adapt it

- **House document style:** edit the files in `templates/`. Keep the ID and Source columns, because the RTM depends on them.
- **Your sector:** add a row or section to `references/domain-lenses.md`, worded as things to ask.
- **Save location:** change `docs/discovery/` in `SKILL.md`.

## Limits

The documents are only as good as the answers and the people consulted. Legal and regulatory points need checking by a qualified person, and sign-off belongs to your stakeholders.
