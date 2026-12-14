---
description: Use the reviewer skill for any code review, self-review, or pre-milestone inspection
---

# Reviewer

When the user asks to review code, self-review changes, inspect a diff before a commit/PR/push milestone, or review **the PR**:

- Prefer the project's reviewer; if none, load this plugin's `skills/ankyr-reviewer/SKILL.md` if installed.
- It applies project standards first, then this plugin's defaults if installed, and reads the `AGENT.md` chain. Findings must trace to a standard that applies to this project.
- Load its `references/` only when a phase needs them.

When reviewing **the open PR**, also load `references/pr-comments.md`: table in chat only; post on GitHub only when there is ≥1 finding (concise inline comments + one-sentence body). Never post clean-pass status reviews, Verdict/Lint checklists, or “intended event” footnotes on the PR. Clean verdicts require `references/thoroughness-pass.md` and every matching `references/lenses/*` specialist lens.

The reviewer reports findings; it does not fix them unless the user asks. See the `ankyr` core plugin's `rules/ankyr/behaviors/code-review-gate.mdc` if installed for milestone wiring.
