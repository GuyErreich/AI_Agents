# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Tests for scripts/sync_version.py."""

from __future__ import annotations

import json
from pathlib import Path

import sync_version


def test_read_pyproject_version() -> None:
    """pyproject.toml in this repo declares a semver version."""
    version = sync_version.read_pyproject_version()
    assert version.count(".") >= 2


def test_sync_is_noop_when_aligned(tmp_path: Path, monkeypatch) -> None:
    """--check succeeds when JSON versions match pyproject."""
    version = sync_version.read_pyproject_version()
    assert sync_version.main(["--check"]) == 0
    assert version


def test_sync_updates_drifted_json(tmp_path: Path, monkeypatch) -> None:
    """sync_version rewrites plugin.json when version drifts."""
    plugin = tmp_path / "plugin.json"
    market = tmp_path / "marketplace.json"
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nversion = "9.9.9"\n', encoding="utf-8")
    plugin.write_text(
        json.dumps({"name": "ankyr", "version": "0.0.1"}, indent=2) + "\n",
        encoding="utf-8",
    )
    market.write_text(
        json.dumps(
            {"name": "ankyr", "metadata": {"version": "0.0.1"}},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(sync_version, "PYPROJECT", pyproject)
    monkeypatch.setattr(sync_version, "MARKETPLACE_JSON", market)
    monkeypatch.setattr(sync_version, "plugin_json_paths", lambda: [plugin])
    monkeypatch.setattr(sync_version, "claude_plugin_json_paths", lambda: [])
    monkeypatch.setattr(sync_version, "codex_plugin_json_paths", lambda: [])
    monkeypatch.setattr(sync_version, "opencode_package_json_paths", lambda: [])

    assert sync_version.main(["--check"]) == 1
    assert sync_version.main([]) == 0
    assert json.loads(plugin.read_text(encoding="utf-8"))["version"] == "9.9.9"
    assert (
        json.loads(market.read_text(encoding="utf-8"))["metadata"]["version"] == "9.9.9"
    )
    assert sync_version.main(["--check"]) == 0


def test_claude_plugin_paths_come_from_marketplace(tmp_path: Path, monkeypatch) -> None:
    """Claude manifests are discovered from the root marketplace sources."""
    marketplace = tmp_path / ".claude-plugin" / "marketplace.json"
    marketplace.parent.mkdir(parents=True)
    marketplace.write_text(
        json.dumps(
            {
                "name": "demo",
                "owner": {"name": "Tester"},
                "plugins": [
                    {"name": "demo", "source": "./plugins/demo"},
                    {"name": "external", "source": "github:owner/repo"},
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(sync_version, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(sync_version, "CLAUDE_MARKETPLACE_JSON", marketplace)

    paths = sync_version.claude_plugin_json_paths()

    assert paths == [tmp_path / "plugins" / "demo" / ".claude-plugin" / "plugin.json"]


def test_codex_plugin_paths_come_from_marketplace(tmp_path: Path, monkeypatch) -> None:
    """Portable manifests are discovered from the Codex marketplace sources."""
    marketplace = tmp_path / ".agents" / "plugins" / "marketplace.json"
    marketplace.parent.mkdir(parents=True)
    marketplace.write_text(
        json.dumps(
            {
                "name": "demo",
                "plugins": [
                    {
                        "name": "demo",
                        "source": {"source": "local", "path": "./plugins/demo"},
                    },
                    {"name": "plain", "source": "./plugins/plain"},
                    {"name": "remote", "source": {"source": "url", "url": "x"}},
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(sync_version, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(sync_version, "CODEX_MARKETPLACE_JSON", marketplace)

    paths = sync_version.codex_plugin_json_paths()

    assert paths == [
        tmp_path / "plugins" / "demo" / "plugin.json",
        tmp_path / "plugins" / "plain" / "plugin.json",
    ]


def test_opencode_package_paths_glob_dist_tree(tmp_path: Path, monkeypatch) -> None:
    """OpenCode packages are discovered under dist/opencode/*/package.json."""
    root = tmp_path / "dist" / "opencode"
    for name in ("demo", "other"):
        package_dir = root / name
        package_dir.mkdir(parents=True)
        (package_dir / "package.json").write_text("{}\n", encoding="utf-8")
    (root / "stray.json").write_text("{}\n", encoding="utf-8")
    monkeypatch.setattr(sync_version, "REPO_ROOT", tmp_path)

    paths = sync_version.opencode_package_json_paths()

    assert paths == [
        root / "demo" / "package.json",
        root / "other" / "package.json",
    ]


def test_opencode_package_paths_missing_tree_is_empty(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(sync_version, "REPO_ROOT", tmp_path)

    assert sync_version.opencode_package_json_paths() == []
