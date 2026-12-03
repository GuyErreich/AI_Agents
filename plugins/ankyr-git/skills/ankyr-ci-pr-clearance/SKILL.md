---
name: ankyr-ci-pr-clearance
description: Measure PR review cost against the 1500-point clearance budget, plan logical stacked PRs when over budget, escalate oversized or cyclic units to the pr-splitter subagent, and execute draft stacks with gh stack after explicit commit and push approval. Use before opening a PR or when a branch looks large, mixed-concern, or over budget.
---

# CI — PR Clearance

Measure review cost before opening a pull request so oversized or mixed-concern branches split into small, reviewable, self-contained stack layers.

## Foundation

Resolve standards in this order: the `AGENT.md` chain (leaf → root), then project rules, then project skills, then this plugin's matching skill if installed. The first source that speaks wins. Consent, review-gate, and security floors always apply.

## When to load references

| Topic | Resource |
|---|---|
| Weights, tiers, edge cases, and manual estimate fallback | `references/scoring.md` |
| Unit grouping, dependency order, standalone layers, `pr-splitter` escalation | `references/splitting.md` |
| Backup ref, selective staging, `gh stack`, worktrees, and `gh pr create` fallback | `references/stacking.md` |

Load a reference only when the current step reaches that path.

## Workflow

1. **Resolve the base branch.** Read the base branch from the repository-root `AGENT.md` (Validate / Worktrees block — never hardcode `dev` or `main`). Confirm the working branch is not the base branch (`git branch --show-current`).

2. **Score the branch.** Run the clearance scorer against `<base>`:

```bash
uvx --from git+https://github.com/GuyErreich/PR-Clearance@v0 pr-clearance score --base <base> --format json
```

   - If the repository defines `.github/pr-clearance.yml`, the tool uses its configured budget and weights (default budget: **1500**).
   - If `uvx` is missing, offline, or fails to fetch, load `references/scoring.md` and compute a manual estimate from `git diff -M --numstat` and `git diff -U0`.

3. **Branch on the score:**
   - **Within budget (`<= 1500`, tiers `clearance/easy`, `clearance/moderate`, `clearance/heavy`):** Report the total score, tier, and any 0-point generated/lock exclusions, then continue to PR creation.
   - **Over budget (`> 1500`, tier `clearance/split`), all units fit (`needs_logic_split` absent/false):** Load `references/splitting.md` and `references/stacking.md`. Present the deterministic split plan as a **Mermaid** dependency chain plus a layer table (branch name, files, estimated points, depends-on) and stop for user approval.
   - **Over budget and `needs_logic_split` is true (a single unit exceeds 1500 points or the import graph has a cycle):** Load `references/splitting.md`. Capture the scorer JSON report and the `git diff $(git merge-base HEAD <base>)...HEAD -- <flagged-paths>` for the flagged unit(s), then launch the `pr-splitter` subagent (`agents/pr-splitter.md`) with both inputs. Present the returned ordered layer table and a **Mermaid** dependency chain for user approval.

4. **Wait for explicit execution approval.** Do **not** create backup refs, slice branches, commit, push, or open PRs during analysis. Execute only after the user explicitly approves the stack plan and authorizes both **commit** and **push**.

5. **Execute the approved stack** (follow `references/stacking.md`):
   - **Save a backup ref first** using `git stash create` (or `git rev-parse HEAD` when clean) and `git update-ref` so the original branch state is recoverable.
   - **Slice in dependency order.** For each layer, stage **only the named files or hunks** (`git add -- <paths>` or selective patch — never `git add -A` or interactive `git add -i`), verify the layer builds and passes tests alone, and commit with a Conventional Commit message.
   - **Stack and submit as drafts.** Run `gh stack init --base <base>`, `gh stack add`, and `gh stack submit` as drafts. If `gh stack` is unavailable, push and open chained draft PRs sequentially with `gh pr create --draft --base <parent>`, then run `gh stack link` when available.
   - Report the backup ref, created branch names, draft PR URLs, and score per layer.
