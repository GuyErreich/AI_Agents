# Ankyr ankyr — always-on instructions

# Code Review Gate

Before a git milestone, review the change with the reviewer skill. Do not commit, push, or open a PR until the required tier passed or the user explicitly skips review.

| Milestone | Skill (ankyr-git if installed) | Reviewer tier |
|---|---|---|
| Commit | `skills/ankyr-ci-commit/SKILL.md` | change |
| Open PR | `skills/ankyr-ci-pr/SKILL.md` | pr |
| Push | `skills/ankyr-ci-push/SKILL.md` | pr |

The reviewer is `skills/ankyr-reviewer/SKILL.md` in the `ankyr-review` plugin if installed. For an iterative fix-until-clean pass, use `skills/ankyr-ci-local-review-loop/SKILL.md`. For an autonomous PR review→fix loop, use `skills/ankyr-ci-pr-review-loop/SKILL.md` (both in `ankyr-review` if installed).

## Consent and skipping

- Commit needs explicit consent (`git-commit-consent.mdc`); push needs explicit consent (`git-push-consent.mdc`).
- If the user explicitly skips review, proceed but state that review was skipped.
- If the repo provides the review-lock helper, the CI skills may use it to skip a redundant scan when the tree is unchanged. It is advisory only — never a substitute for reviewing changed code, never a blocker when absent.

## Skip conditions

- No uncommitted changes → change tier is trivially clean.
- No branch diff vs the base → pr tier is trivially clean.

# Git Commit Consent

**Never run `git commit` without the user's explicit request.**

## What counts as consent

Explicit approval only — for example "commit", "commit this", "create a commit", "commit with message ...".

These do **not** count as commit consent on their own:

- Approving a general code or review plan (not a pr-resolver fix plan)
- Finishing fixes or passing lint/build
- Asking to push or open a PR (confirm the commit step explicitly)

**Exception — pr-resolver / pr-review-loop:** approving the resolver plan, an explicit "resolve comments" request, or invoking the autonomous PR review loop grants scoped commit consent for approved fix commits only. See the `ankyr-review` plugin's `skills/ankyr-pr-resolver/SKILL.md` (`## Scoped consent`) and `skills/ankyr-ci-pr-review-loop/SKILL.md` (`## Scoped consent`) if installed.

## Workflow when committing is requested

1. Prefer the project's commit skill; if none, load the `ankyr-git` plugin's `skills/ankyr-ci-commit/SKILL.md` if installed: consent confirmed, review at change tier, **split by logic into one or more commits**, draft messages, commit.
2. Do not stage files likely to contain secrets (`.env`, credentials, local MCP config). Warn if asked.
3. Do not push afterward unless pr-resolver Step 6 applies — general pushes need separate explicit consent (`git-push-consent.mdc`).

If a commit is rejected by a pre-commit check, fix the issue and create a new commit — do not amend a rejected commit.

# Git Push Consent

**Never run `git push` (or any push variant) without the user's explicit consent.**

## Forbidden Without Consent

- `git push`, `git push -u`, `git push origin <branch>`
- Force push: `git push --force`, `git push --force-with-lease`
- Pushing as part of another workflow (PR creation, review resolution, CI fix) unless the user asked to push or pr-resolver scoped consent applies (see Exceptions)

## What Counts as Consent

Explicit approval only — e.g. "push", "push to remote", "go ahead and push", "push the branch".

These do **not** count as push consent on their own:

- Approving a general code or review plan (not a pr-resolver fix plan)
- Asking to create a PR (ask before pushing; offer to push only if needed)
- Completing fixes, commits, or lint/build validation

## When Push May Be Needed

1. Finish local work (commit if requested).
2. Tell the user the branch is ready and whether a push is needed.
3. Wait for explicit push approval before running any push command.

## Exceptions

**pr-resolver / pr-review-loop:** when running the `ankyr-review` plugin's `ankyr-pr-resolver` or `ankyr-ci-pr-review-loop` (if installed), approving the resolver/loop plan or an explicit "resolve comments" / "run the PR review loop" request grants scoped push consent for approved fix commits on the current PR branch. See those skills' `## Scoped consent`. All other pushes still need explicit approval.

