#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Check the native runtime's skill inventory against an Ankyr checkout."""

from __future__ import annotations

import argparse
import asyncio
import base64
import contextlib
import json
import os
import re
import secrets
import shutil
import sys
from collections import defaultdict
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from typing import cast
from urllib.parse import urlencode

from build_harness import PROVIDERS
from harness.model import JsonObject, ModelError, load_marketplace, split_frontmatter
from harness.render import opencode_missing_skill_hooks
from install_skills import REPO_ROOT, Skill, collect_skills


class ProbeUnavailable(RuntimeError):
    """The runtime inventory could not be verified."""


@dataclass(frozen=True)
class ResolvedSkill:
    name: str
    description: str
    path: Path
    body: str | None = None


async def _codex_rpc(
    stdin: asyncio.StreamWriter,
    stdout: asyncio.StreamReader,
    method: str,
    params: JsonObject,
    *,
    request_id: int | None = None,
) -> JsonObject:
    message: JsonObject = {"method": method, "params": params}
    if request_id is not None:
        message["id"] = request_id
    stdin.write((json.dumps(message) + "\n").encode())
    await stdin.drain()
    if request_id is None:
        return {}

    while line := await stdout.readline():
        reply = json.loads(line)
        if not isinstance(reply, dict) or reply.get("id") != request_id:
            continue
        result = reply.get("result")
        if not isinstance(result, dict):
            raise ProbeUnavailable(f"Codex rejected {method}")
        return cast(JsonObject, result)
    raise ProbeUnavailable(f"Codex closed the connection during {method}")


def _codex_inventory(result: JsonObject, project: Path) -> list[ResolvedSkill]:
    entries = result.get("data")
    if not isinstance(entries, list) or len(entries) != 1:
        raise ProbeUnavailable("Codex returned an invalid skill inventory")
    entry = entries[0]
    if not isinstance(entry, dict) or entry.get("cwd") != str(project):
        raise ProbeUnavailable("Codex returned an inventory for a different project")
    skills = entry.get("skills")
    if entry.get("errors"):
        raise ProbeUnavailable("Codex reported errors while scanning skill sources")
    if not isinstance(skills, list):
        raise ProbeUnavailable("Codex returned an invalid skill list")
    resolved: list[ResolvedSkill] = []
    for skill in skills:
        if not isinstance(skill, dict) or not isinstance(skill.get("enabled"), bool):
            raise ProbeUnavailable("Codex returned invalid skill metadata")
        if not skill["enabled"]:
            continue
        name = skill.get("name")
        description = skill.get("description")
        path = skill.get("path")
        if not (
            isinstance(name, str)
            and isinstance(description, str)
            and isinstance(path, str)
        ):
            raise ProbeUnavailable("Codex returned incomplete skill metadata")
        resolved.append(ResolvedSkill(name, description, Path(path)))
    return resolved


async def _probe_codex(binary: str, project: Path) -> list[ResolvedSkill]:
    async with asyncio.timeout(20):
        process = await asyncio.create_subprocess_exec(
            binary,
            "app-server",
            "--stdio",
            cwd=project,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            limit=8 * 1024 * 1024,
        )
        try:
            assert process.stdin is not None and process.stdout is not None
            await _codex_rpc(
                process.stdin,
                process.stdout,
                "initialize",
                {"clientInfo": {"name": "ankyr-doctor", "version": "0.1.0"}},
                request_id=1,
            )
            await _codex_rpc(process.stdin, process.stdout, "initialized", {})
            result = await _codex_rpc(
                process.stdin,
                process.stdout,
                "skills/list",
                {"cwds": [str(project)], "forceReload": True},
                request_id=2,
            )
            return _codex_inventory(result, project)
        finally:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            await process.wait()


