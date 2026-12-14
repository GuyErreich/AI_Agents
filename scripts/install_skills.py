#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Install Ankyr skills into a harness-native skills directory.

This is the skills-only distribution path. It copies whole skill directories
(``SKILL.md`` plus ``references/``, ``assets/`` and ``scripts/``) into one
native root, records a manifest with per-file hashes, and refuses to overwrite
a skill it does not own. That keeps one effective source per skill ID, which
matters most on OpenCode, where a later root silently wins over an earlier one.

Examples::

    # Personal install for any harness that reads ~/.agents/skills
    uv run python scripts/install_skills.py --all

    # Claude Code, user scope
    uv run python scripts/install_skills.py --plugin ankyr --target claude

    # One project, OpenCode project scope
    uv run python scripts/install_skills.py --all --target opencode --scope project

    # Check, update, remove, restore
    uv run python scripts/install_skills.py --all --check
    uv run python scripts/install_skills.py --all
    uv run python scripts/install_skills.py --remove
    uv run python scripts/install_skills.py --restore
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from harness.model import JsonObject, Marketplace, ModelError, load_marketplace

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_NAME = ".ankyr-install.json"
BACKUP_DIR = ".ankyr-backup"
TARGETS = ("claude", "agents", "cursor", "opencode")


@dataclass(frozen=True)
class Skill:
    """One skill directory from the canonical tree."""

    skill_id: str
    plugin: str
    source: Path


@dataclass(frozen=True)
class InstallState:
    """Recorded ownership from a previous install."""

    version: str
    target: str
    scope: str
    plugins: tuple[str, ...]
    skills: dict[str, str]  # skill_id -> source relative path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _files(root: Path) -> dict[str, str]:
    """Return ``{relative posix path: sha256}`` for a directory tree."""
    return {
        path.relative_to(root).as_posix(): _sha256(path)
        for path in sorted(root.rglob("*"))
        if path.is_file() and not path.is_symlink()
    }


def _write_manifest(path: Path, state: InstallState) -> None:
    data: JsonObject = {
        "version": state.version,
        "target": state.target,
        "scope": state.scope,
        "plugins": list(state.plugins),
        "skills": {
            skill_id: {"source": source}
            for skill_id, source in sorted(state.skills.items())
        },
    }
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _read_manifest(path: Path) -> InstallState | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ModelError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ModelError(f"{path}: expected an object")
    version = data.get("version")
    target = data.get("target")
    scope = data.get("scope")
    plugins = data.get("plugins")
    skills = data.get("skills")
    if not isinstance(version, str) or not isinstance(target, str):
        raise ModelError(f"{path}: version and target must be strings")
    if not isinstance(scope, str):
        raise ModelError(f"{path}: scope must be a string")
    if not isinstance(plugins, list) or not all(
        isinstance(item, str) for item in plugins
    ):
        raise ModelError(f"{path}: plugins must be a list of strings")
    if not isinstance(skills, dict):
        raise ModelError(f"{path}: skills must be an object")
    recorded: dict[str, str] = {}
    for skill_id, entry in skills.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("source"), str):
            raise ModelError(f"{path}: skills.{skill_id} needs a source")
        recorded[str(skill_id)] = str(entry["source"])
    return InstallState(
        version=version,
        target=target,
        scope=scope,
        plugins=tuple(str(item) for item in plugins),
        skills=recorded,
    )


def collect_skills(
    marketplace: Marketplace,
    selected: tuple[str, ...] | None = None,
    skill_ids: tuple[str, ...] | None = None,
) -> list[Skill]:
    """Return skills from the selected plugins or skill IDs.

    Fails on an unknown name and on a duplicate skill ID, because a duplicate
    would create two model-facing entries or let one root silently win.
    """
    chosen = marketplace.plugins
    if selected is not None:
        wanted = set(selected)
        unknown = sorted(wanted - {plugin.name for plugin in marketplace.plugins})
        if unknown:
            raise ModelError(f"unknown plugin(s): {', '.join(unknown)}")
        chosen = tuple(plugin for plugin in chosen if plugin.name in wanted)
    wanted_skills = set(skill_ids) if skill_ids is not None else None
    skills: list[Skill] = []
    seen: dict[str, str] = {}
    for plugin in chosen:
        skills_dir = plugin.root / "skills"
        if not skills_dir.is_dir():
            continue
        for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
            skill_id = skill_md.parent.name
            if wanted_skills is not None and skill_id not in wanted_skills:
                continue
            if skill_id in seen:
                raise ModelError(
                    f"duplicate skill id `{skill_id}` in {seen[skill_id]} and "
                    f"{plugin.name}"
                )
            seen[skill_id] = plugin.name
            skills.append(
                Skill(skill_id=skill_id, plugin=plugin.name, source=skill_md.parent)
            )
    if wanted_skills is not None:
        missing = sorted(wanted_skills - {skill.skill_id for skill in skills})
        if missing:
            raise ModelError(f"unknown skill(s): {', '.join(missing)}")
    return skills


