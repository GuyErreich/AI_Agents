# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Tests for the skills-only installer."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml

import install_skills
from harness.model import ModelError, load_marketplace

REPO_ROOT = Path(__file__).resolve().parents[2]


def write_plugin(root: Path, name: str, skills: dict[str, str]) -> Path:
    plugin = root / "plugins" / name
    shutil.rmtree(plugin, ignore_errors=True)
    plugin.mkdir(parents=True)
    (plugin / "plugin.yaml").write_text(
        yaml.safe_dump(
            {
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
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    for skill_id, body in skills.items():
        directory = plugin / "skills" / skill_id
        (directory / "references").mkdir(parents=True)
        (directory / "SKILL.md").write_text(
            f"---\nname: {skill_id}\ndescription: demo\n---\n\n{body}\n",
            encoding="utf-8",
        )
        (directory / "references" / "notes.md").write_text(
            f"notes for {skill_id}\n", encoding="utf-8"
        )
    return plugin


def write_marketplace(root: Path) -> None:
    (root / "marketplace.yaml").write_text(
        "name: demo\nowner:\n  name: Tester\ndescription: Demo\npluginRoot: plugins\n",
        encoding="utf-8",
    )


def write_repo(root: Path, version: str, skills: dict[str, str]) -> None:
    write_plugin(root, "demo", skills)
    write_marketplace(root)
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "demo"\nversion = "{version}"\n', encoding="utf-8"
    )


def skills_for(root: Path) -> list[install_skills.Skill]:
    return install_skills.collect_skills(load_marketplace(root), None)


def install_repo(root: Path, dest: Path, *, force: bool = False) -> tuple:
    market = load_marketplace(root)
    return install_skills.install(
        root,
        dest,
        skills_for(root),
        version=install_skills.project_version(root),
        target="agents",
        scope="project",
        plugins=tuple(plugin.name for plugin in market.plugins),
        force=force,
    )


def test_install_copies_skill_resources_and_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "repo"
    write_repo(repo, "1.0.0", {"demo-skill": "body"})
    dest = tmp_path / "dest"

    state, backup, dropped = install_repo(repo, dest)

    assert backup is None
    assert dropped == []
    assert state.skills == {"demo-skill": "plugins/demo/skills/demo-skill"}
    assert (dest / "demo-skill" / "SKILL.md").is_file()
    assert (dest / "demo-skill" / "references" / "notes.md").is_file()
    manifest = install_skills._read_manifest(dest / install_skills.MANIFEST_NAME)
    assert manifest is not None
    assert manifest.version == "1.0.0"
    assert install_skills.check(dest, skills_for(repo)) == []


def test_install_refuses_unowned_skill(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    write_repo(repo, "1.0.0", {"demo-skill": "body"})
    dest = tmp_path / "dest"
    (dest / "demo-skill").mkdir(parents=True)
    (dest / "demo-skill" / "SKILL.md").write_text("mine\n", encoding="utf-8")

    with pytest.raises(ModelError, match="refusing to overwrite"):
        install_repo(repo, dest)

    assert (dest / "demo-skill" / "SKILL.md").read_text(encoding="utf-8") == "mine\n"


def test_force_replaces_unowned_skill(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    write_repo(repo, "1.0.0", {"demo-skill": "body"})
    dest = tmp_path / "dest"
    (dest / "demo-skill").mkdir(parents=True)
    (dest / "demo-skill" / "SKILL.md").write_text("mine\n", encoding="utf-8")

    install_repo(repo, dest, force=True)

    assert "body" in (dest / "demo-skill" / "SKILL.md").read_text(encoding="utf-8")


def test_check_reports_changed_and_missing_files(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    write_repo(repo, "1.0.0", {"demo-skill": "body"})
    dest = tmp_path / "dest"
    install_repo(repo, dest)

    (dest / "demo-skill" / "references" / "notes.md").unlink()
    (dest / "demo-skill" / "SKILL.md").write_text("hand edit\n", encoding="utf-8")

    problems = install_skills.check(dest, skills_for(repo))

    assert any("missing" in problem for problem in problems)
    assert any("differs from source" in problem for problem in problems)


def test_update_drops_deselected_skill_and_backs_up(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    write_repo(repo, "1.0.0", {"one": "a", "two": "b"})
    dest = tmp_path / "dest"
    install_repo(repo, dest)

    write_repo(repo, "1.1.0", {"one": "a2"})
    state, backup, dropped = install_repo(repo, dest)

    assert dropped == ["two"]
    assert not (dest / "two").exists()
    assert backup is not None and (backup / "two" / "SKILL.md").is_file()
    assert state.version == "1.1.0"


def test_restore_returns_previous_release(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    write_repo(repo, "1.0.0", {"one": "v1"})
    dest = tmp_path / "dest"
    install_repo(repo, dest)

    write_repo(repo, "1.1.0", {"one": "v2"})
    install_repo(repo, dest)
    assert "v2" in (dest / "one" / "SKILL.md").read_text(encoding="utf-8")

    name, restored = install_skills.restore(dest)

    assert restored
    assert name.startswith("1.1.0-")
    assert "v1" in (dest / "one" / "SKILL.md").read_text(encoding="utf-8")


def test_remove_deletes_only_owned_skills(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    write_repo(repo, "1.0.0", {"one": "a"})
    dest = tmp_path / "dest"
    install_repo(repo, dest)
    (dest / "personal").mkdir()

    removed = install_skills.remove(dest)

    assert removed == [str(dest / "one")]
    assert not (dest / "one").exists()
    assert (dest / "personal").is_dir()
    assert not (dest / install_skills.MANIFEST_NAME).exists()


def test_duplicate_skill_id_is_rejected(tmp_path: Path) -> None:
    write_plugin(tmp_path, "alpha", {"same": "a"})
    write_plugin(tmp_path, "beta", {"same": "b"})
    write_marketplace(tmp_path)

    with pytest.raises(ModelError, match="duplicate skill id"):
        skills_for(tmp_path)


def test_unknown_plugin_is_rejected(tmp_path: Path) -> None:
    write_repo(tmp_path, "1.0.0", {"one": "a"})

    with pytest.raises(ModelError, match="unknown plugin"):
        install_skills.collect_skills(load_marketplace(tmp_path), ("nope",))


def test_target_root_uses_native_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    assert install_skills.target_root("claude", "user") == home / ".claude" / "skills"
    assert install_skills.target_root("agents", "user") == home / ".agents" / "skills"
    assert install_skills.target_root("cursor", "user") == home / ".cursor" / "skills"
    assert install_skills.target_root("opencode", "user") == (
        home / ".config" / "opencode" / "skills"
    )
    assert install_skills.target_root("claude", "project", tmp_path) == (
        tmp_path / ".claude" / "skills"
    )
    assert install_skills.target_root("opencode", "project", tmp_path) == (
        tmp_path / ".opencode" / "skills"
    )


def test_target_root_honors_xdg_config_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    config = tmp_path / "config"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))

    assert install_skills.target_root("opencode", "user") == (
        config / "opencode" / "skills"
    )
    assert install_skills.target_root("claude", "user") == home / ".claude" / "skills"


def test_real_repo_skills_have_unique_ids() -> None:
    """The shipped catalog must not collide on a skill ID."""
    skills = skills_for(REPO_ROOT)
    ids = [skill.skill_id for skill in skills]
    assert len(ids) == len(set(ids))
    expected = {
        path.parent.name for path in REPO_ROOT.glob("plugins/*/skills/*/SKILL.md")
    }
    assert set(ids) == expected
    assert {
        "ankyr-animation",
        "ankyr-character-study",
        "ankyr-character-sculpt",
        "ankyr-character-review",
    } <= expected


def test_collect_skills_by_id(tmp_path: Path) -> None:
    write_repo(tmp_path, "1.0.0", {"one": "a", "two": "b"})
    market = load_marketplace(tmp_path)

    selected = install_skills.collect_skills(market, None, ("two",))

    assert [skill.skill_id for skill in selected] == ["two"]
    with pytest.raises(ModelError, match="unknown skill"):
        install_skills.collect_skills(market, None, ("nope",))


def test_cli_accepts_a_single_skill(tmp_path: Path) -> None:
    """``--skill`` alone is a valid selection."""
    dest = tmp_path / "skills"

    assert install_skills.main(["--skill", "ankyr-react", "--dest", str(dest)]) == 0

    assert (dest / "ankyr-react" / "SKILL.md").is_file()
    assert (
        install_skills.main(["--skill", "ankyr-react", "--dest", str(dest), "--check"])
        == 0
    )


def test_restore_removes_skills_added_after_the_backup(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    write_repo(repo, "1.0.0", {"one": "v1"})
    dest = tmp_path / "dest"
    install_repo(repo, dest)

    write_repo(repo, "1.1.0", {"one": "v2", "two": "new"})
    install_repo(repo, dest)

    install_skills.restore(dest)

    assert (dest / "one" / "SKILL.md").is_file()
    assert not (dest / "two").exists()


def test_update_refreshes_resources_and_keeps_recorded_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "source"
    dest = tmp_path / "installed"
    write_repo(repo, "1.0.0", {"one": "Skill body.", "two": "Unselected."})
    monkeypatch.setattr(install_skills, "REPO_ROOT", repo)
    args = ["--dest", str(dest)]
    assert install_skills.main([*args, "--skill", "one"]) == 0

    write_repo(repo, "1.1.0", {"one": "Skill body.", "two": "Unselected."})
    reference = repo / "plugins/demo/skills/one/references/notes.md"
    reference.write_text("Updated reference.\n", encoding="utf-8")
    assert install_skills.main([*args, "--check"]) == 1
    assert install_skills.main([*args, "--update"]) == 0
    assert install_skills.main([*args, "--check"]) == 0
    assert (dest / "one/references/notes.md").read_text() == "Updated reference.\n"
    assert not (dest / "two").exists()
    assert install_skills.main([*args, "--restore"]) == 0
    assert (dest / "one/references/notes.md").read_text() == "notes for one\n"
    assert not (dest / "two").exists()


def test_update_and_restore_preserve_script_executable_bits(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    dest = tmp_path / "installed"
    write_repo(repo, "1.0.0", {"one": "Skill body."})
    script = repo / "plugins/demo/skills/one/scripts/run.sh"
    script.parent.mkdir()
    script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    script.chmod(0o644)
    install_repo(repo, dest)

    script.chmod(0o755)
    assert install_skills.check(dest, skills_for(repo))
    install_repo(repo, dest)

    installed = dest / "one/scripts/run.sh"
    assert installed.stat().st_mode & 0o111 == 0o111
    assert install_skills.check(dest, skills_for(repo)) == []
    install_skills.restore(dest)
    assert installed.stat().st_mode & 0o111 == 0


def test_partial_activation_restores_previous_skill_files_and_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "repo"
    dest = tmp_path / "installed"
    write_repo(repo, "1.0.0", {"one": "original one", "two": "original two"})
    install_repo(repo, dest)
    manifest = dest / install_skills.MANIFEST_NAME
    previous = manifest.read_bytes()
    write_repo(repo, "1.1.0", {"one": "updated one", "two": "updated two"})

    real_rename = Path.rename

    def fail_second_publish(path: Path, target: Path) -> Path:
        if path.parent.name.startswith(".ankyr-stage-") and target == dest / "two":
            raise OSError("publish failed")
        return real_rename(path, target)

    monkeypatch.setattr(Path, "rename", fail_second_publish)
    with pytest.raises(OSError, match="publish failed"):
        install_repo(repo, dest)
    assert "original one" in (dest / "one/SKILL.md").read_text()
    assert "original two" in (dest / "two/SKILL.md").read_text()
    assert manifest.read_bytes() == previous
    assert not list(dest.glob(".ankyr-stage-*"))


def test_multi_agent_preview_and_install_share_native_roots(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = tmp_path / "consumer"
    project.mkdir()
    args = [
        "--skill",
        "ankyr-react",
        "--scope",
        "project",
        "--project",
        str(project),
        "--target",
        "codex",
        "--target",
        "cursor",
        "--target",
        "opencode",
        "--target",
        "claude",
    ]
    assert install_skills.main([*args, "--dry-run"]) == 0
    preview = capsys.readouterr().out
    assert "Codex, Cursor, OpenCode" in preview
    assert not list(project.iterdir())

    assert install_skills.main(args) == 0
    assert (project / ".agents/skills/ankyr-react/SKILL.md").is_file()
    assert (project / ".claude/skills/ankyr-react/SKILL.md").is_file()
    assert not (project / ".cursor").exists()
    assert not (project / ".opencode").exists()


def test_later_target_conflict_leaves_earlier_target_unmodified(
    tmp_path: Path,
) -> None:
    existing = tmp_path / ".agents/skills/ankyr-react"
    existing.mkdir(parents=True)
    (existing / "SKILL.md").write_text("user content", encoding="utf-8")
    assert (
        install_skills.main(
            [
                "--skill",
                "ankyr-react",
                "--scope",
                "project",
                "--project",
                str(tmp_path),
                "--target",
                "claude",
                "--target",
                "codex",
            ]
        )
        == 1
    )
    assert not (tmp_path / ".claude").exists()
    assert (existing / "SKILL.md").read_text(encoding="utf-8") == "user content"


def test_opencode_selection_rejects_pr_loop_before_writing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        install_skills.main(
            [
                "--skill",
                "ankyr-ci-pr-review-loop",
                "--scope",
                "project",
                "--project",
                str(tmp_path),
                "--target",
                "codex",
                "--target",
                "opencode",
            ]
        )
        == 1
    )
    assert "subagentStart, subagentStop" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


def test_project_install_refuses_existing_user_skill_for_same_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home = tmp_path / "home"
    project = tmp_path / "project"
    project.mkdir()
    existing = home / ".cursor/skills/ankyr-react/SKILL.md"
    existing.parent.mkdir(parents=True)
    existing.write_text("user skill", encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    result = install_skills.main(
        [
            "--skill",
            "ankyr-react",
            "--scope",
            "project",
            "--project",
            str(project),
            "--target",
            "codex",
            "--target",
            "cursor",
        ]
    )

    assert result == 1
    assert str(existing) in capsys.readouterr().err
    assert list(project.iterdir()) == []
    assert existing.read_text(encoding="utf-8") == "user skill"
