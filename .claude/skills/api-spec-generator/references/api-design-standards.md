# API Specification Standards

## Contents
1. Standards this skill follows
2. Which endpoints to specify
3. Document structure (OpenAPI 3.1)
4. Paths, naming and versioning
5. Operations
6. Requests: parameters, bodies, file uploads
7. Responses and status codes
8. Errors: RFC 9457 Problem Details
9. Schemas and data types
10. Security
11. Cross-cutting headers: rate limits, idempotency, pagination, correlation
12. Examples
13. Traceability extensions
14. Final checklist

---

## 1. Standards this skill follows

| Standard | Used for |
|----------|----------|
| OpenAPI Specification 3.1.0 | Document format (`openapi: 3.1.0`); schemas are JSON Schema 2020-12 |
| RFC 9110 HTTP Semantics | Method meaning (safe, idempotent), status codes, `Retry-After` |
| RFC 9457 Problem Details for HTTP APIs | Every error body: `application/problem+json` |
| RFC 3339 / ISO 8601 | `date` and `date-time` formats |
| ISO 4217 | Currency codes (`^[A-Z]{3}$`) |
| RFC 8288 Web Linking | Optional `Link` header for pagination |
| IETF drafts: `Idempotency-Key` header; `RateLimit` / `RateLimit-Policy` headers | Retry-safe POSTs; rate-limit signalling (mark as draft in descriptions) |
| Semantic Versioning | `info.version` of the specification document |

Use OpenAPI 3.0.3 only when the user's toolchain can't read 3.1; then use `nullable: true` and `format: binary` instead of 3.1 type arrays and `contentMediaType`, and say so in `info.description`.

## 2. Which endpoints to specify

Specify the endpoints **the system exposes**: those named in functional requirements, user stories, the HLSA's API components or its inbound integrations (for example "INT-05 FastAPI HTTP interface, In").

Don't specify:
- APIs the system **calls** (outbound integrations such as a payment provider or an LLM API): they are the provider's contract, not ours.
- Endpoints nobody asked for. If the design clearly needs one (for example a job-status endpoint for an async flow), list it under "Open questions" in `info.description` instead of adding it, because a spec is a contract and invented operations become accidental commitments.
- Framework-generated documentation routes (`/docs`, `/openapi.json`) as operations; mention them in `info.description`.

## 3. Document structure (OpenAPI 3.1)

Top-level keys, in this order: `openapi`, `info`, `servers`, `security`, `tags`, `paths`, `components`, then `x-` extensions.

- `info`: `title`, `version` (spec SemVer, start at `0.1.0` for a draft), `summary`, `description` (Markdown: purpose, authentication, error model, limits, versioning policy, open questions), `contact` if known, `license` only if known.
- `servers`: one entry per environment from the HLSA deployment; use server variables with defaults for hosts not yet known, and say they are placeholders.
- `tags`: one per resource or capability, each with a description.
- `components`: `schemas`, `parameters`, `headers`, `responses`, `requestBodies`, `examples`, `securitySchemes`. Reuse through `$ref`; define each error response once.

## 4. Paths, naming and versioning

- Paths: lower-case, hyphen-separated segments, plural nouns for collections (`/invoices`, `/invoices/{invoiceId}`). An action that is not CRUD may be a sub-resource verb (`/invoices/extract`) when the requirements name it so; keep the requirement's path exactly.
- Path parameters: lowerCamelCase in braces, declared in `parameters` with `in: path`, `required: true`.
- Property names: follow the domain model in the requirements (for example snake_case if the data entities use it). Be consistent across the whole spec; mixed casing is the most common review finding.
- Versioning: major version in the path (`/v1/...`) when the requirements show it; non-versioned operational endpoints (`/health`) stay unversioned. Breaking changes need a new major version; additive changes don't.

## 5. Operations

Every operation has:

- `operationId`: unique, lowerCamelCase verb + noun (`extractInvoice`, `getHealth`). Code generators turn it into method names.
- `summary` (one line, under ~60 characters) and `description` (behaviour, side effects, limits, which requirement IDs it implements).
- `tags`: at least one, defined at the top level.
- `security`: inherits the global requirement; set `security: []` explicitly for public endpoints and say why.
- `responses`: every status the requirements name, plus the standard errors in section 7.
- `x-requirements` and `x-components` (section 13).

Respect method semantics (RFC 9110): GET, HEAD and OPTIONS are safe; PUT and DELETE are idempotent; POST is neither unless an `Idempotency-Key` makes it so.

## 6. Requests: parameters, bodies, file uploads

- Define reusable parameters and headers in `components`.
- JSON bodies: `application/json`, with a `$ref` schema and an example.
- File uploads (OpenAPI 3.1): `multipart/form-data` with a binary part:

```yaml
requestBody:
  required: true
  content:
    multipart/form-data:
      schema:
        type: object
        required: [file]
        properties:
          file:
            type: string
            contentMediaType: application/octet-stream
            description: The document to process.
      encoding:
        file:
          contentType: application/pdf, image/png, image/jpeg
```

State size and count limits in the description and map them to 413 / 415 responses.

## 7. Responses and status codes

