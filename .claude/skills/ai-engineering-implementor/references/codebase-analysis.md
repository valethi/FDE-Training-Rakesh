# Codebase Analysis

## Contents
1. First look
2. Follow one feature
3. Conventions to match
4. Impact check
5. Working in code without tests
6. When the project's pattern is poor

## 1. First look

1. Instructions for contributors and agents: `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING`, README, `docs/`.
2. Manifests and lock files: language versions, frameworks, scripts.
3. CI configuration: the commands that decide whether a change is acceptable.
4. Top-level folders, entry points, and the dependency direction between modules.
5. Version control: uncommitted changes, recent commits, and commit style.
6. Baseline: install, build and test. Record failures that were there before you.

If the baseline can't run (missing services, credentials or tools), say so early and find out what can.

## 2. Follow one feature

Pick the existing feature most like yours and trace it: route or screen, validation, permission check, business logic, data access, migration, response, error, log and test. Your feature should look like its sibling. This tells you more than reading many files at random.

## 3. Conventions to match

| Topic | Look at |
|---|---|
| Structure | Folders by layer or by feature; where new files go |
| Naming | Files, classes, tables, endpoints, tests |
| Errors | Exceptions, result types or codes; the shape of error responses |
| Validation | Library, and where it runs |
| Data access | ORM, query builder or SQL; who owns the transaction |
| Dependencies | Injection container, constructor arguments or modules |
| Money, time, IDs | Minor units or decimals; time zone; ID format |
| Tests | Framework, fixtures, naming, what is mocked |
| Frontend | Component library, state, data fetching, forms, styling, text and translation |

## 4. Impact check

Before editing something shared:

1. Find every use: callers, subclasses, tests, scheduled jobs, configuration, templates, SQL, and names built from strings.
2. Find outside users: public API clients, events, exports, reports, other repositories.
3. Ask what each use relies on: return shape, ordering, errors, null handling, timing.
4. Consider stored data: existing rows, cached values, queued messages in the old format.
5. Choose the narrowest safe change:
   - add a new function or optional argument with the old default;
   - extend, then migrate callers, then remove the old form;
   - change in place, only if every use is known and tested.

Tell the user if the impact is wider than the request suggests.

## 5. Working in code without tests

Write a few tests that pin down what it does now, including odd results. Then change it. If it can't be tested because it reaches straight for a database or clock, make the smallest opening you need, such as passing the clock in, and leave the rest.

## 6. When the project's pattern is poor

Follow it if it is only a matter of taste. If it causes a real fault in your change (injection, a missing permission check, lost updates), do it safely in the new code, and tell the user that the older code has the same problem. Don't start a wider refactor unasked.
