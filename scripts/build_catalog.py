#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Build the static plugin catalog published on GitHub Pages.

Reads the marketplace manifest, each plugin manifest, the frontmatter of every
skill, rule, and agent, and the plugin hook table, then writes ``index.html`` and
``styles.css``. Nothing is hand-written per plugin, so the page cannot drift from
the tree it was built from.

Exit 0 on success. Exit 1 and print the reason when a plugin has no shelf, a
supply has no description, or the marketplace lists no plugins.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from frontmatter import parse_frontmatter as _parse_frontmatter_impl

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO_ROOT / "site"
MARKETPLACE_REL = Path(".cursor-plugin") / "marketplace.json"
SOURCE_BRANCH = "dev"

# Shelf order is fixed here; the order of plugins inside a shelf follows the
# marketplace manifest.
DESCRIPTION = (
    "Every Ankyr Cursor plugin and the skills, rules, agents, and hooks "
    "each one supplies."
)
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


def _load_plugin(entry: dict[str, object], plugin_root: Path, root: Path) -> Plugin:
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
        source_url=f"{repository}/tree/{SOURCE_BRANCH}/plugins/{source}",
        skills=_load_skills(plugin_dir, root),
        rules=_load_rules(plugin_dir, root),
        agents=_load_agents(plugin_dir, root),
        hooks=_load_hooks(plugin_dir, manifest, root),
    )


