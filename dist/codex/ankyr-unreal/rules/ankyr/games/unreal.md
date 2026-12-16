---
description: Unreal Engine 5 C++ and module standards
paths:
- '**/Source/**/*.{h,cpp},**/*.{uproject,uplugin},**/*.Build.cs,**/*.Target.cs'
---

# Unreal Engine 5

When editing UE5 source or module files:

- Apply engineering foundations first (always-applied rule).
- Prefer the project's Unreal skill; if none, load this plugin's `skills/ankyr-unreal/SKILL.md` if installed.
- Prefer `ankyr-cpp` if installed for portable C++ rules that do not conflict with this skill.
- Load unreal `references/` only when the skill directs.
- Follow the nearest `AGENT.md` chain for target names, module layout, and naming overrides.

Key rules: Epic naming (`F`/`U`/`A`/`E`/`I`/`T`, `b` bools, PascalCase), `UPROPERTY`/`TObjectPtr` for GC, no world access in constructors, Tick off by default, `HasAuthority` + validated Server RPCs, C++ owns systems / Blueprints compose, `UInterface` at the second variant.
