---
name: ankyr-writing
description: >-
  Bottom-line-first writing for AI replies and authored text — EPIC structure
  over a MECE thought tree, ASD-STE100 plain English, and the richest visual the
  target platform renders (table, Mermaid, inline HTML, canvas). Use when
  writing, rewriting, or tightening a chat answer or summary, Slack message,
  commit message, PR or issue description, code review comment or thread reply,
  email, or documentation, or when the user asks to make text clearer, shorter,
  more executive, or to turn raw notes into a message.
---

# Writing

Readers of AI output review, decide, and act. Give them the bottom line in ten
seconds, and make the rest fast to verify. Structure comes from a thought tree,
delivery from EPIC, sentences from ASD-STE100, and form from what the target
platform can render.

## Foundation

Resolve standards project-first (`AGENT.md` chain, project rules, project skills,
then this plugin if installed). Formats owned elsewhere win over this skill:

- Commit and PR title prefixes, PR body templates, and issue templates: owned
  by the project or the active git and PR workflow.
- Review posting mechanics (pending review, single submission, inline line
  comments): owned by the active code-review workflow.
- Authoring in-chat visuals: the host `visualize` and `canvas` skills when
  available.

This skill owns the words inside those formats and the choice of form.

## Process (fixed order)

1. **Frame.** Name the medium, the audience, and the purpose: decide, align,
   inform, instruct, or record. Unknown audience → a busy peer engineer.
2. **Tree.** One top-level conclusion. Two to five supporting branches that are
   MECE: no overlap, no missing major risk, cost, or counterargument. Keep the
   tree silent unless the user asks to see it.
3. **Form.** Pick text, table, diagram, or interactive artifact from the medium
   profile below. Load `references/visuals.md` when the content has a sequence,
   structure, comparison, quantity, or mechanism.
4. **Draft.** EPIC order, adapted to the medium. Load `references/epic-mece.md`
   for any message that asks the reader to act, or when the user supplies raw
   notes.
5. **Plain English.** Apply `references/ste100-80.md`. Strict for procedures and
   instructions; core rules for everything else.
6. **Check.** Run the self-check below. Fix, then check again.

## Medium profiles

| Medium | Renders | Bottom line lives in | Reference |
|---|---|---|---|
| AI chat reply | GFM, Mermaid, inline HTML, canvas, images | First sentence | `references/media/chat.md` |
| Slack | mrkdwn only — no headings, tables, or Mermaid | First line | `references/media/slack.md` |
| Commit message | Plain text, 72 columns | Subject line | `references/media/commit.md` |
| PR / issue | GFM, Mermaid, `<details>`, images, task lists | First Summary sentence | `references/media/pr-issue.md` |
| Review comment / reply | GFM, suggestion blocks | First sentence | `references/media/review-comment.md` |
| Email | HTML or plain text — no Mermaid | Subject + first paragraph | `references/media/email.md` |
| Documentation | Markdown; Mermaid and embeds depend on the site | Title + first paragraph | `references/media/docs.md` |

Load only the profile for the current medium. When a platform is not listed,
assume plain Markdown without Mermaid and say so if a visual would have helped.

## Self-check

- [ ] The first one or two sentences carry the answer, decision, or ask.
- [ ] When the reader must act, the purpose and the ask are explicit.
- [ ] No two points say the same thing in different words.
- [ ] No major risk, cost, dependency, or counterargument is missing.
- [ ] One idea per sentence. Instructions ≤ 20 words, descriptions ≤ 25 words.
- [ ] Active voice, one term per concept, no filler or stacked hedges.
- [ ] The form fits the medium: nothing the platform cannot render; a visual
      where sequence, structure, or comparison carries the meaning.
- [ ] A specific next step or question ends the text when the reader must act;
      nothing trails when they need not (commits, docs, reference answers).
- [ ] Names, numbers, and quotes match the source. Nothing is invented.

## When to load references

| Topic | Reference |
|---|---|
| Thought tree, MECE, EPIC, raw-notes transformation, good vs bad example | `references/epic-mece.md` |
| ASD-STE100 rules for AI output, filler list | `references/ste100-80.md` |
| Visual form by content shape, platform capability matrix, fallbacks | `references/visuals.md` |
| AI chat reply | `references/media/chat.md` |
| Slack message | `references/media/slack.md` |
| Commit message | `references/media/commit.md` |
| PR or issue description | `references/media/pr-issue.md` |
| Review comment or thread reply | `references/media/review-comment.md` |
| Email | `references/media/email.md` |
| Documentation page | `references/media/docs.md` |

Load a reference only when the matching step needs it. Do not preload.

## Out of scope

- Commit or PR templates and prefixes, issue workflow, review posting — owned by
  the active git and review workflows.
- Persuasion tricks, fake urgency, or marketing copy.
- Translation and localization.
