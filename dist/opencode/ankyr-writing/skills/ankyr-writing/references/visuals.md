# Visuals Over Text

This is the second half of Karpathy's suggestion: move behind text entirely.
Ask for diagrams instead of prose, then interactive HTML pages, then explainer
videos. Use the richest form the target platform renders, and fall back one
step at a time when it cannot.

A reviewer reads a diagram faster than the paragraph that describes it. When the
meaning is a sequence, a structure, a comparison, a quantity, or a mechanism,
show it. Then cut the prose the visual replaced. Pick the richest form the
target platform renders, and fall back one step at a time when it cannot.

## Form by content shape

| Content shape | Form | Mermaid type |
|---|---|---|
| Steps, calls, or messages over time | Sequence diagram or flowchart | `sequenceDiagram`, `flowchart` |
| States and transitions, lifecycle | State diagram | `stateDiagram-v2` |
| Components and dependencies, containment | Flowchart with subgraphs | `flowchart` |
| Data model, schema | ER or class diagram | `erDiagram`, `classDiagram` |
| Options compared on two or more attributes | Table | — |
| Plan over time, milestones | Timeline or Gantt | `timeline`, `gantt` |
| Numbers, trends, parts of a whole | Chart | `xychart-beta`, `pie` — or an HTML chart |
| Mechanism, trade-off, or parameter to explore | Interactive HTML | — |
| UI change | Screenshot, GIF, or before/after wireframe | — |
| Single fact, yes/no, fewer than three items | Plain sentence — no visual | — |

## Platform capability matrix

| Platform | Table | Mermaid | Interactive | Images | Collapsible |
|---|---|---|---|---|---|
| Cursor / IDE chat | Yes | Yes | Inline HTML (`visualize`), `canvas` | Yes | No |
| GitHub PR, issue, comment, `.md` file | Yes | Yes | No — link out | Upload | `<details>` |
| GitLab | Yes | Yes | No | Upload | `<details>` |
| Notion | Yes | Yes (code block) | Embeds | Yes | Toggles |
| Docs site (MkDocs, Docusaurus) | Yes | When the site enables it | MDX components where supported | Yes | Admonitions |
| Slack | No | No | No — link out | Upload | No |
| Email (HTML) | Simple tables | No | No | Inline or attached | No |
| Email (plain text), commit, terminal | No | No | No | No | No |
| Jira, Confluence | Yes | Only with an app | No | Upload | Expand macro |

When unsure, check the project (docs config, a rendered example) or assume
**no** and fall back.

## Fallback ladder

Go down one step only when the platform cannot render the current one:

1. Interactive HTML or canvas (IDE chat only).
2. Rendered diagram (Mermaid where supported).
3. Static image of the diagram (export or screenshot), attached or uploaded.
4. Link to a place that renders it (the PR, the doc page, the canvas).
5. Indented list or a small ASCII sketch in a code block.
6. Numbered prose, one step per sentence.

Never paste raw Mermaid source where it will not render. It reads as noise.

## Rules for every visual

- **Takeaway first.** One sentence above the visual says what to see in it.
- **Replace, do not repeat.** Delete the prose that the visual now carries.
- **Small.** About 12 nodes or 7 table rows. Split, or link to the detail.
- **Label edges with verbs** ("calls", "emits", "reads"). Use the same names as
  the code and the text.
- **Truthful data.** Use source values and units. Never invent numbers to fill
  a chart.
- **Accessible.** Do not let color carry meaning alone. Give a chart or diagram
  a title.

## Interactive and throwaway explainers

Use interactive HTML when the reader must explore: a parameter sweep, a
state machine to click through, a trade-off slider, or a short animation of a
mechanism. Use it only in IDE chat (the host `visualize` skill for an inline
fragment, `canvas` for a durable artifact the user will revisit). For other
platforms, attach a recording or link to the artifact. Keep motion
user-triggered and finite.
