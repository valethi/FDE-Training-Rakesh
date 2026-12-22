# Worked example: job approval

One feature from requirements to tested code, for a fictional property company. It adds an approval step to an existing list of maintenance jobs.

| Item | Shows |
|---|---|
| `01-requirements.md` | What the user supplied |
| `02-implementation-brief.md` | Analysis, questions, impact, design and plan |
| `code/` | The finished code, small enough to read in one sitting |
| `03-verification-report.md` | Criteria matched to evidence, and what wasn't verified |

Before the feature, the code had users, sessions, and jobs that could be listed, created and started (`migrations/001_jobs.sql`). The feature added `002_job_approval.sql`, the approval rules, three endpoints and two buttons.

## Run it

Needs Python 3.11 or later and nothing else. From `code/`:

```
python -m unittest
python -m app.main
```

The second command prints two temporary access tokens and the address of the page.

## What to copy, and what not to

Copy the approach: rules without I/O, permission checks in the use case, a conditional update against races, tests that name their criterion. Don't copy the plain standard-library web server, the token typed into a page, or the tiny migration runner. They keep the example free of dependencies. In a real project use its framework, sign-in and migration tool.
