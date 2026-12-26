#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Build the static plugin catalog published on GitHub Pages.

Reads the canonical marketplace and plugin metadata (``marketplace.yaml`` and
``plugins/<name>/plugin.yaml``), the frontmatter of every skill, rule, and
agent, and the neutral plugin hook table, then fills the hand-written
shell in ``catalog/`` (placeholders for the plugin index and detail sections)
and writes ``site/index.html`` plus copies of the CSS, script, and plugin logos.
Nothing is hand-written per plugin, so the page cannot drift from the tree it
was built from.

Exit 0 on success. Exit 1 and print the reason when a plugin has no shelf, a
supply has no description, the marketplace lists no plugins, or a placeholder
is missing.
"""

from __future__ import annotations

import argparse
import html
import re
import shlex
import shutil
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import cast
from urllib.parse import quote

import yaml

from frontmatter import parse_frontmatter as _parse_frontmatter_impl
from harness.render import opencode_missing_skill_hooks

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO_ROOT / "site"
TEMPLATE_DIR = REPO_ROOT / "catalog"
MARKETPLACE_REL = Path("marketplace.yaml")
PLUGIN_REL = Path("plugin.yaml")
HOOKS_REL = Path("hooks") / "hooks.yaml"
PYPROJECT_REL = Path("pyproject.toml")
DEFAULT_SOURCE_REF = "dev"
DEFAULT_CHANNEL = "dev"
CHANNEL_ORDER: tuple[str, ...] = ("production", "staging", "dev")
CHANNEL_LABELS: dict[str, str] = {
    "production": "Production",
    "staging": "Staging",
    "dev": "Dev",
}
PLACEHOLDER_RE = re.compile(r"<!-- catalog:([a-z]+) -->")
PLACEHOLDERS: tuple[str, ...] = (
    "version",
    "channels",
    "grid",
    "plugins",
    "marketplaces",
    "skillinstall",
)
ASSET_FILES: tuple[str, ...] = ("styles.css", "catalog.js")
LOGO_SCHEMES: tuple[str, ...] = ("dark", "light")

# Shelf order is fixed here; the order of plugins inside a shelf follows
# the canonical marketplace plugin order.
SHELF_ORDER: tuple[str, ...] = ("Core", "Workflow", "Stacks")
SHELF_BY_PLUGIN: dict[str, str] = {
    "ankyr": "Core",
    "ankyr-review": "Workflow",
    "ankyr-git": "Workflow",
    "ankyr-authoring": "Workflow",
    "ankyr-designer": "Workflow",
    "ankyr-character": "Workflow",
    "ankyr-writing": "Workflow",
    "ankyr-python": "Stacks",
    "ankyr-node": "Stacks",
    "ankyr-web": "Stacks",
    "ankyr-cpp": "Stacks",
    "ankyr-unreal": "Stacks",
    "ankyr-animation": "Workflow",
}

_SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z`])")


class CatalogError(ValueError):
    """Raised when the repository tree cannot produce an honest catalog."""


@dataclass(frozen=True)
class Supply:
    """One named thing a plugin ships, with a one-line description."""

    name: str
    description: str
    source_url: str = ""
    skill_id: str = ""
    opencode_unavailable: bool = False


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
    setup: tuple[tuple[str, str, str], ...] = ()
    requires: tuple[str, ...] = ()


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


def _load_yaml(path: Path, root: Path) -> dict[str, object]:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise CatalogError(f"missing {_rel(path, root)}") from None
    try:
        data: object = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise CatalogError(f"invalid YAML {_rel(path, root)}: {exc}") from exc
    if not isinstance(data, dict):
        raise CatalogError(f"{_rel(path, root)}: root must be an object")
    return cast(dict[str, object], data)


def _project_version(root: Path) -> str:
    """Return the version from ``pyproject.toml`` under ``root``."""
    path = root / PYPROJECT_REL
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise CatalogError(f"missing {_rel(path, root)}") from None
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise CatalogError(f"invalid TOML {_rel(path, root)}: {exc}") from exc
    project = data.get("project")
    if not isinstance(project, dict):
        raise CatalogError(f"{_rel(path, root)}: project must be an object")
    return _text(project.get("version"))


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _read_supply(
    path: Path, root: Path, *, fallback_name: str, source_url: str = ""
) -> Supply:
    meta = parse_frontmatter(path.read_text(encoding="utf-8"))
    description = first_sentence(meta.get("description", ""))
    if not description:
        raise CatalogError(f"{_rel(path, root)}: missing frontmatter description")
    return Supply(meta.get("name") or fallback_name, description, source_url)


def _by_name(items: Sequence[Supply]) -> tuple[Supply, ...]:
    return tuple(sorted(items, key=lambda item: item.name))


def _load_skills(plugin_dir: Path, root: Path, source_base: str) -> tuple[Supply, ...]:
    skills_dir = plugin_dir / "skills"
    return _by_name(
        [
            replace(
                _read_supply(
                    path,
                    root,
                    fallback_name=path.parent.name,
                    source_url=f"{source_base}/{quote(_rel(path, root))}",
                ),
                skill_id=path.parent.name if path.parent.parent == skills_dir else "",
                opencode_unavailable=bool(opencode_missing_skill_hooks(path)),
            )
            for path in sorted(skills_dir.rglob("SKILL.md"))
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


def _load_hooks(plugin_dir: Path, root: Path) -> tuple[Supply, ...]:
    hooks_path = plugin_dir / HOOKS_REL
    if not hooks_path.is_file():
        return ()
    events = _load_yaml(hooks_path, root).get("hooks")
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
    slug: str,
    plugin_root: Path,
    root: Path,
    source_ref: str = DEFAULT_SOURCE_REF,
) -> Plugin:
    shelf = SHELF_BY_PLUGIN.get(slug)
    if shelf is None:
        raise CatalogError(f"plugin {slug!r} has no shelf in SHELF_BY_PLUGIN")
    plugin_dir = plugin_root / slug
    meta = _load_yaml(plugin_dir / PLUGIN_REL, root)
    declared = _text(meta.get("name"))
    if declared != slug:
        raise CatalogError(
            f"{_rel(plugin_dir / PLUGIN_REL, root)}: name {declared!r} != {slug!r}"
        )
    repository = _text(meta.get("repository")).rstrip("/")
    source_base = f"{repository}/blob/{source_ref}"
    readme = f"{source_base}/README.md"
    delivery = (
        (
            "Cursor",
            "install-in-cursor",
            plugin_dir / ".cursor-plugin/plugin.json",
            "Import the marketplace and enable this plugin.",
        ),
        (
            "Claude Code",
            "install-in-claude-code",
            plugin_dir / ".claude-plugin/plugin.json",
            f"Install {slug}@ankyr and apply its companion rules.",
        ),
        (
            "Codex",
            "install-in-codex",
            plugin_dir / "plugin.json",
            f"Install {slug}@ankyr and apply its companion instructions or agents.",
        ),
        (
            "OpenCode",
            "install-in-opencode",
            root / "dist/opencode" / slug / "package.json",
            f"Register dist/opencode/{slug} in opencode.jsonc.",
        ),
        (
            "Skills only",
            "install-skills-in-any-agent",
            root / "scripts/install_skills.py",
            f"Run ./ankyr install skill --plugin {slug} and choose your targets.",
        ),
    )
    requires = meta.get("requires")
    return Plugin(
        slug=slug,
        display_name=_text(meta.get("displayName")) or slug,
        description=_text(meta.get("description")),
        shelf=shelf,
        source_url=f"{repository}/tree/{source_ref}/plugins/{slug}",
        skills=_load_skills(plugin_dir, root, source_base),
        rules=_load_rules(plugin_dir, root),
        agents=_load_agents(plugin_dir, root),
        hooks=_load_hooks(plugin_dir, root),
        setup=tuple(
            (name, f"{readme}#{anchor}", instruction)
            for name, anchor, artifact, instruction in delivery
            if artifact.is_file()
        ),
        requires=tuple(_text(item) for item in requires)
        if isinstance(requires, list)
        else (),
    )


def load_catalog(
    root: Path = REPO_ROOT, source_ref: str = DEFAULT_SOURCE_REF
) -> Catalog:
    """Read the canonical marketplace under ``root`` and list every plugin."""
    marketplace = _load_yaml(root / MARKETPLACE_REL, root)
    plugin_root = root / (_text(marketplace.get("pluginRoot")) or ".")
    order = marketplace.get("pluginOrder")
    slugs = [_text(entry) for entry in order] if isinstance(order, list) else []
    slugs = [slug for slug in slugs if slug]
    if not slugs:
        raise CatalogError(f"{MARKETPLACE_REL.as_posix()}: no plugins listed")
    plugins = tuple(_load_plugin(slug, plugin_root, root, source_ref) for slug in slugs)
    return Catalog(version=_project_version(root), plugins=plugins)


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


def _tag(shelf: str) -> str:
    return f'<span class="tag tag-{_e(shelf.lower())}">{_e(shelf)}</span>'


def _logo(slug: str) -> str:
    """Return the light and dark logo markup for one plugin slug."""
    name = _e(slug)
    dark = f'src="logos/dark/{name}.svg" alt="" width="40" height="40"'
    light = f'src="logos/light/{name}.svg" alt="" width="40" height="40"'
    return (
        f'<span class="logo">'
        f'<img class="logo-dark" {dark}>'
        f'<img class="logo-light" {light}>'
        f"</span>"
    )


def _require_logos(template_dir: Path, plugins: Sequence[Plugin]) -> None:
    """Fail when any plugin is missing a light or dark SVG."""
    for plugin in plugins:
        for scheme in LOGO_SCHEMES:
            path = template_dir / "logos" / scheme / f"{plugin.slug}.svg"
            if not path.is_file():
                rel = _rel(path, template_dir)
                raise CatalogError(
                    f"plugin {plugin.slug!r} has no {scheme} logo at {rel}"
                )


def _copy_logos(template_dir: Path, out_dir: Path, plugins: Sequence[Plugin]) -> None:
    """Copy each plugin's light and dark SVG into the site tree."""
    for plugin in plugins:
        for scheme in LOGO_SCHEMES:
            source = template_dir / "logos" / scheme / f"{plugin.slug}.svg"
            dest_dir = out_dir / "logos" / scheme
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest_dir / f"{plugin.slug}.svg")


