---
name: ankyr-agent-hierarchy
description: Agent-library hierarchy — when to add a rule, SKILL.md, reference, or asset; link depth vs folder depth; prefer deepening over widening. Use when creating or reorganizing skills, rules, or AGENT.md under .cursor/ or the agent stack.
---

# Agent Hierarchy

How to organize an **agent library** (skills, rules, `AGENT.md`). In a source tree the main aggregation lever is a parent folder. In an agent library aggregation is usually a `references/` file: context budget punishes eager loading, and every new skill folder adds a discovery surface.

**Prefer deepening an existing skill over widening the tree.**

## Foundation

Resolve standards project-first (`AGENT.md` chain, project rules, project skills, then this plugin if installed). Preferred if installed: hierarchy first. Nesting and retrieval tests apply; this skill adds **container tiers** and agent-specific aggregation.

## Container tiers (context cost, low → high)

| Tier | When | Cost |
|---|---|---|
| `rules/*.mdc` `alwaysApply: true` | Tiny triggers and pointers needed on nearly every request | Highest — every turn |
| `rules/*.mdc` with `globs` | Domain entry while a matching file is open; a workflow that must run before any such file exists uses always-on (Invocation) | High when open |
| `SKILL.md` | One coherent workflow or domain; keep well under 500 lines | Medium — on attach / load |
| `references/<topic>.md` | Depth most tasks do not need | Low — load on demand |
| `references/<group>/<topic>.md` | 3+ references share a real axis **and** `SKILL.md` routes to each file explicitly | Low |
| `assets/` | Copyable templates, images, data files — **never documentation** | On copy only |
| `AGENT.md` chain | Project-local context by path proximity | When working in that folder |

## Link depth, not folder depth

The constraint is how many hops the agent takes to reach a file, not how deep the folder is.

- **`SKILL.md` links directly to every reference.** Never require reading one reference to discover another — chained references risk partial reads.
- **Folder depth under `references/` is unconstrained.** A subfolder is fine when it carries a real axis and `SKILL.md` routes to its files by name.
- Cross-skill pointers inside the same plugin or to core `ankyr` (for example `see skills/ankyr-engineering/references/naming.md`) are "see also" hints, not load paths — the owning skill still links its own references directly.

## No cross-plugin skill references

A plugin may name **only** its own skills or core `ankyr` skills. Both hard first-step loads (`## Extends` + `Load skills/<name>/SKILL.md first`) **and** `"if installed"` pointers, path hints, or handoffs to skills in any other sibling plugin are banned.

**Why:** An agent in a consuming repository cannot reliably know which optional plugins are installed or where they live on disk. Referencing a sibling plugin's skill causes guessed paths, reads of files that do not exist, and silently skipped workflow steps.

- **Inline instead of linking:** Write the minimal behavior or contract the workflow needs directly in the skill, and let Cursor's description-based discovery activate sibling skills on their own.
- **Same plugin or core only:** Open with `## Foundation` and a one-line resolution pointer (`AGENT.md` → project rules → project skills → this plugin if installed). Within the same plugin or core `ankyr`, skill pointers remain "see also" hints, not load paths.

## Plugin skill discovery

Plugin skills must live at **one level** under the skills root: `skills/<name>/SKILL.md`, and frontmatter `name` must equal that folder. Cursor's plugin loader discovers each subdirectory of `skills/` that contains `SKILL.md`; nested trees such as `skills/code/languages/python/` do not register. Category grouping belongs in the skill `name` (`ankyr-hierarchy`, `ankyr-agent-hierarchy`), not extra folders.

## Invocation

Cursor loads a skill from its description. `disable-model-invocation: true` keeps that description out of the catalog, so the skill loads only from `/skill-name` or from a rule that names the file.

A glob rule attaches while a matching file is open and names the skill to load. Plan mode and the start of an Agent task usually have no file of that type open yet, so a workflow that must run first — design, planning, setup — needs both of these:

- A short always-on rule that names when to load the skill. Keep it to a few lines; the procedure stays in the skill.
- A skill description that names the moment ("at the start of Plan or Agent tasks that…"), so catalog discovery fires before a file exists.

Two descriptions that claim the same verb compete, and agents load a single match. Give the verb to the earlier skill. The later skill's description says it applies once that decision is settled.

Skills omit `disable-model-invocation` and omit `paths`. The description stays in the catalog, so the agent can load the skill before a file of that type exists, and the catalog gives the absolute path a rule's plugin-relative pointer cannot.

Push, release, and the review loops (`ankyr-ci-push`, `ankyr-ci-release`, `ankyr-pr-resolver`, `ankyr-ci-local-review-loop`, `ankyr-ci-pr-review-loop`) keep the flag.

## Aggregation decision

Run **before** choosing any new folder:

1. Does an existing skill already own this responsibility? → Add `references/<topic>.md`; do **not** create a sibling skill.
2. Needed on nearly every task and expressible in one to three lines? → Make it a rule. Prefer a glob when the work starts from an open file. When it must run before any file of that type is open, use a short always-on rule (Invocation).
3. Has its own trigger and workflow, and loading it would drag in unrelated context? → New skill.
4. Multiple references share an axis? → Stay flat with filename prefixes until the group reaches **3+ files**; then a `references/<group>/` folder is justified. Add the routing table in the same change.

Then apply the nesting and retrieval tests from `hierarchy` to the chosen path.

## Agent drift signals

Load `references/worked-examples.md` for illustrations. Restructure when:

| Signal | Action |
|---|---|
| `SKILL.md` past ~500 lines | Split into `references/`, not sibling skills |
| Reference reachable only by reading another reference | Link it directly from `SKILL.md` |
| `references/<group>/` holding 1–2 files | Flatten with a filename prefix |
| Subfolder exists with no routing table in `SKILL.md` | Add the routing table or flatten |
| Documentation living in `assets/` | Move to `references/` |
| References always loaded together | Merge them |
| A reference never loaded | Summary sufficed — fold or delete |
| Two skills with identical `Foundation` pointers always loaded together | Merge |
| Short skill, no references, shares axis with siblings | Candidate to become a `references/` file of a parent skill |
| Always-applied rule past ~10 lines | Move body to a skill; keep a pointer rule |
| A pre-file workflow (design, planning, setup) is triggered only by a glob | Add a short always-on rule and name the moment in the skill description |
| Two skill descriptions claim the same verb | Give the verb to the earlier skill; the later one applies once that decision is settled |

## When to load references

| Topic | Reference |
|---|---|
| Agent taxonomy worked examples | `references/worked-examples.md` |
