#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Build harness manifests, hook files, and rule copies from the neutral tree.

Usage:
    uv run python scripts/build_harness.py            # write
    uv run python scripts/build_harness.py --check    # fail on drift
    uv run python scripts/build_harness.py --check-source  # reject tracked outputs
    uv run python scripts/build_harness.py --provider claude

Cursor output is written where the native marketplace loader expects it.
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
import shutil
import stat
import subprocess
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
    scoped_rule_guides,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
PROVIDERS = ("cursor", "claude", "codex", "opencode")
type Output = str | Path

# Only these reserved paths are candidates for stale generated file removal.
OWNED_PATTERNS: dict[str, tuple[str, ...]] = {
    "cursor": (
        ".cursor-plugin/marketplace.json",
        "plugins/*/.cursor-plugin/plugin.json",
        "plugins/*/hooks/cursor.json",
    ),
    "claude": (
        ".claude-plugin/marketplace.json",
        "plugins/*/.claude-plugin/plugin.json",
        "plugins/*/hooks/hooks.json",
        "plugins/*/claude-agents/*.md",
        "dist/claude/**/*",
    ),
    "codex": (
        ".agents/plugins/marketplace.json",
        "plugins/*/plugin.json",
        "plugins/*/.codex-plugin/hooks.json",
        "plugins/*/skills/*/agents/openai.yaml",
        "dist/codex/**/*",
    ),
    "opencode": ("dist/opencode/**/*",),
}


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
        for rel, text in scoped_rule_guides(plugin).items():
            outputs[codex_root / plugin.name / rel] = text
        instructions = codex_instructions(plugin)
        if instructions is not None:
            outputs[codex_root / "instructions" / f"{plugin.name}.md"] = instructions
    return outputs


def _opencode_outputs(marketplace: Marketplace, version: str) -> dict[Path, Output]:
    opencode_root = REPO_ROOT / "dist" / "opencode"
    outputs: dict[Path, Output] = {}
    for plugin in marketplace.plugins:
        package_root = opencode_root / plugin.name
        for rel, text in opencode_files(plugin, version).items():
            outputs[package_root / rel] = text
    return outputs


def build_outputs(
    marketplace: Marketplace, version: str, provider: str
) -> dict[Path, Output]:
    """Return every generated file for the selected provider."""
    outputs: dict[Path, Output] = {}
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


def _matches(path: Path, output: Output) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    if isinstance(output, Path):
        return path.read_bytes() == output.read_bytes() and (
            stat.S_IMODE(path.stat().st_mode) == stat.S_IMODE(output.stat().st_mode)
        )
    return path.read_bytes() == output.encode("utf-8")


def write_outputs(outputs: dict[Path, Output]) -> list[Path]:
    """Write changed outputs, preserving the modes of copied resources."""
    written: list[Path] = []
    for path, output in sorted(outputs.items()):
        if _matches(path, output):
            continue
        if path.is_symlink() or path.resolve() != path.absolute():
            raise ModelError(f"{path}: generated output crosses a symlink")
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(output, Path):
            shutil.copy2(output, path)
        else:
            path.write_text(output, encoding="utf-8")
        written.append(path)
    return written


def stale_outputs(outputs: dict[Path, Output], provider: str = "all") -> list[Path]:
    """Find files in reserved generated locations absent from the render."""
    providers = PROVIDERS if provider == "all" else (provider,)
    actual: set[Path] = set()
    for target in providers:
        for pattern in OWNED_PATTERNS[target]:
            for path in REPO_ROOT.glob(pattern):
                if (
                    path.is_file() or path.is_symlink()
                ) and path.parent.resolve().is_relative_to(REPO_ROOT):
                    actual.add(path)
    return sorted(actual.difference(outputs))


def check_outputs(outputs: dict[Path, Output]) -> list[Path]:
    """Find missing files and differences in content or resource mode."""
    return [
        path for path, output in sorted(outputs.items()) if not _matches(path, output)
    ]


def tracked_outputs(provider: str = "all") -> list[str]:
    """Return indexed files in the selected provider's generated locations."""
    providers = PROVIDERS if provider == "all" else (provider,)
    patterns = [
        f":(top,glob){pattern}"
        for target in providers
        for pattern in OWNED_PATTERNS[target]
    ]
    result = subprocess.check_output(
        ["git", "ls-files", "-z", "--", *patterns], cwd=REPO_ROOT
    )
    return [
        path.decode(errors="surrogateescape") for path in result.split(b"\0") if path
    ]


def _summary(plugins: list[Plugin]) -> str:
    rules = sum(len(plugin.rules) for plugin in plugins)
    hooks = sum(1 for plugin in plugins if plugin.has_hooks)
    return f"{len(plugins)} plugins, {rules} rules, {hooks} with hooks"


def main(argv: list[str] | None = None, *, prog: str | None = None) -> int:
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="fail on drift")
    mode.add_argument(
        "--check-source", action="store_true", help="reject tracked provider outputs"
    )
    parser.add_argument(
        "--provider",
        choices=("all", *PROVIDERS),
        default="all",
        help="limit output to one harness",
    )
    parser.add_argument(
        "--prune", action="store_true", help="remove stale generated files"
    )
    parser.add_argument("--report", type=Path, help="write provider coverage JSON")
    args = parser.parse_args(argv)
    if args.prune and (args.check or args.check_source):
        parser.error("--prune cannot be used in check mode")
    if args.check_source:
        if args.report is not None:
            parser.error("--report requires rendering the provider outputs")
        try:
            tracked = tracked_outputs(args.provider)
        except (OSError, subprocess.CalledProcessError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        for path in tracked:
            print(f"tracked provider output: {path}", file=sys.stderr)
        return int(bool(tracked))

    try:
        marketplace = load_marketplace(REPO_ROOT)
        version = project_version(REPO_ROOT)
    except ModelError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    try:
        outputs = build_outputs(marketplace, version, args.provider)
        stale = stale_outputs(outputs, args.provider)
        if args.report is not None:
            from harness.coverage import report_coverage

            targets = PROVIDERS if args.provider == "all" else (args.provider,)
            report = report_coverage(REPO_ROOT, marketplace, version, targets, outputs)
            args.report.write_text(dump_json(report), encoding="utf-8")
    except (ModelError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.check:
        drifted = check_outputs(outputs) + stale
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

    if stale and not args.prune:
        for path in stale:
            print(f"stale generated file: {_relative(path)}", file=sys.stderr)
        print("Run with --prune to remove stale generated files.", file=sys.stderr)
        return 1
    try:
        written = write_outputs(outputs)
        for path in stale:
            path.unlink()
    except (ModelError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(
        f"wrote {len(written)} files, removed {len(stale)} "
        f"({_summary(list(marketplace.plugins))})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
