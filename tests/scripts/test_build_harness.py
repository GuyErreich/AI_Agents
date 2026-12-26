# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Tests for the neutral layer and harness generator."""

from __future__ import annotations

import json
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml

import build_harness
from harness.model import ModelError, load_marketplace, load_plugin
from harness.render import (
    claude_agents,
    claude_hooks,
    claude_manifest,
    claude_marketplace,
    claude_rules,
    codex_agents,
    codex_hooks,
    codex_instructions,
    codex_manifest,
    codex_marketplace,
    codex_skill_metadata,
    cursor_hooks,
    cursor_manifest,
    cursor_marketplace,
    dump_json,
    opencode_entry,
    opencode_files,
    opencode_package_json,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_check_source_rejects_tracked_provider_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(build_harness, "REPO_ROOT", tmp_path)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    generated = (
        "dist/opencode/demo/index.ts",
        "dist/claude/rules/demo/nested/rule.md",
        "plugins/demo/.cursor-plugin/plugin.json",
    )
    source = "plugins/demo/skills/demo-skill/SKILL.md"
    local = "plugins/demo/skills/demo-skill/agents/openai.yaml"
    for path in (*generated, source, local):
        full_path = tmp_path / path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text("content\n", encoding="utf-8")
    subprocess.run(["git", "add", "--", source], cwd=tmp_path, check=True)
    assert build_harness.main(["--check-source"]) == 0

    subprocess.run(["git", "add", "--", *generated], cwd=tmp_path, check=True)
    assert build_harness.main(["--check-source"]) == 1
    assert capsys.readouterr().err.splitlines() == [
        f"tracked provider output: {path}" for path in sorted(generated)
    ]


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


def test_cursor_manifest_points_at_cursor_hook_file(tmp_path: Path) -> None:
    write_plugin(tmp_path, hooks={"version": 1, "hooks": {}})
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    manifest = cursor_manifest(plugin, "1.0.0")

    assert manifest["hooks"] == "./hooks/cursor.json"


def test_claude_manifest_lists_mapped_agents(tmp_path: Path) -> None:
    plugin_dir = write_plugin(tmp_path, agents=True)
    (plugin_dir / "agents" / "helper.md").write_text(
        "---\nname: helper\ndescription: Helps\nmodel: inherit\n"
        "background: true\ntools: Read\n---\n\nBody\n",
        encoding="utf-8",
    )
    plugin = load_plugin(plugin_dir)

    manifest = claude_manifest(plugin, "2.0.0")
    agents = claude_agents(plugin)

    assert manifest["agents"] == ["./claude-agents/helper.md"]
    assert manifest["version"] == "2.0.0"
    assert "hooks" not in manifest
    text = agents["claude-agents/helper.md"]
    assert "background" not in text
    assert "model: inherit" in text
    assert text.endswith("Body\n")


def test_claude_marketplace_uses_relative_plugin_sources(tmp_path: Path) -> None:
    for name in ("alpha", "beta"):
        write_plugin(tmp_path, name=name)
    write_marketplace(tmp_path, order=["beta", "alpha"])

    rendered = claude_marketplace(load_marketplace(tmp_path))

    assert [entry["source"] for entry in rendered["plugins"]] == [
        "./plugins/beta",
        "./plugins/alpha",
    ]
    assert rendered["owner"] == {"name": "Tester"}


def test_claude_hooks_translate_events_and_resolve_plugin_root(
    tmp_path: Path,
) -> None:
    write_plugin(
        tmp_path,
        hooks={
            "version": 1,
            "hooks": {
                "beforeShellExecution": [
                    {
                        "command": "bash ./hooks/guard.py",
                        "failClosed": True,
                        "claude": {
                            "event": "PreToolUse",
                            "matcher": "Bash",
                            "if": "Bash(git *)",
                        },
                    }
                ],
                "subagentStop": [
                    {"command": "bash ./hooks/round.py", "matcher": "pr-reviewer"}
                ],
                "stop": [{"command": "bash ./hooks/stop.py", "loop_limit": 2}],
            },
        },
    )
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    rendered = claude_hooks(plugin)

    assert rendered is not None
    hooks = rendered["hooks"]
    assert list(hooks) == ["PreToolUse", "SubagentStop", "Stop"]
    guard = hooks["PreToolUse"][0]
    assert guard["matcher"] == "Bash"
    handler = guard["hooks"][0]
    assert handler["if"] == "Bash(git *)"
    assert handler["onFailure"] == "block"
    assert handler["command"] == ('bash "${CLAUDE_PLUGIN_ROOT}"/hooks/guard.py')
    assert hooks["SubagentStop"][0]["matcher"] == "^(demo:pr-reviewer)$"
    assert "matcher" not in hooks["Stop"][0]
    assert "loop_limit" not in hooks["Stop"][0]["hooks"][0]


def test_claude_hooks_reject_unmapped_event(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        hooks={"version": 1, "hooks": {"madeUpEvent": [{"command": "x"}]}},
    )
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    with pytest.raises(ModelError, match="no Claude mapping"):
        claude_hooks(plugin)


def test_claude_hint_rejects_unknown_key(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        hooks={
            "version": 1,
            "hooks": {
                "stop": [{"command": "x", "claude": {"event": "Stop", "x": "y"}}]
            },
        },
    )

    with pytest.raises(ModelError, match="unknown keys"):
        load_plugin(tmp_path / "plugins" / "demo")


def test_claude_hint_rejects_non_string_value(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        hooks={
            "version": 1,
            "hooks": {"stop": [{"command": "x", "claude": {"event": 3}}]},
        },
    )

    with pytest.raises(ModelError, match="claude.event must be a string"):
        load_plugin(tmp_path / "plugins" / "demo")


def test_cursor_outputs_skip_claude_only_options(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        hooks={
            "version": 1,
            "hooks": {
                "beforeShellExecution": [
                    {
                        "command": "guard.sh",
                        "failClosed": True,
                        "claude": {"if": "Bash(git *)"},
                    }
                ]
            },
        },
    )
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    rendered = cursor_hooks(plugin)

    assert rendered is not None
    assert rendered["hooks"]["beforeShellExecution"][0] == {
        "command": "guard.sh",
        "failClosed": True,
    }


def test_claude_outputs_own_hooks_json_and_agents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin_dir = write_plugin(
        tmp_path,
        agents=True,
        hooks={"version": 1, "hooks": {"stop": [{"command": "x"}]}},
    )
    (plugin_dir / "agents" / "helper.md").write_text(
        "---\nname: helper\ndescription: Helps\nbackground: true\n---\n\nBody\n",
        encoding="utf-8",
    )
    (plugin_dir / "rules" / "core").mkdir(parents=True)
    (plugin_dir / "rules" / "core" / "floor.mdc").write_text(
        "---\ndescription: Floor\nalwaysApply: true\n---\n\n# Floor\n",
        encoding="utf-8",
    )
    write_marketplace(tmp_path)
    monkeypatch.setattr(build_harness, "REPO_ROOT", tmp_path)
    market = load_marketplace(tmp_path)

    outputs = build_harness.build_outputs(market, "1.0.0", "claude")

    assert tmp_path / ".claude-plugin" / "marketplace.json" in outputs
    assert plugin_dir / "hooks" / "hooks.json" in outputs
    assert plugin_dir / ".claude-plugin" / "plugin.json" in outputs
    assert plugin_dir / "claude-agents" / "helper.md" in outputs
    assert (
        tmp_path / "dist" / "claude" / "rules" / "demo" / "core" / "floor.md" in outputs
    )
    assert plugin_dir / "hooks" / "cursor.json" not in outputs


def test_codex_manifest_uses_portable_extensions(tmp_path: Path) -> None:
    plugin_dir = write_plugin(
        tmp_path, hooks={"version": 1, "hooks": {"stop": [{"command": "x"}]}}
    )
    plugin = load_plugin(plugin_dir)

    rendered = codex_manifest(plugin, "1.2.3")

    assert rendered["name"] == "demo"
    assert rendered["version"] == "1.2.3"
    openai = rendered["extensions"]["com.openai"]  # type: ignore[index]
    assert openai["hooks"] == "./.codex-plugin/hooks.json"  # type: ignore[index]
    assert openai["interface"]["displayName"] == "Demo"  # type: ignore[index]
    assert openai["interface"]["shortDescription"] == "demo summary"  # type: ignore[index]
    assert "skills" not in rendered


def test_codex_manifest_omits_hooks_without_hook_policy(tmp_path: Path) -> None:
    plugin = load_plugin(write_plugin(tmp_path))

    rendered = codex_manifest(plugin, "1.2.3")

    openai = rendered["extensions"]["com.openai"]  # type: ignore[index]
    assert "hooks" not in openai  # type: ignore[operator]


def test_codex_marketplace_uses_local_sources() -> None:
    marketplace = load_marketplace(REPO_ROOT)
    rendered = codex_marketplace(marketplace)

    first = rendered["plugins"][0]  # type: ignore[index]
    assert first["name"] == "ankyr"  # type: ignore[index]
    assert first["source"] == {  # type: ignore[index]
        "source": "local",
        "path": "./plugins/ankyr",
    }
    assert first["policy"]["installation"] == "AVAILABLE"  # type: ignore[index]
    assert first["policy"]["authentication"] == "ON_INSTALL"  # type: ignore[index]
    entries = rendered["plugins"]
    assert isinstance(entries, list)
    names = [item["name"] for item in entries if isinstance(item, dict)]
    assert len(names) == len(entries)
    assert names == list(marketplace.plugin_order)
    assert "ankyr-character" in names
    assert "ankyr-animation" in names


def test_codex_hooks_translate_events_and_resolve_plugin_root(
    tmp_path: Path,
) -> None:
    write_plugin(
        tmp_path,
        hooks={
            "version": 1,
            "hooks": {
                "beforeShellExecution": [
                    {"command": "bash ./hooks/guard.py", "failClosed": True}
                ],
                "afterFileEdit": [{"command": "bash ./hooks/edit.py"}],
                "afterShellExecution": [
                    {
                        "command": "bash ./hooks/deps.py",
                        "matcher": "(npm\\s+install)",
                    }
                ],
                "subagentStop": [
                    {"command": "bash ./hooks/round.py", "matcher": "pr-reviewer"}
                ],
                "stop": [{"command": "bash ./hooks/stop.py", "loop_limit": 2}],
            },
        },
    )
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    rendered = codex_hooks(plugin)

    assert rendered is not None
    hooks = rendered["hooks"]
    assert list(hooks) == [
        "PreToolUse",
        "PostToolUse",
        "SubagentStop",
        "Stop",
    ]
    guard = hooks["PreToolUse"][0]
    handler = guard["hooks"][0]
    assert guard["matcher"] == "Bash"
    assert handler["command"] == 'bash "${PLUGIN_ROOT}"/hooks/guard.py'
    assert "onFailure" not in handler
    post = hooks["PostToolUse"]
    assert [group["matcher"] for group in post] == ["apply_patch|Write|Edit", "Bash"]
    assert hooks["SubagentStop"][0]["matcher"] == "pr-reviewer"
    assert "loop_limit" not in hooks["Stop"][0]["hooks"][0]


def test_codex_hooks_reject_unmapped_event(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        hooks={"version": 1, "hooks": {"madeUpEvent": [{"command": "x"}]}},
    )
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    with pytest.raises(ModelError, match="no Codex mapping"):
        codex_hooks(plugin)


def test_review_budget_runs_before_native_agent_launch() -> None:
    plugin = load_plugin(REPO_ROOT / "plugins" / "ankyr-review")

    claude = claude_hooks(plugin)
    codex = codex_hooks(plugin)

    assert claude is not None and codex is not None
    for rendered, matcher in ((claude, "Agent|Task"), (codex, "Agent|spawn_agent")):
        hooks = rendered["hooks"]
        assert hooks["PreToolUse"][0]["matcher"] == matcher
        command = hooks["PreToolUse"][0]["hooks"][0]["command"]
        assert command.endswith("review_loop_budget.py")
        assert hooks["SubagentStart"][0]["hooks"][0]["command"] == command


def test_codex_agents_render_toml(tmp_path: Path) -> None:
    plugin_dir = write_plugin(tmp_path, agents=True)
    (plugin_dir / "agents" / "helper.md").write_text(
        "---\nname: helper\ndescription: Helps out\nmodel: inherit\n"
        "background: true\n---\n\nDo the thing.\n",
        encoding="utf-8",
    )
    plugin = load_plugin(plugin_dir)

    rendered = codex_agents(plugin)

    assert list(rendered) == ["agents/demo/helper.toml"]
    data = tomllib.loads(rendered["agents/demo/helper.toml"])
    assert data["name"] == "helper"
    assert data["description"] == "Helps out"
    assert data["developer_instructions"] == "Do the thing.\n"


def test_codex_skill_metadata_only_for_explicit_only_skills(
    tmp_path: Path,
) -> None:
    plugin_dir = write_plugin(tmp_path)
    (plugin_dir / "skills" / "demo-skill" / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: Explicit\n"
        "disable-model-invocation: true\n---\n",
        encoding="utf-8",
    )
    (plugin_dir / "skills" / "quiet-skill").mkdir()
    (plugin_dir / "skills" / "quiet-skill" / "SKILL.md").write_text(
        "---\nname: quiet-skill\ndescription: Implicit\n---\n",
        encoding="utf-8",
    )
    plugin = load_plugin(plugin_dir)

    rendered = codex_skill_metadata(plugin)

    assert rendered == {
        "skills/demo-skill/agents/openai.yaml": (
            "policy:\n  allow_implicit_invocation: false\n"
        )
    }


def test_codex_instructions_only_always_on_rules(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        rules={
            "group/always.mdc": (
                "---\ndescription: Always\nalwaysApply: true\n---\n\n# Always\n"
            ),
            "group/scoped.mdc": (
                "---\ndescription: Scoped\nglobs:\n  - '**/*.ts'\n"
                "alwaysApply: false\n---\n\n# Scoped\n"
            ),
        },
    )
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    rendered = codex_instructions(plugin)

    assert rendered is not None
    assert "# Always" in rendered
    assert "# Scoped" not in rendered
    assert codex_instructions(load_plugin(write_plugin(tmp_path / "bare"))) is None


def test_codex_outputs_wire_manifest_hooks_agents_and_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin_dir = write_plugin(
        tmp_path,
        agents=True,
        hooks={"version": 1, "hooks": {"stop": [{"command": "x"}]}},
    )
    (plugin_dir / "skills" / "demo-skill" / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: Explicit\n"
        "disable-model-invocation: true\n---\n",
        encoding="utf-8",
    )
    write_marketplace(tmp_path)
    monkeypatch.setattr(build_harness, "REPO_ROOT", tmp_path)
    market = load_marketplace(tmp_path)

    outputs = build_harness.build_outputs(market, "1.0.0", "codex")

    assert tmp_path / ".agents" / "plugins" / "marketplace.json" in outputs
    assert plugin_dir / "plugin.json" in outputs
    assert plugin_dir / ".codex-plugin" / "hooks.json" in outputs
    assert plugin_dir / "skills" / "demo-skill" / "agents" / "openai.yaml" in outputs
    assert tmp_path / "dist" / "codex" / "agents" / "demo" / "helper.toml" in outputs
    assert plugin_dir / ".claude-plugin" / "plugin.json" not in outputs


def test_opencode_package_json_shape() -> None:
    plugin = load_plugin(REPO_ROOT / "plugins" / "ankyr-git")

    rendered = opencode_package_json(plugin, "1.2.3")

    assert rendered == {
        "name": "opencode-ankyr-git",
        "version": "1.2.3",
        "type": "module",
        "exports": {".": "./index.ts"},
        "dependencies": {"@opencode/plugin": "latest"},
    }


def test_opencode_entry_registers_agents_skills_and_hooks(
    tmp_path: Path,
) -> None:
    plugin_dir = write_plugin(
        tmp_path,
        agents=True,
        hooks={
            "version": 1,
            "hooks": {
                "beforeShellExecution": [
                    {
                        "command": "bash ./hooks/run-python.sh guard.py",
                        "failClosed": True,
                    }
                ],
                "subagentStart": [{"command": "bash ./hooks/run-python.sh budget.py"}],
            },
        },
    )
    (plugin_dir / "agents" / "helper.md").write_text(
        "---\nname: helper\ndescription: Helps out\n---\n\nDo the thing.\n",
        encoding="utf-8",
    )
    (plugin_dir / "skills" / "demo-skill" / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: Explicit\n"
        "disable-model-invocation: true\n---\n\n# Skill body\n",
        encoding="utf-8",
    )
    plugin = load_plugin(plugin_dir)

    rendered = opencode_entry(plugin)

    assert 'id: "demo"' in rendered
    assert "Plugin.define" in rendered
    assert '"id": "helper"' in rendered
    assert '"description": "Helps out"' in rendered
    assert "Do the thing." in rendered
    assert '"id": "demo-skill"' in rendered
    assert '"explicitOnly": true' in rendered
    assert "# Skill body" in rendered
    assert '"event": "beforeShellExecution"' in rendered
    assert '"script": "guard.py"' in rendered
    assert '"failClosed": true' in rendered
    assert "// - `subagentStart` (budget.py)" in rendered
    assert "__AGENTS__" not in rendered
    assert "__SKILLS__" not in rendered
    assert "__HOOKS__" not in rendered
    assert "__UNWIRED__" not in rendered
    assert "__PLUGIN__" not in rendered


def test_opencode_entry_without_hooks_omits_unwired_note(tmp_path: Path) -> None:
    plugin = load_plugin(write_plugin(tmp_path))

    rendered = opencode_entry(plugin)

    assert "Unwired neutral hook events" not in rendered
    assert "__UNWIRED__" not in rendered
    assert rendered.endswith("\n")


def test_opencode_entry_rejects_non_runner_hook_command(tmp_path: Path) -> None:
    write_plugin(
        tmp_path,
        hooks={
            "version": 1,
            "hooks": {"beforeShellExecution": [{"command": "bash ./hooks/guard.py"}]},
        },
    )
    plugin = load_plugin(tmp_path / "plugins" / "demo")

    with pytest.raises(ModelError, match="run-python"):
        opencode_entry(plugin)


def test_opencode_files_bundles_skills_hooks_and_instructions(
    tmp_path: Path,
) -> None:
    plugin_dir = write_plugin(
        tmp_path,
        hooks={
            "version": 1,
            "hooks": {
                "beforeShellExecution": [
                    {"command": "bash ./hooks/run-python.sh guard.py"}
                ]
            },
        },
        rules={
            "group/always.mdc": (
                "---\ndescription: Always\nalwaysApply: true\n---\n\n# Always\n"
            ),
        },
    )
    (plugin_dir / "hooks" / "run-python.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    (plugin_dir / "hooks" / "guard.py").write_text("# guard\n", encoding="utf-8")
    (plugin_dir / "skills" / "demo-skill" / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: Explicit\n"
        "disable-model-invocation: true\n---\n\n# Skill\n",
        encoding="utf-8",
    )
    (plugin_dir / "skills" / "demo-skill" / "agents").mkdir()
    (plugin_dir / "skills" / "demo-skill" / "agents" / "openai.yaml").write_text(
        "policy:\n  allow_implicit_invocation: false\n", encoding="utf-8"
    )
    plugin = load_plugin(plugin_dir)

    rendered = opencode_files(plugin, "1.2.3")

    assert json.loads(str(rendered["package.json"]))["name"] == "opencode-demo"
    assert "index.ts" in rendered
    assert "# Always" in str(rendered["instructions.md"])
    assert "skills/demo-skill/SKILL.md" in rendered
    assert "skills/demo-skill/agents/openai.yaml" not in rendered
    assert rendered["hooks/run-python.sh"] == plugin_dir / "hooks/run-python.sh"
    assert rendered["hooks/guard.py"] == plugin_dir / "hooks/guard.py"
    assert "hooks/hooks.yaml" not in rendered


def test_opencode_outputs_wire_package_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_plugin(tmp_path)
    write_marketplace(tmp_path)
    monkeypatch.setattr(build_harness, "REPO_ROOT", tmp_path)
    market = load_marketplace(tmp_path)

    outputs = build_harness.build_outputs(market, "1.0.0", "opencode")

    package_root = tmp_path / "dist" / "opencode" / "demo"
    assert package_root / "package.json" in outputs
    assert package_root / "index.ts" in outputs
    assert package_root / "skills" / "demo-skill" / "SKILL.md" in outputs
    assert tmp_path / ".cursor-plugin" / "marketplace.json" not in outputs


def test_opencode_filters_only_workflows_with_unsupported_hook_requirements() -> None:
    plugin = load_plugin(REPO_ROOT / "plugins" / "ankyr-review")

    output = opencode_entry(plugin)

    assert '"id": "ankyr-ci-pr-review-loop"' not in output
    assert '"id": "ankyr-ci-local-review-loop"' in output
    assert '"id": "ankyr-reviewer"' in output
    assert '"ankyr-ci-pr-review-loop": [' in output
    assert 'event.action === "skill"' in output


def test_binary_resources_modes_and_renamed_skill_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = write_plugin(tmp_path)
    write_marketplace(tmp_path)
    monkeypatch.setattr(build_harness, "REPO_ROOT", tmp_path)
    skill = plugin / "skills/demo-skill"
    resource = skill / "asset.bin"
    resource.write_bytes(b"\x00\xff")
    resource.chmod(0o755)
    package = tmp_path / "dist/opencode/demo"

    def render() -> dict[Path, build_harness.Output]:
        return build_harness.build_outputs(
            load_marketplace(tmp_path), "1.0.0", "opencode"
        )

    outputs = render()
    build_harness.write_outputs(outputs)
    installed = package / "skills/demo-skill/asset.bin"
    assert installed.read_bytes() == b"\x00\xff"
    assert installed.stat().st_mode & 0o111
    assert build_harness.write_outputs(outputs) == []
    skill.rename(skill.with_name("renamed"))
    stale = build_harness.stale_outputs(render(), "opencode")
    assert installed in stale
    assert not any(path.is_relative_to(plugin) for path in stale)
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.0.0"\n')
    assert build_harness.main(["--provider", "opencode", "--check"]) == 1
    assert build_harness.main(["--provider", "opencode", "--prune"]) == 0
    assert build_harness.main(["--provider", "opencode", "--check"]) == 0
    assert not installed.exists()
    assert (package / "skills/renamed/asset.bin").read_bytes() == b"\x00\xff"


def test_coverage_accounts_for_every_provider() -> None:
    from harness.coverage import report_coverage

    marketplace = load_marketplace(REPO_ROOT)
    outputs = build_harness.build_outputs(marketplace, "1.0.0", "all")
    report = report_coverage(
        REPO_ROOT, marketplace, "1.0.0", build_harness.PROVIDERS, outputs
    )
    items = report["items"]
    assert isinstance(items, list)
    assert all(
        isinstance(item, dict)
        and set(item["providers"]) == set(build_harness.PROVIDERS)
        for item in items
    )
    review = next(item for item in items if item["id"] == "ankyr-ci-pr-review-loop")
    assert review["providers"]["opencode"]["status"] == "unavailable"
    output = next(path for path in outputs if path.name == "pr-reviewer.toml")
    del outputs[output]
    with pytest.raises(ModelError, match="Codex|codex delivery is missing"):
        report_coverage(
            REPO_ROOT, marketplace, "1.0.0", build_harness.PROVIDERS, outputs
        )


def test_coverage_detects_missing_opencode_registration() -> None:
    from harness.coverage import report_coverage

    marketplace = load_marketplace(REPO_ROOT)
    outputs = build_harness.build_outputs(marketplace, "1.0.0", "opencode")
    path = REPO_ROOT / "dist/opencode/ankyr-web/index.ts"
    assert isinstance(outputs[path], str)
    outputs[path] = outputs[path].replace('"id": "ankyr-react"', '"id": "omitted"')
    with pytest.raises(ModelError, match="incorrect OpenCode skill registration"):
        report_coverage(REPO_ROOT, marketplace, "1.0.0", ("opencode",), outputs)
