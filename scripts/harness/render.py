# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Render the neutral tree into harness-specific files.

Cursor and Claude renderers are implemented. Cursor hooks land in
``hooks/cursor.json`` because Claude always auto-loads ``hooks/hooks.json``;
the Claude renderer owns that file name.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from harness.model import (
    ClaudeHookHint,
    HookHandler,
    JsonObject,
    JsonValue,
    Marketplace,
    ModelError,
    Plugin,
    Rule,
    split_frontmatter,
)


def dump_json(value: JsonValue, *, ascii_safe: bool = False) -> str:
    """Return repo-style JSON: two-space indent, trailing newline."""
    return json.dumps(value, indent=2, ensure_ascii=ascii_safe) + "\n"


def _cursor_rule_entry(handler: HookHandler) -> JsonObject:
    entry: JsonObject = {"command": handler.command}
    if handler.matcher is not None:
        entry["matcher"] = handler.matcher
    if handler.fail_closed:
        entry["failClosed"] = True
    if handler.loop_limit is not None:
        entry["loop_limit"] = handler.loop_limit
    return entry


def cursor_manifest(plugin: Plugin, version: str) -> JsonObject:
    """Return the Cursor ``plugin.json`` body in its historical key order."""
    manifest: JsonObject = {
        "name": plugin.name,
        "displayName": plugin.display_name,
        "version": version,
        "description": plugin.description,
        "author": {"name": plugin.author},
        "homepage": plugin.homepage,
        "repository": plugin.repository,
        "license": plugin.license,
        "logo": plugin.logo,
        "keywords": list(plugin.keywords),
    }
    if (plugin.root / "rules").is_dir():
        manifest["rules"] = "./rules/"
    if plugin.has_skills:
        manifest["skills"] = "./skills/"
    if plugin.has_agents:
        manifest["agents"] = "./agents/"
    if plugin.has_hooks:
        manifest["hooks"] = "./hooks/cursor.json"
    return manifest


def _ordered_plugins(marketplace: Marketplace) -> list[Plugin]:
    ranked = {name: index for index, name in enumerate(marketplace.plugin_order)}
    return sorted(
        marketplace.plugins,
        key=lambda plugin: (ranked.get(plugin.name, len(ranked)), plugin.name),
    )


def cursor_marketplace(marketplace: Marketplace, version: str) -> JsonObject:
    """Return ``.cursor-plugin/marketplace.json``."""
    entries: list[JsonValue] = [
        {
            "name": plugin.name,
            "source": plugin.name,
            "description": plugin.summary,
        }
        for plugin in _ordered_plugins(marketplace)
    ]
    return {
        "name": marketplace.name,
        "owner": {"name": marketplace.owner},
        "metadata": {
            "description": marketplace.description,
            "version": version,
            "pluginRoot": marketplace.plugin_root,
        },
        "plugins": entries,
    }


def cursor_hooks(plugin: Plugin) -> JsonObject | None:
    """Return the Cursor ``hooks/cursor.json`` body, or ``None``."""
    if plugin.hooks is None:
        return None
    return {
        "version": plugin.hooks.version,
        "hooks": {
            event: [_cursor_rule_entry(handler) for handler in handlers]
            for event, handlers in plugin.hooks.events.items()
        },
    }


def _claude_rule_frontmatter(rule: Rule) -> str:
    fields: JsonObject = {}
    if rule.description:
        fields["description"] = rule.description
    if rule.is_scoped:
        fields["paths"] = list(rule.globs)
    if not fields:
        return ""
    body = yaml.safe_dump(fields, sort_keys=False, allow_unicode=True, width=4096)
    return f"---\n{body}---\n"


def claude_rules(plugin: Plugin) -> dict[str, str]:
    """Return ``{relative path: file text}`` for Claude rule files.

    ``globs`` becomes ``paths``. An always-on rule keeps no ``paths`` key, so
    Claude loads it at launch. Output is relative to the Claude rules root;
    callers place it under ``.claude/rules/ankyr/`` or ``~/.claude/rules/ankyr/``.
    """
    files: dict[str, str] = {}
    for rule in plugin.rules:
        rel = rule.rel[: -len(".mdc")] + ".md"
        files[f"{plugin.name}/{rel}"] = _claude_rule_frontmatter(rule) + rule.body
    return files


# Neutral event -> (Claude event, default tool matcher). Subagent events match
# on agent type, so they keep the neutral matcher instead of a tool matcher.
CLAUDE_EVENTS: dict[str, tuple[str, str | None]] = {
    "sessionStart": ("SessionStart", None),
    "sessionEnd": ("SessionEnd", None),
    "stop": ("Stop", None),
    "subagentStart": ("SubagentStart", None),
    "subagentStop": ("SubagentStop", None),
    "beforeShellExecution": ("PreToolUse", "Bash"),
    "afterShellExecution": ("PostToolUse", "Bash"),
    "afterFileEdit": ("PostToolUse", "Write|Edit"),
    "beforeReadFile": ("PreToolUse", "Read"),
    "beforeSubmitPrompt": ("UserPromptSubmit", None),
    "preCompact": ("PreCompact", None),
    "postCompact": ("PostCompact", None),
}


