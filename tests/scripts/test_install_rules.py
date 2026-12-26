# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Tests for the Claude rules installer."""

from __future__ import annotations

from pathlib import Path

import pytest

import install_rules
from harness.model import ModelError


def make_rule(root: Path, plugin: str, topic: str, body: str) -> install_rules.RuleFile:
    source = root / "dist" / "claude" / "rules" / plugin / topic
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(body, encoding="utf-8")
    return install_rules.RuleFile(
        rel=source.relative_to(root / "dist" / "claude" / "rules").as_posix(),
        source=source,
        plugin=plugin,
    )


def test_install_copies_rules_and_manifest(tmp_path: Path) -> None:
    rule = make_rule(tmp_path, "demo", "ankyr/core/floor.md", "# Floor\n")
    dest = tmp_path / "rules"

    state, backup, dropped = install_rules.install(
        dest,
        [rule],
        root=tmp_path,
        version="1.0.0",
        scope="project",
        plugins=("demo",),
    )

    assert backup is None
    assert dropped == []
    assert (dest / rule.rel).read_text(encoding="utf-8") == "# Floor\n"
    assert install_rules.check(dest, [rule]) == []
    manifest = install_rules._read_manifest(dest / install_rules.MANIFEST_NAME)
    assert manifest is not None
    assert manifest.plugins == ("demo",)
    assert manifest.version == "1.0.0"


def test_install_refuses_unowned_rule(tmp_path: Path) -> None:
    rule = make_rule(tmp_path, "demo", "ankyr/core/floor.md", "# Floor\n")
    dest = tmp_path / "rules"
    target = dest / rule.rel
    target.parent.mkdir(parents=True)
    target.write_text("mine\n", encoding="utf-8")

    with pytest.raises(ModelError, match="refusing to overwrite"):
        install_rules.install(
            dest,
            [rule],
            root=tmp_path,
            version="1.0.0",
            scope="project",
            plugins=("demo",),
        )

    assert target.read_text(encoding="utf-8") == "mine\n"


def test_force_replaces_unowned_rule(tmp_path: Path) -> None:
    rule = make_rule(tmp_path, "demo", "ankyr/core/floor.md", "# Floor\n")
    dest = tmp_path / "rules"
    target = dest / rule.rel
    target.parent.mkdir(parents=True)
    target.write_text("mine\n", encoding="utf-8")

    install_rules.install(
        dest,
        [rule],
        root=tmp_path,
        version="1.0.0",
        scope="project",
        plugins=("demo",),
        force=True,
    )

    assert target.read_text(encoding="utf-8") == "# Floor\n"


def test_update_drops_deselected_rule_and_backs_up(tmp_path: Path) -> None:
    keep = make_rule(tmp_path, "demo", "ankyr/core/floor.md", "# Floor\n")
    drop = make_rule(tmp_path, "demo", "ankyr/core/other.md", "# Other\n")
    dest = tmp_path / "rules"
    install_rules.install(
        dest,
        [keep, drop],
        root=tmp_path,
        version="1.0.0",
        scope="project",
        plugins=("demo",),
    )

    state, backup, dropped = install_rules.install(
        dest,
        [keep],
        root=tmp_path,
        version="1.1.0",
        scope="project",
        plugins=("demo",),
    )

    assert dropped == [drop.rel]
    assert not (dest / drop.rel).exists()
    assert backup is not None
    assert (backup / drop.rel).is_file()
    assert state.version == "1.1.0"


def test_remove_deletes_only_owned_rules(tmp_path: Path) -> None:
    rule = make_rule(tmp_path, "demo", "ankyr/core/floor.md", "# Floor\n")
    dest = tmp_path / "rules"
    install_rules.install(
        dest,
        [rule],
        root=tmp_path,
        version="1.0.0",
        scope="project",
        plugins=("demo",),
    )
    personal = dest / "personal.md"
    personal.write_text("mine\n", encoding="utf-8")

    removed = install_rules.remove(dest)

    assert removed == [str(dest / rule.rel)]
    assert not (dest / rule.rel).exists()
    assert personal.is_file()
    assert not (dest / install_rules.MANIFEST_NAME).exists()


