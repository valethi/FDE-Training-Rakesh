# Testing Strategy

## Contents
1. Choosing the level
2. From criterion to test
3. Good tests
4. What to replace with a fake
5. Unit, integration and end-to-end
6. Other checks
7. Intermittent tests
8. Coverage

## 1. Choosing the level

Test each behaviour at the lowest level that would really catch the fault.

| Behaviour | Level |
|---|---|
| Rule, calculation, boundary, state change | Unit |
| Query, constraint, migration, transaction | Integration with the real database engine |
| Status codes, validation, permissions, error shape | Integration through the API |
| Interface states and interaction | Component |
| A whole user journey that must not break | End to end, a few only |
| Agreement between two services | Contract |

## 2. From criterion to test

> Given a non-emergency job costing £501, when it has not been approved, then it can't start.

1. Unit: £500 needs no approval, £501 does, an emergency at £501 doesn't.
2. API: starting the held job returns 409 and leaves it unchanged.
3. API: a coordinator who tries to approve gets 403.

For each criterion cover the normal case, the exact boundary, the refusal, and what must *not* change. Add cases the criteria missed (repeats, two people at once, empty data), and ask if the right outcome is a business decision.

## 3. Good tests

- The name states the behaviour: `refuses_approval_by_coordinator`.
- Arrange, act, assert, with one reason to fail.
- Assert results a caller can see, not internal calls.
- Independent of order, clock, network and each other's data.
- See it fail once, so you know it can. For a bug, write the failing test before the fix.

## 4. What to replace with a fake

Replace things you don't control or that are slow: external APIs, email, the clock, randomness. Use the real thing for your own code and, where practical, the real database engine, because an in-memory substitute can accept what production rejects. If a test needs many fakes, the design is probably too tangled.

## 5. Unit, integration and end-to-end

- **Unit:** fast enough to run on every save. Use table-driven cases for boundaries.
- **Integration:** start dependencies in containers if the project does so. Isolate each test with a transaction or fresh data. Include migrations.
- **End to end:** use the project's browser tool. Select elements by role or label. Wait for conditions, never for a fixed time. Create the data you need through the API.

If the environment can't run a level, still write the tests if they are wanted, and report plainly that they haven't been run.

## 6. Other checks

- Accessibility: an automated scan plus a keyboard walk-through.
- Performance: only against a stated target, with realistic data.
- Security: refused access, malformed input, limits.
- Compatibility: old clients and old data against the new version.

## 7. Intermittent tests

Don't rerun until it passes. The usual causes are shared data, ordering, real time, unawaited work or a genuine race in the product. Repeat the test many times to reproduce it, then fix the cause.

## 8. Coverage

Meet the project's threshold. Use coverage to find untested branches, not as proof of quality: a line can run without anything being checked.
