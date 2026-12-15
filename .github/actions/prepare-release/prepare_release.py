#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Prepare a validated release tree for promotion to a channel branch.

Sets the destination version, regenerates every provider, runs the release
gate, smoke-tests the resulting bundle, and exports a patch plus a manifest.
The workflow uploads that tree and tags a GitHub-signed release commit.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Sequence
from pathlib import Path

import yaml

# Workflow helpers run by path, so make the repository's tooling importable.
_ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "pyproject.toml").is_file()
)
if str(_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(_ROOT / "scripts"))

CHANNELS = {"staging": ("dev", "-dev", "-rc"), "main": ("staging", "-rc", "")}
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"


def _git(*args: str, cwd: Path = Path(".")) -> str:
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def _run(*args: str, cwd: Path = Path(".")) -> None:
    subprocess.run(args, cwd=cwd, check=True)


def _version(text: str) -> str:
    project = tomllib.loads(text)["project"]
    return str(project["version"])


def _destination(tag: str, branch: str) -> tuple[str, str]:
    source, suffix, destination_suffix = CHANNELS[branch]
    if not re.fullmatch(VERSION + re.escape(suffix), tag):
        raise ValueError(f"{branch} promotion requires a {source} tag")
    return source, tag.removesuffix(suffix) + destination_suffix


def _set_version(root: Path, source: str, version: str) -> None:
    project = root / "pyproject.toml"
    original = project.read_text(encoding="utf-8")
    section, found, tail = original.partition("[project]\n")
    if not found:
        raise ValueError("Missing [project] section")
    header, separator, rest = tail.partition("\n[")
    header, changed = re.subn(
        rf'(?m)^(version\s*=\s*)"{re.escape(source)}"$',
        rf'\g<1>"{version}"',
        header,
    )
    if changed != 1:
        raise ValueError("Expected one project version matching the source tag")
    project.write_text(section + found + header + separator + rest, encoding="utf-8")
    log = root / "CHANGELOG.md"
    if log.is_file():
        content = log.read_text(encoding="utf-8")
        log.write_text(
            content.replace(f"## [{source}]", f"## [{version}]", 1), encoding="utf-8"
        )


def _smoke(root: Path, candidate: str) -> None:
    from build_release_bundle import DISTRIBUTION

    with tempfile.TemporaryDirectory(prefix="ankyr-promotion-smoke-") as scratch:
        workspace = Path(scratch)
        archive = workspace / "bundle.tar.gz"
        _run(
            "git",
            "archive",
            "--format=tar.gz",
            "--prefix=bundle/",
            f"--output={archive}",
            candidate,
            "--",
            *DISTRIBUTION,
            "ankyr",
            cwd=root,
        )
        _run("tar", "-xzf", str(archive), "-C", scratch)
        consumer = workspace / "consumer"
        consumer.mkdir()
        launcher = str(workspace / "bundle/ankyr")
        scope = ("--scope", "project", "--project", str(consumer))
        targets = tuple(
            value
            for target in ("claude", "codex", "cursor", "opencode")
            for value in ("--target", target)
        )
        _run(launcher, "install", "skill", "ankyr-react", *scope, *targets)
        _run(launcher, "install", "skill", "--check", *scope, *targets)
        _run(launcher, "install", "rules", "--plugin", "ankyr", *scope)
        if not (
            consumer / ".agents/skills/ankyr-react/references/hooks-deps.md"
        ).is_file():
            raise ValueError("The release bundle lost a skill reference")


def prepare(root: Path, source_tag: str, branch: str, out: Path) -> None:
    """Validate a source snapshot at the destination version and export its diff."""
    source_branch, version = _destination(source_tag, branch)
    if out.is_relative_to(root):
        raise ValueError("Write the preparation artifact outside the release checkout")
    source = _git("rev-parse", f"refs/tags/{source_tag}^{{commit}}", cwd=root)
    base = _git("rev-parse", f"origin/{branch}", cwd=root)
    _run(
        "git",
        "merge-base",
        "--is-ancestor",
        source,
        f"origin/{source_branch}",
        cwd=root,
    )
    if _git("rev-parse", "HEAD", cwd=root) != source or _git(
        "status", "--porcelain", cwd=root
    ):
        raise ValueError("Prepare in a clean checkout of the source tag")
    previous = _version(_git("show", f"{base}:pyproject.toml", cwd=root))
    parse = re.compile(VERSION)
    prior = parse.match(previous)
    new = tuple(map(int, version.removesuffix("-rc").split(".")))
    if prior and tuple(map(int, prior.group().split("."))) >= new:
        raise ValueError(f"{branch} already has version {previous} or newer")
    _set_version(root, source_tag, version)
    lock: dict[str, object] = {
        "version": version,
        "source_branch": source_branch,
        "target_branch": branch,
        "target_base_sha": base,
        "finalized": True,
        "managed_by": "auto-semver",
    }
    (root / ".semver.lock").write_text(
        yaml.safe_dump(lock, sort_keys=False), encoding="utf-8"
    )
    out.mkdir(parents=True, exist_ok=True)
    _run("uv", "lock", cwd=root)
    _run(
        "./ankyr", "build", "--prune", "--report", str(out / "coverage.json"), cwd=root
    )
    _run(
        "uv",
        "run",
        "--locked",
        "python",
        "scripts/sync_version.py",
        "--check",
        cwd=root,
    )
    subprocess.run(
        ["uv", "run", "--locked", "python", "scripts/release_gate.py"],
        env={**os.environ, "RELEASE_TAG": version},
        cwd=root,
        check=True,
    )
    _run("git", "add", "-A", cwd=root)
    tree = _git("write-tree", cwd=root)
    _smoke(root, tree)
    with (out / "candidate.patch").open("wb") as patch:
        subprocess.run(
            ["git", "diff", "--cached", "--binary", "--no-renames", source],
            cwd=root,
            stdout=patch,
            check=True,
        )
    manifest = {
        "source_tag": source_tag,
        "source": source,
        "base": base,
        "branch": branch,
        "version": version,
        "tree": tree,
    }
    (out / "candidate.json").write_text(json.dumps(manifest) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    """Prepare the release candidate selected on the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--branch", choices=CHANNELS, required=True)
    parser.add_argument("--source-tag", required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    try:
        prepare(
            args.root.resolve(),
            args.source_tag,
            args.branch,
            args.artifact.resolve(),
        )
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Preparation failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
