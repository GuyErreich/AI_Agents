---
name: ankyr-ci-pr
description: Pull-request creation workflow — review at PR tier, then open the PR with a conventional title and Summary + Test plan body from the assets template. Use when the user asks to create or open a PR.
---

# CI — Pull Request

The milestone workflow for opening a pull request.

## Foundation

Resolve standards in this order: the `AGENT.md` chain (leaf → root), then project rules, then project skills, then this plugin's matching skill if installed. The first source that speaks wins. Consent, review-gate, and security floors always apply.

## When to load references and assets

| Topic | Resource |
|---|---|
| Title prefix (`feat:`, `fix:`, etc.) and release-notes grouping | `references/title-conventions.md` |
| Refresh a stale existing PR body | `references/body-refresh.md` |
| PR body scaffold (Summary + Test plan) | `assets/pr-template.md` |

Load `title-conventions.md` before choosing the PR title. Copy/adapt `pr-template.md` for the body. Under **Summary**, place each change in the matching section (Features, Bug Fixes, etc.); **omit empty sections**. Load `body-refresh.md` when the user asks to update an existing PR body, or when step 1 finds a PR already open.

## Read-only during create

PR creation must **not** create commits or modify repository files. Describe the branch as it already is.

**Exception:** the `ankyr-review` plugin's `ankyr-pr-resolver` and `ankyr-ci-pr-review-loop` (if installed) hold scoped consent to commit and push approved fixes — that is a different workflow, not this one.

## Workflow

1. **Existing-PR check.** `gh pr list --head <branch> --base <base> --state all` (base from `AGENT.md`). If a PR exists, print the URL and **stop** — or, if the user asked to refresh the body, follow `references/body-refresh.md`. Never attempt a duplicate create.
2. **Understand the full branch.** Inspect status, the full diff since the branch diverged from the base, and the commit history — not just the latest commit.
3. **Review at PR tier.** Prefer the project's reviewer; if none, load the `ankyr-review` plugin's `skills/ankyr-reviewer/SKILL.md` if installed (tier: pr, `merge-base...HEAD`). Require a clean verdict or an explicit skip before opening the PR.
4. **Ensure the branch is pushed.** Opening a PR requires the branch on the remote — but pushing requires explicit push consent (see `git-push-consent.mdc` and the push skill). Ask before pushing if needed.
5. **Open the PR:**
   - **Title** — one line; prefix from `references/title-conventions.md` matching the primary change type (prefer `feat:` / `fix:` for auto-semver repos).
   - **Body** — from `assets/pr-template.md`, passed via HEREDOC to `gh pr create --body "$(cat <<'EOF' ... EOF)"`. Group changes under Summary by type (Features, Bug Fixes, …); drop sections with no items.
   - **Assignee** — pass `--assignee @me` (`@me` is the authenticated `gh` user). If the user named a different assignee, use that login instead of `@me`.
   - Multi-concern branches: use multiple Summary sections when needed; **title** still reflects the dominant change type for squash-merge release notes (`header_only`).
6. **Verify assignee.** `gh pr view --json assignees,url` — confirm the chosen login is present. If create did not assign, run `gh pr edit <n> --add-assignee @me` (or the named login) and re-check. Report if assignment still fails; do not claim success.
7. Write complete sentences. Reflect all commits in the branch, not only the most recent. For the wording (bottom line first, diagram for flow changes, specific reviewer question), prefer the project's writing skill; if none, see the `ankyr-writing` plugin's `skills/ankyr-writing/references/media/pr-issue.md` if installed. Return the PR URL when done.
