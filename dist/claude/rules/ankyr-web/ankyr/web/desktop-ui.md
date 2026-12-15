---
description: Desktop variant UI structure — hierarchy and composition under components/ui/desktop
paths:
- '**/components/ui/**/desktop/**/*.{tsx,jsx,css,scss}'
---

# Desktop variant UI

When editing files under `**/components/ui/**/desktop/**`:

- Prefer the project's UI skill; if none, load this plugin's `skills/ankyr-ui/SKILL.md` if installed, and **`references/components-ui-hierarchy.md`**.
- Desktop folder is **layout composition only** — compose from domain `common/`, never duplicate base logic.
- Thin selectors live at domain root, not inside `desktop/`. See `references/responsive-variants.md`.
- Reuse section wrappers; keep variant files declarative.

Hover, wide nav, motion: paired **`desktop-ux.mdc`** (same glob) → `ux` + `references/desktop/*`.
