---
description: Use the CI skills when starting work off base, committing, opening an issue, opening a PR, pushing, or releasing
---

# CI Milestones

When the user asks to start new work, commit, open an issue, open a PR, push, or release/promote, run the matching CI skill (each reviews before the git action and respects consent):

| Intent | Skill |
|---|---|
| Start new work / new branch / implement off base | `skills/ankyr-ci-worktree/SKILL.md` |
| Create / switch branch | `skills/ankyr-ci-worktree/SKILL.md` (`references/branch-naming.md`) |
| Commit | `skills/ankyr-ci-commit/SKILL.md` |
| Open / create an issue | `skills/ankyr-ci-issue/SKILL.md` |
| Clear / size-check / split a PR | `skills/ankyr-ci-pr-clearance/SKILL.md` |
| Open / create a PR | `skills/ankyr-ci-pr/SKILL.md` |
| Update an existing PR body | `skills/ankyr-ci-pr/SKILL.md` (`references/body-refresh.md`) |
| Push | `skills/ankyr-ci-push/SKILL.md` |
| Release / promote / publish | `skills/ankyr-ci-release/SKILL.md` |
| Fix-until-clean self-review | `ankyr-review` plugin `skills/ankyr-ci-local-review-loop/SKILL.md` if installed |
| Autonomous PR review-fix loop | `ankyr-review` plugin `skills/ankyr-ci-pr-review-loop/SKILL.md` if installed |

See the `ankyr` core plugin's `rules/ankyr/behaviors/worktree-first.mdc` for the worktree gate, `rules/ankyr/behaviors/code-review-gate.mdc` for the review gate, and `rules/ankyr/behaviors/git-*-consent.mdc` for consent rules (if installed).
