---
description: Flag gaps in skills, rules, and agent instructions after completing a task
---

# Improvement Flagging

After completing a task — especially when a reusable pattern, class-of-bug, or instruction gap showed up, or when editing `skills/` / `rules/`:

1. End the response with a **`## Improvement flags`** section (use `- [none]` when nothing applies).
2. Flag **class-of-bug** fixes on first occurrence — not only after the pattern repeats.
3. Prefer the project's improvement-protocol skill; if none, load the `ankyr-authoring` plugin's `skills/ankyr-improvement-protocol/SKILL.md` if installed when drafting flags or implementing doc updates.
4. **Do not** implement skill/rule file changes unless the user approved (parallel session or explicit request).

Portable lessons → Ankyr plugins (`skills/**`). Project contracts → consuming repo `.cursor/skills/project/**`.
