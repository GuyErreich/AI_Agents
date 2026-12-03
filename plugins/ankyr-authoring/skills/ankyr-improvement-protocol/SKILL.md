---
name: ankyr-improvement-protocol
description: Flags and implements improvements to skills, rules, and agent instructions. Use when discovering patterns that should be documented, after any task that surfaces a reusable gap, or when updating `skills/` or `rules/`.
disable-model-invocation: true
---

# Improvement Protocol

When a new improvement is discovered during development or review, **flag it before implementing doc changes**. Non-blocking doc work goes in **separate parallel sessions**.

**Canonical location:** this plugin's `skills/ankyr-improvement-protocol/SKILL.md` ([GuyErreich/AI_Agents](https://github.com/GuyErreich/AI_Agents)) — do not duplicate per project.

## When to flag

- Code pattern or rule would benefit if documented
- Existing instruction is incomplete or outdated
- New architectural or UI pattern should be standardized
- Skill or rule needs expansion
- Fix addresses a **class of defect** (clip boundary, dismiss lifecycle, RLS pattern) — even on first occurrence

## Mandatory post-task flag block

After completing a task — especially when a reusable pattern, class-of-bug, or instruction gap showed up, or when editing skills or rules — end the task with:

```markdown
## Improvement flags
- [none]
```

or one or more flags using the template below.

**Flagging is automatic.** **Implementing** doc/skill changes still requires user approval (parallel session recommended) unless the user explicitly asked to update skills in the same task.

## Flag template

```markdown
🔧 IMPROVEMENT FLAGGED:

**Category:** [Skills | Rules | Agents]
**Target File:** [path/to/file.mdc or SKILL.md]
**Title:** [Concise name]
**Description:** [What to add/change and why]
**Scope:** [Single file | Multiple files | New file]
**Portable or project:** [portable this plugin `skills/**` | project `<repo>/.cursor/skills/project/**` | plugin `rules/**`]
**Estimated Effort:** [Quick | Medium | Complex]
**Priority:** [Nice-to-have | Recommended | Critical]
```

## Process

1. **Flag** explicitly with context (mandatory block above). Before proposing a pointer to another skill, confirm the target lives in the **same plugin** or core **`ankyr`**; otherwise **inline** the minimal guidance instead.
2. **Ask:** implement now, parallel session (recommended), or skip
3. **Parallel session:** read target file, draft, implement, validate, report back
4. Main session continues uninterrupted

## Good vs skip

**Good:**

- Pattern appears 2+ times
- Clarifies ambiguity or standardizes naming
- **Class-of-bug** — reusable category (overflow clip vs padding, overlay dismiss lifecycle, boundary validation)
- Documents edge cases agents will hit again

**Skip:**

- One-off typo or single-instance data bug
- Contradicts existing style
- Massive refactor required
- Speculative features

## Target files

| Layer | Path |
|---|---|
| System behaviors | `ankyr` core plugin `rules/ankyr/behaviors/*.mdc` |
| Portable foundations rules | `ankyr` core plugin `rules/ankyr/foundations/**/*.mdc` |
| Portable foundations skills | `ankyr` core plugin `skills/ankyr-hierarchy/SKILL.md` |
| Portable ai-agent rules | this plugin `rules/ankyr/ai-agent/**/*.mdc` |
| Portable ai-agent skills | this plugin `skills/ankyr-agent-hierarchy/SKILL.md`, `skills/ankyr-improvement-protocol/SKILL.md` |
| Portable code rules | sibling plugins `rules/ankyr/{languages,web,quality}/**/*.mdc` |
| Portable skills | Ankyr plugins `skills/<name>/SKILL.md` |
| Project skills | `<repo>/.cursor/skills/project/**/SKILL.md` |
| Project rules | `<repo>/.cursor/rules/project/*.mdc` |
| Agent entry | `<repo>/AGENTS.md`, `AGENT.md` chain |
| CI only | `.github/workflows/` (not agent context) |

Keep portable plugin skills free of project paths, project commands, and cross-plugin skill pointers (a plugin may name only its own skills or core `ankyr` skills — inline minimal guidance rather than pointing to another plugin). Project-specific guidance belongs in `project/**` or the repo `AGENT.md` chain.

## Portable vs project (quick rule)

| If the lesson is… | Put it in… |
|---|---|
| Generic web UX / layout pattern | `ankyr-web` plugin `skills/ankyr-ux/references/` |
| App shell tokens, component names, tab mapping | Repo `AGENT.md` or future project skill |
| Supabase / Postgres | Repo `project/platform/supabase` |
