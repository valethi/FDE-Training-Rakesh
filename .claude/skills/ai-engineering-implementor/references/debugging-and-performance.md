# Debugging and Performance

## Contents
1. Finding a cause
2. Common causes by symptom
3. When stuck
4. Performance method
5. Frequent performance causes

## 1. Finding a cause

1. **Reproduce** it with the smallest input that fails. For an intermittent fault, raise the odds: repeat, run in parallel, use production-like data.
2. **Read** the whole error, from the first failure. Later ones are often consequences.
3. **Narrow** it: which layer, which input, since which change? `git bisect` helps if it once worked.
4. **Form one explanation** that fits every fact, and predict what else would be true.
5. **Test the prediction** with a log, a debugger or a small experiment. Change one thing at a time.
6. **Fix the cause** where it arises. A null check at the crash site often hides the real fault.
7. **Prove it:** a test that failed before and passes now, then the full suite.
8. **Look for siblings** of the same mistake, and report the ones outside your scope.

Remove temporary logging afterwards. Don't delete data, caches or lock files as an experiment without knowing what they hold.

## 2. Common causes by symptom

| Symptom | Check first |
|---|---|
| Works locally, fails elsewhere | Versions, configuration, case-sensitive paths, time zone, permissions |
| Fails only sometimes | Races, shared test data, ordering, time, unawaited work |
| Fails after an upgrade | Release notes, changed defaults, duplicate versions |
| Wrong data, no error | Swallowed exception, stale cache, rounding, time zone, wrong join |
| 401 or 403 unexpectedly | Expired session, audience, cookie attributes, proxy headers |
| Browser blocks a request | CORS, mixed content, content security policy |
| Hangs | Lock, exhausted connection pool, missing timeout, unresolved promise |
| Import or build error | Circular import, path alias, missing generated code, stale build output |

## 3. When stuck

After three failed attempts, stop editing. Undo the experiments, list what is known and what has been ruled out, and question the assumption you haven't checked. Read the library's source or documentation for the installed version. If it still resists, report the evidence, the most likely cause and the next step, and don't ship a guess.

## 4. Performance method

1. Get a target: which operation, how fast, at what load. If there isn't one, ask or measure the present state first.
2. Measure with realistic data, and keep the figures.
3. Profile to find the dominant cost. Intuition is often wrong.
4. Change one thing, and measure again the same way.
5. Keep the change only if the gain justifies the added complexity, and report before and after with the conditions.

## 5. Frequent performance causes

| Cause | Remedy |
|---|---|
| One query per row | Join, batch or preload |
| Missing or unused index | Read the query plan, then index for the filter and sort |
| Loading everything | Page, select fewer columns, stream |
| Calls made one after another | Run independent ones together, with a limit |
| Repeated identical work | Cache, with a clear invalidation rule |
| Slow work inside a request | Move it to a queue |
| Large front-end bundle | Split by route, drop heavy libraries, compress images |
| Needless re-rendering | Fix state placement before adding memoisation |
| Lock contention | Shorter transactions, consistent lock order |
