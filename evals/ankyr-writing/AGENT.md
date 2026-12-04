# ankyr-writing evals

Agent SDK evals that measure the `ankyr-writing` skill. Not shipped with the plugin and not run in CI: every case is a real model turn and needs a Cursor credential.

## What it measures

| Measure | How |
|---|---|
| Trigger accuracy | `with-skill` must load the skill on every writing case (`t.loadedSkill`) and must not load it on short coding or fact prompts (`trigger.eval.ts`) |
| Output quality | Each writing case gets format checks for its medium, a filler scan, a sentence-length score, and LLM judges for bottom line, MECE, required facts, ask, and plain English |
| Lift | `baseline` runs the same cases and assertions without the rule or the skill; `npm run compare` prints pass rates per criterion |

## Layout

- `shared/cases.ts` — the dataset. One `WritingCase` per medium task, plus `NON_WRITING_CASES`.
- `shared/suite.ts` — the assertions. Each name starts with a `[family]` tag that `compare.ts` groups by.
- `shared/agent.ts` — model, judge model, and instructions. `with-skill` inlines the shipped always-on rule from `plugins/ankyr-writing/rules/` because Agent SDK does not mount plugin rules.
- `with-skill/` — mounts `plugins/ankyr-writing` with `cursorPlugin`, so the eval uses the shipped files.
- `baseline/` — the same agent with neither the rule nor the skill.

## Validate

Run from this folder:

```bash
npm install
npm run check        # tsc
npm run validate     # agent-sdk validate, both variants
npm run list         # case ids, no credential needed
npm run audit        # high/critical advisories (see below)
npx agent-sdk login  # once, interactive
npm run eval         # both variants, then the comparison table
```

`npm audit` also reports moderate advisories inside `@grok/agent-sdk`'s pinned
dependencies (minimatch, `@opentelemetry/*`): there is no in-range fix, and
`npm audit fix` changes nothing. The gate above fails on high and critical only.
Treat a new high or critical entry as a real blocker, and re-check when the SDK
version is bumped — an SDK release is the fix.

Set `WRITING_EVAL_ITERATIONS=3` to repeat each case and average out model variance. Results land in `.results/<variant>/` (`summary.json`, `results.jsonl`, `evals/<case-id>.json`). Read the per-case JSON before you change the skill.

## Hillclimb rules

- Change one lever per round (one skill section, one reference, or the rule), rerun the same cases, and keep the change only when the comparison improves without a new failure.
- Never weaken an assertion or delete a case to make a round pass. Add a case that would have failed before a kept fix.
- Keep cases free of the skill's own wording, so the evals test behavior instead of keyword echo.