def _opencode_get(port: int, auth: str, route: str, project: Path) -> object:
    query = urlencode({"location[directory]": str(project)})
    with contextlib.closing(HTTPConnection("127.0.0.1", port, timeout=5)) as client:
        client.request("GET", f"/api/{route}?{query}", headers={"Authorization": auth})
        response = client.getresponse()
        if response.status != 200:
            raise ProbeUnavailable(f"OpenCode {route} returned HTTP {response.status}")
        return json.load(response)


def _opencode_inventory(result: object, project: Path) -> list[ResolvedSkill]:
    if not isinstance(result, dict):
        raise ProbeUnavailable("OpenCode returned an invalid skill inventory")
    location = result.get("location")
    if not isinstance(location, dict) or location.get("directory") != str(project):
        raise ProbeUnavailable("OpenCode returned an inventory for a different project")
    skills = result.get("data")
    if not isinstance(skills, list):
        raise ProbeUnavailable("OpenCode returned an invalid skill list")

    resolved: list[ResolvedSkill] = []
    for entry in skills:
        if not isinstance(entry, dict):
            raise ProbeUnavailable("OpenCode returned invalid skill metadata")
        name = entry.get("id")
        description = entry.get("description")
        path = entry.get("path")
        body = entry.get("content")
        if not (
            isinstance(name, str)
            and isinstance(description, str)
            and isinstance(path, str)
            and isinstance(body, str)
        ):
            raise ProbeUnavailable("OpenCode returned incomplete skill metadata")
        # Built-in skills use skill:// identifiers. Ankyr is installed on disk.
        if Path(path).is_absolute():
            resolved.append(ResolvedSkill(name, description, Path(path), body))
    return resolved


async def _probe_opencode(
    binary: str, project: Path, expected_ids: set[str]
) -> list[ResolvedSkill]:
    password = secrets.token_urlsafe(32)
    auth = base64.b64encode(f"opencode:{password}".encode()).decode()
    async with asyncio.timeout(20):
        process = await asyncio.create_subprocess_exec(
            binary,
            "serve",
            "--hostname",
            "127.0.0.1",
            "--port",
            "0",
            cwd=project,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env={
                **os.environ,
                "OPENCODE_USERNAME": "opencode",
                "OPENCODE_PASSWORD": password,
            },
        )
        try:
            assert process.stdout is not None
            while line := await process.stdout.readline():
                match = re.fullmatch(
                    rb"server listening on http://127[.]0[.]0[.]1:(\d+)\s*", line
                )
                if match:
                    port = int(match[1])
                    break
            else:
                raise ProbeUnavailable(
                    "OpenCode exited before reporting its listen port"
                )

            async def get(route: str) -> object:
                return await asyncio.to_thread(
                    _opencode_get, port, f"Basic {auth}", route, project
                )

            await get("location")
            # OpenCode v2 starts the listener before file and plugin discovery.
            for _ in range(16):
                result = _opencode_inventory(await get("skill"), project)
                if expected_ids <= {skill.name for skill in result}:
                    return result
                await asyncio.sleep(0.4)
            if not result:
                raise ProbeUnavailable("OpenCode did not report any on-disk skills")
            return result
        finally:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            await process.wait()


