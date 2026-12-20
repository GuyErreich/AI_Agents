---
description: Plan-first artifact — when the host has no Plan mode, write plan.md and wait for user review before implementation
---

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
