---
description: Never commit without explicit user consent
---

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
