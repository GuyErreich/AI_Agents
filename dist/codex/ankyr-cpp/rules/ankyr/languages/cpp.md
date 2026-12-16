---
description: C++20 language standards
paths:
- '**/*.{h,hpp,hh,hxx,inl,ipp,cc,cpp,cxx}'
---

# C++

When editing matching files:

- Apply engineering foundations first (always-applied rule).
- Prefer the project's C++ skill; if none, load this plugin's `skills/ankyr-cpp/SKILL.md` if installed.
- Load its `references/` only when the skill directs (including `references/tooling.md` when CMake, tidy, sanitizers, or the dependency manifest come up).
- Follow the nearest `AGENT.md` chain for Validate commands and the project C++ standard.

Key rules: honest types (no `void*` / C-style casts), no diagnostic suppression, RAII (no raw `new`/`delete`), explicit ownership at signatures, fail-fast status types, no `printf`/`std::cout` in shipped code, pure-virtual or concept at the second variant.