def _render_grid(plugins: Sequence[Plugin]) -> str:
    ordered = [
        plugin for shelf in SHELF_ORDER for plugin in plugins if plugin.shelf == shelf
    ]
    cards = [
        f'<li><a class="card" href="#{_e(plugin.slug)}"'
        f' data-plugin="{_e(plugin.slug)}"'
        f' data-shelf="{_e(plugin.shelf.lower())}">'
        f"{_logo(plugin.slug)}"
        f'<span class="card-name">{_e(plugin.display_name)}</span>'
        f'<span class="card-summary">'
        f"{_e(first_sentence(plugin.description))}</span>"
        f'<span class="card-foot">{_tag(plugin.shelf)}'
        f'<span class="card-counts">{_e(_counts(plugin))}</span></span>'
        f'<span class="card-match" hidden></span></a></li>'
        for plugin in ordered
    ]
    return '<ul class="grid" aria-label="Plugins">\n' + "\n".join(cards) + "\n</ul>"


def _render_supply_name(item: Supply) -> str:
    name = f"<code>{_e(item.name)}</code>"
    if item.source_url:
        return f'<a href="{_e(item.source_url)}">{name}</a>'
    return name


def _render_skill_action(item: Supply) -> str:
    if not item.skill_id:
        return ""
    unavailable = (
        ' data-opencode-unavailable="true"' if item.opencode_unavailable else ""
    )
    return (
        '<button class="install-copy skill-install-action" type="button" '
        f'aria-haspopup="dialog" aria-label="Install skill {_e(item.name)}" '
        f'data-install-skill="{_e(item.skill_id)}" '
        f'data-skill-argument="{_e(shlex.quote(item.skill_id))}"{unavailable}>'
        "Install skill</button>"
    )


