# Splitting Rules and `pr-splitter` Escalation

Rules for turning an over-budget diff (`clearance/split`) into a clean stack of independently reviewable PRs.

## Core principles

1. **Keep logic together.** Group each source file with its paired tests (for example `foo.py` + `test_foo.py`, `foo.ts` + `foo.test.ts`, `foo.go` + `foo_test.go`) and co-located package files into a single **unit**. Do not split a cohesive unit across layers unless it exceeds budget or introduces a cycle.
2. **Split foundations before consumers.** Order units along the dependency graph so schemas, types, core utilities, and shared contracts land in earlier layers, followed by callers, services, UI wiring, and docs.
3. **Each layer must build and pass tests alone.** A stacked PR is reviewed and merged bottom-up. Never leave a broken import, missing symbol, failing type check, or red test suite in an intermediate layer.
4. **Separate deletions and mechanical sweeps.** Peel deletions into a deletions-only layer first, then pure renames/moves and mechanical formatting/import-rewrite sweeps into their own dedicated layers before behavioral changes.
5. **Stay comfortably inside budget.** Target `<= 1500` points per layer (prefer `<= 1200` when clean seams exist so small follow-up fixes do not push a layer back into `clearance/split`).

## Presenting a deterministic split

When `pr-clearance score --format json` reports no `needs_logic_split` units:

1. Render the layer dependency chain as a Mermaid diagram:

```mermaid
flowchart LR
  Base["<base>"] --> L1["<layer-1-branch> (~pts)"]
  L1 --> L2["<layer-2-branch> (~pts)"]
```

2. Follow with a compact layer summary table (`Layer`, `Branch`, `Files`, `Est. Points`, `Depends On`) and the proposed `gh stack init` command.
3. Ask for explicit approval naming **commit** and **push** before executing.

## Escalating `needs_logic_split` to `pr-splitter`

Escalate only when the JSON report flags a single unit above 1500 points or a cycle in the unit import graph (`needs_logic_split`):

1. Capture the full JSON output from `pr-clearance score --base <base> --format json`.
2. Extract the diff for each flagged unit:

```bash
MERGE_BASE="$(git merge-base HEAD <base>)"
git diff -M "$MERGE_BASE...HEAD" -- <flagged-unit-paths>
```

3. Invoke the `pr-splitter` subagent (`agents/pr-splitter.md`) with the JSON report and flagged diffs. Do not ask `pr-splitter` to edit files, commit, or push.
4. Review the returned ordered layer table (`Layer`, `Branch`, `Files & Hunks`, `Rationale`, `Est. Points`, `Depends On`) to confirm every layer builds and pairs code with its tests, then present the table plus a Mermaid chain to the user for explicit approval.
