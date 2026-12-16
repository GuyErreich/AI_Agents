#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Install Ankyr skills into native discovery directories.

This is the skills-only distribution path. It copies whole skill directories
(``SKILL.md`` plus ``references/``, ``assets/`` and ``scripts/``) into the
selected roots, records ownership, and checks standard folders for existing
copies visible to the selected agents.

Examples::

    # Personal install for any harness that reads ~/.agents/skills
    uv run python scripts/install_skills.py --all

    # Claude Code, user scope
    uv run python scripts/install_skills.py --plugin ankyr --target claude

    # One selection for several agents in a project
    uv run python scripts/install_skills.py --skill ankyr-react \
        --target codex --target cursor --target claude --scope project

    # Check, update, remove, restore
    uv run python scripts/install_skills.py --check
    uv run python scripts/install_skills.py --update
    uv run python scripts/install_skills.py --remove
    uv run python scripts/install_skills.py --restore
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
import tomllib
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from harness.model import JsonObject, Marketplace, ModelError, load_marketplace
from harness.render import opencode_missing_skill_hooks

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_NAME = ".ankyr-install.json"
BACKUP_DIR = ".ankyr-backup"
LOCK_DIR = ".ankyr-install.lock"
TARGETS = ("claude", "agents", "cursor", "opencode")
DISCOVERY = {
    "claude": frozenset(("Claude Code", "OpenCode")),
    "agents": frozenset(("Codex", "Cursor", "OpenCode")),
    "cursor": frozenset(("Cursor",)),
    "opencode": frozenset(("OpenCode",)),
}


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


def _files(root: Path) -> dict[str, tuple[str, int]]:
    """Compare file contents and executable bits for a skill tree."""
    return {
        path.relative_to(root).as_posix(): (
            _sha256(path),
            path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH),
        )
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
        if (
            not isinstance(skill_id, str)
            or not skill_id
            or skill_id.startswith(".")
            or "/" in skill_id
            or chr(92) in skill_id
        ):
            raise ModelError(f"{path}: invalid skill ID {skill_id!r}")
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
    xdg_config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    return {
        "claude": home / ".claude" / "skills",
        "agents": home / ".agents" / "skills",
        "cursor": home / ".cursor" / "skills",
        "opencode": xdg_config / "opencode" / "skills",
    }[target]


@dataclass(frozen=True)
class Destination:
    target: str
    path: Path


def _destinations(
    targets: list[str], scope: str, project: Path | None, explicit: Path | None
) -> list[Destination]:
    names = dict.fromkeys("agents" if name == "codex" else name for name in targets)
    if explicit is not None:
        if len(names) != 1:
            raise ModelError("--dest requires a single target")
        return [Destination(next(iter(names)), explicit.resolve())]
    destinations: dict[Path, Destination] = {}
    for name, readers in DISCOVERY.items():
        if name not in names:
            continue
        if any(readers < DISCOVERY[other] for other in names):
            continue
        path = target_root(name, scope, project).resolve()
        destinations.setdefault(path, Destination(name, path))
    return list(destinations.values())


def _conflicts(
    dest: Path, skills: list[Skill], state: InstallState | None
) -> list[Path]:
    owned: set[str] = set(state.skills) if state else set()
    return [
        dest / skill.skill_id
        for skill in skills
        if _present(dest / skill.skill_id) and skill.skill_id not in owned
    ]


def _other_discovery_sources(
    selections: list[tuple[Destination, list[Skill]]],
    targets: list[str],
    *,
    scope: str,
    project: Path | None,
) -> list[Path]:
    selected_readers: set[str] = set()
    for target in targets:
        selected_readers.update(DISCOVERY["agents" if target == "codex" else target])

    by_reader: dict[str, set[str]] = {reader: set() for reader in selected_readers}
    planned_roots = {destination.path for destination, _ in selections}
    for destination, skills in selections:
        for reader in DISCOVERY[destination.target] & selected_readers:
            by_reader[reader].update(skill.skill_id for skill in skills)

    scopes = ("user", "project") if scope == "project" or project else ("user",)
    found: set[Path] = set()
    for target, readers in DISCOVERY.items():
        skill_ids = {
            skill_id
            for reader in readers & selected_readers
            for skill_id in by_reader[reader]
        }
        for search_scope in scopes:
            root = target_root(target, search_scope, project).resolve()
            if root in planned_roots:
                continue
            for skill_id in skill_ids:
                path = root / skill_id / "SKILL.md"
                if path.is_file():
                    found.add(path)
    return sorted(found)


def _backup(dest: Path, state: InstallState, version: str) -> Path | None:
    owned = [dest / skill_id for skill_id in state.skills]
    existing = [path for path in owned if path.is_dir()]
    if not existing:
        return None
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ")
    root = dest / BACKUP_DIR / f"{version}-{stamp}"
    root.mkdir(parents=True, exist_ok=False)
    for path in existing:
        shutil.copytree(path, root / path.name)
    _write_manifest(root / MANIFEST_NAME, state)
    return root


