# Architecture Patterns

## Contents
1. Principles
2. Choosing the system shape
3. Structuring the code
4. Common patterns and their cost
5. Data
6. Choosing technology
7. Designing for growth and failure
8. Recording decisions

In an existing system, its architecture is the default. Use this file for new applications, new modules, or a case the current design clearly can't support.

## 1. Principles

- Start from the forces in the requirements: users, volume, consistency, availability, security, team, budget. A pattern without a force behind it is only cost.
- Prefer the simplest shape that meets today's requirements and doesn't block the known next step.
- Keep business rules independent of framework, database and network, so they can be tested quickly and outlive the tools.
- Give each piece of data one owner.

## 2. Choosing the system shape

| Shape | Choose when | Cost |
|---|---|---|
| Modular monolith | One team, one product, moderate scale. The default for new applications | Needs discipline at module boundaries |
| Separate services | Parts need independent release, scaling or isolation, and teams can run them | Network failure, data consistency, operations |
| Serverless functions | Irregular or event-driven work, small team | Cold starts, limits, vendor ties, harder local testing |
| Event-driven | Several consumers react to the same fact, or work can finish later | Duplicates, ordering, harder tracing |
| Static site or SPA with API | Rich interaction, or several clients using one API | Two deployables, client state |
| Server-rendered application | Forms and content, search visibility, small team | Less suited to offline or highly interactive use |

Splitting a monolith later along clean module boundaries is much easier than merging services that were split too early.

## 3. Structuring the code

```
interface      HTTP handlers, CLI, consumers, UI       translate and validate
application    use cases                               coordinate, authorise, own the transaction
domain         rules and types                         decide; no I/O
infrastructure database, external APIs, files          implement what the application needs
```

Dependencies point towards the domain. In a small application these can be four files. In a larger one, group by feature first and by layer inside it, so a change stays in one place.

Separate a layer only if it does something. A class that only passes calls along can go.

## 4. Common patterns and their cost

| Pattern | Problem it solves | Avoid when |
|---|---|---|
| Repository | Keeps queries out of the rules, eases testing | The ORM already gives you this and the logic is simple |
| Strategy | Several interchangeable behaviours chosen at run time | There is only one |
| Adapter | Isolates a third-party interface | Never skip it for an external service you may replace |
| Transactional outbox | A database change and a message must both happen | Losing the odd message is acceptable |
| Cache-aside | Repeated expensive reads that may be slightly stale | You haven't measured, or can't say when to invalidate |
| CQRS | Reads and writes have very different shapes or load | Ordinary record keeping |
| Saga | One process spans several services | One database transaction would do |
| Circuit breaker | A failing dependency drags the system down | Low volume, where a timeout is enough |
| Feature flag | Release separately from deployment | Nobody will remove it later |

## 5. Data

| Need | Usual choice |
|---|---|
| Related records, transactions, reporting | Relational database. The default |
| Documents read whole, with varied structure | Document store, or JSON columns in a relational database |
| Very high write rate over time | Time-series or wide-column store |
| Text search beyond simple matching | Search index, fed from the main database |
| Short-lived or shared fast data | In-memory store, which must be safe to lose |
| Files | Object storage, with metadata in the database |

Decide who owns each entity, which changes must be atomic, how long data is kept, and how it will be restored.

## 6. Choosing technology

Keep what the project already uses unless it can't meet a requirement. When there is a real choice:

1. List what the requirements demand, separating must-haves from preferences.
2. Consider two or three realistic options, including "use what we have" and "buy it".
3. Compare them on fit, team experience, maturity and support, security record, licence, running cost, and how hard it would be to leave.
4. Check current versions and support status in official documentation. Remembered details may be out of date.
5. Recommend one, say what would change your mind, and get the user's agreement.

Without other constraints, favour widely used, well-documented tools the team already knows. Don't hand-build identity, cryptography or payment handling.

## 7. Designing for growth and failure

- Keep application processes stateless, so more can be added.
- Move slow work to a queue once a person would otherwise wait for it.
- Bound everything: page sizes, request sizes, timeouts, retries, queue lengths.
- Make operations that may be repeated safe to repeat.
- Decide what users see when each dependency is down.
- Size from stated volumes. If none are given, ask, and don't design for imagined scale.

## 8. Recording decisions

Use `templates/adr.md` when reversing a decision would take days or longer, such as a database, a service boundary, an identity approach or a public contract. State the forces, the options, the choice, and what it makes harder.
