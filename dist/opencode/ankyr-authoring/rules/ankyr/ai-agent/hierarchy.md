---
description: Load agent-hierarchy when editing skills, rules, or agent markdown
paths:
- '**/.cursor/**/*.{md,mdc}'
- '**/skills/**/*.{md,mdc}'
- '**/rules/**/*.mdc'
- '**/agents/**/*.md'
---

# Agent Hierarchy

When creating or reorganizing skills, rules, or agent docs in this plugin or a project `.cursor/` overlay:

- Prefer **deepening** (`references/`) over new sibling skills.
- Tiers by cost: always-on rule → glob rule → `SKILL.md` → `references/` → `references/<group>/` → `assets/`.
- **Link depth, not folder depth:** `SKILL.md` links directly to every reference; never chain reference → reference. Subfolders need a routing table and 3+ files on one axis. `assets/` is templates/images/data, never docs.
- Prefer the project's agent-hierarchy skill; if none, load this plugin's `skills/ankyr-agent-hierarchy/SKILL.md` if installed. Project-local context uses the `AGENT.md` chain (outside this glob).
- Nesting/retrieval still come from `hierarchy`.