def _present(path: Path) -> bool:
    return path.exists() or path.is_symlink()


class InstallRecoveryError(ModelError):
    """An interrupted activation needs files from the staging directory."""


@contextmanager
def _staging(dest: Path) -> Generator[Path, None, None]:
    stage = Path(tempfile.mkdtemp(prefix=".ankyr-stage-", dir=dest))
    try:
        yield stage
    except InstallRecoveryError:
        raise
    except BaseException:
        shutil.rmtree(stage)
        raise
    else:
        shutil.rmtree(stage)


@contextmanager
def _install_lock(dest: Path) -> Generator[None, None, None]:
    lock = dest / LOCK_DIR
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ModelError(f"{dest}: another installation owns {lock.name}") from exc
    try:
        yield
    finally:
        lock.rmdir()


def _activate(
    dest: Path, staged: Path, affected: set[str], new_skills: list[str]
) -> None:
    """Activate staged skills and retain the previous install on a write failure."""
    previous = staged / ".previous"
    previous.mkdir()
    moved: list[str] = []
    installed: list[str] = []
    try:
        for name in sorted(affected):
            path = dest / name
            if _present(path):
                path.rename(previous / name)
                moved.append(name)
        for name in new_skills:
            (staged / name).rename(dest / name)
            installed.append(name)
        (staged / MANIFEST_NAME).replace(dest / MANIFEST_NAME)
    except BaseException:
        try:
            for name in reversed(installed):
                (dest / name).rename(staged / name)
            for name in reversed(moved):
                (previous / name).rename(dest / name)
        except OSError as exc:
            raise InstallRecoveryError(
                f"{dest}: rollback was interrupted. Previous files are in {previous}"
            ) from exc
        raise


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
    owned: set[str] = set(state.skills) if state else set()
    dropped = sorted(owned - new_state.skills.keys())
    with _staging(dest) as staged:
        changed: list[str] = []
        for skill in skills:
            installed = dest / skill.skill_id
            if (
                skill.skill_id in owned
                and installed.is_dir()
                and not installed.is_symlink()
                and _files(skill.source) == _files(installed)
            ):
                continue
            shutil.copytree(skill.source, staged / skill.skill_id)
            changed.append(skill.skill_id)
        _write_manifest(staged / MANIFEST_NAME, new_state)
        with _install_lock(dest):
            if state != _read_manifest(dest / MANIFEST_NAME):
                raise ModelError(
                    f"{dest}: installation changed during preparation. Retry."
                )
            backup = (
                _backup(dest, state, version)
                if state and (changed or dropped or state != new_state)
                else None
            )
            _activate(dest, staged, set(changed).union(dropped), changed)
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
    if not dest.is_dir():
        return [f"{dest}: no {MANIFEST_NAME}"]
    with _install_lock(dest):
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
        sorted(
            (dest / BACKUP_DIR).glob("*/"),
            key=lambda path: path.name.rsplit("-", 1)[-1],
        )
        if (dest / BACKUP_DIR).is_dir()
        else []
    )
    if not backups:
        raise ModelError(f"{dest}: no backup to restore")
    candidates = [path for path in backups if (path / MANIFEST_NAME).is_file()]
    if not candidates:
        raise ModelError(f"{dest}: no complete backup to restore")
    latest = candidates[-1]
    backup_state = _read_manifest(latest / MANIFEST_NAME)
    current_state = _read_manifest(dest / MANIFEST_NAME)
    if backup_state is None:
        raise ModelError(f"{latest}: missing backup manifest")
    owned: set[str] = set(current_state.skills) if current_state else set()
    names = [name for name in backup_state.skills if (latest / name).is_dir()]
    conflicts = [name for name in names if name not in owned and _present(dest / name)]
    if conflicts:
        raise ModelError(
            f"{dest}: restore would overwrite unowned skills: {', '.join(conflicts)}"
        )
    with _staging(dest) as staged:
        for name in names:
            shutil.copytree(latest / name, staged / name)
        _write_manifest(staged / MANIFEST_NAME, backup_state)
        with _install_lock(dest):
            if current_state != _read_manifest(dest / MANIFEST_NAME):
                raise ModelError(
                    f"{dest}: installation changed during preparation. Retry."
                )
            _activate(dest, staged, owned | set(names), names)
    return latest.name, [str(dest / name) for name in names]


def project_version(root: Path) -> str:
    """Return the version from ``pyproject.toml``."""
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    value = data["project"]["version"]
    if not isinstance(value, str):
        raise ModelError("pyproject.toml: project.version must be a string")
    return value


