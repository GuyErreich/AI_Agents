---
description: Test-authoring standards
paths:
- '**/test_*.py'
- '**/*_test.py'
- '**/*.{test,spec}.{ts,tsx,js,mjs}'
- '**/conftest.py'
---

# Testing

When editing matching files:

- Apply engineering foundations first (always-applied rule).
- Prefer the project's testing skill; if none, load this plugin's `skills/ankyr-testing/SKILL.md` if installed.
- Load the matching language skill's `references/testing.md` for runner specifics (`python` for pytest files, `nodejs` for `.js`/`.mjs`/`.ts` scripts).

Key rules: test behavior at seams; mock only true I/O (except real-boundary smoke tests); prefer fakes and shared data files; table-driven cases; failing tests must exit non-zero.
