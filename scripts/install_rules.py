#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Install generated Claude rules into a Claude rules root.

Claude plugins cannot carry rules. The generator renders each neutral rule to
``dist/claude/rules/<plugin>/...md`` with ``globs`` mapped to ``paths``; this
installer copies the selected plugins' files to ``.claude/rules`` or
``~/.claude/rules`` and records what it owns. Copies, never symlinks, because
Claude reads ``paths`` frontmatter from the file at the installed location.

Examples::

    # Every plugin, user scope
    uv run python scripts/install_rules.py --all

    # Two plugins in one project
    uv run python scripts/install_rules.py --plugin ankyr --plugin ankyr-python \
        --scope project

    # Check, remove, restore
    uv run python scripts/install_rules.py --all --check
    uv run python scripts/install_rules.py --remove
    uv run python scripts/install_rules.py --restore
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from harness.model import JsonObject, ModelError, load_marketplace
from install_skills import _sha256, project_version

REPO_ROOT = Path(__file__).resolve().parents[1]
RULES_ROOT = REPO_ROOT / "dist" / "claude" / "rules"
MANIFEST_NAME = ".ankyr-rules.json"
BACKUP_DIR = ".ankyr-backup"


@dataclass(frozen=True)
class RuleFile:
    """One generated Claude rule file."""

    rel: str
    source: Path
    plugin: str


@dataclass(frozen=True)
class InstallState:
    """Recorded ownership from a previous rules install."""

    version: str
    scope: str
    plugins: tuple[str, ...]
    files: dict[str, str]  # rules-relative path -> source relative path


def rules_root(scope: str, project: Path | None = None) -> Path:
    """Resolve the Claude rules root for a scope."""
    if scope not in {"user", "project"}:
        raise ModelError("scope must be `user` or `project`")
    if scope == "project":
        return ((project or Path.cwd()) / ".claude" / "rules").resolve()
    return Path.home() / ".claude" / "rules"


def collect_rules(selected: tuple[str, ...] | None = None) -> list[RuleFile]:
    """Return generated rules for the selected plugins.

    Selection is validated against the canonical marketplace, then read from
    ``dist/claude/rules``. Run the generator first so the two agree.
    """
    marketplace = load_marketplace(REPO_ROOT)
    known = {plugin.name for plugin in marketplace.plugins}
    if selected is not None:
        unknown = sorted(set(selected) - known)
        if unknown:
            raise ModelError(f"unknown plugin(s): {', '.join(unknown)}")
    chosen = [name for name in sorted(known) if selected is None or name in selected]
    rules: list[RuleFile] = []
    for plugin in chosen:
        directory = RULES_ROOT / plugin
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*.md")):
            rules.append(
                RuleFile(
                    rel=path.relative_to(RULES_ROOT).as_posix(),
                    source=path,
                    plugin=plugin,
                )
            )
    return rules


def _write_manifest(path: Path, state: InstallState) -> None:
    data: JsonObject = {
        "version": state.version,
        "scope": state.scope,
        "plugins": list(state.plugins),
        "files": {
            rel: {"source": source} for rel, source in sorted(state.files.items())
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
    scope = data.get("scope")
    plugins = data.get("plugins")
    files = data.get("files")
    if not isinstance(version, str) or not isinstance(scope, str):
        raise ModelError(f"{path}: version and scope must be strings")
    if not isinstance(plugins, list) or not all(
        isinstance(item, str) for item in plugins
    ):
        raise ModelError(f"{path}: plugins must be a list of strings")
    if not isinstance(files, dict):
        raise ModelError(f"{path}: files must be an object")
    recorded: dict[str, str] = {}
    for rel, entry in files.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("source"), str):
            raise ModelError(f"{path}: files.{rel} needs a source")
        recorded[str(rel)] = str(entry["source"])
    return InstallState(
        version=version,
        scope=scope,
        plugins=tuple(str(item) for item in plugins),
        files=recorded,
    )


def _conflicts(
    dest: Path, rules: list[RuleFile], state: InstallState | None
) -> list[Path]:
    owned = set(state.files) if state else set()
    return [
        dest / rule.rel
        for rule in rules
        if (dest / rule.rel).exists() and rule.rel not in owned
    ]


def _prune(path: Path, stop: Path) -> None:
    """Remove empty parent directories up to ``stop``."""
    current = path.parent
    while current != stop and stop in current.parents:
        try:
            current.rmdir()
        except OSError:
            return
        current = current.parent


def _backup(dest: Path, state: InstallState, version: str) -> Path | None:
    existing = [rel for rel in state.files if (dest / rel).is_file()]
    if not existing:
        return None
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    root = dest / BACKUP_DIR / f"{version}-{stamp}"
    root.mkdir(parents=True, exist_ok=False)
    backup_manifest = root / MANIFEST_NAME
    _write_manifest(backup_manifest, state)
    for rel in existing:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dest / rel, target)
    return root


