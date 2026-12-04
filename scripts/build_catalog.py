#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Build the static plugin catalog published on GitHub Pages.

Reads the marketplace manifest, each plugin manifest, the frontmatter of every
skill, rule, and agent, and the plugin hook table, then fills the hand-written
shell in ``catalog/`` (placeholders for the plugin index and detail sections)
and writes ``site/index.html`` plus copies of the CSS, script, and mark. Nothing is
hand-written per plugin, so the page cannot drift from the tree it was built
from.

Exit 0 on success. Exit 1 and print the reason when a plugin has no shelf, a
supply has no description, the marketplace lists no plugins, or a placeholder
is missing.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from frontmatter import parse_frontmatter as _parse_frontmatter_impl

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO_ROOT / "site"
TEMPLATE_DIR = REPO_ROOT / "catalog"
MARKETPLACE_REL = Path(".cursor-plugin") / "marketplace.json"
DEFAULT_SOURCE_REF = "dev"
DEFAULT_CHANNEL = "dev"
CHANNEL_ORDER: tuple[str, ...] = ("production", "staging", "dev")
CHANNEL_LABELS: dict[str, str] = {
    "production": "Production",
    "staging": "Staging",
    "dev": "Dev",
}
PLACEHOLDER_RE = re.compile(r"<!-- catalog:([a-z]+) -->")
PLACEHOLDERS: tuple[str, ...] = ("version", "channels", "grid", "plugins")
ASSET_FILES: tuple[str, ...] = ("styles.css", "catalog.js", "mark.svg")

# Shelf order is fixed here; the order of plugins inside a shelf follows the
# marketplace manifest.
SHELF_ORDER: tuple[str, ...] = ("Core", "Workflow", "Stacks")
SHELF_BY_PLUGIN: dict[str, str] = {
    "ankyr": "Core",
    "ankyr-review": "Workflow",
    "ankyr-git": "Workflow",
    "ankyr-authoring": "Workflow",
    "ankyr-designer": "Workflow",
    "ankyr-writing": "Workflow",
    "ankyr-python": "Stacks",
    "ankyr-node": "Stacks",
    "ankyr-web": "Stacks",
    "ankyr-cpp": "Stacks",
    "ankyr-unreal": "Stacks",
}

_SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z`])")


class CatalogError(ValueError):
    """Raised when the repository tree cannot produce an honest catalog."""


@dataclass(frozen=True)
class Supply:
    """One named thing a plugin ships, with a one-line description."""

    name: str
    description: str


@dataclass(frozen=True)
class Plugin:
    """One marketplace plugin and everything it supplies."""

    slug: str
    display_name: str
    description: str
    shelf: str
    source_url: str
    skills: tuple[Supply, ...]
    rules: tuple[Supply, ...]
    agents: tuple[Supply, ...]
    hooks: tuple[Supply, ...]


@dataclass(frozen=True)
class Catalog:
    """The whole marketplace as shown on the page."""

    version: str
    plugins: tuple[Plugin, ...]


def parse_frontmatter(text: str) -> dict[str, str]:
    """Return top-level ``key: value`` pairs from YAML frontmatter."""
    return _parse_frontmatter_impl(text)


def first_sentence(text: str) -> str:
    """Return the first sentence of ``text`` with whitespace collapsed."""
    collapsed = " ".join(text.split())
    return str(_SENTENCE_END_RE.split(collapsed, maxsplit=1)[0])


def _rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _load_object(path: Path, root: Path) -> dict[str, object]:
    try:
        data: object = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CatalogError(f"missing {_rel(path, root)}") from None
    except json.JSONDecodeError as exc:
        raise CatalogError(f"invalid JSON {_rel(path, root)}: {exc}") from exc
    if not isinstance(data, dict):
        raise CatalogError(f"{_rel(path, root)}: root must be an object")
    return cast(dict[str, object], data)


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _read_supply(path: Path, root: Path, *, fallback_name: str) -> Supply:
    meta = parse_frontmatter(path.read_text(encoding="utf-8"))
    description = first_sentence(meta.get("description", ""))
    if not description:
        raise CatalogError(f"{_rel(path, root)}: missing frontmatter description")
    return Supply(name=meta.get("name") or fallback_name, description=description)


def _by_name(items: Sequence[Supply]) -> tuple[Supply, ...]:
    return tuple(sorted(items, key=lambda item: item.name))


def _load_skills(plugin_dir: Path, root: Path) -> tuple[Supply, ...]:
    return _by_name(
        [
            _read_supply(path, root, fallback_name=path.parent.name)
            for path in sorted((plugin_dir / "skills").rglob("SKILL.md"))
        ]
    )


def _load_rules(plugin_dir: Path, root: Path) -> tuple[Supply, ...]:
    # Rules are named by file, not by an optional frontmatter ``name``.
    supplies = []
    for path in sorted((plugin_dir / "rules").rglob("*.mdc")):
        supply = _read_supply(path, root, fallback_name=path.stem)
        supplies.append(Supply(name=path.stem, description=supply.description))
    return _by_name(supplies)


def _load_agents(plugin_dir: Path, root: Path) -> tuple[Supply, ...]:
    return _by_name(
        [
            _read_supply(path, root, fallback_name=path.stem)
            for path in sorted((plugin_dir / "agents").glob("*.md"))
        ]
    )


def _load_hooks(
    plugin_dir: Path, manifest: dict[str, object], root: Path
) -> tuple[Supply, ...]:
    hooks_rel = _text(manifest.get("hooks"))
    if not hooks_rel:
        return ()
    hooks_path = plugin_dir / hooks_rel
    events = _load_object(hooks_path, root).get("hooks")
    if not isinstance(events, dict):
        raise CatalogError(f"{_rel(hooks_path, root)}: hooks must be an object")
    hooks: list[Supply] = []
    for event, entries in events.items():
        if not isinstance(entries, list):
            raise CatalogError(f"{_rel(hooks_path, root)}: hooks.{event} not a list")
        for entry in entries:
            command = _text(entry.get("command")) if isinstance(entry, dict) else ""
            if not command:
                raise CatalogError(
                    f"{_rel(hooks_path, root)}: hooks.{event} entry missing command"
                )
            hooks.append(Supply(name=event, description=Path(command.split()[-1]).stem))
    return tuple(hooks)


def _load_plugin(
    entry: dict[str, object],
    plugin_root: Path,
    root: Path,
    source_ref: str = DEFAULT_SOURCE_REF,
) -> Plugin:
    slug = _text(entry.get("name"))
    source = _text(entry.get("source"))
    if not slug or not source:
        raise CatalogError("marketplace plugin needs both name and source")
    shelf = SHELF_BY_PLUGIN.get(slug)
    if shelf is None:
        raise CatalogError(f"plugin {slug!r} has no shelf in SHELF_BY_PLUGIN")
    plugin_dir = plugin_root / source
    manifest = _load_object(plugin_dir / ".cursor-plugin" / "plugin.json", root)
    repository = _text(manifest.get("repository")).rstrip("/")
    return Plugin(
        slug=slug,
        display_name=_text(manifest.get("displayName")) or slug,
        description=_text(manifest.get("description")),
        shelf=shelf,
        source_url=f"{repository}/tree/{source_ref}/plugins/{source}",
        skills=_load_skills(plugin_dir, root),
        rules=_load_rules(plugin_dir, root),
        agents=_load_agents(plugin_dir, root),
        hooks=_load_hooks(plugin_dir, manifest, root),
    )


def load_catalog(
    root: Path = REPO_ROOT, source_ref: str = DEFAULT_SOURCE_REF
) -> Catalog:
    """Read the marketplace under ``root`` and return every plugin it lists."""
    marketplace = _load_object(root / MARKETPLACE_REL, root)
    raw_metadata = marketplace.get("metadata")
    metadata = raw_metadata if isinstance(raw_metadata, dict) else {}
    plugin_root = root / (_text(metadata.get("pluginRoot")) or ".")
    entries = marketplace.get("plugins")
    if not isinstance(entries, list) or not entries:
        raise CatalogError(f"{MARKETPLACE_REL.as_posix()}: no plugins listed")
    plugins = tuple(
        _load_plugin(entry, plugin_root, root, source_ref)
        for entry in entries
        if isinstance(entry, dict)
    )
    if not plugins:
        raise CatalogError(f"{MARKETPLACE_REL.as_posix()}: no plugins listed")
    return Catalog(version=_text(metadata.get("version")), plugins=plugins)


def _e(value: str) -> str:
    return html.escape(value, quote=True)


def _counts(plugin: Plugin) -> str:
    groups = (
        (len(plugin.skills), "skill"),
        (len(plugin.rules), "rule"),
        (len(plugin.agents), "agent"),
        (len(plugin.hooks), "hook"),
    )
    return " · ".join(
        f"{count} {label}{'' if count == 1 else 's'}"
        for count, label in groups
        if count
    )


def _render_grid(plugins: Sequence[Plugin]) -> str:
    label_id = "plugins-label"
    shelves: list[str] = [
        f'<p class="visually-hidden" id="{label_id}">Plugins by group</p>'
    ]
    for shelf in SHELF_ORDER:
        members = [plugin for plugin in plugins if plugin.shelf == shelf]
        if not members:
            continue
        heading_id = f"shelf-{shelf.lower()}"
        cards = []
        for plugin in members:
            cards.append(
                f'<li><a class="card" href="#{_e(plugin.slug)}"'
                f' data-plugin="{_e(plugin.slug)}"'
                f' data-shelf="{_e(plugin.shelf.lower())}">'
                f'<span class="card-name">{_e(plugin.display_name)}</span>'
                f'<span class="card-summary">'
                f"{_e(first_sentence(plugin.description))}</span>"
                f'<span class="card-counts">{_e(_counts(plugin))}</span>'
                f'<span class="card-match" hidden></span></a></li>'
            )
        shelves.append(
            f'<section class="shelf" aria-labelledby="{heading_id}">'
            f'<h2 class="shelf-label" id="{heading_id}">{_e(shelf)}</h2>'
            f'<ul class="grid" aria-labelledby="{heading_id}">\n'
            + "\n".join(cards)
            + "\n</ul></section>"
        )
    return "\n".join(shelves)


def _render_group(title: str, supplies: Sequence[Supply]) -> str:
    if not supplies:
        return ""
    kind = title.lower()
    rows = "\n".join(
        f"<dt><code>{_e(item.name)}</code></dt><dd>{_e(item.description)}</dd>"
        for item in supplies
    )
    return (
        f'<div class="kind-group" data-kind="{_e(kind)}">\n'
        f"<h3>{_e(title)}</h3>\n"
        f'<dl class="supplies">\n{rows}\n</dl>\n'
        "</div>"
    )


def _script_supplies(hooks: Sequence[Supply]) -> tuple[Supply, ...]:
    """One row per hook script, described by the events that call it."""
    events_by_script: dict[str, list[str]] = {}
    for hook in hooks:
        events_by_script.setdefault(hook.description, []).append(hook.name)
    return tuple(
        Supply(name=script, description=", ".join(events))
        for script, events in sorted(events_by_script.items())
    )


def _render_plugin(plugin: Plugin) -> str:
    title_id = f"{plugin.slug}-title"
    groups = "\n".join(
        group
        for group in (
            _render_group("Skills", plugin.skills),
            _render_group("Rules", plugin.rules),
            _render_group("Agents", plugin.agents),
            _render_group("Hooks", plugin.hooks),
            _render_group("Scripts", _script_supplies(plugin.hooks)),
        )
        if group
    )
    return (
        f'<section class="detail" id="{_e(plugin.slug)}" '
        f'aria-labelledby="{title_id}">\n'
        f'<h2 id="{title_id}">{_e(plugin.display_name)}</h2>\n'
        f'<p class="detail-desc">{_e(plugin.description)}</p>\n'
        f"{groups}\n"
        f'<p class="source"><a href="{_e(plugin.source_url)}">'
        "Source on GitHub</a></p>\n"
        "</section>"
    )


def _channel_href(current: str, target: str) -> str:
    if target == "production":
        return "./" if current == "production" else "../"
    if current == "production":
        return f"{target}/"
    return f"../{target}/"


def _render_channels(channel: str) -> str:
    if channel not in CHANNEL_ORDER:
        raise CatalogError(f"unknown channel {channel!r}")
    parts: list[str] = []
    for name in CHANNEL_ORDER:
        label = _e(CHANNEL_LABELS[name])
        if name == channel:
            parts.append(f'<span aria-current="page">{label}</span>')
        else:
            parts.append(f'<a href="{_e(_channel_href(channel, name))}">{label}</a>')
    return '<p class="channels">' + " · ".join(parts) + "</p>"


def render_fragments(
    catalog: Catalog, channel: str = DEFAULT_CHANNEL
) -> dict[str, str]:
    """Return placeholder name to escaped markup for the shell template."""
    version = f"v{catalog.version}" if catalog.version else ""
    details = "\n".join(_render_plugin(plugin) for plugin in catalog.plugins)
    return {
        "version": _e(version),
        "channels": _render_channels(channel),
        "grid": _render_grid(catalog.plugins),
        "plugins": details,
    }


def fill_template(template: str, fragments: dict[str, str]) -> str:
    """Replace each ``<!-- catalog:name -->`` placeholder exactly once.

    Raises CatalogError when a placeholder is missing or duplicated, or when
    a fragment has no placeholder in the template.
    """
    found = PLACEHOLDER_RE.findall(template)
    for name in PLACEHOLDERS:
        count = found.count(name)
        if count != 1:
            raise CatalogError(
                f"template has {count} <!-- catalog:{name} --> placeholder(s), "
                "expected exactly 1"
            )
        if name not in fragments:
            raise CatalogError(f"no fragment supplied for placeholder {name!r}")
    for name in fragments:
        if name not in PLACEHOLDERS:
            raise CatalogError(f"no placeholder for fragment {name!r}")

    def _sub(match: re.Match[str]) -> str:
        return fragments[match.group(1)]

    return PLACEHOLDER_RE.sub(_sub, template)


def build(
    root: Path,
    out_dir: Path,
    template_dir: Path = TEMPLATE_DIR,
    source_ref: str = DEFAULT_SOURCE_REF,
    channel: str = DEFAULT_CHANNEL,
) -> Catalog:
    """Write the catalog for ``root`` into ``out_dir`` and return what it shows."""
    catalog = load_catalog(root, source_ref)
    template_path = template_dir / "index.html"
    try:
        template = template_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise CatalogError(f"missing {template_path}") from None
    out_dir.mkdir(parents=True, exist_ok=True)
    page = fill_template(template, render_fragments(catalog, channel))
    (out_dir / "index.html").write_text(page, encoding="utf-8")
    for asset in ASSET_FILES:
        source = template_dir / asset
        try:
            shutil.copyfile(source, out_dir / asset)
        except FileNotFoundError:
            raise CatalogError(f"missing {source}") from None
    return catalog


def main(argv: Sequence[str] | None = None) -> int:
    """Build the catalog site. Return a process exit code."""
    parser = argparse.ArgumentParser(description="Build the plugin catalog site.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output folder")
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="data tree to read the marketplace and plugins from",
    )
    parser.add_argument(
        "--source-ref",
        default=DEFAULT_SOURCE_REF,
        help="git ref used in 'Source on GitHub' links",
    )
    parser.add_argument(
        "--channel",
        choices=CHANNEL_ORDER,
        default=DEFAULT_CHANNEL,
        help="release channel this build is for",
    )
    args = parser.parse_args(argv)
    try:
        catalog = build(
            args.root, args.out, source_ref=args.source_ref, channel=args.channel
        )
    except CatalogError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"catalog ok: {len(catalog.plugins)} plugins -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
