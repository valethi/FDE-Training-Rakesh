# Implementation Guide

Read only the parts you are building.

## Contents
1. Database
2. API
3. Backend logic
4. Frontend
5. Third-party integrations
6. Background work and events
7. AI model features

## 1. Database

- Put rules the data must always obey in the schema: not null, unique, foreign keys, checks.
- Change the schema through the project's migration tool. Never edit a migration that has been applied elsewhere.
- Think about existing rows for every change: which value do they get, and is it true?
- For a live system use expand and contract: add the new form, write both, backfill in batches, switch reads, then remove the old form in a later release.
- Check whether a change locks a large table on the engine in use.
- Index for real queries, including foreign keys used in joins. Each index slows writes.
- Page long lists. Prefer keyset paging for large or fast-changing data.
- Test the migration on a copy with realistic data, and test the way back. If there is no way back, say so before running it.

## 2. API

- Follow the API's current style and version policy. If there is a contract file such as OpenAPI, change it with the code.
- Names are resources, methods carry the meaning, and actions that don't fit get a sub-resource (`POST /jobs/7/approval`).

| Status | Use |
|---|---|
| 200, 201, 204 | Success, created, success with no body |
| 400 or 422 | Invalid input. Follow whichever the project uses |
| 401, 403 | Not signed in; signed in but not allowed |
| 404 | Not found, or hidden from this person |
| 409 | Conflicts with the current state |
| 429 | Too many requests |
| 500, 503 | Our fault; temporarily unavailable |

- Return one error shape everywhere, with a stable code, a readable message and field details. No stack traces.
- Accept only known fields, so nobody can set `role` or `owner_id` by adding it.
- Support an idempotency key where a repeated request would cost money or send something twice.
- Adding optional fields is safe. Removing, renaming or tightening is a breaking change.

## 3. Backend logic

- Handler: parse, call one use case, translate the result.
- Use case: check permission, load, let the domain decide, save, in one transaction.
- Domain: plain functions and types with no I/O.
- Make state changes explicit: which states allow which actions, and refuse the rest with a clear reason.
- Write the audit record in the same transaction as the change it describes.

## 4. Frontend

- Reuse the project's components, form handling, data fetching and design tokens before writing new ones.
- Design every state: loading, empty, error, partial, success, and not allowed.
- Validate in the browser for convenience. The server's validation is the one that counts.
- Hiding a button isn't access control. The API must refuse as well.
- Disable or guard repeat submission. Keep what the user typed when a request fails.
- Accessibility: semantic elements, labels on inputs, keyboard operation, visible focus, sufficient contrast, errors announced and linked to their field.
- Insert text as text. Avoid raw HTML insertion.
- Keep server data in the fetching layer and only true interface state in components.
- Check narrow screens, long text and slow networks.

## 5. Third-party integrations

1. Read the provider's current official documentation, including limits, errors and test environment. Don't write calls from memory.
2. Put it behind an adapter that speaks your domain's language.
3. Set timeouts on every call. Retry only failures that are temporary and operations that are safe to repeat, with increasing, randomised delays and a limit.
4. Send idempotency keys when supported.
5. Webhooks: verify the signature on the raw body, reject old timestamps, answer quickly, process later, and expect duplicates and reordering.
6. Decide what users see during an outage, and how the two systems are reconciled afterwards.
7. Test against recorded or simulated responses, including errors and timeouts, plus a small check in the provider's sandbox if there is access.

Never use live credentials in development.

## 6. Background work and events

- Assume a message can arrive twice, late or out of order.
- Pass IDs rather than whole records, and reload current state.
- Limit retries, then move failures somewhere visible with an alert.
- Record start, end, duration and result. Prevent overlapping runs if they would conflict.

## 7. AI model features

- Check current model names, limits and prices in the provider's documentation.
- Treat model output as untrusted input: validate structure, never execute it or insert it raw.
- Treat text from users and documents as data that may contain instructions. Limit what tools the model can call, and require a person's approval for consequential actions.
- Send only the data needed, and confirm the provider's data terms suit it.
- Set limits on time, tokens and cost, and define the behaviour when the model fails or is unsure.
- Keep prompts in version control and measure changes against a fixed set of examples.
