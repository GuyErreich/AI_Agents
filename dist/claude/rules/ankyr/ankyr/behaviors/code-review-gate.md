---
description: Run the reviewer at commit, PR, and push milestones via the CI skills
---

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
