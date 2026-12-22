# Contributing
- No runtime dependencies.
- Use cases return `ok(value)` or `fail(code, message)` from `src/result.js`. They don't throw for expected refusals.
- Dates are `YYYY-MM-DD` strings. Use cases receive `today` as an argument and never read the clock.
- Tests live in `test/`, one file per module, run with `npm test`.