def target_root(target: str, scope: str, project: Path | None = None) -> Path:
    """Resolve the native skills root for a harness and scope."""
    if target not in TARGETS:
        raise ModelError(
            f"unknown target `{target}` (choose from {', '.join(TARGETS)})"
        )
    if scope not in {"user", "project"}:
        raise ModelError("scope must be `user` or `project`")
    if scope == "project":
        base = project or Path.cwd()
        relative = {
            "claude": Path(".claude") / "skills",
            "agents": Path(".agents") / "skills",
            "cursor": Path(".cursor") / "skills",
            "opencode": Path(".opencode") / "skills",
        }[target]
        return (base / relative).resolve()
    home = Path.home()
    return {
        "claude": home / ".claude" / "skills",
        "agents": home / ".agents" / "skills",
        "cursor": home / ".cursor" / "skills",
        "opencode": home / ".config" / "opencode" / "skills",
    }[target]


def _conflicts(
    dest: Path, skills: list[Skill], state: InstallState | None
) -> list[Path]:
    owned = set(state.skills) if state else set()
    return [
        dest / skill.skill_id
        for skill in skills
        if (dest / skill.skill_id).exists() and skill.skill_id not in owned
    ]


def _backup(dest: Path, state: InstallState, version: str) -> Path | None:
    owned = [dest / skill_id for skill_id in state.skills]
    existing = [path for path in owned if path.is_dir()]
    if not existing:
        return None
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    root = dest / BACKUP_DIR / f"{version}-{stamp}"
    root.mkdir(parents=True, exist_ok=False)
    for path in existing:
        shutil.copytree(path, root / path.name)
    _write_manifest(root / MANIFEST_NAME, state)
    return root


def _copy_skill(skill: Skill, dest: Path) -> None:
    target = dest / skill.skill_id
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(skill.source, target)


def install(
    root: Path,
    dest: Path,
    skills: list[Skill],
    *,
    version: str,
    target: str,
    scope: str,
    plugins: tuple[str, ...],
    force: bool = False,
    dry_run: bool = False,
) -> tuple[InstallState, Path | None, list[str]]:
    """Copy skills into ``dest`` and write the ownership manifest."""
    state = _read_manifest(dest / MANIFEST_NAME)
    conflicts = _conflicts(dest, skills, state)
    if conflicts and not force:
        joined = ", ".join(path.name for path in conflicts)
        raise ModelError(
            f"{dest}: refusing to overwrite unowned skill(s): {joined}. "
            "Remove them, choose another target, or pass --force."
        )
    if dry_run:
        return (
            InstallState(
                version,
                target,
                scope,
                plugins,
                {
                    skill.skill_id: skill.source.relative_to(root).as_posix()
                    for skill in skills
                },
            ),
            None,
            [],
        )
    dest.mkdir(parents=True, exist_ok=True)
    backup = _backup(dest, state, version) if state else None
    for skill in skills:
        _copy_skill(skill, dest)
    dropped = (
        sorted(set(state.skills) - {skill.skill_id for skill in skills})
        if state
        else []
    )
    for skill_id in dropped:
        shutil.rmtree(dest / skill_id, ignore_errors=True)
    new_state = InstallState(
        version=version,
        target=target,
        scope=scope,
        plugins=plugins,
        skills={
            skill.skill_id: skill.source.relative_to(root).as_posix()
            for skill in skills
        },
    )
    _write_manifest(dest / MANIFEST_NAME, new_state)
    return new_state, backup, dropped


def check(dest: Path, skills: list[Skill]) -> list[str]:
    """Return human-readable differences between ``dest`` and the source."""
    problems: list[str] = []
    state = _read_manifest(dest / MANIFEST_NAME)
    if state is None:
        return [f"{dest}: no {MANIFEST_NAME}"]
    expected = {skill.skill_id for skill in skills}
    missing = sorted(expected - set(state.skills))
    extra = sorted(set(state.skills) - expected)
    problems.extend(f"{dest / skill_id}: not in this release" for skill_id in missing)
    problems.extend(f"{dest / skill_id}: no longer selected" for skill_id in extra)
    for skill in skills:
        installed = dest / skill.skill_id
        if not installed.is_dir():
            problems.append(f"{installed}: missing")
            continue
        source_files = _files(skill.source)
        installed_files = _files(installed)
        for name, digest in sorted(source_files.items()):
            if name not in installed_files:
                problems.append(f"{installed / name}: missing")
            elif installed_files[name] != digest:
                problems.append(f"{installed / name}: differs from source")
        for name in sorted(set(installed_files) - set(source_files)):
            problems.append(f"{installed / name}: not in source")
    return problems


