#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Build an Ankyr distribution archive and skill index from a Git ref."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tarfile
import tomllib
from pathlib import Path

import yaml

from harness.model import JsonValue, split_frontmatter

ROOT = Path(__file__).resolve().parents[1]
DISTRIBUTION = (
    ".agents",
    ".claude-plugin",
    ".cursor-plugin",
    "dist",
    "plugins",
    "scripts",
    "docs/RELEASE.md",
    "LICENSE",
    "README.md",
    "marketplace.yaml",
    "pyproject.toml",
    "uv.lock",
)


def _git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def build_bundle(ref: str, out: Path, *, expected_version: str | None = None) -> None:
    """Archive tracked distribution files and index the exact archived bytes."""
    commit = _git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}")
    version = str(
        tomllib.loads(_git("show", f"{commit}:pyproject.toml"))["project"]["version"]
    )
    if expected_version is not None and expected_version != version:
        raise ValueError(
            f"Tag {expected_version} does not match package version {version}"
        )
    prefix = f"ankyr-harness-{version}"
    if Path(prefix).name != prefix or chr(92) in prefix:
        raise ValueError(f"Invalid package version {version!r}")
    out.mkdir(parents=True, exist_ok=True)
    archive = out / f"{prefix}.tar.gz"
    paths = DISTRIBUTION
    if _git("ls-tree", "--name-only", commit, "--", "ankyr"):
        paths = (*paths, "ankyr")
    subprocess.run(
        [
            "git",
            "archive",
            "--format=tar.gz",
            f"--prefix={prefix}/",
            f"--output={archive.resolve()}",
            commit,
            "--",
            *paths,
        ],
        cwd=ROOT,
        check=True,
    )
    files: dict[str, bytes] = {}
    with tarfile.open(archive) as bundle:
        for member in bundle:
            if member.isdir():
                continue
            stream = bundle.extractfile(member) if member.isfile() else None
            if stream is None:
                raise ValueError(f"Unsupported archive entry: {member.name}")
            files[member.name.removeprefix(f"{prefix}/")] = stream.read()
    dependencies = {
        Path(path).parent.name: yaml.safe_load(data).get("requires", [])
        for path, data in files.items()
        if Path(path).match("plugins/*/plugin.yaml")
    }
    skills: list[JsonValue] = []
    for descriptor in sorted(Path(path) for path in files):
        if not descriptor.match("plugins/*/skills/*/SKILL.md"):
            continue
        directory = descriptor.parent.as_posix()
        fields, _ = split_frontmatter(files[descriptor.as_posix()].decode(), descriptor)
        metadata = fields.get("metadata")
        hashes: dict[str, JsonValue] = {
            path.removeprefix(f"{directory}/"): hashlib.sha256(data).hexdigest()
            for path, data in sorted(files.items())
            if path.startswith(f"{directory}/")
        }
        skills.append(
            {
                "id": descriptor.parent.name,
                "description": fields.get("description"),
                "disable_model_invocation": fields.get(
                    "disable-model-invocation", False
                ),
                "plugin": descriptor.parts[1],
                "required_plugins": dependencies[descriptor.parts[1]],
                "path": directory,
                "metadata": metadata,
                "files": hashes,
            }
        )
    (out / f"{prefix}-index.json").write_text(
        json.dumps({"version": version, "commit": commit, "skills": skills}, indent=2)
        + "\n",
        encoding="utf-8",
    )


def main(argv: list[str] | None = None, *, prog: str | None = None) -> int:
    """Build the assets selected on the command line."""
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expect-version")
    args = parser.parse_args(argv)
    build_bundle(args.ref, args.out, expected_version=args.expect_version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
