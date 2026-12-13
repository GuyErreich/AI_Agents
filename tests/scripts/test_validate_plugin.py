# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Unit tests for validate_plugin packaging gates."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import build_harness
import validate_plugin as vp

validate_plugin = vp


def _minimal_plugin(root: Path) -> Path:
    """Create a tiny fake plugin tree for stray/PEP723 checks."""
    plugin = root / "plugins" / "ankyr-review"
    (plugin / ".cursor-plugin").mkdir(parents=True)
    (plugin / ".cursor-plugin" / "plugin.json").write_text(
        json.dumps(
            {
                "name": "ankyr-review",
                "description": "test",
                "version": "0.0.1",
                "hooks": "./hooks/hooks.json",
            }
        ),
        encoding="utf-8",
    )
    hooks = plugin / "hooks"
    hooks.mkdir()
    (hooks / "hooks.json").write_text(
        json.dumps(
            {
                "version": 1,
                "hooks": {
                    "stop": [
                        {
                            "command": "bash ./hooks/run-python.sh npm_dep_gate.py",
                        }
                    ]
                },
            }
        ),
        encoding="utf-8",
    )
    return plugin


def test_stray_hooks_tests_fails(tmp_path: Path) -> None:
    """Tracked hooks/tests directory is rejected."""
    plugin = _minimal_plugin(tmp_path)
    (plugin / "hooks" / "tests").mkdir()
    errors: list[str] = []
    vp.check_stray_artifacts(plugin, errors)
    assert any("hooks/tests" in e for e in errors)


def test_missing_pep723_on_entrypoint_fails(tmp_path: Path) -> None:
    """Entrypoint without PEP 723 metadata is an error."""
    plugin = _minimal_plugin(tmp_path)
    script = plugin / "hooks" / "npm_dep_gate.py"
    script.write_text("print('hi')\n", encoding="utf-8")
    events = {
        "stop": [{"command": "bash ./hooks/run-python.sh npm_dep_gate.py"}],
    }
    errors: list[str] = []
    vp.check_pep723_scripts(plugin, events, errors)
    assert any("PEP 723" in e for e in errors)


def test_library_module_without_pep723_ok(tmp_path: Path) -> None:
    """Private ``_*.py`` library modules do not require PEP 723."""
    plugin = _minimal_plugin(tmp_path)
    (plugin / "hooks" / "_types.py").write_text("x = 1\n", encoding="utf-8")
    (plugin / "hooks" / "npm_dep_gate.py").write_text(
        '# /// script\n# requires-python = ">=3.12"\n# ///\nprint(1)\n',
        encoding="utf-8",
    )
    events = {
        "stop": [{"command": "bash ./hooks/run-python.sh npm_dep_gate.py"}],
    }
    errors: list[str] = []
    vp.check_pep723_scripts(plugin, events, errors)
    assert errors == []


def test_current_tree_validates() -> None:
    """The committed plugin tree must pass manifest validation."""
    assert vp.main() == 0


def _write_skill(path: Path, *, name: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"---\nname: {name}\ndescription: test skill\n---\n# Test\n",
        encoding="utf-8",
    )
    return path


def test_skill_name_must_match_folder(tmp_path: Path) -> None:
    """Frontmatter name must equal the folder that contains SKILL.md."""
    skill = _write_skill(tmp_path / "commit" / "SKILL.md", name="ci-commit")
    errors: list[str] = []
    validate_plugin.check_skill_identity([skill], errors)
    assert any("ci-commit" in item and "commit" in item for item in errors)


def test_duplicate_skill_folder_names(tmp_path: Path) -> None:
    """Two SKILL.md parents with the same folder name fail validation."""
    first = _write_skill(tmp_path / "a" / "hierarchy" / "SKILL.md", name="hierarchy")
    second = _write_skill(
        tmp_path / "b" / "hierarchy" / "SKILL.md", name="agent-hierarchy"
    )
    errors: list[str] = []
    validate_plugin.check_skill_identity([first, second], errors)
    assert any("duplicate skill folder name 'hierarchy'" in item for item in errors)


def test_matching_unique_skill_names_pass(tmp_path: Path) -> None:
    """Aligned unique names produce no identity errors."""
    python = _write_skill(tmp_path / "python" / "SKILL.md", name="python")
    nodejs = _write_skill(tmp_path / "nodejs" / "SKILL.md", name="nodejs")
    errors: list[str] = []
    validate_plugin.check_skill_identity([python, nodejs], errors)
    assert errors == []