def remove(dest: Path) -> list[str]:
    """Delete installer-owned skills and the manifest."""
    state = _read_manifest(dest / MANIFEST_NAME)
    if state is None:
        return [f"{dest}: no {MANIFEST_NAME}"]
    removed: list[str] = []
    for skill_id in sorted(state.skills):
        path = dest / skill_id
        if path.is_dir():
            shutil.rmtree(path)
            removed.append(str(path))
    (dest / MANIFEST_NAME).unlink(missing_ok=True)
    return removed


def restore(dest: Path) -> tuple[str, list[str]]:
    """Restore the most recent backup into ``dest``."""
    backups = (
        sorted((dest / BACKUP_DIR).glob("*/")) if (dest / BACKUP_DIR).is_dir() else []
    )
    if not backups:
        raise ModelError(f"{dest}: no backup to restore")
    latest = backups[-1]
    backup_state = _read_manifest(latest / MANIFEST_NAME)
    current_state = _read_manifest(dest / MANIFEST_NAME)
    if backup_state is not None and current_state is not None:
        for skill_id in sorted(set(current_state.skills) - set(backup_state.skills)):
            shutil.rmtree(dest / skill_id, ignore_errors=True)
    restored: list[str] = []
    for skill_dir in sorted(path for path in latest.iterdir() if path.is_dir()):
        target = dest / skill_dir.name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(skill_dir, target)
        restored.append(str(target))
    shutil.copy2(latest / MANIFEST_NAME, dest / MANIFEST_NAME)
    return latest.name, restored


def project_version(root: Path) -> str:
    """Return the version from ``pyproject.toml``."""
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    value = data["project"]["version"]
    if not isinstance(value, str):
        raise ModelError("pyproject.toml: project.version must be a string")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--all", action="store_true", help="install every plugin")
    selection.add_argument(
        "--plugin", action="append", default=None, help="plugin name; repeatable"
    )
    selection.add_argument(
        "--skill", action="append", default=None, help="skill ID; repeatable"
    )
    parser.add_argument("--target", choices=TARGETS, default="agents")
    parser.add_argument("--scope", choices=("user", "project"), default="user")
    parser.add_argument("--project", type=Path, default=None)
    parser.add_argument("--dest", type=Path, default=None, help="explicit skills root")
    parser.add_argument("--check", action="store_true", help="report drift and exit 1")
    parser.add_argument("--remove", action="store_true", help="remove owned skills")
    parser.add_argument("--restore", action="store_true", help="restore last backup")
    parser.add_argument("--force", action="store_true", help="replace unowned skills")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    try:
        marketplace = load_marketplace(REPO_ROOT)
        version = project_version(REPO_ROOT)
        if (
            args.plugin is None
            and args.skill is None
            and not args.all
            and not (args.check or args.remove or args.restore)
        ):
            parser.error("choose --all, --plugin, or --skill")
        selected = tuple(args.plugin) if args.plugin else None
        skill_ids = tuple(args.skill) if args.skill else None
        skills = collect_skills(marketplace, selected, skill_ids)
        plugins = tuple(
            plugin.name
            for plugin in marketplace.plugins
            if any(skill.plugin == plugin.name for skill in skills)
        )
        dest = (
            args.dest or target_root(args.target, args.scope, args.project)
        ).resolve()

        if args.restore:
            name, restored = restore(dest)
            print(f"restored {len(restored)} skill(s) from {name} into {dest}")
            return 0
        if args.remove:
            removed = remove(dest)
            print(f"removed {len(removed)} skill(s) from {dest}")
            return 0
        if args.check:
            problems = check(dest, skills)
            for problem in problems:
                print(problem, file=sys.stderr)
            if problems:
                print(f"{len(problems)} install difference(s)", file=sys.stderr)
                return 1
            print(f"install ok ({len(skills)} skills in {dest})")
            return 0
        state, backup, dropped = install(
            REPO_ROOT,
            dest,
            skills,
            version=version,
            target=args.target,
            scope=args.scope,
            plugins=plugins,
            force=args.force,
            dry_run=args.dry_run,
        )
        verb = "would install" if args.dry_run else "installed"
        print(f"{verb} {len(state.skills)} skill(s) in {dest}")
        if dropped:
            print(f"removed deselected: {', '.join(dropped)}")
        if backup is not None:
            print(f"backup: {backup}")
        return 0
    except ModelError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