def _claude_command(command: str) -> str:
    """Resolve a neutral script path through ``${CLAUDE_PLUGIN_ROOT}``."""
    if command.startswith("bash ./hooks/"):
        return 'bash "${CLAUDE_PLUGIN_ROOT}"/hooks/' + command[len("bash ./hooks/") :]
    if command.startswith("./"):
        return f'"${{CLAUDE_PLUGIN_ROOT}}"/{command[2:]}'
    return command


def _claude_group(handler: HookHandler, matcher: str | None) -> JsonObject:
    entry: JsonObject = {
        "type": "command",
        "command": _claude_command(handler.command),
    }
    hint = handler.claude or ClaudeHookHint()
    if hint.if_ is not None:
        entry["if"] = hint.if_
    if handler.fail_closed:
        entry["onFailure"] = "block"
    group: JsonObject = {"hooks": [entry]}
    if matcher:
        group["matcher"] = matcher
    return group


def claude_hooks(plugin: Plugin) -> JsonObject | None:
    """Return the Claude ``hooks/hooks.json`` body, or ``None``.

    Neutral events compile to PascalCase events with nested handler arrays.
    ``failClosed`` becomes ``onFailure: block``. ``loop_limit`` has no Claude
    equivalent; the hook script enforces its own limit.
    """
    if plugin.hooks is None:
        return None
    events: dict[str, JsonValue] = {}
    for neutral, handlers in plugin.hooks.events.items():
        for handler in handlers:
            hint = handler.claude or ClaudeHookHint()
            target, default_matcher = CLAUDE_EVENTS.get(neutral, (None, None))
            target = hint.event or target
            if target is None:
                raise ModelError(f"{plugin.name}: no Claude mapping for `{neutral}`")
            if hint.matcher is not None:
                matcher = hint.matcher
            elif neutral.startswith("subagent") and handler.matcher:
                # Claude namespaces plugin agents as ``<plugin>:<agent>``.
                names = [
                    f"{plugin.name}:{part}"
                    for part in handler.matcher.split("|")
                    if part
                ]
                matcher = f"^({'|'.join(names)})$" if names else None
            else:
                matcher = default_matcher
            groups = events.setdefault(target, [])
            assert isinstance(groups, list)
            groups.append(_claude_group(handler, matcher))
    return {
        "description": f"Ankyr {plugin.name} hook policy",
        "hooks": events,
    }


def claude_manifest(plugin: Plugin, version: str) -> JsonObject:
    """Return ``.claude-plugin/plugin.json``.

    Skills load from the default ``skills/`` scan and hooks from the
    auto-loaded ``hooks/hooks.json``, so neither needs a manifest key. Agents
    are mapped copies because Cursor's ``background`` key is not a Claude
    subagent field.
    """
    manifest: JsonObject = {
        "name": plugin.name,
        "displayName": plugin.display_name,
        "version": version,
        "description": plugin.description,
        "author": {"name": plugin.author},
        "homepage": plugin.homepage,
        "repository": plugin.repository,
        "license": plugin.license,
        "keywords": list(plugin.keywords),
    }
    if plugin.agents:
        manifest["agents"] = [f"./claude-agents/{name}" for name in plugin.agents]
    return manifest


def claude_marketplace(marketplace: Marketplace) -> JsonObject:
    """Return the root ``.claude-plugin/marketplace.json``."""
    entries: list[JsonValue] = [
        {
            "name": plugin.name,
            "source": f"./plugins/{plugin.name}",
            "description": plugin.summary,
        }
        for plugin in _ordered_plugins(marketplace)
    ]
    return {
        "name": marketplace.name,
        "description": marketplace.description,
        "owner": {"name": marketplace.owner},
        "plugins": entries,
    }


def _claude_agent(path: Path) -> str:
    """Map one canonical agent file to Claude subagent frontmatter."""
    fields, body = split_frontmatter(path.read_text(encoding="utf-8"), path)
    keep: JsonObject = {
        key: fields[key]
        for key in ("name", "description", "model", "tools")
        if key in fields
    }
    frontmatter = yaml.safe_dump(keep, sort_keys=False, allow_unicode=True, width=4096)
    return f"---\n{frontmatter}---\n{body}"


def claude_agents(plugin: Plugin) -> dict[str, str]:
    """Return ``{relative path: file text}`` for mapped Claude agents."""
    return {
        f"claude-agents/{name}": _claude_agent(plugin.root / "agents" / name)
        for name in plugin.agents
    }