def load_catalog(root: Path = REPO_ROOT) -> Catalog:
    """Read the marketplace under ``root`` and return every plugin it lists."""
    marketplace = _load_object(root / MARKETPLACE_REL, root)
    raw_metadata = marketplace.get("metadata")
    metadata = raw_metadata if isinstance(raw_metadata, dict) else {}
    plugin_root = root / (_text(metadata.get("pluginRoot")) or ".")
    entries = marketplace.get("plugins")
    if not isinstance(entries, list) or not entries:
        raise CatalogError(f"{MARKETPLACE_REL.as_posix()}: no plugins listed")
    plugins = tuple(
        _load_plugin(entry, plugin_root, root)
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


def _render_index(plugins: Sequence[Plugin]) -> str:
    shelves: list[str] = []
    for shelf in SHELF_ORDER:
        members = [plugin for plugin in plugins if plugin.shelf == shelf]
        if not members:
            continue
        label_id = f"shelf-{shelf.lower()}"
        items = "\n".join(
            f'<li><a class="index-link" href="#{_e(plugin.slug)}"'
            f"{' aria-current="page"' if plugin is plugins[0] else ''}>"
            f'<span class="index-name">{_e(plugin.display_name)}</span>'
            f'<span class="index-counts">{_e(_counts(plugin))}</span></a></li>'
            for plugin in members
        )
        shelves.append(
            f'<div class="shelf"><p class="shelf-label" id="{label_id}">{_e(shelf)}</p>'
            f'<ul aria-labelledby="{label_id}">\n{items}\n</ul></div>'
        )
    return (
        '<nav class="index" aria-label="Plugins">\n' + "\n".join(shelves) + "\n</nav>"
    )


def _render_group(title: str, supplies: Sequence[Supply]) -> str:
    if not supplies:
        return ""
    rows = "\n".join(
        f"<dt><code>{_e(item.name)}</code></dt><dd>{_e(item.description)}</dd>"
        for item in supplies
    )
    return f'<h3>{_e(title)}</h3>\n<dl class="supplies">\n{rows}\n</dl>'


def _render_plugin(plugin: Plugin) -> str:
    title_id = f"{plugin.slug}-title"
    groups = "\n".join(
        group
        for group in (
            _render_group("Skills", plugin.skills),
            _render_group("Rules", plugin.rules),
            _render_group("Agents", plugin.agents),
            _render_group("Hooks", plugin.hooks),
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


def render_page(catalog: Catalog) -> str:
    """Return the complete ``index.html`` document for ``catalog``."""
    version = f"v{catalog.version}" if catalog.version else ""
    details = "\n".join(_render_plugin(plugin) for plugin in catalog.plugins)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ankyr plugin catalog</title>
<meta name="description" content="{_e(DESCRIPTION)}">
<link rel="stylesheet" href="styles.css">
</head>
<body>
<a class="skip" href="#plugin-detail">Skip to plugin details</a>
<header class="masthead">
<h1>Ankyr</h1>
<p class="version">{_e(version)}</p>
<p class="lede">Plugins in this repo, and what each one supplies.</p>
</header>
<div class="layout">
{_render_index(catalog.plugins)}
<main class="detail-pane" id="plugin-detail" tabindex="-1">
{details}
</main>
</div>
<script>
{SCRIPT}
</script>
</body>
</html>
"""


SCRIPT = """(function () {
  var links = Array.prototype.slice.call(document.querySelectorAll(".index-link"));
  var panels = Array.prototype.slice.call(document.querySelectorAll(".detail"));
  if (!panels.length) { return; }
  function currentId() {
    var id = decodeURIComponent(location.hash.slice(1));
    var known = panels.some(function (panel) { return panel.id === id; });
    return known ? id : panels[0].id;
  }
  function show() {
    var id = currentId();
    panels.forEach(function (panel) { panel.hidden = panel.id !== id; });
    links.forEach(function (link) {
      if (link.getAttribute("href") === "#" + id) {
        link.setAttribute("aria-current", "page");
      } else {
        link.removeAttribute("aria-current");
      }
    });
    return id;
  }
  show();
  window.addEventListener("hashchange", function () {
    var panel = document.getElementById(show());
    if (panel) { panel.scrollIntoView(); }
  });
})();"""

STYLES = """:root {
  color-scheme: light dark;
  --bg: #fafaf9;
  --fg: #1c1917;
  --muted: #57534e;
  --line: #d6d3d1;
  --panel: #ffffff;
  --accent: #1d4ed8;
  --accent-bg: #e0e7ff;
  --code-bg: #f5f5f4;
}

@media (prefers-color-scheme: dark) {
  :root {
    --bg: #141413;
    --fg: #f5f5f4;
    --muted: #a8a29e;
    --line: #3a3836;
    --panel: #1c1b1a;
    --accent: #93b4ff;
    --accent-bg: #1e2a4a;
    --code-bg: #242220;
  }
}

* { box-sizing: border-box; }

body {
  margin: 0;
  background: var(--bg);
  color: var(--fg);
  font: 1rem/1.55 system-ui, -apple-system, "Segoe UI", sans-serif;
}

a:focus-visible,
main:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.skip {
  position: absolute;
  left: 0.5rem;
  top: -4rem;
  z-index: 10;
  padding: 0.5rem 0.75rem;
  border-radius: 0.25rem;
  background: var(--fg);
  color: var(--bg);
}

.skip:focus { top: 0.5rem; }

.masthead {
  display: grid;
  grid-template-columns: 1fr auto;
  align-items: baseline;
  gap: 0.25rem 1rem;
  max-width: 72rem;
  margin: 0 auto;
  padding: 2rem 1.25rem 1.25rem;
}

.masthead h1 { margin: 0; font-size: 2rem; line-height: 1.1; }

.version {
  margin: 0;
  color: var(--muted);
  font-size: 0.875rem;
  font-variant-numeric: tabular-nums;
}

.lede { grid-column: 1 / -1; margin: 0; color: var(--muted); }

.layout {
  display: grid;
  grid-template-columns: 18rem minmax(0, 1fr);
  align-items: start;
  gap: 2rem;
  max-width: 72rem;
  margin: 0 auto;
  padding: 0 1.25rem 3rem;
}

.index {
  position: sticky;
  top: 1rem;
  max-height: calc(100vh - 2rem);
  overflow: auto;
}

.shelf + .shelf { margin-top: 1.25rem; }

.shelf-label {
  margin: 0 0 0.35rem;
  color: var(--muted);
  font-size: 0.75rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.shelf ul { margin: 0; padding: 0; list-style: none; }

.index-link {
  display: block;
  padding: 0.5rem 0.75rem;
  border-left: 3px solid transparent;
  border-radius: 0 0.375rem 0.375rem 0;
  color: inherit;
  text-decoration: none;
}

.index-link:hover { background: var(--code-bg); }

.index-link[aria-current="page"] {
  border-left-color: var(--accent);
  background: var(--accent-bg);
}

.index-link[aria-current="page"] .index-name { color: var(--accent); }

.index-name { display: block; font-weight: 600; }

.index-counts { display: block; color: var(--muted); font-size: 0.8125rem; }

.detail {
  padding: 1.5rem;
  border: 1px solid var(--line);
  border-radius: 0.5rem;
  background: var(--panel);
  scroll-margin-top: 1rem;
}

.detail + .detail { margin-top: 1.5rem; }

.detail h2 { margin: 0 0 0.25rem; font-size: 1.5rem; line-height: 1.2; }

.detail-desc { margin: 0 0 0.5rem; color: var(--muted); }

.detail h3 {
  margin: 1.5rem 0 0.5rem;
  color: var(--muted);
  font-size: 0.8125rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.supplies {
  display: grid;
  grid-template-columns: minmax(0, 16rem) minmax(0, 1fr);
  gap: 0.5rem 1.25rem;
  margin: 0;
}

.supplies dt { overflow-wrap: anywhere; }

.supplies dd { margin: 0; }

code {
  padding: 0.1rem 0.35rem;
  border-radius: 0.25rem;
  background: var(--code-bg);
  font: 0.875em ui-monospace, SFMono-Regular, Menlo, monospace;
}

.source { margin: 1.5rem 0 0; font-size: 0.875rem; }

.source a { color: var(--accent); }

@media (max-width: 48rem) {
  .layout { grid-template-columns: 1fr; gap: 1rem; }

  .index {
    top: 0;
    z-index: 5;
    max-height: 40vh;
    margin: 0 -1.25rem;
    padding: 0.5rem 1.25rem;
    border-bottom: 1px solid var(--line);
    background: var(--bg);
  }

  .shelf { display: flex; flex-wrap: wrap; align-items: center; gap: 0.25rem 0.5rem; }
  .shelf + .shelf { margin-top: 0.25rem; }
  .shelf-label { margin: 0; }
  .shelf ul { display: flex; flex-wrap: wrap; gap: 0.25rem; }

  .index-link {
    padding: 0.4rem 0.85rem;
    border: 1px solid var(--line);
    border-radius: 999px;
  }

  .index-link[aria-current="page"] { border-color: var(--accent); }
  .index-counts { display: none; }

  .detail { padding: 1rem; scroll-margin-top: 40vh; }
  .supplies { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .supplies dd { margin-bottom: 0.75rem; }
}
"""


def build(root: Path, out_dir: Path) -> Catalog:
    """Write the catalog for ``root`` into ``out_dir`` and return what it shows."""
    catalog = load_catalog(root)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(render_page(catalog), encoding="utf-8")
    (out_dir / "styles.css").write_text(STYLES, encoding="utf-8")
    return catalog


def main(argv: Sequence[str] | None = None) -> int:
    """Build the catalog site. Return a process exit code."""
    parser = argparse.ArgumentParser(description="Build the plugin catalog site.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output folder")
    args = parser.parse_args(argv)
    try:
        catalog = build(REPO_ROOT, args.out)
    except CatalogError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"catalog ok: {len(catalog.plugins)} plugins -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
