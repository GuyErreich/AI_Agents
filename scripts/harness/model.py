# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Load the canonical, harness-neutral plugin tree.

The neutral layer is three files per plugin (``plugin.yaml``, ``rules/``,
``hooks/hooks.yaml``) plus the existing ``skills/`` and ``agents/`` trees.
Nothing in this module knows about a harness; renderers do the translation.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

import yaml

type JsonPrimitive = str | int | float | bool | None
type JsonValue = JsonPrimitive | list["JsonValue"] | dict[str, "JsonValue"]
type JsonObject = dict[str, JsonValue]

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*\r?\n?", re.DOTALL)
RULE_SUFFIX = ".mdc"
HOOK_KEYS = ("command", "matcher", "failClosed", "loop_limit", "claude")
CLAUDE_HINT_KEYS = ("event", "matcher", "if")
PLUGIN_KEYS = (
    "name",
    "displayName",
    "summary",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "logo",
    "keywords",
    "requires",
)


class ModelError(ValueError):
    """Raised when the neutral tree is malformed."""


def _load_yaml(path: Path) -> JsonValue:
    try:
        return cast(JsonValue, yaml.safe_load(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        raise ModelError(f"missing {path.name}") from None
    except yaml.YAMLError as exc:
        raise ModelError(f"{path}: invalid YAML: {exc}") from exc


def split_frontmatter(text: str, source: Path) -> tuple[JsonObject, str]:
    """Return (frontmatter mapping, body) for a Markdown file."""
    match = FRONTMATTER_RE.match(text)
    if match is None:
        return {}, text
    try:
        parsed = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        raise ModelError(f"{source}: invalid frontmatter: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ModelError(f"{source}: frontmatter must be a mapping")
    return cast(JsonObject, parsed), text[match.end() :]


def required_skill_hooks(fields: JsonObject, source: Path) -> frozenset[str]:
    """Return lifecycle events declared as prerequisites for a skill."""
    metadata = fields.get("metadata")
    value = metadata.get("ankyr/required-hooks") if isinstance(metadata, dict) else None
    if value is None:
        return frozenset()
    if not isinstance(value, str) or not all(part.strip() for part in value.split(",")):
        raise ModelError(
            f"{source}: ankyr/required-hooks must list events separated by commas"
        )
    return frozenset(part.strip() for part in value.split(","))


def _as_globs(value: JsonValue, source: Path) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return (value,)
    if isinstance(value, list):
        items: list[str] = []
        for item in value:
            if not isinstance(item, str):
                raise ModelError(f"{source}: globs must contain only strings")
            items.append(item)
        return tuple(items)
    raise ModelError(f"{source}: globs must be a string or a list of strings")


@dataclass(frozen=True)
class Rule:
    """One canonical rule with Cursor-compatible frontmatter."""

    rel: str
    description: str
    globs: tuple[str, ...]
    always_apply: bool
    body: str

    @property
    def is_scoped(self) -> bool:
        return bool(self.globs) and not self.always_apply


@dataclass(frozen=True)
class ClaudeHookHint:
    """Claude-specific overrides for one neutral hook handler."""

    event: str | None = None
    matcher: str | None = None
    if_: str | None = None


@dataclass(frozen=True)
class HookHandler:
    """One command hook and its neutral options."""

    command: str
    matcher: str | None = None
    fail_closed: bool = False
    loop_limit: int | None = None
    claude: ClaudeHookHint | None = None


@dataclass(frozen=True)
class HookPolicy:
    """Ordered event map. Order is preserved so output is deterministic."""

    version: int
    events: Mapping[str, tuple[HookHandler, ...]]


@dataclass(frozen=True)
class Plugin:
    """A plugin's canonical metadata and content."""

    root: Path
    name: str
    display_name: str
    summary: str
    description: str
    author: str
    homepage: str
    repository: str
    license: str
    logo: str
    keywords: tuple[str, ...]
    requires: tuple[str, ...]
    rules: tuple[Rule, ...] = ()
    agents: tuple[str, ...] = ()
    hooks: HookPolicy | None = None

    @property
    def has_skills(self) -> bool:
        return any((self.root / "skills").glob("*/SKILL.md"))

    @property
    def has_agents(self) -> bool:
        return bool(self.agents)

    @property
    def has_hooks(self) -> bool:
        return self.hooks is not None


@dataclass(frozen=True)
class Marketplace:
    """Canonical marketplace metadata; entries derive from plugins."""

    name: str
    owner: str
    description: str
    plugin_root: str
    plugin_order: tuple[str, ...] = ()
    plugins: tuple[Plugin, ...] = field(default_factory=tuple)


def _require_str(data: Mapping[str, JsonValue], key: str, source: Path) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ModelError(f"{source}: `{key}` must be a non-empty string")
    return value


def _string_tuple(
    data: Mapping[str, JsonValue], key: str, source: Path
) -> tuple[str, ...]:
    value = data.get(key) or []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ModelError(f"{source}: `{key}` must be a list of strings")
    return tuple(item for item in value if isinstance(item, str))


def _load_rules(plugin_root: Path) -> tuple[Rule, ...]:
    rules: list[Rule] = []
    rules_dir = plugin_root / "rules"
    if not rules_dir.is_dir():
        return ()
    for path in sorted(rules_dir.rglob(f"*{RULE_SUFFIX}")):
        text = path.read_text(encoding="utf-8")
        fields, body = split_frontmatter(text, path)
        rel = path.relative_to(rules_dir).as_posix()
        description = fields.get("description")
        rules.append(
            Rule(
                rel=rel,
                description=(
                    description.strip() if isinstance(description, str) else ""
                ),
                globs=_as_globs(fields.get("globs"), path),
                always_apply=bool(fields.get("alwaysApply", False)),
                body=body,
            )
        )
    return tuple(rules)


def _optional_str(value: JsonValue, key: str, source: Path) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ModelError(f"{source}: `{key}` must be a string")
    return value


def _optional_int(value: JsonValue, key: str, source: Path) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ModelError(f"{source}: `{key}` must be an integer")
    return value


def _claude_hint(value: JsonValue, source: Path) -> ClaudeHookHint | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ModelError(f"{source}: `claude` must be a mapping")
    unknown = set(value) - set(CLAUDE_HINT_KEYS)
    if unknown:
        raise ModelError(f"{source}: claude hook has unknown keys {sorted(unknown)}")
    event = value.get("event")
    matcher = value.get("matcher")
    condition = value.get("if")
    for key, item in (("event", event), ("matcher", matcher), ("if", condition)):
        if item is not None and not isinstance(item, str):
            raise ModelError(f"{source}: claude.{key} must be a string")
    return ClaudeHookHint(
        event=event if isinstance(event, str) else None,
        matcher=matcher if isinstance(matcher, str) else None,
        if_=condition if isinstance(condition, str) else None,
    )


def _load_hooks(plugin_root: Path) -> HookPolicy | None:
    path = plugin_root / "hooks" / "hooks.yaml"
    if not path.is_file():
        return None
    data = _load_yaml(path)
    if not isinstance(data, dict):
        raise ModelError(f"{path}: expected a mapping")
    version = data.get("version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise ModelError(f"{path}: `version` must be an integer")
    raw_events = data.get("hooks")
    if not isinstance(raw_events, dict):
        raise ModelError(f"{path}: `hooks` must be a mapping")
    events: dict[str, tuple[HookHandler, ...]] = {}
    for event, raw_handlers in raw_events.items():
        if not isinstance(raw_handlers, list):
            raise ModelError(f"{path}: `{event}` must hold a list")
        handlers: list[HookHandler] = []
        for raw in raw_handlers:
            if not isinstance(raw, dict) or not isinstance(raw.get("command"), str):
                raise ModelError(f"{path}: {event} handler needs a command")
            unknown = set(raw) - set(HOOK_KEYS)
            if unknown:
                raise ModelError(f"{path}: {event} has unknown keys {sorted(unknown)}")
            handlers.append(
                HookHandler(
                    command=_require_str(raw, "command", path),
                    matcher=_optional_str(raw.get("matcher"), "matcher", path),
                    fail_closed=bool(raw.get("failClosed", False)),
                    loop_limit=_optional_int(raw.get("loop_limit"), "loop_limit", path),
                    claude=_claude_hint(raw.get("claude"), path),
                )
            )
        events[event] = tuple(handlers)
    return HookPolicy(version=version, events=events)


def load_plugin(plugin_root: Path) -> Plugin:
    """Read one plugin directory. ``version`` stays out; it comes from pyproject."""
    manifest_path = plugin_root / "plugin.yaml"
    data = _load_yaml(manifest_path)
    if not isinstance(data, dict):
        raise ModelError(f"{manifest_path}: expected a mapping")
    unknown = set(data) - set(PLUGIN_KEYS)
    if unknown:
        raise ModelError(f"{manifest_path}: unknown keys {sorted(unknown)}")
    author = data.get("author")
    if not isinstance(author, dict):
        raise ModelError(f"{manifest_path}: `author` must be a mapping")
    name = _require_str(data, "name", manifest_path)
    if name != plugin_root.name:
        raise ModelError(f"{manifest_path}: name `{name}` must match the directory")
    return Plugin(
        root=plugin_root,
        name=name,
        display_name=_require_str(data, "displayName", manifest_path),
        summary=_require_str(data, "summary", manifest_path),
        description=_require_str(data, "description", manifest_path),
        author=_require_str(author, "name", manifest_path),
        homepage=_require_str(data, "homepage", manifest_path),
        repository=_require_str(data, "repository", manifest_path),
        license=_require_str(data, "license", manifest_path),
        logo=_require_str(data, "logo", manifest_path),
        keywords=_string_tuple(data, "keywords", manifest_path),
        requires=_string_tuple(data, "requires", manifest_path),
        rules=_load_rules(plugin_root),
        agents=tuple(
            path.name for path in sorted((plugin_root / "agents").glob("*.md"))
        ),
        hooks=_load_hooks(plugin_root),
    )


def load_marketplace(root: Path) -> Marketplace:
    """Read ``marketplace.yaml`` and every plugin under ``plugins/``."""
    path = root / "marketplace.yaml"
    data = _load_yaml(path)
    if not isinstance(data, dict):
        raise ModelError(f"{path}: expected a mapping")
    owner = data.get("owner")
    if not isinstance(owner, dict):
        raise ModelError(f"{path}: `owner` must be a mapping")
    plugins_dir = root / "plugins"
    plugins = tuple(
        load_plugin(child)
        for child in sorted(plugins_dir.iterdir())
        if child.is_dir() and (child / "plugin.yaml").is_file()
    )
    names = {plugin.name for plugin in plugins}
    for plugin in plugins:
        missing = sorted(set(plugin.requires) - names)
        if missing:
            raise ModelError(f"{plugin.name}: unknown requirements {missing}")
    plugin_order = _string_tuple(data, "pluginOrder", path)
    unknown_order = sorted(set(plugin_order) - names)
    if unknown_order:
        raise ModelError(f"{path}: `pluginOrder` names {unknown_order} are unknown")
    return Marketplace(
        name=_require_str(data, "name", path),
        owner=_require_str(owner, "name", path),
        description=_require_str(data, "description", path),
        plugin_root=_require_str(data, "pluginRoot", path),
        plugin_order=plugin_order,
        plugins=plugins,
    )
