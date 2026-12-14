#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Prepare a release snapshot and publish that exact tree with the GitHub App."""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import cast

import yaml

from harness.model import JsonObject, JsonValue

CHANNELS = {"staging": ("dev", "-dev", "-rc"), "main": ("staging", "-rc", "")}
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"
SHA = re.compile(r"[0-9a-f]{40}")


def _git(*args: str, cwd: Path = Path(".")) -> str:
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def _run(*args: str, cwd: Path = Path(".")) -> None:
    subprocess.run(args, cwd=cwd, check=True)


def _object(value: JsonValue) -> JsonObject:
    if not isinstance(value, dict):
        raise ValueError("Expected an object")
    return value


def _api(method: str, path: str, payload: JsonObject | None = None) -> JsonObject:
    args = ["gh", "api", "--method", method, path]
    data = None
    if payload is not None:
        args.extend(("--input", "-"))
        data = json.dumps(payload)
    raw = subprocess.check_output(args, input=data, text=True)
    return _object(cast(JsonValue, json.loads(raw)))


def _version(text: str) -> str:
    project = tomllib.loads(text)["project"]
    return str(project["version"])


def _destination(tag: str, branch: str) -> tuple[str, str]:
    source, suffix, destination_suffix = CHANNELS[branch]
    if not re.fullmatch(VERSION + re.escape(suffix), tag):
        raise ValueError(f"{branch} promotion requires a {source} tag")
    return source, tag.removesuffix(suffix) + destination_suffix


def _remote(ref: str) -> str:
    lines = _git("ls-remote", "--refs", "origin", ref).splitlines()
    return lines[0].split()[0] if lines else ""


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
    lock: JsonObject = {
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


def _create_tree(repo: str, source: str, candidate: str) -> None:
    base_tree = _git("rev-parse", f"{source}^{{tree}}")
    raw = _git(
        "diff-tree",
        "-r",
        "--no-commit-id",
        "--no-renames",
        "--no-abbrev",
        "--raw",
        "-z",
        base_tree,
        candidate,
    )
    entries: list[JsonValue] = []
    parts = raw.rstrip("\0").split("\0") if raw else []
    for header, path in zip(parts[::2], parts[1::2], strict=True):
        old_mode, mode, _, oid, status = header[1:].split()
        if status == "D":
            entries.append(
                {"path": path, "sha": None, "mode": old_mode, "type": "blob"}
            )
            continue
        if mode not in {"100644", "100755", "120000"}:
            raise ValueError(f"Unsupported file mode {mode}: {path}")
        data = subprocess.check_output(["git", "cat-file", "blob", oid])
        blob = _api(
            "POST",
            f"{repo}/git/blobs",
            {
                "content": base64.b64encode(data).decode("ascii"),
                "encoding": "base64",
            },
        )
        if blob.get("sha") != oid:
            raise ValueError(f"Uploaded blob differs: {path}")
        entries.append({"path": path, "sha": oid, "mode": mode, "type": "blob"})
    tree = _api("POST", f"{repo}/git/trees", {"base_tree": base_tree, "tree": entries})
    if tree.get("sha") != candidate:
        raise ValueError("GitHub tree differs from the validated tree")


def _verify_commit(info: JsonObject, tree: str, base: str) -> None:
    parents = info.get("parents")
    if (
        _object(info.get("tree")).get("sha") != tree
        or _object(info.get("verification")).get("verified") is not True
        or not isinstance(parents, list)
        or [_object(parent).get("sha") for parent in parents] != [base]
    ):
        raise ValueError("GitHub commit does not match the prepared signed promotion")


def publish(artifact: Path, branch: str, source_tag: str, repository: str) -> None:
    """Publish a verified release commit; reject a changed destination tip."""
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
        raise ValueError("Expected owner/repository")
    _, version = _destination(source_tag, branch)
    manifest = _object(
        cast(JsonValue, json.loads((artifact / "candidate.json").read_text()))
    )
    if (
        manifest.get("branch"),
        manifest.get("source_tag"),
        manifest.get("version"),
    ) != (branch, source_tag, version):
        raise ValueError("Artifact does not match the requested promotion")
    source, base, tree = (str(manifest.get(key)) for key in ("source", "base", "tree"))
    if not all(SHA.fullmatch(value) for value in (source, base, tree)):
        raise ValueError("Invalid artifact object IDs")
    source_ref = f"refs/tags/{source_tag}"
    if _git("rev-parse", f"{source_ref}^{{commit}}") != source or _remote(
        source_ref
    ) != _git("rev-parse", source_ref):
        raise ValueError("Source tag moved after preparation")
    ref = f"refs/heads/{branch}"
    tag = f"refs/tags/{version}"
    tip = _remote(ref)
    tagged = _remote(tag)
    repo = f"repos/{repository}"
    if tagged or tip != base:
        # A rerun may resume a promotion whose branch update succeeded.
        commit = tagged or tip
        _verify_commit(_api("GET", f"{repo}/git/commits/{commit}"), tree, base)
        if tagged:
            _run("git", "merge-base", "--is-ancestor", tagged, f"origin/{branch}")
            return
    else:
        _run("git", "read-tree", source)
        _run("git", "apply", "--cached", "--binary", str(artifact / "candidate.patch"))
        if _git("write-tree") != tree:
            raise ValueError("Artifact patch does not recreate the validated tree")
        _create_tree(repo, source, tree)
        result = _api(
            "POST",
            f"{repo}/git/commits",
            {
                "message": (
                    f"chore(release): promote {source_tag} to {version}\n\n"
                    f"Source: {source}"
                ),
                "tree": tree,
                "parents": [base],
            },
        )
        _verify_commit(result, tree, base)
        commit = str(result["sha"])
        if _remote(ref) != base:
            raise ValueError("Destination branch moved during publishing")
        _api(
            "PATCH", f"{repo}/git/refs/heads/{branch}", {"sha": commit, "force": False}
        )
    if _remote(ref) != commit:
        raise ValueError("Destination branch moved before tagging")
    _api("POST", f"{repo}/git/refs", {"ref": tag, "sha": commit})


def main(argv: Sequence[str] | None = None) -> int:
    """Run the selected release phase."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "publish"))
    parser.add_argument("--branch", choices=CHANNELS, required=True)
    parser.add_argument("--source-tag", required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--repository")
    args = parser.parse_args(argv)
    try:
        if args.phase == "prepare":
            prepare(
                args.root.resolve(),
                args.source_tag,
                args.branch,
                args.artifact.resolve(),
            )
        elif args.repository:
            publish(
                args.artifact.resolve(), args.branch, args.source_tag, args.repository
            )
        else:
            parser.error("publish requires --repository")
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Promotion failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