def main(argv: list[str] | None = None, *, prog: str | None = None) -> int:
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--all", action="store_true", help="install every plugin")
    selection.add_argument(
        "--plugin", action="append", default=None, help="plugin name; repeatable"
    )
    selection.add_argument(
        "--skill", action="append", default=None, help="skill ID; repeatable"
    )
    parser.add_argument(
        "--target",
        action="append",
        choices=(*TARGETS, "codex"),
        help="agent or shared skills root; repeatable (default: agents)",
    )
    parser.add_argument("--scope", choices=("user", "project"), default="user")
    parser.add_argument("--project", type=Path, default=None)
    parser.add_argument("--dest", type=Path, default=None, help="explicit skills root")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="report drift and exit 1")
    actions.add_argument(
        "--update", action="store_true", help="refresh the recorded selection"
    )
    actions.add_argument("--remove", action="store_true", help="remove owned skills")
    actions.add_argument("--restore", action="store_true", help="restore last backup")
    parser.add_argument("--force", action="store_true", help="replace unowned skills")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    try:
        targets = args.target or ["agents"]
        destinations = _destinations(targets, args.scope, args.project, args.dest)
        for destination in destinations:
            readers = ", ".join(sorted(DISCOVERY[destination.target]))
            print(f"{destination.path} ({readers})")

        if args.remove or args.restore:
            for destination in destinations:
                if args.dry_run:
                    operation = "remove" if args.remove else "restore"
                    print(
                        f"would {operation} the managed install in {destination.path}"
                    )
                elif args.restore:
                    name, restored = restore(destination.path)
                    print(
                        f"restored {len(restored)} skill(s) from {name} "
                        f"into {destination.path}"
                    )
                else:
                    removed = remove(destination.path)
                    print(f"removed {len(removed)} skill(s) from {destination.path}")
            return 0

        if not (args.plugin or args.skill or args.all or args.check or args.update):
            parser.error("choose --all, --plugin, or --skill")
        marketplace = load_marketplace(REPO_ROOT)
        version = project_version(REPO_ROOT)
        selected = tuple(args.plugin) if args.plugin else None
        requested = tuple(args.skill) if args.skill else None
        selections: list[tuple[Destination, list[Skill]]] = []
        for destination in destinations:
            skill_ids = requested
            previous = _read_manifest(destination.path / MANIFEST_NAME)
            if (args.update or args.check) and not (args.all or selected or skill_ids):
                if previous is None:
                    raise ModelError(f"{destination.path}: no {MANIFEST_NAME}")
                skill_ids = tuple(previous.skills)
            skills = collect_skills(marketplace, selected, skill_ids)
            selections.append((destination, skills))

        if args.dest is None:
            overlaps = _other_discovery_sources(
                selections, targets, scope=args.scope, project=args.project
            )
            if overlaps:
                paths = "\n".join(f"  {path}" for path in overlaps)
                raise ModelError(
                    f"selected skills already visible from other roots:\n{paths}"
                )

        if args.check:
            problems = [
                problem
                for destination, skills in selections
                for problem in check(destination.path, skills)
            ]
            for problem in problems:
                print(problem, file=sys.stderr)
            if problems:
                print(f"{len(problems)} install difference(s)", file=sys.stderr)
                return 1
            print(f"install ok ({len(selections)} destination(s))")
            return 0

        for destination, skills in selections:
            if "OpenCode" not in DISCOVERY[destination.target]:
                continue
            for skill in skills:
                missing = opencode_missing_skill_hooks(skill.source / "SKILL.md")
                if not missing:
                    continue
                reason = (
                    f"{skill.skill_id} requires unavailable OpenCode hooks: "
                    f"{', '.join(missing)}"
                )
                if "opencode" in targets:
                    raise ModelError(reason)
                print(f"{destination.path}: {reason}", file=sys.stderr)

        if len(selections) > 1:
            # Check every destination before applying any change. Each destination
            # is still its own transaction, so rerunning can recover a partial run.
            for destination, skills in selections:
                install(
                    REPO_ROOT,
                    destination.path,
                    skills,
                    version=version,
                    target=destination.target,
                    scope=args.scope,
                    plugins=tuple(sorted({skill.plugin for skill in skills})),
                    force=args.force,
                    dry_run=True,
                )

        for destination, skills in selections:
            state, backup, dropped = install(
                REPO_ROOT,
                destination.path,
                skills,
                version=version,
                target=destination.target,
                scope=args.scope,
                plugins=tuple(sorted({skill.plugin for skill in skills})),
                force=args.force,
                dry_run=args.dry_run,
            )
            verb = "would install" if args.dry_run else "installed"
            print(f"{verb} {len(state.skills)} skill(s) in {destination.path}")
            if args.dry_run:
                print(f"  {', '.join(state.skills)}")
            if dropped:
                print(f"removed deselected: {', '.join(dropped)}")
            if backup is not None:
                print(f"backup: {backup}")
        return 0
    except (ModelError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
