---
description: Mobile variant UI structure — hierarchy and composition under components/ui/mobile
paths:
- '**/components/ui/**/mobile/**/*.{tsx,jsx,css,scss}'
---

# Mobile variant UI

When editing files under `**/components/ui/**/mobile/**`:

- Prefer the project's UI skill; if none, load this plugin's `skills/ankyr-ui/SKILL.md` if installed, and **`references/components-ui-hierarchy.md`**.
- Mobile folder is **layout composition only** — compose from domain `common/`, never duplicate base logic.
- Thin selectors live at domain root, not inside `mobile/`. See `references/responsive-variants.md`.
- Reuse section wrappers; keep variant files declarative.

Motion, pickers, edge entrance: paired **`mobile-ux.mdc`** (same glob) → `ux` + `references/mobile/*`.