def test_hard_extends_heading_fails(tmp_path: Path) -> None:
    """An Extends heading is a hard cross-skill dependency."""
    skill = tmp_path / "python" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: python\ndescription: test skill\n---\n"
        "# Test\n\n## Extends\n\nPreferred if installed.\n",
        encoding="utf-8",
    )
    errors: list[str] = []
    validate_plugin.check_no_hard_skill_deps([skill], errors)
    assert any("## Extends" in item for item in errors)


def test_hard_skill_load_fails(tmp_path: Path) -> None:
    """Load skills/<name>/SKILL.md first is a hard dependency."""
    skill = tmp_path / "python" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: python\ndescription: test skill\n---\n"
        "# Test\n\n## Foundation\n\n"
        "Load `skills/engineering/SKILL.md` first.\n",
        encoding="utf-8",
    )
    errors: list[str] = []
    validate_plugin.check_no_hard_skill_deps([skill], errors)
    assert any("hard Load" in item for item in errors)


def test_foundation_pointer_passes(tmp_path: Path) -> None:
    """A Foundation resolution pointer is not a hard dependency."""
    skill = tmp_path / "python" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: python\ndescription: test skill\n---\n"
        "# Test\n\n## Foundation\n\n"
        "Resolve standards project-first, then this plugin if installed.\n",
        encoding="utf-8",
    )
    errors: list[str] = []
    validate_plugin.check_no_hard_skill_deps([skill], errors)
    assert errors == []


def test_extends_in_description_fails(tmp_path: Path) -> None:
    """Frontmatter must not say Extends <skill>."""
    skill = tmp_path / "python" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: python\ndescription: Python rules. Extends engineering.\n---\n"
        "# Test\n",
        encoding="utf-8",
    )
    errors: list[str] = []
    validate_plugin.check_no_extends_in_description([skill], errors)
    assert any("Extends " in item for item in errors)


def test_local_skill_claim_fails_when_missing(tmp_path: Path) -> None:
    """this plugin's skills/X fails when X is not a local skill folder."""
    plugin = tmp_path / "plugin"
    local = _write_skill(
        plugin / "skills" / "ankyr-engineering" / "SKILL.md",
        name="ankyr-engineering",
    )
    rule = plugin / "rules" / "gate.mdc"
    rule.parent.mkdir(parents=True)
    rule.write_text(
        "---\ndescription: gate\n---\n"
        "Load this plugin's `skills/ankyr-reviewer/SKILL.md` if installed.\n",
        encoding="utf-8",
    )
    errors: list[str] = []
    validate_plugin.check_local_skill_claims(plugin, [local, rule], errors)
    assert any("ankyr-reviewer" in item and "not in" in item for item in errors)


def test_frontmatter_reads_folded_block_scalar(tmp_path: Path) -> None:
    """A ``description: >-`` block folds to one line, not the literal marker."""
    skill = tmp_path / "designer" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: designer\ndescription: >-\n"
        "  Plans screens the way a designer works: what the person came to\n"
        "  finish, and a literal picture of the result.\n---\n# Test\n",
        encoding="utf-8",
    )

    meta = validate_plugin._frontmatter(skill)

    assert meta["description"] == (
        "Plans screens the way a designer works: what the person came to "
        "finish, and a literal picture of the result."
    )


def test_local_skill_claim_passes_when_present(tmp_path: Path) -> None:
    """this plugin's skills/X is fine when X lives in the same plugin."""
    plugin = tmp_path / "plugin"
    skill = _write_skill(
        plugin / "skills" / "ankyr-reviewer" / "SKILL.md",
        name="ankyr-reviewer",
    )
    rule = plugin / "rules" / "reviewer.mdc"
    rule.parent.mkdir(parents=True)
    rule.write_text(
        "---\ndescription: reviewer\n---\n"
        "Load this plugin's `skills/ankyr-reviewer/SKILL.md` if installed.\n",
        encoding="utf-8",
    )
    errors: list[str] = []
    validate_plugin.check_local_skill_claims(plugin, [skill, rule], errors)
    assert errors == []


