# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Tests for the neutral layer and harness generator."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

import build_harness
from harness.model import ModelError, load_marketplace, load_plugin
from harness.render import (
    claude_rules,
    cursor_hooks,
    cursor_manifest,
    cursor_marketplace,
    dump_json,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def write_plugin(
    root: Path,
    name: str = "demo",
    *,
    rules: dict[str, str] | None = None,
    hooks: dict | None = None,
    agents: bool = False,
) -> Path:
    plugin = root / "plugins" / name
    plugin.mkdir(parents=True)
    data = {
        "name": name,
        "displayName": name.title(),
        "summary": f"{name} summary",
        "description": f"{name} description",
        "author": {"name": "Tester"},
        "homepage": "https://example.com",
        "repository": "https://example.com/repo",
        "license": "MIT",
        "logo": "assets/logo.svg",
        "keywords": ["demo"],
        "requires": [],
    }
    (plugin / "plugin.yaml").write_text(
        yaml.safe_dump(data, sort_keys=False), encoding="utf-8"
    )
    (plugin / "skills" / "demo-skill").mkdir(parents=True)
    (plugin / "skills" / "demo-skill" / "SKILL.md").write_text(
        "---\nname: demo\n---\n", encoding="utf-8"
    )
    if rules:
        for rel, text in rules.items():
            path = plugin / "rules" / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    if hooks is not None:
        (plugin / "hooks").mkdir()
        (plugin / "hooks" / "hooks.yaml").write_text(
            yaml.safe_dump(hooks, sort_keys=False), encoding="utf-8"
        )
    if agents:
        (plugin / "agents").mkdir()
        (plugin / "agents" / "helper.md").write_text("# helper\n", encoding="utf-8")
    return plugin


def write_marketplace(root: Path, *, order: list[str] | None = None) -> None:
    data = {
        "name": "demo-market",
        "owner": {"name": "Tester"},
        "description": "Demo marketplace",
        "pluginRoot": "plugins",
    }
    if order is not None:
        data["pluginOrder"] = order
    (root / "marketplace.yaml").write_text(
        yaml.safe_dump(data, sort_keys=False), encoding="utf-8"
    )


def test_load_plugin_reads_scoped_and_always_on_rules(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        rules={
            "group/scoped.mdc": (
                "---\ndescription: Scoped\nglobs:\n  - '**/*.ts'\n"
                "alwaysApply: false\n---\n\n# Scoped\n"
            ),
            "group/always.mdc": (
                "---\ndescription: Always\nalwaysApply: true\n---\n\n# Always\n"
            ),
        },
    )
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    scoped = next(rule for rule in plugin.rules if rule.rel.endswith("scoped.mdc"))
    always = next(rule for rule in plugin.rules if rule.rel.endswith("always.mdc"))
    assert scoped.rel == "group/scoped.mdc"
    assert scoped.globs == ("**/*.ts",)
    assert scoped.is_scoped
    assert always.always_apply
    assert always.globs == ()
    assert not always.is_scoped


def test_load_plugin_rejects_unknown_metadata_key(tmp_path: Path) -> None:
    plugin = write_plugin(tmp_path)
    path = plugin / "plugin.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["rules"] = "./rules/"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    with pytest.raises(ModelError, match="unknown keys"):
        load_plugin(plugin)


def test_load_plugin_requires_directory_name_match(tmp_path: Path) -> None:
    plugin = write_plugin(tmp_path)
    path = plugin / "plugin.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["name"] = "other"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    with pytest.raises(ModelError, match="must match the directory"):
        load_plugin(plugin)


def test_load_plugin_rejects_unknown_hook_key(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        hooks={"version": 1, "hooks": {"stop": [{"command": "x", "when": "y"}]}},
    )

    with pytest.raises(ModelError, match="unknown keys"):
        load_plugin(tmp_path / "plugins" / "demo")


def test_cursor_manifest_orders_fields_and_optional_keys(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        agents=True,
        hooks={"version": 1, "hooks": {}},
        rules={"a/rule.mdc": "---\ndescription: A\n---\n\n# A\n"},
    )
    (tmp_path / "marketplace.yaml").write_text(
        "name: m\nowner:\n  name: T\ndescription: d\npluginRoot: plugins\n",
        encoding="utf-8",
    )
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    manifest = cursor_manifest(plugin, "9.9.9")

    assert list(manifest) == [
        "name",
        "displayName",
        "version",
        "description",
        "author",
        "homepage",
        "repository",
        "license",
        "logo",
        "keywords",
        "rules",
        "skills",
        "agents",
        "hooks",
    ]
    assert manifest["version"] == "9.9.9"


def test_cursor_marketplace_honours_plugin_order(tmp_path: Path) -> None:
    for name in ("alpha", "beta"):
        write_plugin(tmp_path, name=name)
    write_marketplace(tmp_path, order=["beta", "alpha"])

    market = load_marketplace(tmp_path)
    rendered = cursor_marketplace(market, "1.0.0")

    assert [entry["source"] for entry in rendered["plugins"]] == ["beta", "alpha"]


def test_cursor_hooks_preserve_event_and_key_order(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        hooks={
            "version": 1,
            "hooks": {
                "beforeShellExecution": [
                    {
                        "command": "guard.sh",
                        "matcher": "git",
                        "failClosed": True,
                    }
                ],
                "stop": [{"command": "stop.sh", "loop_limit": 2}],
            },
        },
    )
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    rendered = cursor_hooks(plugin)

    assert rendered is not None
    assert list(rendered["hooks"]) == ["beforeShellExecution", "stop"]
    guard = rendered["hooks"]["beforeShellExecution"][0]
    assert list(guard) == ["command", "matcher", "failClosed"]
    assert rendered["hooks"]["stop"][0] == {"command": "stop.sh", "loop_limit": 2}


def test_claude_rules_map_globs_to_paths(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        rules={
            "web/scoped.mdc": (
                "---\ndescription: Web\nglobs: '**/*.tsx'\n"
                "alwaysApply: false\n---\n\n# Web\n"
            ),
            "core/floor.mdc": (
                "---\ndescription: Floor\nalwaysApply: true\n---\n\n# Floor\n"
            ),
        },
    )
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    files = claude_rules(plugin)

    assert set(files) == {"demo/web/scoped.md", "demo/core/floor.md"}
    scoped = files["demo/web/scoped.md"]
    assert "paths:" in scoped
    assert "'**/*.tsx'" in scoped or '"**/*.tsx"' in scoped
    assert "paths:" not in files["demo/core/floor.md"]
    assert files["demo/core/floor.md"].endswith("\n# Floor\n")


def test_dump_json_is_stable() -> None:
    text = dump_json({"b": 1, "a": [1, 2]})
    assert text == '{\n  "b": 1,\n  "a": [\n    1,\n    2\n  ]\n}\n'


def test_committed_cursor_manifests_are_generated() -> None:
    """The real tree must round-trip byte for byte."""
    market = load_marketplace(REPO_ROOT)
    version = build_harness.project_version(REPO_ROOT)

    for plugin in market.plugins:
        path = plugin.root / ".cursor-plugin" / "plugin.json"
        expected = dump_json(cursor_manifest(plugin, version))
        assert path.read_text(encoding="utf-8") == expected, path


def test_checked_in_tree_has_no_drift() -> None:
    market = load_marketplace(REPO_ROOT)
    version = build_harness.project_version(REPO_ROOT)
    outputs = build_harness.build_outputs(market, version, "all")

    assert build_harness.check_outputs(outputs) == []


def test_check_detects_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "file.txt"
    path.write_text("old\n", encoding="utf-8")

    assert build_harness.check_outputs({path: "new\n"}) == [path]
    assert build_harness.write_outputs({path: "new\n"}) == [path]
    assert path.read_text(encoding="utf-8") == "new\n"
    assert build_harness.write_outputs({path: "new\n"}) == []


def test_rendered_marketplace_matches_committed_file() -> None:
    market = load_marketplace(REPO_ROOT)
    version = build_harness.project_version(REPO_ROOT)
    path = REPO_ROOT / ".cursor-plugin" / "marketplace.json"

    rendered = dump_json(cursor_marketplace(market, version), ascii_safe=True)

    assert path.read_text(encoding="utf-8") == rendered
    assert json.loads(rendered)["metadata"]["version"] == version