def install(
    dest: Path,
    rules: list[RuleFile],
    *,
    root: Path = REPO_ROOT,
    version: str,
    scope: str,
    plugins: tuple[str, ...],
    force: bool = False,
    dry_run: bool = False,
) -> tuple[InstallState, Path | None, list[str]]:
    """Copy rule files into ``dest`` and write the ownership manifest."""
    state = _read_manifest(dest / MANIFEST_NAME)
    conflicts = _conflicts(dest, rules, state)
    if conflicts and not force:
        joined = ", ".join(path.name for path in conflicts)
        raise ModelError(
            f"{dest}: refusing to overwrite unowned rule(s): {joined}. "
            "Remove them, choose another root, or pass --force."
        )
    recorded = {rule.rel: rule.source.relative_to(root).as_posix() for rule in rules}
    new_state = InstallState(version, scope, plugins, recorded)
    if dry_run:
        return new_state, None, []
    dest.mkdir(parents=True, exist_ok=True)
    backup = _backup(dest, state, version) if state else None
    for rule in rules:
        target = dest / rule.rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(rule.source, target)
    dropped = sorted(set(state.files) - {rule.rel for rule in rules}) if state else []
    for rel in dropped:
        target = dest / rel
        target.unlink(missing_ok=True)
        _prune(target, dest)
    _write_manifest(dest / MANIFEST_NAME, new_state)
    return new_state, backup, dropped


def check(dest: Path, rules: list[RuleFile]) -> list[str]:
    """Return human-readable differences between ``dest`` and the generated rules."""
    problems: list[str] = []
    state = _read_manifest(dest / MANIFEST_NAME)
    if state is None:
        return [f"{dest}: no {MANIFEST_NAME}"]
    expected = {rule.rel for rule in rules}
    missing = sorted(expected - set(state.files))
    extra = sorted(set(state.files) - expected)
    problems.extend(f"{dest / rel}: not in this release" for rel in missing)
    problems.extend(f"{dest / rel}: no longer selected" for rel in extra)
    for rule in rules:
        installed = dest / rule.rel
        if not installed.is_file():
            problems.append(f"{installed}: missing")
            continue
        if _sha256(installed) != _sha256(rule.source):
            problems.append(f"{installed}: differs from source")
    return problems


def remove(dest: Path) -> list[str]:
    """Delete installer-owned rule files and the manifest."""
    state = _read_manifest(dest / MANIFEST_NAME)
    if state is None:
        return [f"{dest}: no {MANIFEST_NAME}"]
    removed: list[str] = []
    for rel in sorted(state.files):
        target = dest / rel
        if target.is_file():
            target.unlink()
            removed.append(str(target))
        _prune(target, dest)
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
    manifest = latest / MANIFEST_NAME
    state = _read_manifest(manifest)
    if state is None:
        raise ModelError(f"{latest}: backup manifest is missing")
    current = _read_manifest(dest / MANIFEST_NAME)
    if current is not None:
        for rel in sorted(set(current.files) - set(state.files)):
            target = dest / rel
            target.unlink(missing_ok=True)
            _prune(target, dest)
    restored: list[str] = []
    for rel in sorted(state.files):
        source = latest / rel
        if not source.is_file():
            continue
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        restored.append(str(target))
    shutil.copy2(manifest, dest / MANIFEST_NAME)
    return latest.name, restored


def main(argv: list[str] | None = None, *, prog: str | None = None) -> int:
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--all", action="store_true", help="install every plugin")
    selection.add_argument(
        "--plugin", action="append", default=None, help="plugin name; repeatable"
    )
    parser.add_argument("--scope", choices=("user", "project"), default="user")
    parser.add_argument("--project", type=Path, default=None)
    parser.add_argument("--dest", type=Path, default=None, help="explicit rules root")
    parser.add_argument("--check", action="store_true", help="report drift and exit 1")
    parser.add_argument("--remove", action="store_true", help="remove owned rules")
    parser.add_argument("--restore", action="store_true", help="restore last backup")
    parser.add_argument("--force", action="store_true", help="replace unowned rules")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    try:
        version = project_version(REPO_ROOT)
        if (
            args.plugin is None
            and not args.all
            and not (args.check or args.remove or args.restore)
        ):
            parser.error("choose --all or at least one --plugin")
        selected = tuple(args.plugin) if args.plugin else None
        rules = collect_rules(selected)
        plugins = tuple(sorted({rule.plugin for rule in rules}))
        dest = (args.dest or rules_root(args.scope, args.project)).resolve()

        if args.restore:
            name, restored = restore(dest)
            print(f"restored {len(restored)} rule(s) from {name} into {dest}")
            return 0
        if args.remove:
            removed = remove(dest)
            print(f"removed {len(removed)} rule(s) from {dest}")
            return 0
        if args.check:
            problems = check(dest, rules)
            for problem in problems:
                print(problem, file=sys.stderr)
            if problems:
                print(f"{len(problems)} rule difference(s)", file=sys.stderr)
                return 1
            print(f"rules ok ({len(rules)} rules in {dest})")
            return 0
        state, backup, dropped = install(
            dest,
            rules,
            version=version,
            scope=args.scope,
            plugins=plugins,
            force=args.force,
            dry_run=args.dry_run,
        )
        verb = "would install" if args.dry_run else "installed"
        print(f"{verb} {len(state.files)} rule(s) in {dest}")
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