def _render_group(title: str, supplies: Sequence[Supply]) -> str:
    if not supplies:
        return ""
    kind = title.lower()
    rows = "\n".join(
        f'<div class="supply">'
        f'<p class="supply-name">{_render_supply_name(item)}</p>'
        f'<div><p class="supply-desc">{_e(item.description)}</p>'
        f"{_render_skill_action(item)}</div>"
        f"</div>"
        for item in supplies
    )
    return (
        f'<div class="kind-group" data-kind="{_e(kind)}">\n'
        f"<h3>{_e(title)}"
        f'<span class="group-sep" aria-hidden="true"> · </span>'
        f'<span class="group-count">{len(supplies)}</span></h3>\n'
        f'<div class="supplies">\n{rows}\n</div>\n'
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


def _render_requires(plugin: Plugin, plugin_slugs: set[str]) -> str:
    if not plugin.requires:
        return ""
    names = ", ".join(
        f'<a href="#{_e(name)}">{_e(name)}</a>' if name in plugin_slugs else _e(name)
        for name in plugin.requires
    )
    pronoun = "it" if len(plugin.requires) == 1 else "them"
    return (
        f'<p class="setup-requires"><strong>Depends on {names}.</strong> '
        f"Install {pronoun} first.</p>"
    )


def _render_setup(plugin: Plugin) -> str:
    if not plugin.setup:
        return ""
    items = "".join(
        f'<a class="setup-method" href="{_e(url)}">'
        f'<span class="setup-method-name">{_e(name)}</span>'
        f'<span class="setup-method-desc">{_e(instruction)}</span>'
        f'<span class="setup-method-arrow" aria-hidden="true">›</span></a>'
        for name, url, instruction in plugin.setup
    )
    return (
        '<details class="plugin-setup">'
        '<summary class="setup-toggle"><span>Install this plugin</span>'
        '<span class="setup-toggle-arrow" aria-hidden="true">›</span></summary>'
        f'<div class="setup-methods">{items}</div></details>'
    )


def _render_plugin(plugin: Plugin, plugin_slugs: set[str], channel: str) -> str:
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
        f'<div class="detail-heading">{_logo(plugin.slug)}'
        f'<h2 id="{title_id}">{_e(plugin.display_name)}</h2></div>\n'
        f'<p class="detail-meta">{_tag(plugin.shelf)}'
        f'<span class="detail-counts">{_e(_counts(plugin))}</span></p>\n'
        f'<p class="detail-desc">{_e(plugin.description)}</p>\n'
        f"{_render_requires(plugin, plugin_slugs)}"
        f"{_render_setup(plugin)}\n"
        f"{_render_plugin_install(plugin, channel)}\n"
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
    return '<nav class="channels" aria-label="Channel">' + "".join(parts) + "</nav>"


def _render_install_method(
    key: str,
    title: str,
    description: str,
    icon: str,
    content: str,
    copy_label: str,
    note: str = "",
    *,
    group: str = "install-method",
) -> str:
    return (
        f'<details class="install-method" name="{group}">'
        '<summary class="install-method-heading">\n'
        f'<span class="install-method-icon" aria-hidden="true">{_e(icon)}</span>'
        f"<span><strong>{_e(title)}</strong><small>{_e(description)}</small></span>"
        '<span class="install-method-chevron" aria-hidden="true"></span></summary>\n'
        f'<div class="install-method-content">{note}'
        f'<pre class="install-repo"><code id="install-{key}">'
        f"{_e(content)}</code></pre>\n"
        '<button class="install-copy" type="button" '
        f'data-copy="install-{key}">{_e(copy_label)}</button>\n</div></details>'
    )


def _render_marketplaces(channel: str) -> str:
    repository = "GuyErreich/AI_Agents"
    repository_url = f"https://github.com/{repository}"
    ref = "main" if channel == "production" else channel
    checkout = f"ankyr-{ref}"
    clone = f"git clone --depth 1 --branch {ref} {repository_url}"
    prepare = f"{clone} {checkout}"
    dev = channel == "dev"
    if dev:
        prepare += f" &&\n./{checkout}/ankyr build --prune"

    cursor = repository_url
    cursor_note = (
        "<p>In Cursor, open <strong>Dashboard → Settings → Plugins</strong>, "
        "then choose <strong>Team Marketplaces → Import from Repo</strong> "
        "and paste this URL.</p>"
    )
    cursor_copy_label = "Copy repo URL"
    if channel != "production":
        cursor = (
            f"{prepare} &&\n"
            'mkdir -p "$HOME/.cursor/plugins/local" &&\n'
            f'ln -s "$PWD/{checkout}/plugins/ankyr" "$HOME/.cursor/plugins/local/ankyr"'
        )
        cursor_note = (
            "<p>Run from a directory for local checkouts, then reload Cursor. "
            "Team marketplace imports use <code>main</code>.</p>"
        )
        cursor_copy_label = "Copy setup commands"

    claude = f"claude plugin marketplace add {repository}#{ref}"
    codex = f"codex plugin marketplace add {repository} --ref {ref}"
    checkout_note = ""
    if dev:
        claude = f'{prepare} &&\nclaude plugin marketplace add "$PWD/{checkout}"'
        codex = f'{prepare} &&\ncodex plugin marketplace add "$PWD/{checkout}"'
        checkout_note = "<p>Run from a directory for local checkouts.</p>"

    opencode_build = prepare
    if not dev:
        opencode_build = f"{prepare} &&\n./{checkout}/ankyr build --prune"
    opencode = (
        f"{opencode_build} &&\n"
        "mkdir -p .opencode/plugins &&\n"
        f'cp -R "$PWD/{checkout}/dist/opencode/ankyr" .opencode/plugins/ankyr'
    )
    opencode_note = (
        "<p>Add <code>./.opencode/plugins/ankyr</code> to <code>plugins</code> "
        "in <code>opencode.jsonc</code>. Repeat the copy for each plugin you "
        "want and add its <code>instructions.md</code> for always-on rules.</p>"
    )

    choices = []
    providers = []
    for target, label, native, native_note, copy_label, anchor in (
        (
            "cursor",
            "Cursor",
            cursor,
            cursor_note,
            cursor_copy_label,
            "install-in-cursor",
        ),
        (
            "claude",
            "Claude Code",
            claude,
            checkout_note,
            "Copy command",
            "install-in-claude-code",
        ),
        ("codex", "Codex", codex, checkout_note, "Copy command", "install-in-codex"),
        (
            "opencode",
            "OpenCode",
            opencode,
            opencode_note,
            "Copy setup commands",
            "install-in-opencode",
        ),
    ):
        selected = target == "cursor"
        checked = " checked" if selected else ""
        hidden = "" if selected else " hidden"
        choices.append(
            '<label class="install-provider">'
            f'<input class="visually-hidden" type="radio" name="install-provider" '
            f'value="{target}" aria-controls="install-{target}-methods"{checked}>'
            f"<span>{label}</span></label>"
        )
        readme = f"{repository_url}/blob/{ref}/README.md"
        prompt = (
            f"Set up Ankyr for {label} from {repository_url}/tree/{ref}. "
            "Ask which plugins or skills I want and whether to use project or user "
            "scope if I haven't specified. Follow the README for this ref. Use the "
            "native plugin setup for full plugins and the Ankyr CLI for individual "
            "skills. Apply the companion files and verify what the agent discovers."
        )
        if dev:
            prompt += " Build the provider files before registering a local plugin."
        if target == "cursor" and channel != "production":
            prompt += " Use Cursor's local plugin setup for this branch."
        cli = (
            "ankyr_source=$(mktemp -d) &&\n"
            f'{clone} "$ankyr_source" &&\n'
            '"$ankyr_source/ankyr" install skill ankyr-react '
            f"--target {target} --scope project"
        )
        native_note += f'<p><a href="{readme}#{anchor}">Plugin setup guide</a></p>'
        methods = (
            _render_install_method(
                f"{target}-plugin",
                "Native plugin setup",
                "Enable full plugins",
                "⊞",
                native,
                copy_label,
                native_note,
            ),
            _render_install_method(
                f"{target}-prompt",
                "Prompt for your agent",
                "Paste setup instructions into a chat",
                "✦",
                prompt,
                "Copy prompt",
            ),
            _render_install_method(
                f"{target}-cli",
                "Ankyr CLI",
                "Install an individual skill",
                ">_",
                cli,
                "Copy command",
                "<p>Run from your project. Replace <code>ankyr-react</code> "
                "with the skill you want.</p>",
            ),
        )
        providers.append(
            f'<div class="install-methods" id="install-{target}-methods"{hidden}>\n'
            + "\n".join(methods)
            + "\n</div>"
        )
    return (
        '<fieldset class="install-providers">'
        '<legend class="visually-hidden">Agent</legend>'
        + "".join(choices)
        + "</fieldset>\n"
        + "\n".join(providers)
    )


def _render_plugin_install(plugin: Plugin, channel: str) -> str:
    if not plugin.setup:
        return ""
    ref = "main" if channel == "production" else channel
    repository = "GuyErreich/AI_Agents"
    source = f"https://github.com/{repository}/tree/{ref}"
    ids = (*plugin.requires, plugin.slug)
    names = ", ".join(ids)
    dependencies = (
        f" Install these required plugins first: {', '.join(plugin.requires)}."
        if plugin.requires
        else ""
    )
    local_checkout = (
        f"Clone https://github.com/{repository} at branch {ref} "
        "and open a terminal in the checkout."
    )
    if ref == "dev":
        local_checkout += " Run ./ankyr build --prune before registering plugins."
    guides = {name: url for name, url, _ in plugin.setup}
    choices = []
    methods = []
    for agent, target in (
        ("Cursor", "cursor"),
        ("Claude Code", "claude"),
        ("Codex", "codex"),
        ("OpenCode", "opencode"),
    ):
        if agent not in guides:
            continue
        key = f"plugin-{plugin.slug}-{target}"
        guide = guides[agent]
        checked, hidden = ("", " hidden") if choices else (" checked", "")
        choices.append(
            '<label class="install-provider">'
            '<input class="visually-hidden" type="radio" '
            'name="plugin-install-provider" '
            f'value="{target}" aria-controls="install-{key}-methods"{checked}>'
            f"<span>{agent}</span></label>"
        )
        if target == "cursor":
            if ref == "main":
                prepare = (
                    "In Cursor, open Dashboard → Settings → Plugins → Team "
                    "Marketplaces → Import from Repo. Import "
                    f"https://github.com/{repository}."
                )
                install = f"Enable these plugins in order: {names}."
            else:
                prepare = local_checkout
                install = (
                    "Link these plugin directories from the checkout under "
                    f"~/.cursor/plugins/local/: {names}. Reload Cursor."
                )
        elif target == "claude":
            if ref == "dev":
                prepare = (
                    f"{local_checkout}\n"
                    "In Claude Code, run "
                    "/plugin marketplace add /absolute/path/to/checkout"
                )
            else:
                prepare = f"/plugin marketplace add {repository}#{ref}"
            install = "\n".join(f"/plugin install {slug}@ankyr" for slug in ids)
        elif target == "codex":
            if ref == "dev":
                prepare = (
                    f"{local_checkout}\n"
                    "codex plugin marketplace add /absolute/path/to/checkout"
                )
            else:
                prepare = f"codex plugin marketplace add {repository} --ref {ref}"
            install = "\n".join(f"codex plugin add {slug}@ankyr" for slug in ids)
        else:
            prepare = (
                f"{local_checkout} Choose project scope (.opencode/plugins/ in your "
                "target project) or user scope (~/.config/opencode/plugins/)."
            )
            install = (
                f"Copy these packages from dist/opencode/ in order: {names}. "
                "Add each package directory to the plugins array in the scope's "
                "opencode.jsonc. Add bundled instructions.md files to instructions."
            )
        prompt = (
            f"Install the full {plugin.slug} plugin for {agent} from {source}."
            f"{dependencies} Ask for project or user scope if I haven't specified "
            f"and the agent supports both. Follow {guide} and use native plugin setup. "
            "Apply the companion files for the plugins installed, then verify "
            "what the agent discovers."
        )
        if ref == "dev":
            prompt += " Build the provider files before registering local plugins."
        if target == "cursor" and ref != "main":
            prompt += " Use Cursor's local plugin setup for this branch."
        note = (
            f'<p><a href="{_e(guide)}">{agent} plugin setup guide</a> '
            "with companion file instructions.</p>"
        )
        methods.append(
            f'<div class="install-methods" id="install-{key}-methods"{hidden}>'
            + _render_install_method(
                f"{key}-instructions",
                "Install instructions",
                f"Set up {plugin.slug} in {agent}",
                ">_",
                f"{prepare}\n\n{install}",
                "Copy instructions",
                note,
                group="plugin-install-method",
            )
            + _render_install_method(
                f"{key}-prompt",
                "Prompt for your agent",
                "Paste the instructions into a chat",
                "✦",
                prompt,
                "Copy prompt",
                group="plugin-install-method",
            )
            + "</div>"
        )
    skills_guide = guides.get("Skills only")
    skills_option = (
        f'<p class="source"><a href="{_e(skills_guide)}">'
        "Install individual skills</a></p>"
        if skills_guide
        else ""
    )
    return (
        '<template class="plugin-install-options">'
        '<fieldset class="install-providers">'
        '<legend class="visually-hidden">Agent</legend>'
        + "".join(choices)
        + "</fieldset>"
        + "".join(methods)
        + skills_option
        + "</template>"
        if choices
        else ""
    )


def _render_skill_install(channel: str) -> str:
    ref = "main" if channel == "production" else channel
    repository = "https://github.com/GuyErreich/AI_Agents"
    choices = []
    for target, label in (
        ("cursor", "Cursor"),
        ("claude", "Claude Code"),
        ("codex", "Codex"),
        ("opencode", "OpenCode"),
    ):
        checked = " checked" if target == "cursor" else ""
        choices.append(
            '<label class="install-provider">'
            '<input class="visually-hidden" type="radio" name="skill-install-provider" '
            f'value="{target}" data-agent="{label}"{checked}>'
            f"<span>{label}</span></label>"
        )
    command = (
        "ankyr_source=$(mktemp -d) &&\n"
        f'git clone --depth 1 --branch {ref} {repository} "$ankyr_source" &&\n'
        '"$ankyr_source/ankyr" install skill {argument} '
        "--target {target} --scope project"
    )
    prompt = (
        f"Install only the {{skill}} skill for {{agent}} from {repository}/tree/{ref}. "
        "Ask whether to use project or user scope if I haven't specified. "
        f"Follow {repository}/blob/{ref}/README.md#install-skills-in-any-agent. "
        "Use the Ankyr CLI with the selected scope and --target {target}. "
        "Preview the install with --dry-run, check for an existing copy, "
        "and verify that the agent discovers the installed skill."
    )
    note = (
        "<p>Run from your project directory. Add <code>--dry-run</code> to preview, "
        "or use <code>--scope user</code> to install for all projects.</p>"
        f'<p><a href="{repository}/blob/{ref}/README.md#install-skills-in-any-agent">'
        "Skill installation guide</a></p>"
    )
    return (
        '<fieldset class="install-providers">'
        '<legend class="visually-hidden">Agent</legend>'
        + "".join(choices)
        + '</fieldset><p id="skill-install-unavailable" hidden>'
        "This skill requires hooks that OpenCode does not support.</p>"
        + '<div class="install-methods">'
        + _render_install_method(
            "skill-command",
            "Install instructions",
            "Install this skill with the Ankyr CLI",
            ">_",
            command,
            "Copy command",
            note,
            group="skill-install-method",
        )
        + _render_install_method(
            "skill-prompt",
            "Prompt for your agent",
            "Paste the instructions into a chat",
            "✦",
            prompt,
            "Copy prompt",
            group="skill-install-method",
        )
        + "</div>"
    )


def render_fragments(
    catalog: Catalog, channel: str = DEFAULT_CHANNEL
) -> dict[str, str]:
    """Return placeholder name to escaped markup for the shell template."""
    version = f"v{catalog.version}" if catalog.version else ""
    plugin_slugs = {plugin.slug for plugin in catalog.plugins}
    details = "\n".join(
        _render_plugin(plugin, plugin_slugs, channel) for plugin in catalog.plugins
    )
    return {
        "version": _e(version),
        "channels": _render_channels(channel),
        "grid": _render_grid(catalog.plugins),
        "plugins": details,
        "marketplaces": _render_marketplaces(channel),
        "skillinstall": _render_skill_install(channel),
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
    _require_logos(template_dir, catalog.plugins)
    out_dir.mkdir(parents=True, exist_ok=True)
    page = fill_template(template, render_fragments(catalog, channel))
    (out_dir / "index.html").write_text(page, encoding="utf-8")
    for asset in ASSET_FILES:
        source = template_dir / asset
        try:
            shutil.copyfile(source, out_dir / asset)
        except FileNotFoundError:
            raise CatalogError(f"missing {source}") from None
    _copy_logos(template_dir, out_dir, catalog.plugins)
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
