# Review and Delivery

## Contents
1. Reviewing code
2. Definition of done
3. Documentation
4. Deployment readiness

## 1. Reviewing code

Read the requirement first, then the tests, then the code. Look in this order, because the first items cost most when missed:

1. **Correct:** does it meet each criterion, including boundaries and failures?
2. **Safe:** permissions, input, secrets, personal data, concurrency, data loss.
3. **Compatible:** existing callers, clients and stored data.
4. **Tested:** would a test fail if this broke?
5. **Clear:** placement, names, duplication, needless abstraction.
6. **Efficient:** only where volume makes it matter.

Each finding needs a location, what goes wrong in a concrete situation, and a suggested fix. Check a suspicion by reading or running the code before reporting it. Use `templates/code-review.md`.

| Severity | Meaning |
|---|---|
| Blocker | Wrong result, security flaw, data loss, broken criterion |
| Important | Likely to cause faults or costly maintenance |
| Minor | Small improvement |

Leave style to the formatter. If the code is good, say so, and don't pad the list.

When asked only to review, don't edit the code.

## 2. Definition of done

- [ ] Every in-scope criterion has passing evidence, or is listed as not met
- [ ] Every business decision traces to a requirement or an answer
- [ ] Existing tests pass, or the failures were in the baseline
- [ ] Formatter, linter, type check and build pass
- [ ] Security checklist completed
- [ ] The diff holds only intended changes: no debug output, stray files or unrelated edits
- [ ] The user's earlier uncommitted work is intact
- [ ] Documentation matches the behaviour
- [ ] Migrations, settings and new dependencies are listed

## 3. Documentation

| Document | Update when |
|---|---|
| README | Setup, commands or purpose changed |
| API description | Any contract change |
| Configuration reference | A setting was added or changed |
| ADR | A costly-to-reverse decision was made |
| Feature documentation | Maintainers need to know how it works |
| Changelog | The project keeps one |
| Runbook | Someone may have to act on a failure |

Write for the reader's task, use examples you have run, and don't repeat what the code already says. Correct existing documents before creating new ones.

## 4. Deployment readiness

Prepare the release, but leave running it to the user unless they have asked for it.

- **Order:** migrations, configuration and application versions, and whether the old and new versions can run side by side.
- **Way back:** how to undo it, how long that takes, and what can't be undone.
- **Checks after release:** the first signs that it works or doesn't, and who watches them.
- **Monitoring:** logs, measures and alerts for the new behaviour.
- **Exposure:** flag, staged release or everyone at once.
