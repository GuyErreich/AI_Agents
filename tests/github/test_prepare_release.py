# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Verify release preparation guards and the exported candidate artifact."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

import prepare_release as preparation


@pytest.mark.parametrize(
    ("tag", "branch", "expected"),
    [
        ("1.2.3-dev", "staging", ("dev", "1.2.3-rc")),
        ("1.2.3-rc", "main", ("staging", "1.2.3")),
    ],
)
def test_destination_maps_tags_to_channels(
    tag: str, branch: str, expected: tuple[str, str]
) -> None:
    assert preparation._destination(tag, branch) == expected


@pytest.mark.parametrize(
    ("tag", "branch"),
    [
        ("1.2.3-rc", "staging"),
        ("1.2.3", "main"),
        ("1.2.3-dev", "main"),
        ("1.2.3-rc4", "main"),
    ],
)
def test_destination_rejects_tags_from_other_channels(tag: str, branch: str) -> None:
    with pytest.raises(ValueError, match="requires a"):
        preparation._destination(tag, branch)


def test_set_version_updates_project_and_changelog(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "ankyr"\nversion = "1.2.3-dev"\n\n[tool.x]\na = 1\n',
        encoding="utf-8",
    )
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [1.2.3-dev]\n\n## [1.2.2-rc]\n", encoding="utf-8"
    )

    preparation._set_version(tmp_path, "1.2.3-dev", "1.2.3-rc")

    assert (tmp_path / "pyproject.toml").read_text(encoding="utf-8") == (
        '[project]\nname = "ankyr"\nversion = "1.2.3-rc"\n\n[tool.x]\na = 1\n'
    )
    assert "## [1.2.3-rc]" in (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8")


def test_set_version_rejects_missing_project_section(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('name = "ankyr"\n', encoding="utf-8")

    with pytest.raises(ValueError, match="Missing"):
        preparation._set_version(tmp_path, "1.2.3-dev", "1.2.3-rc")


def test_set_version_requires_the_source_version(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nversion = "9.9.9"\n', encoding="utf-8"
    )

    with pytest.raises(ValueError, match="source tag"):
        preparation._set_version(tmp_path, "1.2.3-dev", "1.2.3-rc")


def _git(*args: str, cwd: Path) -> str:
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


@pytest.fixture
def release_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Build a repository with a source tag and a destination branch tip."""
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Fixture")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "fixture@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Fixture")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "fixture@example.invalid")
    root = tmp_path / "repo"
    root.mkdir()
    _git("init", "-q", cwd=root)
    (root / "pyproject.toml").write_text(
        '[project]\nname = "ankyr"\nversion = "1.2.2-rc"\n', encoding="utf-8"
    )
    _git("add", "-A", cwd=root)
    _git("commit", "-qm", "base", cwd=root)
    base = _git("rev-parse", "HEAD", cwd=root)
    _git("update-ref", "refs/remotes/origin/staging", base, cwd=root)
    (root / "pyproject.toml").write_text(
        '[project]\nname = "ankyr"\nversion = "1.2.3-dev"\n', encoding="utf-8"
    )
    (root / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [1.2.3-dev]\n", encoding="utf-8"
    )
    (root / "ankyr").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (root / "ankyr").chmod(0o755)
    _git("add", "-A", cwd=root)
    _git("commit", "-qm", "source", cwd=root)
    source = _git("rev-parse", "HEAD", cwd=root)
    _git("update-ref", "refs/remotes/origin/dev", source, cwd=root)
    _git("tag", "1.2.3-dev", cwd=root)

    binaries = tmp_path / "bin"
    binaries.mkdir()
    for name in ("uv",):
        binary = binaries / name
        binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        binary.chmod(0o755)
    monkeypatch.setenv("PATH", f"{binaries}:{Path('/usr/bin')}:{Path('/bin')}")
    return root


def test_prepare_exports_the_validated_tree(
    release_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    smoke: list[tuple[Path, str]] = []
    monkeypatch.setattr(
        preparation,
        "_smoke",
        lambda root, candidate: smoke.append((root, candidate)),
    )

    out = tmp_path / "artifact"
    preparation.prepare(release_repo, "1.2.3-dev", "staging", out)

    manifest = json.loads((out / "candidate.json").read_text(encoding="utf-8"))
    assert manifest["version"] == "1.2.3-rc"
    assert manifest["source_tag"] == "1.2.3-dev"
    assert manifest["branch"] == "staging"
    assert manifest["source"] == _git(
        "rev-parse", "refs/tags/1.2.3-dev^{commit}", cwd=release_repo
    )
    assert manifest["tree"]
    assert smoke == [(release_repo, manifest["tree"])]
    patch = (out / "candidate.patch").read_text(encoding="utf-8")
    assert '-version = "1.2.3-dev"' in patch
    assert '+version = "1.2.3-rc"' in patch
    assert "## [1.2.3-rc]" in (release_repo / "CHANGELOG.md").read_text(
        encoding="utf-8"
    )
    lock = (release_repo / ".semver.lock").read_text(encoding="utf-8")
    assert "version: 1.2.3-rc" in lock


def test_prepare_refuses_an_artifact_inside_the_checkout(
    release_repo: Path,
) -> None:
    with pytest.raises(ValueError, match="outside the release checkout"):
        preparation.prepare(
            release_repo, "1.2.3-dev", "staging", release_repo / "artifact"
        )


def test_prepare_requires_the_source_snapshot(
    release_repo: Path, tmp_path: Path
) -> None:
    (release_repo / "extra.txt").write_text("dirty\n", encoding="utf-8")

    with pytest.raises(ValueError, match="clean checkout"):
        preparation.prepare(release_repo, "1.2.3-dev", "staging", tmp_path / "a")


def test_prepare_refuses_an_older_destination_version(
    release_repo: Path, tmp_path: Path
) -> None:
    _git("update-ref", "refs/remotes/origin/staging", "HEAD", cwd=release_repo)

    with pytest.raises(ValueError, match="already has version"):
        preparation.prepare(release_repo, "1.2.3-dev", "staging", tmp_path / "a")


def test_main_reports_preparation_failure(
    release_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = preparation.main(
        [
            "--branch",
            "main",
            "--source-tag",
            "1.2.3-dev",
            "--artifact",
            str(tmp_path / "a"),
            "--root",
            str(release_repo),
        ]
    )

    assert code == 1
    assert "Preparation failed" in capsys.readouterr().err
