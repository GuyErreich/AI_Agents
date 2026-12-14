#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Build harness manifests, hook files, and rule copies from the neutral tree.

Usage:
    uv run python scripts/build_harness.py            # write
    uv run python scripts/build_harness.py --check    # fail on drift
    uv run python scripts/build_harness.py --provider claude

Cursor output is written in place so a regression shows up in the diff.
Claude rules are written under ``dist/claude/rules``; the installer copies
them to ``.claude/rules`` or ``~/.claude/rules``. Cursor hooks move to
``hooks/cursor.json`` so ``hooks/hooks.json`` can hold the Claude schema,
which Claude always auto-loads. Codex output is a portable root
``plugin.json`` plus ``.codex-plugin/hooks.json`` in place; Codex agents,
skill invocation metadata, and always-on instruction bundles are written
under ``dist/codex`` or beside each explicit-only skill. OpenCode output is
a self-contained package tree under ``dist/opencode/<plugin>/``.
"""

from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

from harness.model import Marketplace, ModelError, Plugin, load_marketplace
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
    opencode_files,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
PROVIDERS = ("cursor", "claude", "codex", "opencode")


def project_version(root: Path) -> str:
    """Return the version from ``pyproject.toml``."""
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    version = data["project"]["version"]
    if not isinstance(version, str):
        raise ModelError("pyproject.toml: project.version must be a string")
    return version


def _cursor_outputs(marketplace: Marketplace, version: str) -> dict[Path, str]:
    outputs: dict[Path, str] = {
        REPO_ROOT / ".cursor-plugin" / "marketplace.json": dump_json(
            cursor_marketplace(marketplace, version), ascii_safe=True
        )
    }
    for plugin in marketplace.plugins:
        manifest_path = plugin.root / ".cursor-plugin" / "plugin.json"
        outputs[manifest_path] = dump_json(cursor_manifest(plugin, version))
        hooks = cursor_hooks(plugin)
        if hooks is not None:
            # Cursor honours the manifest path, so ``hooks/hooks.json`` stays
            # free for Claude, which always auto-loads that file name.
            outputs[plugin.root / "hooks" / "cursor.json"] = dump_json(hooks)
    return outputs


def _claude_outputs(marketplace: Marketplace, version: str) -> dict[Path, str]:
    rules_root = REPO_ROOT / "dist" / "claude" / "rules"
    outputs: dict[Path, str] = {
        REPO_ROOT / ".claude-plugin" / "marketplace.json": dump_json(
            claude_marketplace(marketplace)
        )
    }
    for plugin in marketplace.plugins:
        manifest_path = plugin.root / ".claude-plugin" / "plugin.json"
        outputs[manifest_path] = dump_json(claude_manifest(plugin, version))
        hooks = claude_hooks(plugin)
        if hooks is not None:
            outputs[plugin.root / "hooks" / "hooks.json"] = dump_json(hooks)
        for rel, text in claude_agents(plugin).items():
            outputs[plugin.root / rel] = text
        for rel, text in claude_rules(plugin).items():
            outputs[rules_root / rel] = text
    return outputs


def _codex_outputs(marketplace: Marketplace, version: str) -> dict[Path, str]:
    codex_root = REPO_ROOT / "dist" / "codex"
    outputs: dict[Path, str] = {
        REPO_ROOT / ".agents" / "plugins" / "marketplace.json": dump_json(
            codex_marketplace(marketplace)
        )
    }
    for plugin in marketplace.plugins:
        outputs[plugin.root / "plugin.json"] = dump_json(
            codex_manifest(plugin, version)
        )
        hooks = codex_hooks(plugin)
        if hooks is not None:
            outputs[plugin.root / ".codex-plugin" / "hooks.json"] = dump_json(hooks)
        for rel, text in codex_skill_metadata(plugin).items():
            outputs[plugin.root / rel] = text
        for rel, text in codex_agents(plugin).items():
            outputs[codex_root / rel] = text
        instructions = codex_instructions(plugin)
        if instructions is not None:
            outputs[codex_root / "instructions" / f"{plugin.name}.md"] = instructions
    return outputs


def _opencode_outputs(marketplace: Marketplace, version: str) -> dict[Path, str]:
    opencode_root = REPO_ROOT / "dist" / "opencode"
    outputs: dict[Path, str] = {}
    for plugin in marketplace.plugins:
        package_root = opencode_root / plugin.name
        for rel, text in opencode_files(plugin, version).items():
            outputs[package_root / rel] = text
    return outputs


def build_outputs(
    marketplace: Marketplace, version: str, provider: str
) -> dict[Path, str]:
    """Return every generated file for the selected provider."""
    outputs: dict[Path, str] = {}
    if provider in ("all", "cursor"):
        outputs.update(_cursor_outputs(marketplace, version))
    if provider in ("all", "claude"):
        outputs.update(_claude_outputs(marketplace, version))
    if provider in ("all", "codex"):
        outputs.update(_codex_outputs(marketplace, version))
    if provider in ("all", "opencode"):
        outputs.update(_opencode_outputs(marketplace, version))
    return outputs


def _relative(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def write_outputs(outputs: dict[Path, str]) -> list[Path]:
    """Write each file, creating parent directories. Return written paths."""
    written: list[Path] = []
    for path, text in sorted(outputs.items()):
        if path.is_file() and path.read_text(encoding="utf-8") == text:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written.append(path)
    return written


def check_outputs(outputs: dict[Path, str]) -> list[Path]:
    """Return paths whose on-disk text differs from the rendered text."""
    drifted: list[Path] = []
    for path, text in sorted(outputs.items()):
        if not path.is_file():
            drifted.append(path)
            continue
        if path.read_text(encoding="utf-8") != text:
            drifted.append(path)
    return drifted


def _summary(plugins: list[Plugin]) -> str:
    rules = sum(len(plugin.rules) for plugin in plugins)
    hooks = sum(1 for plugin in plugins if plugin.has_hooks)
    return f"{len(plugins)} plugins, {rules} rules, {hooks} with hooks"


def main(argv: list[str] | None = None, *, prog: str | None = None) -> int:
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail on drift")
    parser.add_argument(
        "--provider",
        choices=("all", *PROVIDERS),
        default="all",
        help="limit output to one harness",
    )
    args = parser.parse_args(argv)

    try:
        marketplace = load_marketplace(REPO_ROOT)
        version = project_version(REPO_ROOT)
    except ModelError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    outputs = build_outputs(marketplace, version, args.provider)
    if args.check:
        drifted = check_outputs(outputs)
        if drifted:
            for path in drifted:
                print(f"drift: {_relative(path)}", file=sys.stderr)
            print(
                "run `uv run python scripts/build_harness.py` to regenerate",
                file=sys.stderr,
            )
            return 1
        print(f"no drift ({_summary(list(marketplace.plugins))})")
        return 0

    written = write_outputs(outputs)
    print(f"wrote {len(written)} files ({_summary(list(marketplace.plugins))})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
