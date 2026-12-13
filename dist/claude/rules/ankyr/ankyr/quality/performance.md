---
description: Memory cleanup and render performance
paths:
- '**/*.{ts,tsx,jsx}'
---

# Performance & Memory

When creating effects, listeners, timers, animations, or GPU/audio resources:

- Apply engineering foundations first (always-applied rule).
- Prefer the project's performance skill; if none, load this plugin's `skills/ankyr-performance/SKILL.md` if installed.
- Load its `references/` only when the skill directs.

Key rules: every effect that allocates a resource returns a cleanup that frees it; close AudioContext; dispose Three.js geom/mat/textures; remove listeners and clear timers; abort in-flight fetches; no allocation in the render loop; optimize renders only where it matters.
