# Design process

Every UI/UX plan answers six things **in this order**. Do not skip ahead to
components or pixels until Job and Approach are stated.

## Brief template

```markdown
## Design brief

### Job
<one sentence: what the person came to finish>

### Approach
<mermaid: entry → scan → recognize → decide → act → confirm>

### Primary action
<control label + where it sits + why it is the one action>

### Placement reasons
- <element>: <one sentence why>
- …

### States (when relevant)
- empty: …
- loading: …
- error: …
- pressed / success: …

### Palette
| Role | Value | Token | Use |
|---|---|---|---|
| background | <#hex or css var> | <token or `new`> | page / canvas |
| surface | … | … | cards / panels |
| text | … | … | body copy |
| muted | … | … | secondary copy |
| accent | … | … | primary action |
| border | … | … | dividers / outlines |
| danger | … | … | (when the flow has destructive actions) |
| success | … | … | (when the flow has success chrome) |

Builder uses no color outside this table.

### Pictures
- proposed: <palette mock generated>
- before (if changing existing): <mock or reference screenshot>
- attached references (if any): <binding; palette derived from them>

### Reference fidelity
Every picture and reference in this brief is a visual contract. Implement it 1:1,
not as an approximation. This covers palette, layout and hierarchy, spacing and
margins, borders and dividers, container structure (no extra wrappers, no missing
sections), ordering of tables, lists, columns, rows, and control groups, and
every other visible structural detail. When the build cannot match a detail,
stop and ask; do not substitute.

Detail inventory (one block per picture):
- <picture id>: containers …; order …; spacing …; borders …
```

## Order rules

1. **Job first.** If you cannot say the job in one sentence, ask — do not invent
   a multipurpose screen.
2. **Approach is the person.** Draw how they move through the moment, not how
   components nest.
3. **One primary.** If two controls compete for primary styling, the job is
   unclear — resolve before drawing.
4. **Reason every placement.** Labels, size, and position without a reason are
   incomplete. Prefer “Save sits at the end of the form because that is where the
   decision finishes” over “put Save on the right.”
5. **Palette before Picture.** Role → value mappings the builder can apply without
   inventing colors. Read the project's tokens first (CSS variables or the
   Tailwind theme). Mark Token `new` only when no existing token fits. Minimum
   roles: background, surface, text, muted, accent, border; add danger and
   success when the flow needs them. When the user attaches references, those
   images are binding — derive the Palette from them, mapping each color to an
   existing project token where one matches. The Palette is the source of exact
   color values (GenerateImage cannot hit hex exactly).
6. **Picture after Palette.** Graph, reasons, and Palette come before
   `GenerateImage`. Render pictures in the Palette. See `artifacts.md`. A
   picture whose colors visibly drift from the Palette fails critique and must
   be regenerated.
7. **Fidelity when pictures exist.** Include the Reference fidelity statement
   verbatim and a detail inventory per picture (container nesting, order of
   regions and items, spacing and margins, borders and dividers). Builders work
   from that list instead of guessing from pixels.

## Handoff

When the user accepts the brief or asks to build:

1. Stop redesigning unless they reopen design questions.
2. Hand structure/reuse/a11y to `ankyr-ui` (or the project UI skill).
3. Hand press/motion/overlays to `ankyr-ux` (or the project UX skill).
4. Keep this brief as the source of truth for hierarchy and primary action —
   implementation must not invent a second primary.
5. Carry **Palette** and **Reference fidelity** (statement + detail inventory)
   verbatim into the implementation plan. Do not summarize them away.
6. When any picture or reference exists, always include this implementation
   task (verbatim intent):

   > Match reference pictures 1:1: implement each listed picture identically
   > (Palette values, layout, spacing and margins, borders and dividers,
   > container nesting, ordering, visible details). Compare the build side by
   > side with each picture before marking done; any difference is a defect.