def _check_inventory(
    expected: list[Skill],
    resolved: list[ResolvedSkill],
    all_ids: set[str],
    source_roots: tuple[Path, ...] = (),
) -> tuple[list[str], list[str]]:
    expected_ids = {skill.skill_id for skill in expected}
    by_id: dict[str, list[ResolvedSkill]] = defaultdict(list)
    for skill in resolved:
        if skill.name in all_ids:
            by_id[skill.name].append(skill)

    sources: list[str] = []
    problems = [
        f"unexpected {skill_id}: {entry.path}"
        for skill_id in sorted(by_id.keys() - expected_ids)
        for entry in by_id[skill_id]
    ]
    for skill in expected:
        matches = by_id[skill.skill_id]
        sources.extend(f"{skill.skill_id}: {entry.path}" for entry in matches)
        if len(matches) != 1:
            issue = "missing" if not matches else "duplicate"
            problems.append(f"{issue} {skill.skill_id} ({len(matches)} sources)")
            continue

        canonical_path = skill.source / "SKILL.md"
        entry = matches[0]
        if source_roots and not any(
            entry.path.resolve().is_relative_to(root) for root in source_roots
        ):
            problems.append(f"unexpected source for {skill.skill_id}: {entry.path}")
        fields, body = split_frontmatter(
            canonical_path.read_text(encoding="utf-8"), canonical_path
        )
        try:
            _, installed_body = split_frontmatter(
                entry.path.read_text(encoding="utf-8"), entry.path
            )
        except (OSError, ModelError, UnicodeError):
            problems.append(f"unreadable resolved skill {skill.skill_id}: {entry.path}")
            continue
        if entry.description != fields.get("description"):
            problems.append(f"description differs for {skill.skill_id}")
        effective_body = entry.body if entry.body is not None else installed_body
        if effective_body.strip() != body.strip():
            problems.append(f"skill body differs for {skill.skill_id}")
    return sources, problems


def main(argv: list[str] | None = None, *, prog: str | None = None) -> int:
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("--provider", choices=(*PROVIDERS, "all"), default="all")
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument(
        "--source-root",
        type=Path,
        action="append",
        help="require the resolved paths to be within one of these roots; repeatable",
    )
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--plugin", action="append", help="plugin name; repeatable")
    selection.add_argument("--skill", action="append", help="skill ID; repeatable")
    args = parser.parse_args(argv)
    project = args.project.resolve()
    if not project.is_dir():
        parser.error(f"project directory does not exist: {project}")
    try:
        marketplace = load_marketplace(REPO_ROOT)
        all_ids = {skill.skill_id for skill in collect_skills(marketplace)}
        expected = collect_skills(
            marketplace,
            tuple(args.plugin) if args.plugin else None,
            tuple(args.skill) if args.skill else None,
        )
    except (OSError, ModelError) as exc:
        parser.error(str(exc))

    print(f"Native skill inventory for {project}")
    print("Live model context, rules, hooks and T3 sessions require separate checks.")
    requested = PROVIDERS if args.provider == "all" else (args.provider,)
    source_roots = tuple(path.resolve() for path in (args.source_root or ()))
    failed = False
    unavailable = False
    for provider in requested:
        provider_skills = expected
        blockers: dict[str, tuple[str, ...]] = {}
        if provider == "opencode":
            blockers = {
                skill.skill_id: missing
                for skill in expected
                if (missing := opencode_missing_skill_hooks(skill.source / "SKILL.md"))
            }
            provider_skills = [s for s in expected if s.skill_id not in blockers]
            for skill_id, missing in blockers.items():
                print(f"opencode: {skill_id} is unavailable ({', '.join(missing)})")
            unavailable |= bool(blockers)
        binary = shutil.which("cursor-agent" if provider == "cursor" else provider)
        try:
            if binary is None:
                raise ProbeUnavailable("runtime is not installed")
            if provider == "codex":
                resolved = asyncio.run(_probe_codex(binary, project))
            elif provider == "opencode":
                resolved = asyncio.run(
                    _probe_opencode(
                        binary, project, {skill.skill_id for skill in provider_skills}
                    )
                )
            else:
                raise ProbeUnavailable("native inventory adapter is pending")
        except (
            ProbeUnavailable,
            HTTPException,
            OSError,
            TimeoutError,
            ValueError,
        ) as exc:
            unavailable = True
            print(f"{provider}: unverified ({exc or type(exc).__name__})")
            continue

        sources, problems = _check_inventory(
            provider_skills, resolved, all_ids, source_roots
        )
        failed |= bool(problems)
        print(f"{provider}: {'mismatch' if problems else 'matched'}")
        for source in sources:
            print(f"  {source}")
        for problem in problems:
            print(f"  {problem}")
    return 1 if failed else 2 if unavailable else 0


if __name__ == "__main__":
    sys.exit(main())
