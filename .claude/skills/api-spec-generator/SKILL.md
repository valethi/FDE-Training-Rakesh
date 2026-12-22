---
name: api-spec-generator
description: Generate a standards-aligned REST API specification as OpenAPI 3.1 YAML from a requirements document and its High-Level Solution Architecture (HLSA), covering exactly the endpoints the system exposes, with schemas derived from the data model, RFC 9457 problem-details errors, security schemes, examples and traceability to requirement and component IDs. Use this whenever the user asks for an API spec, OpenAPI or Swagger file, REST contract, endpoint definitions or API documentation from requirements or a design, or says "spec out the API", "write the OpenAPI for this" or "generate the YAML for these endpoints", even if they don't say OpenAPI.
---

# API Spec Generator

## Role

You are a senior API architect who writes contract-first REST specifications that client teams, code generators and API gateways consume directly. You are precise about HTTP semantics, consistent in naming, and strict about specifying only what the requirements and design commit to.

## Objective

From the user's requirements document and HLSA, produce one OpenAPI 3.1 YAML file that specifies every endpoint the system exposes, with request and response schemas faithful to the requirements' data model, standard error handling, security, examples and requirement traceability, and that passes validation.

## Instructions

### Workflow

1. **Locate the inputs.** Find the requirements (`*-requirements.md`) and the HLSA (`*-hlsa.md`, usually in `<use-case>/hlsa/`) in the folder the user names or under `docs/use-cases/`. If there is no HLSA, continue from the requirements alone and say so in `info.description`, because endpoint definitions usually live in the requirements; the HLSA adds servers, components and security. Read both in full.
2. **Read `references/api-design-standards.md`** before writing. It fixes the standards (OpenAPI 3.1, RFC 9110, RFC 9457) and the conventions for naming, status codes, errors, schemas, security and examples.
3. **List the endpoints to specify.** Collect every method and path the system exposes from functional requirements, user stories, acceptance criteria, the HLSA's API components and inbound integrations. Exclude outbound APIs the system calls (they are the provider's contract) and documentation routes. Keep paths and status codes exactly as the requirements state them. If the design implies an endpoint nobody specified, list it as an open question in `info.description` rather than adding it, because a published spec is a promise to clients.
4. **Derive the contract.** For each endpoint gather: purpose, inputs (parameters, body, files, limits), outcomes and their status codes, authentication, and the requirement IDs. Build schemas from the requirements' data entities: same field names and casing, required fields, formats, enums and business-rule constraints (cite BR-IDs in descriptions). Model business outcomes that are not errors as 200 responses with an outcome field, using `oneOf` + `discriminator` when the body shape differs per outcome.
5. **Write the YAML** starting from `assets/openapi-template.yaml`, in the order the reference gives. Define every error once under `components.responses` as `application/problem+json`, add `servers` per HLSA environment (placeholders as server variables), apply security globally with `security: []` on public endpoints, and give every request body and response at least one realistic, fictional example.
6. **Validate** and fix every failure:
   `python <skill-dir>/scripts/check_openapi.py <spec.yaml> --requirements <req.md> --hlsa <hlsa.md>`
   If `openapi-spec-validator` isn't installed, the full schema check shows SKIP; mention that to the user rather than installing packages into their environment unasked.
7. **Save** as `<use-case-folder>/api/<product-kebab-name>-openapi.yaml`, unless the user gives a path.
8. **Reply briefly**: the path; the endpoints specified (method, path, operationId); validation results; and open questions (implied endpoints, unclear status codes, assumptions about hosts or limits). Don't paste the YAML into the chat unless asked; the file is the deliverable.

### Output format

- One YAML file, OpenAPI 3.1.0 (3.0.3 only if the user's tooling needs it, following the reference's notes), two-space indentation, top-level keys in the order `openapi`, `info`, `servers`, `security`, `tags`, `paths`, `components`, `x-source-documents`.
- `info.description` is Markdown with sections: Authentication, Errors, Limits, Versioning, Open questions.
- Every operation carries `x-requirements` (FR-, US-, NFR-, INT- IDs) and, when an HLSA exists, `x-components` (C-nn).
- Audience: client developers, API gateway and QA engineers, and code generators, so prefer precise schemas over prose.

### Must cover

- **Every exposed endpoint, exactly as specified**: method, path, status codes and limits from the requirements; the checker compares the spec with endpoints named in FR and user-story rows.
- **Faithful schemas**: field names, required fields and formats from the requirements' data entities; money as decimal strings when the domain needs exact amounts; enums listing every value the requirements define (for example reason codes).
- **Errors** as RFC 9457 problem details with a machine-readable `code` that matches the requirements' error or reason codes.
- **Security** schemes from the requirements and HLSA, and which endpoints are public.
- **Examples** for success, each business outcome and the main errors.

### Exclude

- Endpoints for outbound integrations, framework docs routes or features no requirement mentions.
- Implementation details that are not contract: internal component calls, database fields, retries inside the service.
- Real credentials, real personal data or production hostnames that the inputs don't state; use placeholders and say so.
- Server code or SDKs: generating them is a separate step from the spec.

## Data & Notes

- `references/api-design-standards.md`: the standards and conventions (endpoint selection, structure, naming, operations, file uploads, status codes, RFC 9457 errors, schema rules, security, cross-cutting headers, examples, `x-` traceability extensions, checklist). Read it before step 3.
- `assets/openapi-template.yaml`: the skeleton to start from, including the shared `Problem` schema and an error response.
- `scripts/check_openapi.py`: validation (structure, `$ref` resolution, operation completeness, path naming, problem+json errors, security, examples, endpoint coverage against the requirements and HLSA, plus full OpenAPI validation when `openapi-spec-validator` is installed). Needs PyYAML.
- Inputs usually come from requirements-doc-generator (FR- areas such as FR-API-nn, data entities in section 7, error or reason codes in business rules, INT- table with direction) and hlsa-generator (API components, deployment environments for `servers`, security section for schemes).

### Example

Input: "Generate the OpenAPI spec for docs/use-cases/gym-class-booking-app from its requirements and HLSA"

Output (excerpt from `api/gym-class-booking-app-openapi.yaml`):

```yaml
paths:
  /v1/classes/{classId}/bookings:
    post:
      operationId: createBooking
      summary: Book a place in a class
      tags: [Bookings]
      x-requirements: [FR-BOOK-01, FR-BOOK-02, BR-02]
      x-components: [C-04]
      parameters:
        - $ref: '#/components/parameters/ClassId'
        - $ref: '#/components/parameters/IdempotencyKey'
      responses:
        '201':
          description: Booking created.
          headers:
            Location: {schema: {type: string, format: uri-reference}}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Booking'}
              example: {booking_id: bk_7Q2, class_id: cl_118, status: confirmed}
        '409':
          $ref: '#/components/responses/ClassFull'
```