| Situation | Status |
|-----------|--------|
| Success with body | 200 (201 + `Location` when a resource is created; 202 + status URL for async work) |
| Malformed syntax that can't be parsed at all | 400 |
| Missing or invalid credentials | 401 (+ `WWW-Authenticate` when the scheme defines one) |
| Authenticated but not allowed | 403 |
| Resource not found | 404 |
| Conflict with current state, duplicate | 409 |
| Body too large | 413 |
| Unsupported media type | 415 |
| Well-formed but semantically invalid request | 422 |
| Rate limited | 429 + `Retry-After` |
| Unexpected server error | 500 |
| Upstream dependency failed | 502 (bad response) / 504 (timeout) |
| Temporarily unavailable | 503 + `Retry-After` |

Use the requirements' status codes exactly when they specify them. A business outcome is not an HTTP error: "the document was processed and needs human review" is a 200 with an outcome field, not a 4xx, because the request itself succeeded.

## 8. Errors: RFC 9457 Problem Details

All 4xx and 5xx responses use media type `application/problem+json` and one shared `Problem` schema:

| Member | Type | Meaning |
|--------|------|---------|
| `type` | URI reference | Identifies the problem type; documentable, stable (`https://errors.example.com/file-too-large` or a relative URI). Defaults to `about:blank` |
| `title` | string | Short human summary of the type |
| `status` | integer | The HTTP status code |
| `detail` | string | Human explanation of this occurrence; no stack traces or secrets |
| `instance` | URI reference | Identifies this occurrence (for example a request ID) |
| extensions | any | Allowed; for example `code` (machine-readable reason) and `errors` (list of field errors for 422) |

Define each error once under `components.responses` (`Unauthorized`, `PayloadTooLarge`, …) and reference it from operations.

## 9. Schemas and data types

- Name schemas in PascalCase nouns (`InvoiceExtraction`, `LineItem`, `Problem`).
- Mark `required` explicitly; use `additionalProperties: false` on request bodies and on closed response objects so clients and validators catch drift.
- Optional values that may be absent: omit from `required`. Values that may be explicitly null (OpenAPI 3.1): `type: [string, "null"]`.
- Money: decimal **strings** with a pattern (`^\d+(\.\d{1,2})?$`) when the domain demands exact arithmetic; never binary floats.
- Dates: `type: string, format: date`; timestamps: `format: date-time` in UTC.
- Enums: list every value with a description of each (OpenAPI 3.1 allows `oneOf` of `const` with `description`, or a description table).
- Variants: `oneOf` + `discriminator` (`propertyName`, `mapping`) when the response shape depends on a field such as an outcome or status.
- Descriptions on every schema and every non-obvious property, citing the business rule IDs that constrain it.

## 10. Security

- Declare schemes in `components.securitySchemes` and apply a global `security` requirement:
  - API key in a header: `type: apiKey`, `in: header`, `name: X-API-Key`.
  - Bearer tokens: `type: http`, `scheme: bearer`, `bearerFormat: JWT`.
  - OAuth 2.0 / OIDC: `type: oauth2` with flows and scopes, or `type: openIdConnect`.
- Public endpoints override with `security: []`.
- State in descriptions: where credentials come from, that they are never put in URLs, and what a 401 vs 403 means.
- Never include real keys, tokens or personal data in examples.

## 11. Cross-cutting headers: rate limits, idempotency, pagination, correlation

Add these only when the requirements or HLSA call for them, or mark them optional with the reason:

- **Rate limiting:** 429 with `Retry-After` (RFC 9110); optionally `RateLimit` and `RateLimit-Policy` (IETF draft).
- **Idempotency:** `Idempotency-Key` request header (IETF draft) on POSTs that create resources or cost money, with the replay behaviour described.
- **Pagination:** cursor-based `limit` + `cursor` query parameters and a `next_cursor` (or `Link: rel="next"`) in the response for any list endpoint.
- **Correlation:** an optional `X-Request-ID` request header echoed in responses and used as the problem `instance`.

## 12. Examples

Give at least one example for every request body and every response with content, using realistic but fictional values (`Acme Supplies Ltd`, `PO-88213`, IBAN `GB82WEST12345698765432`, the standard documentation IBAN). Use named `examples` when there are several cases (success, each business outcome, each error), because reviewers and mock servers rely on them.

## 13. Traceability extensions

Specification extensions (`x-` keys) are allowed by OpenAPI and ignored by tools that don't know them:

| Location | Extension | Content |
|----------|-----------|---------|
| Root | `x-source-documents` | Relative paths and versions of the requirements and HLSA used |
| Operation | `x-requirements` | Requirement IDs the operation implements (FR-, US-, NFR-, INT-) |
| Operation | `x-components` | HLSA component IDs that implement it (C-nn) |
| Schema | `x-data-entity` | The requirements' data entity it represents |

## 14. Final checklist

- [ ] Every endpoint the requirements or HLSA say the system exposes is specified, with the exact method and path; no outbound or invented endpoints.
- [ ] `openapi: 3.1.0`; `info` has title, SemVer version, description with auth, errors, limits and open questions; `servers` match the HLSA environments.
- [ ] Every operation: unique lowerCamelCase `operationId`, summary, tag, `x-requirements`, explicit security (or `security: []`).
- [ ] Status codes match the requirements; all errors are `application/problem+json` via shared `components.responses`.
- [ ] Schemas follow the requirements' data entities (names, required fields, formats, enums); money as decimal strings; consistent property casing.
- [ ] Every request body and response with content has an example; no real secrets or personal data.
- [ ] `check_openapi.py` passes (and the full validator, when installed).