def test_restore_returns_previous_release(tmp_path: Path) -> None:
    rule = make_rule(tmp_path, "demo", "ankyr/core/floor.md", "v1\n")
    dest = tmp_path / "rules"
    install_rules.install(
        dest,
        [rule],
        root=tmp_path,
        version="1.0.0",
        scope="project",
        plugins=("demo",),
    )

    rule.source.write_text("v2\n", encoding="utf-8")
    install_rules.install(
        dest,
        [rule],
        root=tmp_path,
        version="1.1.0",
        scope="project",
        plugins=("demo",),
    )
    assert (dest / rule.rel).read_text(encoding="utf-8") == "v2\n"

    name, restored = install_rules.restore(dest)

    assert restored
    assert name.startswith("1.1.0-")
    assert (dest / rule.rel).read_text(encoding="utf-8") == "v1\n"


def test_check_reports_a_hand_edit(tmp_path: Path) -> None:
    rule = make_rule(tmp_path, "demo", "ankyr/core/floor.md", "# Floor\n")
    dest = tmp_path / "rules"
    install_rules.install(
        dest,
        [rule],
        root=tmp_path,
        version="1.0.0",
        scope="project",
        plugins=("demo",),
    )

    (dest / rule.rel).write_text("edited\n", encoding="utf-8")

    problems = install_rules.check(dest, [rule])

    assert any("differs from source" in problem for problem in problems)


def test_rules_root_uses_claude_scope_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    assert install_rules.rules_root("user") == home / ".claude" / "rules"
    assert (
        install_rules.rules_root("project", tmp_path)
        == (tmp_path / ".claude" / "rules").resolve()
    )
    with pytest.raises(ModelError, match="scope must be"):
        install_rules.rules_root("global")


def test_collect_rules_filters_plugins_and_rejects_unknown() -> None:
    rules = install_rules.collect_rules(("ankyr",))

    assert rules
    assert {rule.plugin for rule in rules} == {"ankyr"}
    assert all(rule.rel.endswith(".md") for rule in rules)
    with pytest.raises(ModelError, match="unknown plugin"):
        install_rules.collect_rules(("nope",))


def test_real_repo_generated_rules_cover_every_rule() -> None:
    rules = install_rules.collect_rules()
    plugins = Path(__file__).resolve().parents[2] / "plugins"
    expected = {
        f"{path.parent.name}/{rule.relative_to(path).with_suffix('.md').as_posix()}"
        for path in plugins.glob("*/rules")
        for rule in path.rglob("*.mdc")
    }
    assert "ankyr-character/ankyr/characters/character-form.md" in expected
    assert "ankyr-animation/ankyr/games/animation.md" in expected
    assert sorted(rule.rel for rule in rules) == sorted(expected)
    for rule in rules:
        text = rule.source.read_text(encoding="utf-8")
        assert text.endswith("\n")


def test_restore_drops_rules_added_after_the_backup(tmp_path: Path) -> None:
    first = make_rule(tmp_path, "demo", "ankyr/core/floor.md", "v1\n")
    dest = tmp_path / "rules"
    install_rules.install(
        dest,
        [first],
        root=tmp_path,
        version="1.0.0",
        scope="project",
        plugins=("demo",),
    )
    later = make_rule(tmp_path, "demo", "ankyr/core/later.md", "later\n")
    install_rules.install(
        dest,
        [first, later],
        root=tmp_path,
        version="1.1.0",
        scope="project",
        plugins=("demo",),
    )

    install_rules.restore(dest)

    assert not (dest / later.rel).exists()
    assert (dest / first.rel).is_file()
