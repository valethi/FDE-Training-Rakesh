# {{use_case}}: {{suite}} tests

{{description}}.

```bash
./gradlew :qe:{{suite}}:{{use_case}}:{{suite_task}}
```

Tests marked `needs_task("T-nnn")` are written ahead of the feature and skip until the app's code carries `Implements: T-nnn`.
Traceability: `covers(...)` markers, reported in `qe/TRACEABILITY-{{use_case}}.md` by the ai-tester `check_tests.py`.