def _make_xplugin_tree(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Create core ankyr plus ankyr-git and ankyr-review plugins under tmp_path."""
    core = tmp_path / "plugins" / "ankyr"
    _write_skill(
        core / "skills" / "ankyr-engineering" / "SKILL.md", name="ankyr-engineering"
    )

    git_plugin = tmp_path / "plugins" / "ankyr-git"
    _write_skill(git_plugin / "skills" / "ankyr-ci-pr" / "SKILL.md", name="ankyr-ci-pr")
    _write_skill(
        git_plugin / "skills" / "ankyr-ci-commit" / "SKILL.md",
        name="ankyr-ci-commit",
    )

    review_plugin = tmp_path / "plugins" / "ankyr-review"
    _write_skill(
        review_plugin / "skills" / "ankyr-reviewer" / "SKILL.md",
        name="ankyr-reviewer",
    )
    return core, git_plugin, review_plugin


def test_cross_plugin_allows_own_and_core_and_prose(tmp_path: Path) -> None:
    """Own skills, core ankyr skills, and unbackticked prose/emphasis pass."""
    core, git_plugin, review_plugin = _make_xplugin_tree(tmp_path)
    (git_plugin / "skills" / "ankyr-ci-pr" / "SKILL.md").write_text(
        "---\nname: ankyr-ci-pr\ndescription: pr\n---\n"
        "Follow `ankyr-engineering` and `skills/ankyr-ci-commit/SKILL.md`.\n"
        "Policy prose: never load ankyr-reviewer or *ankyr-reviewer* across plugins.\n",
        encoding="utf-8",
    )
    errors: list[str] = []
    validate_plugin.check_cross_plugin_skill_refs(
        [core, git_plugin, review_plugin],
        errors,
        repo_root=tmp_path,
        baseline={},
    )
    assert errors == []


def test_cross_plugin_rejects_path_and_backtick_refs(tmp_path: Path) -> None:
    """Both skills/<name> paths and backticked <name> from other plugins fail."""
    core, git_plugin, review_plugin = _make_xplugin_tree(tmp_path)
    (git_plugin / "skills" / "ankyr-ci-pr" / "SKILL.md").write_text(
        "---\nname: ankyr-ci-pr\ndescription: pr\n---\n"
        "Load `skills/ankyr-reviewer/SKILL.md` or `ankyr-reviewer`.\n",
        encoding="utf-8",
    )
    (core / "rules").mkdir(parents=True)
    (core / "rules" / "gate.mdc").write_text(
        "---\ndescription: gate\n---\nUse `ankyr-ci-commit`.\n",
        encoding="utf-8",
    )
    errors: list[str] = []
    validate_plugin.check_cross_plugin_skill_refs(
        [core, git_plugin, review_plugin],
        errors,
        repo_root=tmp_path,
        baseline={},
    )
    assert len(errors) == 2
    assert any("ankyr-ci-pr/SKILL.md: 2" in err for err in errors)
    assert any("gate.mdc: 1" in err for err in errors)


def test_cross_plugin_baseline_exact_passes(tmp_path: Path) -> None:
    """Exact baseline count passes when loaded from a baseline JSON file."""
    core, git_plugin, review_plugin = _make_xplugin_tree(tmp_path)
    target = git_plugin / "skills" / "ankyr-ci-pr" / "SKILL.md"
    target.write_text(
        "---\nname: ankyr-ci-pr\ndescription: pr\n---\nUse `ankyr-reviewer`.\n",
        encoding="utf-8",
    )
    baseline_path = tmp_path / "baseline.json"
    baseline_path.write_text(
        json.dumps({"plugins/ankyr-git/skills/ankyr-ci-pr/SKILL.md": 1}),
        encoding="utf-8",
    )
    errors: list[str] = []
    validate_plugin.check_cross_plugin_skill_refs(
        [core, git_plugin, review_plugin],
        errors,
        repo_root=tmp_path,
        baseline_path=baseline_path,
    )
    assert errors == []


def test_cross_plugin_baseline_exceeded_fails(tmp_path: Path) -> None:
    """Adding a cross-plugin reference past baseline fails."""
    core, git_plugin, review_plugin = _make_xplugin_tree(tmp_path)
    target = git_plugin / "skills" / "ankyr-ci-pr" / "SKILL.md"
    target.write_text(
        "---\nname: ankyr-ci-pr\ndescription: pr\n---\n"
        "Use `ankyr-reviewer` and `skills/ankyr-reviewer/SKILL.md`.\n",
        encoding="utf-8",
    )
    errors: list[str] = []
    validate_plugin.check_cross_plugin_skill_refs(
        [core, git_plugin, review_plugin],
        errors,
        repo_root=tmp_path,
        baseline={"plugins/ankyr-git/skills/ankyr-ci-pr/SKILL.md": 1},
    )
    assert any("exceeds baseline 1" in err for err in errors)


def test_cross_plugin_ratchet_requires_shrinking_baseline(tmp_path: Path) -> None:
    """Dropping below baseline or deleting a baselined file asks to shrink baseline."""
    core, git_plugin, review_plugin = _make_xplugin_tree(tmp_path)
    errors: list[str] = []
    validate_plugin.check_cross_plugin_skill_refs(
        [core, git_plugin, review_plugin],
        errors,
        repo_root=tmp_path,
        baseline={
            "plugins/ankyr-git/skills/ankyr-ci-pr/SKILL.md": 1,
            "plugins/ankyr-git/skills/ankyr-deleted/SKILL.md": 2,
        },
    )
    assert len(errors) == 2
    assert all("shrink the baseline" in err for err in errors)


def test_cross_plugin_invalid_baseline_reports_error(tmp_path: Path) -> None:
    """Missing or malformed baseline JSON reports a clear error."""
    core, git_plugin, review_plugin = _make_xplugin_tree(tmp_path)
    missing = tmp_path / "missing.json"
    errors: list[str] = []
    validate_plugin.check_cross_plugin_skill_refs(
        [core, git_plugin, review_plugin],
        errors,
        repo_root=tmp_path,
        baseline_path=missing,
    )
    assert any("missing" in err for err in errors)

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"a.md": 0}), encoding="utf-8")
    errors2: list[str] = []
    validate_plugin.check_cross_plugin_skill_refs(
        [core, git_plugin, review_plugin],
        errors2,
        repo_root=tmp_path,
        baseline_path=bad,
    )
    assert any("positive integer" in err for err in errors2)


def test_generated_tree_has_no_drift() -> None:
    """Committed manifests and Claude rules match the neutral tree."""
    errors: list[str] = []
    validate_plugin.check_generated_drift(errors)
    assert errors == []


def test_generated_drift_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stale generated file becomes a validation error."""
    stale = tmp_path / "stale.json"
    monkeypatch.setattr(build_harness, "check_outputs", lambda outputs: [stale])
    errors: list[str] = []
    validate_plugin.check_generated_drift(errors)
    assert any("generated file is stale" in err for err in errors)
    assert any(str(stale) in err for err in errors)


def test_claude_manifest_reports_missing_agent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = tmp_path / "plugins" / "demo"
    (plugin / ".claude-plugin").mkdir(parents=True)
    (plugin / ".claude-plugin" / "plugin.json").write_text(
        json.dumps(
            {
                "name": "demo",
                "version": "1.0.0",
                "agents": ["./claude-agents/missing.md"],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(validate_plugin, "_pyproject_version", lambda: "1.0.0")

    errors: list[str] = []
    validate_plugin.check_claude_manifest(plugin, errors)

    assert any("agent path not found" in err for err in errors)


def test_claude_marketplace_requires_existing_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".claude-plugin").mkdir()
    (tmp_path / ".claude-plugin" / "marketplace.json").write_text(
        json.dumps(
            {
                "name": "demo",
                "owner": {"name": "Tester"},
                "plugins": [
                    {"name": "here", "source": "./plugins/here"},
                    {"name": "gone", "source": "./plugins/gone"},
                ],
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "plugins" / "here").mkdir(parents=True)
    monkeypatch.setattr(validate_plugin, "REPO_ROOT", tmp_path)

    errors: list[str] = []
    validate_plugin.check_claude_marketplace(errors)

    assert len(errors) == 1
    assert "source not found: ./plugins/gone" in errors[0]


def test_codex_manifest_reports_missing_hooks_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = tmp_path / "plugins" / "demo"
    plugin.mkdir(parents=True)
    (plugin / "plugin.json").write_text(
        json.dumps(
            {
                "name": "demo",
                "version": "1.0.0",
                "extensions": {"com.openai": {"hooks": "./.codex-plugin/hooks.json"}},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(validate_plugin, "_pyproject_version", lambda: "1.0.0")

    errors: list[str] = []
    validate_plugin.check_codex_manifest(plugin, errors)

    assert any("hooks path not found" in err for err in errors)


def test_codex_marketplace_requires_existing_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    marketplace = tmp_path / ".agents" / "plugins" / "marketplace.json"
    marketplace.parent.mkdir(parents=True)
    marketplace.write_text(
        json.dumps(
            {
                "name": "demo",
                "plugins": [
                    {
                        "name": "here",
                        "source": {"source": "local", "path": "./plugins/here"},
                        "policy": {"installation": "AVAILABLE"},
                    },
                    {
                        "name": "gone",
                        "source": {"source": "local", "path": "./plugins/gone"},
                        "policy": {"installation": "AVAILABLE"},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "plugins" / "here").mkdir(parents=True)
    monkeypatch.setattr(validate_plugin, "REPO_ROOT", tmp_path)

    errors: list[str] = []
    validate_plugin.check_codex_marketplace(errors)

    assert len(errors) == 1
    assert "source.path not found: ./plugins/gone" in errors[0]


def _write_opencode_package(
    tmp_path: Path,
    *,
    name: str = "opencode-demo",
    version: str = "1.0.0",
    exports: object = {".": "./index.ts"},
    with_index: bool = True,
    with_hooks: bool = False,
) -> Path:
    package_dir = tmp_path / "dist" / "opencode" / "demo"
    package_dir.mkdir(parents=True)
    (package_dir / "package.json").write_text(
        json.dumps({"name": name, "version": version, "exports": exports}),
        encoding="utf-8",
    )
    if with_index:
        (package_dir / "index.ts").write_text(
            "export default Plugin.define({})\n", encoding="utf-8"
        )
    if with_hooks:
        (package_dir / "hooks").mkdir()
        (package_dir / "hooks" / "run-python.sh").write_text(
            "#!/bin/sh\n", encoding="utf-8"
        )
    return tmp_path / "plugins" / "demo"


def test_opencode_package_accepts_generated_shape(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = _write_opencode_package(tmp_path)
    plugin.mkdir(parents=True)
    monkeypatch.setattr(validate_plugin, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(validate_plugin, "_pyproject_version", lambda: "1.0.0")

    errors: list[str] = []
    validate_plugin.check_opencode_package(plugin, errors)

    assert errors == []


def test_opencode_package_reports_wrong_name_and_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = _write_opencode_package(tmp_path, name="demo", version="0.0.1")
    plugin.mkdir(parents=True)
    monkeypatch.setattr(validate_plugin, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(validate_plugin, "_pyproject_version", lambda: "1.0.0")

    errors: list[str] = []
    validate_plugin.check_opencode_package(plugin, errors)

    assert any("name must be opencode-demo" in err for err in errors)
    assert any("version must be 1.0.0" in err for err in errors)


def test_opencode_package_reports_missing_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = _write_opencode_package(tmp_path, with_index=False)
    plugin.mkdir(parents=True)
    monkeypatch.setattr(validate_plugin, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(validate_plugin, "_pyproject_version", lambda: "1.0.0")

    errors: list[str] = []
    validate_plugin.check_opencode_package(plugin, errors)

    assert any("generated entry point missing" in err for err in errors)


def test_opencode_package_reports_bad_exports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = _write_opencode_package(tmp_path, exports={".": "./main.ts"})
    plugin.mkdir(parents=True)
    monkeypatch.setattr(validate_plugin, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(validate_plugin, "_pyproject_version", lambda: "1.0.0")

    errors: list[str] = []
    validate_plugin.check_opencode_package(plugin, errors)

    assert any("exports['.'] must be ./index.ts" in err for err in errors)


def test_opencode_package_reports_missing_hook_runner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = _write_opencode_package(tmp_path)
    (plugin / "hooks").mkdir(parents=True)
    (plugin / "hooks" / "hooks.yaml").write_text("version: 1\n", encoding="utf-8")
    monkeypatch.setattr(validate_plugin, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(validate_plugin, "_pyproject_version", lambda: "1.0.0")

    errors: list[str] = []
    validate_plugin.check_opencode_package(plugin, errors)

    assert any("bundled hook runner missing" in err for err in errors)
