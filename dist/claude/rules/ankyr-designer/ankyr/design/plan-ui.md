---
description: Design-first gate — load the designer at the start of every Plan or Agent UI/UX task, before layout code
---

# Plan UI

At the **start** of any Plan or Agent task that designs, builds, or changes a screen or interactive surface (layout, user flow, visual hierarchy, call to action, new page, dialog, or state) — before plan steps or component code:

- Prefer the project's designer skill; if none, load this plugin's `skills/ankyr-designer/SKILL.md` if installed. Follow its **When to run** table; the `designer` subagent may produce the brief when the host delegates.
- A UI/UX plan opens with a Design step (Job → Approach → One primary → Reasons → Palette → Picture), right after any worktree Setup step.
- When the brief has pictures or references, carry the binding Reference fidelity statement and a dedicated 1:1 fidelity implementation task into the plan.
- No host Plan mode → write the Design step into `plan.md` at the workspace root (create the file with the general plan-first setup when absent) and stop for user review before implementation.
- Brief already accepted → implement via the skill's **Handoff**; do not redraw it.
- Copy-only, token-only, or a bug fix that does not move layout or the primary action → skip the brief and state the one-line reason.