Prefer the project's push skill; if none, load the `ankyr-git` plugin's `skills/ankyr-ci-push/SKILL.md` if installed when the user asks to push.

# Improvement Flagging

After completing a task — especially when a reusable pattern, class-of-bug, or instruction gap showed up, or when editing `skills/` / `rules/`:

1. End the response with a **`## Improvement flags`** section (use `- [none]` when nothing applies).
2. Flag **class-of-bug** fixes on first occurrence — not only after the pattern repeats.
3. Prefer the project's improvement-protocol skill; if none, load the `ankyr-authoring` plugin's `skills/ankyr-improvement-protocol/SKILL.md` if installed when drafting flags or implementing doc updates.
4. **Do not** implement skill/rule file changes unless the user approved (parallel session or explicit request).

Portable lessons → Ankyr plugins (`skills/**`). Project contracts → consuming repo `.cursor/skills/project/**`.

# Plan First

When the host has **no Plan mode or plan approval gate** and the task is
plan-worthy (branch-worthy work, a multi-file change, a new feature, or a UI
change):

1. Write `plan.md` at the workspace root before changing application code.
2. Open with a **Setup** step naming the branch (`<prefix>/<slug>`), the base
   branch from `AGENT.md`, and the target worktree path — see `worktree-first.mdc`.
3. For UI/UX work, add the **Design** step from the designer skill right after
   Setup.
4. List ordered implementation steps and the validation commands from `AGENT.md`.
5. Stop and ask the user to review `plan.md`. Do not edit application code until
   they approve.

`plan.md` is a planning artifact, not branch work: writing it is allowed in the
current workspace, but never commit it unless the user asks. The worktree from
Setup is created only after approval, before the first implementation edit.

When the host provides Plan mode, follow the host's Plan mode instead; the
Setup-step requirement still applies.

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

# Engineering Foundations

Before writing or reviewing code, apply these universal principles:

- Reuse before creating. Extract when a second copy is the same reason to change. Similar shape with an unclear reason waits for a third occurrence. Do not extract coincidental similarity.
- Use explicit, honest types at boundaries; never use typing to hide a design problem.
- Name by responsibility and domain; stay consistent within a feature.
- Place code by responsibility; shared vs feature-local must be obvious from the path.
- Separate data, orchestration, presentation, and I/O; one module, one reason to change. Prefer a deep module — a small interface over rich behavior — over a chain of shallow wrappers.
- Couple what changes together; decouple what changes for different reasons — avoid both duplication and premature abstraction.
- Prefer composition and delegation. Use a function when there is no state to protect. At the second variant of one concern, depend on an interface and select the implementation in one place. Extend along the axis that will keep growing (new types or new operations). Do not add an interface for a single implementation.

These seven principles are the **default**, not the authority. Resolve a question in this order; the first source that speaks wins:

1. The `AGENT.md` chain (leaf → root)
2. Project rules (`.cursor/rules/project/**`)
3. Project skills (`.cursor/skills/project/**`)
4. This plugin's skills, if installed

Consent, review-gate, and security floors always apply and are not overridable by a later source.

Load this plugin's `skills/ankyr-engineering/SKILL.md` only when the project is silent on a principle and the skill is installed. Load its `references/` only when a principle needs deep guidance. Glob-specific rules and downstream skills must not repeat these bullets — they reference this foundation instead.

# Folder Hierarchy

Before creating, naming, moving, or reorganizing any folder:

Resolve folder-taxonomy questions in this order; the first source that speaks wins: the `AGENT.md` chain, then project rules, then project skills, then this plugin's `skills/ankyr-hierarchy/SKILL.md` if installed.

- Run the **nesting test** (wrong/meaningless outside parent?) and the **retrieval test** (where would a newcomer look?).
- Favor retrieval on conflict; leave a pointer from the other path.
- Load skill `references/` only when restructuring or when the resolved skill directs.
- Consent, review-gate, and security floors always apply.
