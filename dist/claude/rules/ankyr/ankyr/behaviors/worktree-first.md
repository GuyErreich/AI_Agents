---
description: Worktree-first gate — before editing on the AGENT.md base branch or in the primary checkout, create a wtp worktree; plans for branch-worthy work must open with a worktree Setup step; continue by absolute path in the worktree (no Cursor workspace switch required)
---

# Worktree First

Every new branch lives in its own worktree (prefer `wtp`). Never implement branch-worthy work in the **primary checkout** or **on the AGENT.md base branch** in place, unless the user **explicitly** waives.

## Hard gate (non-negotiable)

Before the **first file edit** on branch-worthy work (features, fixes, chores, refactors, issue/plan implementation, any task that will produce commits):

1. Prefer the project's worktree skill; if none, load the `ankyr-git` plugin's `skills/ankyr-ci-worktree/SKILL.md` if installed. Run **Detect checkout type** + **Preflight**.
2. Read the base branch from the repository-root `AGENT.md` Validate block (do not hardcode `dev` / `master`).
3. If the open workspace is the **primary checkout**, **or** `git branch --show-current` equals the base branch → **do not edit, commit, or push in that checkout**. Create or reuse a worktree, print its absolute path, and **continue there**: write tools use absolute paths under the worktree; shell uses that path as cwd (request elevated permissions when the sandbox cannot write outside the open workspace).

Plan approval alone is **not** a waiver.

## Plan mode

Planning writes no application code. Where the host has no Plan mode, write the plan to `plan.md` per `plan-first.mdc`. A plan for branch-worthy work **must** open with a Setup step that names the branch (`<prefix>/<slug>`), the base from `AGENT.md`, and the target worktree path. A plan without that step is incomplete — amend it before the first edit.

## Allowed without a new worktree

- Read-only exploration, questions, reviews, and planning (no file writes).
- Edits when the user explicitly says **work in place**, **skip worktree**, or **stay in this checkout**.
- Edits when the open workspace is already the **correct linked worktree** for the target branch (reuse via `wtp list` / `git worktree list`).

## Branch creation

- Do not `git checkout -b` / branch in the primary checkout by default.
- If a worktree for the target branch already exists, reuse it — do not create a duplicate.

## After create

Tell the user the worktree path. Do **not** require them to open that path as the Cursor workspace. Continue in the current session by targeting the worktree with absolute paths and worktree cwd. Relative edits against the primary checkout stay there — always pass the worktree path explicitly.
