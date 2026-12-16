---
name: ankyr-designer
description: >-
  UI/UX design planning — user job, approach graph, one primary action, a reason
  for every placement, a concrete builder palette, and literal screen pictures
  with 1:1 reference fidelity. Load at the start of any Plan or Agent task that
  designs, builds, or changes a screen, page, dialog, user flow, layout,
  hierarchy, button or call to action, or empty/error/loading state — before
  writing plan steps or layout code. Skip only for copy-only, token-only, or
  layout-neutral bug fixes.
---

# Designer

Plans screens the way a designer works: what the person came to finish, how they
approach the surface, which control is primary, why each placement exists, which
colors the builder must use, and a literal picture of the result. Implementation
structure and feel belong to `ankyr-ui` and `ankyr-ux` after the brief is
accepted.

## Foundation

Resolve standards project-first (`AGENT.md` chain, project rules, project skills,
then this plugin if installed). Preferred companions if installed: `ankyr-ui` for
structure/reuse/a11y and `ankyr-ux` for press/motion/overlays — load them only
**after** the design brief is accepted, never as a substitute for this process.

## When to run

Run at the **start** of the task in both Plan and Agent mode — before plan steps
that touch UI and before the first layout edit. In a plan, the Design step comes
right after any worktree Setup step and before every implementation step.

| Situation | Action |
|---|---|
| New or changed screen, page, dialog, flow, layout, hierarchy, call to action, or state | Full brief (Process below) |
| Brief already accepted, or the user asked only to implement a settled layout | Skip to **Handoff** |
| Copy-only, token-only, or bug fix that does not move layout or the primary action | Skip the brief; state the one-line reason |

When the host delegates to subagents, the `designer` agent can produce the brief;
the parent agent still owns implementation after acceptance.

When the host has **no Plan mode**, put the brief in `plan.md` at the workspace
root — as the Design step of the general plan when it exists, otherwise create
the file with a Setup step followed by Design — and stop for the user to review
before implementation. `plan.md` is never committed unless the user asks.

## Process (fixed order)

1. **Job** — one sentence: what the person came to finish.
2. **Approach** — their path: scan → recognize → decide → act → confirm (person
   flow, not a component tree).
3. **One primary action** — the control they came for is obvious; everything else
   is quieter and farther from where the eye finishes and the hand lands.
4. **Reason** — each placement, label, and size gets a sentence.
5. **Palette** — role → value mappings (reuse project tokens; mark `new` only when
   none fit). Exact colors live here; pictures render in this palette.
6. **Picture** — a palette mock of the proposed screen (and before/after when
   changing an existing screen); include empty/error/pressed when the change is a
   state. When any picture or reference exists, include the Reference fidelity
   contract and a detail inventory (see `design-process.md`).

Load `references/design-process.md` for the full brief template. Load
`references/user-approach.md` for button and engagement rules. Load
`references/artifacts.md` before drawing graphs or calling `GenerateImage`. Load
`references/critique.md` and pass the self-check before handoff.

## When to load references

| Topic | Reference |
|---|---|
| Brief template, order, handoff | `references/design-process.md` |
| Approach path, buttons, engagement | `references/user-approach.md` |
| Mermaid graphs, GenerateImage palette mocks, skip rules | `references/artifacts.md` |
| Pre-handoff self-check | `references/critique.md` |

Load a reference only when the matching decision arises. Do not preload.

## Handoff

After the brief is accepted (or the user asks to implement):

- Prefer the project's UI skill; if none, load `ankyr-ui` if installed.
- Prefer the project's UX skill; if none, load `ankyr-ux` if installed.
- Carry **Palette**, **Reference fidelity**, and the dedicated 1:1 fidelity
  implementation task into the plan verbatim when pictures or references exist.
- Do **not** pick animation libraries, invent primitives, or restate press
  feedback / a11y here — those are ui/ux responsibilities.
- Do **not** redraw the brief when the design is already accepted; implement.

## Out of scope

- Hooks (judgment, not mechanical gates)
- Nested critic subagents (critique is in-process via `references/critique.md`)
- Growth tricks, fake urgency, hidden dismiss, confirm-shaming
