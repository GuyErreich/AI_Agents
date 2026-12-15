---
description: Web UI structure, reuse, and accessibility standards
paths:
- '**/*.{tsx,jsx,css,scss}'
---

# Web UI

When editing UI files:

- Apply engineering foundations first (always-applied rule).
- Layout, flow, hierarchy, or primary-action change with no accepted design brief → produce the brief first with the project's or an installed designer skill; copy-only, token-only, and layout-neutral fixes skip it with a one-line reason.
- Prefer the project's UI skill; if none, load this plugin's `skills/ankyr-ui/SKILL.md` if installed.
- Load its `references/` only when the skill directs.
- For motion, overlays, pickers, press feedback, or library choice → prefer the project's UX skill; if none, load this plugin's `skills/ankyr-ux/SKILL.md` if installed.
- Follow the nearest `AGENT.md` chain for the project's layout/viewport contract.

Key rules: reuse before creating, minimal wrappers, data/view separation via hooks, no magic values, hierarchy-first sizing, interactive behavior on semantic elements.
