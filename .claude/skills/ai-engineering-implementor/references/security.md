# Security

## Contents
1. Quick threat check
2. Authentication
3. Authorisation
4. Input and output
5. Secrets and personal data
6. Web protections
7. Dependencies and configuration
8. Checklist

## 1. Quick threat check

Before building, answer in a line each: What is valuable here? Who can reach this code? What do they control? What if they are signed in but malicious? What if they repeat, reorder or flood requests? How would we know?

Turn each real answer into a control and a test.

## 2. Authentication

- Use the project's identity system, an established provider (OpenID Connect) or the framework's own module. Don't design your own.
- If passwords must be stored: a password hash such as Argon2id, scrypt or bcrypt, with settings from current OWASP guidance.
- Browser sessions: cookies with `Secure`, `HttpOnly` and `SameSite`; a new session ID at sign-in; expiry; sign-out that ends the session on the server.
- Tokens: verify signature, issuer, audience, expiry and the expected algorithm. Keep access tokens short-lived. Don't store them where page scripts can read them.
- Reset and invitation links: random, single use, short-lived, stored hashed.
- Give the same response whether or not an account exists, and limit repeated attempts.
- Ask whether multi-factor sign-in is required, especially for administrators.

## 3. Authorisation

- Refuse by default. Check on the server, on every request.
- Check the action **and** the record: "may approve jobs" and "may approve this job". Missing record checks are among the most common serious flaws.
- Take identity from the session, never from a request field.
- Include the tenant or owner in the query itself.
- Keep the rules in one place, named after the business rule.
- Roles and permissions are business decisions. If the requirements don't say who may do something, ask.
- Test each rule from the refused side: another role, another person's record, another tenant, nobody signed in.

## 4. Input and output

| Risk | Control |
|---|---|
| SQL and other injection | Parameterised queries. Choose identifiers such as sort columns from a fixed list |
| Command injection | Avoid the shell, and pass arguments as a list |
| Cross-site scripting | Automatic escaping in templates, a content security policy, sanitising where rich text is required |
| Path traversal | Generate names yourself, resolve the path and confirm it stays inside the folder |
| Server-side request forgery | Allow-list destinations, block internal addresses, limit redirects |
| Unsafe deserialisation | Plain data formats with a schema |
| File uploads | Limit size, check content as well as extension, store outside the web root, serve as a download |
| Overload | Limits on size, page length and rate |

## 5. Secrets and personal data

- Keep secrets out of code, history, logs, error messages, URLs and front-end bundles. If one has been committed, tell the user that it needs replacing. Deleting the line isn't enough.
- Collect only the personal data that is needed, restrict who sees it, and implement the stated retention.
- Encrypt in transit always, and at rest where the platform or requirement calls for it. Use standard libraries.
- Compare secret values with a constant-time function.
- Whether a law applies is for the organisation's legal or compliance team. Raise it, and don't declare compliance yourself.

## 6. Web protections

- Cross-site request forgery protection for cookie-based sessions.
- CORS limited to known origins. Never reflect any origin while allowing credentials.
- Headers: content security policy, `Strict-Transport-Security`, `X-Content-Type-Options`, frame restrictions.
- Redirect only to known destinations.

## 7. Dependencies and configuration

Run the project's dependency audit and secret scan if it has them. Turn debug modes off in production, give database and cloud accounts the least access they need, and leave no default accounts.

## 8. Checklist

- [ ] Every new entry point checks identity and permission, including per record
- [ ] Refused cases have tests
- [ ] Input is validated against known fields, and queries are parameterised
- [ ] Output is escaped, and errors reveal nothing internal
- [ ] No secrets or personal data in code, logs or tests
- [ ] Security-relevant actions are recorded with who and when
- [ ] Limits exist on size, rate and repetition
- [ ] New dependencies were checked

Report what was checked and how. This isn't a substitute for a penetration test, so recommend one where the risk justifies it.
