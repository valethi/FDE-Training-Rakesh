# Coding Standards

The project's formatter, linter and habits win over this file.

## Contents
1. Readable code
2. SOLID in practice
3. DRY without over-sharing
4. Errors
5. Boundaries and types
6. Concurrency and state
7. Logging and configuration
8. Dependencies
9. Language notes
10. Warning signs

## 1. Readable code

- Name things after the business concept: `approve_job`, not `process_data`.
- Keep a function at one level of detail. Return early rather than nesting.
- Name constants that carry a rule, with their unit: `APPROVAL_LIMIT_PENCE = 50_000`.
- Comment on why: a rule's origin, a workaround, a surprising constraint. Let the code show what.
- Delete dead code. Version control remembers it.

## 2. SOLID in practice

| Principle | In practice | Overdone |
|---|---|---|
| Single responsibility | One reason to change: rules, storage and presentation apart | A class for every function |
| Open/closed | Add a case by adding code where cases really do grow | Plug-in points for one implementation |
| Liskov substitution | A subtype honours its parent's promises and errors | Deep inheritance. Prefer composition |
| Interface segregation | Callers depend only on what they use | One-method interfaces everywhere |
| Dependency inversion | Pass in the clock, database and external clients | Interfaces for plain calculations |

## 3. DRY without over-sharing

Keep each business rule in one place: a limit that appears in the UI, API and database will drift apart. Code that merely looks alike but changes for different reasons should stay separate. Wait for the third real repetition before extracting, unless it is a rule.

## 4. Errors

- Separate expected refusals (validation, not found, not allowed, conflict) from faults (bugs, outages). The first get clear messages; the second get logged and a generic response.
- Fail early, and keep the original cause when wrapping an error.
- Catch only what you can handle. An empty catch hides the next incident.
- Release resources with the language's own construct (`with`, `using`, `defer`, `finally`).

## 5. Boundaries and types

- Validate at the edge, convert to a well-typed value, and trust it inside.
- Use types to rule out bad states: an enumeration instead of a free string, one status instead of three booleans.
- Money: integer minor units or a decimal type, with the currency. Never binary floating point.
- Time: store in UTC, convert for display, and inject the clock. Be exact about dates versus moments.

## 6. Concurrency and state

- Assume two requests arrive together. Protect "check, then change" with a transaction, a conditional update, a unique constraint or a lock.
- Avoid shared mutable state. Prefer values that don't change.
- Never hold a transaction open during a network call.

## 7. Logging and configuration

- Log events with useful context (IDs, outcome, duration) at a level someone would act on. Leave out secrets, tokens and personal data.
- Read configuration once at start-up, validate it, and stop with a clear message if it is wrong.
- Keep secrets in the environment or a secret store, and document every setting.

## 8. Dependencies

Before adding one: does the standard library or an existing dependency already do it? Is it maintained, suitably licensed and proportionate? Pin it through the project's lock file. Confirm the exact package name in the official registry, because a mistyped name can be malicious.

## 9. Language notes

| Language | Watch for |
|---|---|
| Python | Type hints on public functions, `pathlib`, context managers, no mutable default arguments, no bare `except` |
| TypeScript, JavaScript | `strict` mode, `unknown` over `any`, every promise awaited or handled, `===`, run-time validation of external data |
| Java, Kotlin | Constructor injection, records or data classes, `Optional` for returns only, clear transaction boundaries |
| C# | Nullable reference types, async all the way with cancellation tokens, `IDisposable` handled |
| Go | Errors wrapped with context, `context.Context` passed first, no leaked goroutines, small interfaces defined by the caller |
| SQL | Explicit columns, parameters only, constraints in the schema, indexes that match real queries |

## 10. Warning signs

A boolean argument that switches behaviour; a file everything imports; a `utils` that keeps growing; a comment apologising for the code; the same condition checked in several layers; a test that needs ten mocks; a catch-all that returns success.
