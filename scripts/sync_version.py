#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT


# /// script
# requires-python = ">=3.12"
# ///

"""Sync plugin/marketplace JSON versions from pyproject.toml.

Action-Semver-Control updates these files through ``version_files``. This
script remains the local and CI guard that they still match ``pyproject.toml``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import cast

type JsonPrimitive = str | int | float | bool | None
type JsonValue = JsonPrimitive | list["JsonValue"] | dict[str, "JsonValue"]
type JsonObject = dict[str, JsonValue]

REPO_ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = REPO_ROOT / "pyproject.toml"
MARKETPLACE_JSON = REPO_ROOT / ".cursor-plugin" / "marketplace.json"
CLAUDE_MARKETPLACE_JSON = REPO_ROOT / ".claude-plugin" / "marketplace.json"
CODEX_MARKETPLACE_JSON = REPO_ROOT / ".agents" / "plugins" / "marketplace.json"

VERSION_RE = re.compile(
    r'^version\s*=\s*["\']([^"\']+)["\']\s*$',
    re.MULTILINE,
)


def read_pyproject_version(path: Path | None = None) -> str:
    """Return the project version from ``pyproject.toml``."""
    target = path if path is not None else PYPROJECT
    text = target.read_text(encoding="utf-8")
    match = VERSION_RE.search(text)
    if not match:
        raise ValueError(f'no version = "..." found in {target}')
    version = match.group(1)
    assert isinstance(version, str)
    return version


def _load_json(path: Path) -> JsonObject:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: root must be an object")
    return cast(JsonObject, data)


def _write_json(path: Path, data: JsonObject) -> None:
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def plugin_json_paths() -> list[Path]:
    """Return every ``plugin.json`` listed in marketplace.json."""
    marketplace = _load_json(MARKETPLACE_JSON)
    metadata = marketplace.get("metadata")
    plugin_root = metadata.get("pluginRoot") if isinstance(metadata, dict) else None
    prefix = Path(str(plugin_root or "."))
    paths: list[Path] = []
    plugins = marketplace.get("plugins")
    if not isinstance(plugins, list):
        return paths
    for entry in plugins:
        if not isinstance(entry, dict):
            continue
        source = str(entry.get("source") or "").strip()
        if source:
            paths.append(REPO_ROOT / prefix / source / ".cursor-plugin" / "plugin.json")
    return paths


def claude_plugin_json_paths() -> list[Path]:
    """Return every Claude ``plugin.json`` listed in the root marketplace."""
    if not CLAUDE_MARKETPLACE_JSON.is_file():
        return []
    marketplace = _load_json(CLAUDE_MARKETPLACE_JSON)
    paths: list[Path] = []
    plugins = marketplace.get("plugins")
    if not isinstance(plugins, list):
        return paths
    for entry in plugins:
        if not isinstance(entry, dict):
            continue
        source = str(entry.get("source") or "").strip()
        if not source.startswith("./") or ".." in source:
            continue
        paths.append(REPO_ROOT / source[2:] / ".claude-plugin" / "plugin.json")
    return paths


def codex_plugin_json_paths() -> list[Path]:
    """Return every portable root ``plugin.json`` listed in the marketplace."""
    if not CODEX_MARKETPLACE_JSON.is_file():
        return []
    marketplace = _load_json(CODEX_MARKETPLACE_JSON)
    paths: list[Path] = []
    plugins = marketplace.get("plugins")
    if not isinstance(plugins, list):
        return paths
    for entry in plugins:
        if not isinstance(entry, dict):
            continue
        source = entry.get("source")
        rel = source.get("path") if isinstance(source, dict) else source
        if not isinstance(rel, str) or not rel.startswith("./") or ".." in rel:
            continue
        paths.append(REPO_ROOT / rel[2:] / "plugin.json")
    return paths


def opencode_package_json_paths() -> list[Path]:
    """Return every generated OpenCode ``package.json`` under ``dist/opencode``."""
    root = REPO_ROOT / "dist" / "opencode"
    if not root.is_dir():
        return []
    return sorted(root.glob("*/package.json"))


def sync_plugin_jsons(version: str, *, check_only: bool) -> list[Path]:
    """Update each plugin.json version. Return paths that needed a change."""
    dirty: list[Path] = []
    all_paths = [
        *plugin_json_paths(),
        *claude_plugin_json_paths(),
        *codex_plugin_json_paths(),
        *opencode_package_json_paths(),
    ]
    for path in all_paths:
        data = _load_json(path)
        current = str(data.get("version") or "")
        if current == version:
            continue
        if not check_only:
            data["version"] = version
            _write_json(path, data)
        dirty.append(path)
    return dirty


def sync_marketplace_json(version: str, *, check_only: bool) -> bool:
    """Update marketplace metadata.version. Return True if change needed."""
    data = _load_json(MARKETPLACE_JSON)
    metadata = data.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
        data["metadata"] = metadata
    current = str(metadata.get("version") or "")
    if current == version:
        return False
    if check_only:
        return True
    metadata["version"] = version
    _write_json(MARKETPLACE_JSON, data)
    return True


def main(argv: list[str] | None = None) -> int:
    """CLI entry: sync or check version consistency."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit 1 if JSON versions drift from pyproject.toml (no writes).",
    )
    args = parser.parse_args(argv)

    try:
        version = read_pyproject_version()
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1

    try:
        plugin_dirty = sync_plugin_jsons(version, check_only=args.check)
        market_dirty = sync_marketplace_json(version, check_only=args.check)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(exc, file=sys.stderr)
        return 1

    if args.check:
        if plugin_dirty or market_dirty:
            print(
                f"version drift: pyproject.toml={version}; run scripts/sync_version.py",
                file=sys.stderr,
            )
            return 1
        print(f"version sync ok ({version})")
        return 0

    changed = [_display_path(path) for path in plugin_dirty]
    if market_dirty:
        changed.append(_display_path(MARKETPLACE_JSON))
    if changed:
        print(f"synced version {version} -> {', '.join(changed)}")
    else:
        print(f"already at {version}")
    return 0


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


if __name__ == "__main__":
    raise SystemExit(main())
