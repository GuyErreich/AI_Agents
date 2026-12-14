# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Account for each source item and its delivery on every selected provider."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

from harness.model import (
    JsonObject,
    JsonValue,
    Marketplace,
    ModelError,
    required_skill_hooks,
    split_frontmatter,
)
from harness.render import OPENCODE_WIRED_EVENTS, opencode_missing_skill_hooks


def _opencode_entries(
    outputs: Mapping[Path, str | Path], package: Path, table: str, field: str
) -> list[str]:
    entry = outputs.get(package / "index.ts")
    if not isinstance(entry, str):
        raise ModelError(f"{package}: OpenCode registration is missing")
    marker = f"const {table} = "
    _, found, value = entry.partition(marker)
    if not found:
        raise ModelError(f"{package}: OpenCode {table} table is missing")
    rows, _ = json.JSONDecoder().raw_decode(value)
    if not isinstance(rows, list):
        raise ModelError(f"{package}: OpenCode {table} table must be an array")
    return [
        str(row[field])
        for row in rows
        if isinstance(row, dict) and isinstance(row.get(field), str)
    ]


def report_coverage(
    root: Path,
    marketplace: Marketplace,
    version: str,
    providers: Sequence[str],
    outputs: Mapping[Path, str | Path],
) -> JsonObject:
    """Return source-to-provider outcomes and reject missing delivery files."""
    items: list[JsonValue] = []
    skill_ids: dict[str, Path] = {}
    agent_ids: dict[str, Path] = {}

    def record(
        kind: str,
        source: Path,
        destinations: dict[str, tuple[Path, str]],
        *,
        item_id: str,
        requires: Sequence[str],
        unavailable: dict[str, str] | None = None,
    ) -> None:
        outcomes: JsonObject = {}
        for provider in providers:
            if unavailable and provider in unavailable:
                outcomes[provider] = {
                    "status": "unavailable",
                    "reason": unavailable[provider],
                }
                continue
            path, activation = destinations[provider]
            if path not in outputs and (path != source or not path.is_file()):
                raise ModelError(f"{source}: {provider} delivery is missing: {path}")
            outcomes[provider] = {
                "status": "delivered",
                "path": path.relative_to(root).as_posix(),
                "activation": activation,
            }
        items.append(
            {
                "id": item_id,
                "kind": kind,
                "source": source.relative_to(root).as_posix(),
                "requires": [*requires],
                "providers": outcomes,
            }
        )

    for plugin in marketplace.plugins:
        source_root = plugin.root
        package = root / "dist/opencode" / plugin.name
        codex = root / "dist/codex"
        hook_events = plugin.hooks.events if plugin.hooks else {}
        native_skills: set[str] = set()
        native_agents: set[str] = set()
        native_hooks: list[str] = []
        if "opencode" in providers:
            for table, destination in (
                ("SKILLS", native_skills),
                ("AGENTS", native_agents),
            ):
                ids = _opencode_entries(outputs, package, table, "id")
                if len(set(ids)) != len(ids):
                    raise ModelError(f"{package}: duplicate OpenCode {table} entries")
                destination.update(ids)
            native_hooks = _opencode_entries(outputs, package, "HOOKS", "event")

        for skill in sorted(source_root.glob("skills/*/SKILL.md")):
            fields, _ = split_frontmatter(skill.read_text(encoding="utf-8"), skill)
            name = skill.parent.name
            if fields.get("name") != name:
                raise ModelError(f"{skill}: skill name must match its directory")
            if name in skill_ids:
                raise ModelError(
                    f"{skill}: duplicate skill ID also in {skill_ids[name]}"
                )
            skill_ids[name] = skill
            needed = required_skill_hooks(fields, skill)
            if needed.difference(hook_events):
                raise ModelError(f"{skill}: required hooks missing from {plugin.name}")
            missing = opencode_missing_skill_hooks(skill)
            if "opencode" in providers and (name in native_skills) == bool(missing):
                raise ModelError(f"{skill}: incorrect OpenCode skill registration")
            explicit = fields.get("disable-model-invocation", False)
            if not isinstance(explicit, bool):
                if isinstance(explicit, str) and explicit.lower() in {"true", "false"}:
                    explicit = explicit.lower() == "true"
                else:
                    raise ModelError(
                        f"{skill}: disable-model-invocation must be boolean"
                    )
            activation = "explicit only" if explicit else "agent discovery"
            if explicit and "codex" in providers:
                metadata = skill.parent / "agents/openai.yaml"
                if metadata not in outputs:
                    raise ModelError(f"{skill}: Codex invocation policy is missing")
            requires = [*plugin.requires, *sorted(needed)]
            unavailable = (
                {"opencode": f"Requires lifecycle hooks: {', '.join(missing)}"}
                if missing
                else None
            )
            rel = skill.relative_to(source_root)
            record(
                "skill",
                skill,
                {
                    "cursor": (skill, activation),
                    "claude": (skill, activation),
                    "codex": (skill, activation),
                    "opencode": (package / rel, activation),
                },
                item_id=name,
                requires=requires,
                unavailable=unavailable,
            )
            for resource in sorted(skill.parent.rglob("*")):
                if (
                    not resource.is_file()
                    or resource == skill
                    or resource == skill.parent / "agents/openai.yaml"
                ):
                    continue
                relative = resource.relative_to(source_root)
                record(
                    "resource",
                    resource,
                    {
                        "cursor": (resource, "relative file"),
                        "claude": (resource, "relative file"),
                        "codex": (resource, "relative file"),
                        "opencode": (package / relative, "relative file"),
                    },
                    item_id=f"{name}/{resource.relative_to(skill.parent).as_posix()}",
                    requires=requires,
                )

        for rule in plugin.rules:
            source = source_root / "rules" / rule.rel
            guide = Path(rule.rel).with_suffix(".md")
            native = "always on" if rule.always_apply else "provider rule"
            manual = "always on after setup" if rule.always_apply else "manual guidance"
            codex_rule = (
                codex / "instructions" / f"{plugin.name}.md"
                if rule.always_apply
                else codex / plugin.name / "rules" / guide
            )
            opencode_rule = (
                package / "instructions.md"
                if rule.always_apply
                else package / "rules" / guide
            )
            record(
                "rule",
                source,
                {
                    "cursor": (source, native),
                    "claude": (
                        root / "dist/claude/rules" / plugin.name / guide,
                        native,
                    ),
                    "codex": (codex_rule, manual),
                    "opencode": (opencode_rule, manual),
                },
                item_id=f"{plugin.name}:{rule.rel}",
                requires=plugin.requires,
            )

        for agent in plugin.agents:
            source = source_root / "agents" / agent
            fields, _ = split_frontmatter(source.read_text(encoding="utf-8"), source)
            name = fields.get("name")
            if not isinstance(name, str) or not name.strip():
                raise ModelError(f"{source}: agent needs a name")
            if name in agent_ids:
                raise ModelError(
                    f"{source}: duplicate agent name also in {agent_ids[name]}"
                )
            agent_ids[name] = source
            if "opencode" in providers and name not in native_agents:
                raise ModelError(f"{source}: OpenCode subagent registration is missing")
            record(
                "subagent",
                source,
                {
                    "cursor": (source, "plugin agent"),
                    "claude": (source_root / "claude-agents" / agent, "plugin agent"),
                    "codex": (
                        codex
                        / "agents"
                        / plugin.name
                        / Path(agent).with_suffix(".toml"),
                        "companion agent",
                    ),
                    "opencode": (package / "index.ts", "plugin agent"),
                },
                item_id=f"{plugin.name}:{name}",
                requires=plugin.requires,
            )

        for event, handlers in hook_events.items():
            if (
                "opencode" in providers
                and event in OPENCODE_WIRED_EVENTS
                and native_hooks.count(event) != len(handlers)
            ):
                raise ModelError(
                    f"{plugin.name}: incomplete OpenCode {event} registration"
                )
            source = source_root / "hooks/hooks.yaml"
            record(
                "hook",
                source,
                {
                    "cursor": (source_root / "hooks/cursor.json", event),
                    "claude": (source_root / "hooks/hooks.json", "native hook"),
                    "codex": (
                        source_root / ".codex-plugin/hooks.json",
                        "trusted native hook",
                    ),
                    "opencode": (package / "index.ts", "native hook"),
                },
                item_id=f"{plugin.name}:{event}",
                requires=plugin.requires,
                unavailable={"opencode": "OpenCode has no equivalent lifecycle hook"}
                if event not in OPENCODE_WIRED_EVENTS
                else None,
            )
    return {"version": version, "providers": [*providers], "items": items}
