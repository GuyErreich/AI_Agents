# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Render the neutral tree into harness-specific files.

Only renderers that the plan marks as decided are implemented here. Claude
manifests and hooks stay out until M3 can probe the runtime, because the
Cursor-schema ``hooks/hooks.json`` collision is still unverified.
"""

from __future__ import annotations

import json

import yaml

from harness.model import HookHandler, JsonObject, JsonValue, Marketplace, Plugin, Rule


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
        manifest["hooks"] = "./hooks/hooks.json"
    return manifest


def cursor_marketplace(marketplace: Marketplace, version: str) -> JsonObject:
    """Return ``.cursor-plugin/marketplace.json``."""
    ranked = {name: index for index, name in enumerate(marketplace.plugin_order)}
    ordered = sorted(
        marketplace.plugins,
        key=lambda plugin: (ranked.get(plugin.name, len(ranked)), plugin.name),
    )
    entries: list[JsonValue] = [
        {
            "name": plugin.name,
            "source": plugin.name,
            "description": plugin.summary,
        }
        for plugin in ordered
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
    """Return the Cursor ``hooks/hooks.json`` body, or ``None``."""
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
