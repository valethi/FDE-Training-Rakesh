# AI Engineering Implementor

A Claude skill that turns approved requirements into working, tested software. It studies your code first, follows your conventions, asks when a business rule is missing, and shows evidence that each acceptance criterion is met. It works with any language or framework.

## Install

| Where | Path |
|---|---|
| One project in Claude Code, shared through git | `<repo>/.claude/skills/ai-engineering-implementor/` |
| All your projects in Claude Code | `~/.claude/skills/ai-engineering-implementor/` |
| Claude apps | Upload the ZIP in the skills settings |

The skill has no dependencies. It works best in Claude Code, where Claude can read your repository and run your tests.

## Use

Describe the work, or type `/ai-engineering-implementor` in Claude Code.

| You want to | Say something like |
|---|---|
| Build a feature | "Implement US-14 from docs/stories.md." |
| Start an application | "Build the first release of this SRS." |
| See a design first | "Design this feature, but don't write code yet." |
| Check finished work | "Does this branch meet the acceptance criteria?" |
| Fix a problem | "This story's test fails now and then. Find out why." |
| Prepare a release | "Write the deployment notes for this feature." |

Point it to the BRD, SRS, stories or ticket. Requirements with acceptance criteria give the best results.

## How it behaves

- **Asks about business rules**, and never makes them up. Technical details follow your project's conventions.
- **Studies existing code** and checks who uses it before changing it. Your uncommitted work stays intact.
- **Scales the process:** a bug fix gets a fix and a test, and a new application gets a brief, slices and a report.
- **Asks first** before destructive migrations, breaking changes, major dependencies, deployments, commits and pushes.
- **Reports honestly** what was run and what wasn't.

## Contents

```
ai-engineering-implementor/
├── SKILL.md        Workflow and rules of behaviour
├── README.md       This file
├── references/     Requirements, codebase analysis, architecture, coding, layers,
│                   security, testing, debugging, review and delivery
├── templates/      Brief, ADR, code review, verification, deployment, feature documentation
└── examples/       Ten judgement calls, and one feature with runnable code
```

Claude reads `SKILL.md` when the skill starts and opens the other files only when it needs them.

## Adapt it

- **Your standards:** put project rules in `CLAUDE.md` or `CONTRIBUTING.md`. They take precedence over this skill.
- **Your documents:** edit the files in `templates/`.
- **When it must ask:** edit "Get agreement first" in `SKILL.md`.

## Limits

Generated code needs a human review before release. The security checks don't replace a penetration test, and legal compliance needs a qualified person.
