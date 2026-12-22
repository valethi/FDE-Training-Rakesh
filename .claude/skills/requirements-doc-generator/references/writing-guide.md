# Requirement writing guide

Read this when the source is thin, the domain is unfamiliar, or you want a quick refresher before the self-check.

## Good requirement statements

A good requirement is **atomic** (one behaviour), **unambiguous** (one interpretation), **testable** (QA can write a pass/fail test), **traceable** (has a source), and **solution-neutral** (says what, not how).

| Weak | Why | Better |
|---|---|---|
| The system should be fast. | Vague, untestable | NFR: Search results shall return within 2 s at p95 for up to 500 concurrent users. |
| Users can log in and reset passwords. | Two behaviours | FR-001 login; FR-002 password reset |
| Use PostgreSQL to store orders. | Implementation, not need | The system shall persist orders durably for 7 years. (Note the DB choice as a constraint only if the source mandates it.) |
| The system shall handle errors appropriately. | Ambiguous | When the payment gateway times out, the system shall show "Payment could not be completed" and keep the cart intact. |

Words that signal ambiguity: fast, easy, user-friendly, intuitive, flexible, robust, secure, scalable, appropriate, etc., and/or, as needed, support (unspecified), minimal, maximise. Either quantify or raise an Open Question.

## Acceptance criteria

Given / When / Then, one scenario each. Cover the happy path, at least one negative path (invalid input, unauthorised user, missing data), and boundaries (limits, expiry, empty states).

```
AC-004.1 Given a cart with 1–50 items, when the user clicks Checkout, then the order summary page shows each item, quantity and total.
AC-004.2 (negative) Given an empty cart, when the user clicks Checkout, then the button is disabled and the message "Your cart is empty" is shown.
AC-004.3 (boundary) Given a cart with 51 items, when the user adds an item, then the system rejects it with "Maximum 50 items per order".
```

## NFR categories checklist

- **Performance:** response time (p95), throughput, batch windows.
- **Scalability:** user/data growth targets.
- **Availability & reliability:** uptime %, RPO/RTO, degraded-mode behaviour.
- **Security:** authentication, authorisation/roles, encryption in transit and at rest, OWASP concerns.
- **Privacy & compliance:** PII handling, consent, retention, GDPR/HIPAA/PCI/SOX where relevant.
- **Accessibility:** WCAG 2.2 AA unless the source says otherwise.
- **Auditability & logging:** who did what when; retention of audit logs.
- **Usability & localisation:** supported languages, time zones, currencies.
- **Compatibility:** browsers, devices, OS versions.
- **Maintainability & operability:** monitoring, alerting, configuration without deploy.

Include only categories relevant to the feature, but consider each one. Numbers you supply yourself are assumptions: label them `(inferred)` and add them to the Assumptions table.

## MoSCoW

- **Must:** release fails without it (legal, core flow).
- **Should:** important, workaround exists.
- **Could:** nice to have.
- **Won't (this release):** explicitly deferred; also list under Out of Scope.

## Handling thin input

When the description is a sentence or two, still produce the full document, but expect a long Open Questions list and many `(inferred)` labels. That is the honest result, and it gives stakeholders a concrete checklist to answer.
