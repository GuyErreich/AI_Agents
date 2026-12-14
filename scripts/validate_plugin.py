#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Validate Cursor marketplace and plugin manifests against the on-disk tree.

Exit 0 when every listed plugin has a manifest, required fields, and
discoverable skills/rules/agents/hooks. Exit 1 and print failures otherwise.

Extra release checks (version consistency, logo, hook events, executable bits,
reference links, stray artifacts, context budget) always run.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import cast

from frontmatter import parse_frontmatter as _parse_frontmatter_impl

type JsonPrimitive = str | int | float | bool | None
type JsonValue = JsonPrimitive | list["JsonValue"] | dict[str, "JsonValue"]
type JsonObject = dict[str, JsonValue]


REPO_ROOT = Path(__file__).resolve().parents[1]
MARKETPLACE_PATH = REPO_ROOT / ".cursor-plugin" / "marketplace.json"
CROSS_PLUGIN_REFS_BASELINE_PATH = (
    REPO_ROOT / "scripts" / "cross_plugin_refs_baseline.json"
)
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"
KEBAB = re.compile(r"^[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")
VERSION_RE = re.compile(
    r'^version\s*=\s*["\']([^"\']+)["\']\s*$',
    re.MULTILINE,
)
MD_LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")
ALWAYS_APPLY_RE = re.compile(
    r"^alwaysApply:\s*(true|false)\s*$",
    re.MULTILINE | re.IGNORECASE,
)
EXTENDS_HEADING_RE = re.compile(r"^## Extends\s*$", re.MULTILINE)
HARD_SKILL_LOAD_RE = re.compile(
    r"^Load `skills/[^`]+/SKILL\.md` first",
    re.MULTILINE,
)
LOCAL_SKILL_CLAIM_RE = re.compile(
    r"this plugin's `skills/([a-z0-9][a-z0-9.-]*)(?:/SKILL\.md)?`",
    re.IGNORECASE,
)
SKILLS_PATH_REF_RE = re.compile(
    r"(?<![a-z0-9_-])skills/([a-z0-9](?:[a-z0-9.-]*[a-z0-9])?)"
)
BACKTICK_SKILL_REF_RE = re.compile(r"`([a-z0-9](?:[a-z0-9.-]*[a-z0-9])?)`")

# Cursor-documented hook events (plugins reference).
KNOWN_HOOK_EVENTS = frozenset(
    {
        "sessionStart",
        "sessionEnd",
        "preToolUse",
        "postToolUse",
        "postToolUseFailure",
        "subagentStart",
        "subagentStop",
        "beforeShellExecution",
        "afterShellExecution",
        "beforeMCPExecution",
        "afterMCPExecution",
        "beforeReadFile",
        "afterFileEdit",
        "beforeSubmitPrompt",
        "preCompact",
        "stop",
        "afterAgentResponse",
        "afterAgentThought",
        "beforeTabFileRead",
        "afterTabFileEdit",
        "workspaceOpen",
    }
)

# Soft budget: always-applied rules inject into every session.
MAX_ALWAYS_APPLY_RULES = 12
MAX_ALWAYS_APPLY_BYTES = 48_000

STRAY_SUFFIXES = (".pyc",)


def _load_json(path: Path) -> JsonValue:
    """Parse JSON or raise a tagged error string."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"missing {path.relative_to(REPO_ROOT)}") from None
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON {path.relative_to(REPO_ROOT)}: {exc}") from exc
    return cast(JsonValue, data)


def _frontmatter(path: Path) -> dict[str, str]:
    """Return simple ``key: value`` pairs from YAML frontmatter."""
    return _parse_frontmatter_impl(path.read_text(encoding="utf-8"))


def _rel(path: Path) -> str:
    """Return a path relative to the repo root when possible."""
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return path.as_posix()


def _pyproject_version() -> str:
    text = PYPROJECT_PATH.read_text(encoding="utf-8")
    match = VERSION_RE.search(text)
    if not match:
        raise ValueError(f"{_rel(PYPROJECT_PATH)}: missing version")
    version = match.group(1)
    assert isinstance(version, str)
    return version


def _git_ls_files_mode(path: Path) -> str | None:
    """Return the git index mode for ``path``, or None if untracked."""
    try:
        result = subprocess.run(
            ["git", "ls-files", "-s", "--", str(path.relative_to(REPO_ROOT))],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if result.returncode != 0 or not result.stdout.strip():
        return None
    # Format: <mode> <sha> <stage>\t<path>
    return result.stdout.split(None, 1)[0]


def _expect_tag_version() -> str | None:
    """Optional expected version from RELEASE_TAG / GITHUB_REF_NAME.

    Channel tags from Action-Semver-Control keep their suffixes (``-dev``,
    ``-rc``) and must match ``pyproject.toml`` exactly.
    """
    for key in ("RELEASE_TAG", "GITHUB_REF_NAME"):
        raw = os.environ.get(key, "").strip()
        if not raw:
            continue
        tag = raw.removeprefix("refs/tags/")
        if re.fullmatch(r"\d+\.\d+\.\d+(?:-(?:dev|rc))?", tag):
            return tag
    return None


def check_skill_identity(skill_files: list[Path], errors: list[str]) -> None:
    """Require unique skill folders and frontmatter ``name`` == parent folder."""
    seen: dict[str, Path] = {}
    for skill in skill_files:
        meta = _frontmatter(skill)
        folder = skill.parent.name
        name = meta.get("name") or ""
        if name and name != folder:
            errors.append(
                f"{_rel(skill)}: frontmatter name {name!r} != parent folder {folder!r}"
            )
        previous = seen.get(folder)
        if previous is not None:
            errors.append(
                f"{_rel(skill.parent)}: duplicate skill folder name {folder!r} "
                f"(also {_rel(previous)})"
            )
            continue
        seen[folder] = skill.parent


def check_no_hard_skill_deps(skill_files: list[Path], errors: list[str]) -> None:
    """Reject ``## Extends`` and hard first-step skill loads."""
    for skill in skill_files:
        text = skill.read_text(encoding="utf-8")
        if EXTENDS_HEADING_RE.search(text):
            errors.append(f"{_rel(skill)}: hard ## Extends heading (use ## Foundation)")
        if HARD_SKILL_LOAD_RE.search(text):
            errors.append(
                f"{_rel(skill)}: hard Load skills/.../SKILL.md first "
                "(use a Foundation resolution pointer)"
            )


def check_no_extends_in_description(skill_files: list[Path], errors: list[str]) -> None:
    """Reject leftover ``Extends <x>.`` in skill frontmatter descriptions."""
    for skill in skill_files:
        description = _frontmatter(skill).get("description") or ""
        if "Extends " in description:
            errors.append(
                f"{_rel(skill)}: frontmatter description must not contain 'Extends '"
            )


def check_local_skill_claims(
    plugin_root: Path,
    text_files: list[Path],
    errors: list[str],
) -> None:
    """Reject ``this plugin's skills/<name>`` when ``<name>`` is not in this plugin."""
    skills_dir = plugin_root / "skills"
    local_names: set[str] = set()
    if skills_dir.is_dir():
        for child in skills_dir.iterdir():
            if child.is_dir() and (child / "SKILL.md").is_file():
                local_names.add(child.name)
    for path in text_files:
        text = path.read_text(encoding="utf-8")
        for match in LOCAL_SKILL_CLAIM_RE.finditer(text):
            claimed = match.group(1)
            if claimed not in local_names:
                errors.append(
                    f"{_rel(path)}: claims this plugin's skills/{claimed} "
                    f"but that skill is not in {_rel(plugin_root)}"
                )


def _build_skill_owner_map(plugin_dirs: list[Path]) -> dict[str, str]:
    """Map each discovered skill folder name to its owning plugin name."""
    owners: dict[str, str] = {}
    for plugin_dir in plugin_dirs:
        skills_dir = plugin_dir / "skills"
        if not skills_dir.is_dir():
            continue
        for child in sorted(skills_dir.iterdir()):
            if child.is_dir() and (child / "SKILL.md").is_file():
                owners.setdefault(child.name, plugin_dir.name)
    return owners


def _find_cross_plugin_refs(
    text: str,
    plugin_name: str,
    skill_owners: dict[str, str],
) -> list[str]:
    """Return referenced external skill names found via skills/ paths or backticks."""
    found: list[str] = []
    for regex in (SKILLS_PATH_REF_RE, BACKTICK_SKILL_REF_RE):
        for match in regex.finditer(text):
            skill_name = match.group(1)
            owner = skill_owners.get(skill_name)
            if owner is not None and owner not in {plugin_name, "ankyr"}:
                found.append(skill_name)
    return found


def _load_cross_plugin_baseline(
    baseline_path: Path,
    *,
    repo_root: Path,
    errors: list[str],
) -> dict[str, int] | None:
    """Load per-file cross-plugin reference count baseline JSON."""
    try:
        rel_baseline = baseline_path.relative_to(repo_root).as_posix()
    except ValueError:
        rel_baseline = baseline_path.as_posix()
    try:
        raw = json.loads(baseline_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        errors.append(f"missing {rel_baseline}")
        return None
    except json.JSONDecodeError as exc:
        errors.append(f"invalid JSON {rel_baseline}: {exc}")
        return None
    if not isinstance(raw, dict):
        errors.append(f"{rel_baseline}: root must be an object")
        return None
    baseline_raw = cast(dict[object, object], raw)
    baseline: dict[str, int] = {}
    for key, value in baseline_raw.items():
        if (
            not isinstance(key, str)
            or isinstance(value, bool)
            or not isinstance(value, int)
            or value <= 0
        ):
            errors.append(
                f"{rel_baseline}: entry {key!r} must map to a positive integer"
            )
            return None
        baseline[key] = value
    return baseline


def check_cross_plugin_skill_refs(
    plugin_dirs: list[Path],
    errors: list[str],
    *,
    repo_root: Path = REPO_ROOT,
    baseline_path: Path | None = CROSS_PLUGIN_REFS_BASELINE_PATH,
    baseline: dict[str, int] | None = None,
) -> None:
    """Reject cross-plugin skill refs beyond the ratcheting per-file baseline.

    A plugin may name only its own skills or core ``ankyr`` skills.
    """
    if baseline is None:
        if baseline_path is None:
            resolved_baseline: dict[str, int] = {}
        else:
            loaded = _load_cross_plugin_baseline(
                baseline_path, repo_root=repo_root, errors=errors
            )
            if loaded is None:
                return
            resolved_baseline = loaded
    else:
        resolved_baseline = dict(baseline)

    skill_owners = _build_skill_owner_map(plugin_dirs)
    seen_files: set[str] = set()
    for plugin_dir in sorted(plugin_dirs, key=lambda path: path.name):
        plugin_name = plugin_dir.name
        for path in sorted(plugin_dir.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in {".md", ".mdc"}:
                continue
            if path.relative_to(plugin_dir).parts[:1] == ("claude-agents",):
                # Generated Claude copies restate a canonical file; the
                # canonical file is scanned and ratcheted on its own.
                continue
            try:
                rel = path.relative_to(repo_root).as_posix()
            except ValueError:
                rel = path.as_posix()
            seen_files.add(rel)
            refs = _find_cross_plugin_refs(
                path.read_text(encoding="utf-8"),
                plugin_name,
                skill_owners,
            )
            actual = len(refs)
            expected = resolved_baseline.get(rel, 0)
            if actual > expected:
                unique = ", ".join(sorted(set(refs)))
                if expected == 0:
                    errors.append(
                        f"{rel}: {actual} cross-plugin skill reference(s) ({unique}) "
                        "— only own plugin or core 'ankyr' allowed"
                    )
                else:
                    errors.append(
                        f"{rel}: {actual} cross-plugin skill reference(s) exceeds "
                        f"baseline {expected} ({unique})"
                    )
            elif actual < expected:
                errors.append(
                    f"{rel}: {actual} cross-plugin skill reference(s) below "
                    f"baseline {expected} — shrink the baseline"
                )

    for rel, expected in sorted(resolved_baseline.items()):
        if rel not in seen_files:
            errors.append(
                f"{rel}: 0 cross-plugin skill reference(s) below "
                f"baseline {expected} — shrink the baseline"
            )


def check_version_consistency(plugin_root: Path, errors: list[str]) -> None:
    """Require pyproject, plugin.json, marketplace metadata, and tag to agree."""
    try:
        expected = _pyproject_version()
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
        return

    manifest_path = plugin_root / ".cursor-plugin" / "plugin.json"
    try:
        manifest_raw = _load_json(manifest_path)
    except ValueError as exc:
        errors.append(str(exc))
        return
    if not isinstance(manifest_raw, dict):
        errors.append(f"{_rel(manifest_path)}: root must be an object")
        return
    plugin_ver = str(manifest_raw.get("version") or "")
    if plugin_ver != expected:
        errors.append(
            f"{_rel(manifest_path)}: version {plugin_ver!r} != pyproject {expected!r}"
        )

    try:
        marketplace = _load_json(MARKETPLACE_PATH)
    except ValueError as exc:
        errors.append(str(exc))
        return
    metadata = marketplace.get("metadata") if isinstance(marketplace, dict) else None
    market_ver = ""
    if isinstance(metadata, dict):
        market_ver = str(metadata.get("version") or "")
    if market_ver != expected:
        errors.append(
            f"{_rel(MARKETPLACE_PATH)}: metadata.version {market_ver!r} != "
            f"pyproject {expected!r}"
        )

    tag_ver = _expect_tag_version()
    if tag_ver is not None and tag_ver != expected:
        errors.append(f"release tag version {tag_ver!r} != pyproject {expected!r}")


def _is_unsafe_path(value: str) -> bool:
    """Return True when ``value`` looks like an absolute or escaping path."""
    if not value or value.startswith(("http://", "https://", "mailto:")):
        return False
    if value.startswith(("/", "\\", "~")):
        return True
    parts = Path(value).parts
    return ".." in parts


def _collect_path_like_strings(
    node: JsonValue, *, prefix: str = ""
) -> list[tuple[str, str]]:
    """Walk JSON and collect string values that look like file paths."""
    found: list[tuple[str, str]] = []
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{prefix}.{key}" if prefix else key
            # Manifest path fields and nested path references.
            if isinstance(value, str) and key in {
                "logo",
                "rules",
                "skills",
                "agents",
                "hooks",
                "commands",
                "mcpServers",
                "source",
                "pluginRoot",
            }:
                found.append((path, value))
            else:
                found.extend(_collect_path_like_strings(value, prefix=path))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            found.extend(_collect_path_like_strings(value, prefix=f"{prefix}[{index}]"))
    return found


def check_manifest_paths(
    label: str,
    document: JsonObject,
    errors: list[str],
) -> None:
    """Reject absolute paths and ``..`` segments in manifest path fields."""
    for field, value in _collect_path_like_strings(document):
        if _is_unsafe_path(value):
            errors.append(
                f"{label}: {field} must be a relative path without '..' (got {value!r})"
            )


def check_readme(errors: list[str]) -> None:
    """Require a root README for marketplace submission."""
    readme = REPO_ROOT / "README.md"
    if not readme.is_file():
        errors.append("README.md: missing (required for marketplace submission)")
        return
    if not readme.read_text(encoding="utf-8").strip():
        errors.append("README.md: empty (required for marketplace submission)")


def check_logo(plugin_root: Path, manifest: JsonObject, errors: list[str]) -> None:
    """Require a committed logo referenced by relative path."""
    logo = str(manifest.get("logo") or "").strip()
    if not logo:
        errors.append(
            f"{_rel(plugin_root / '.cursor-plugin' / 'plugin.json')}: "
            "logo is required (relative path to committed asset)"
        )
        return
    if logo.startswith(("http://", "https://")):
        errors.append(
            f"{_rel(plugin_root / '.cursor-plugin' / 'plugin.json')}: "
            "logo must be a relative path in the repo, not a URL"
        )
        return
    if _is_unsafe_path(logo):
        errors.append(
            f"{_rel(plugin_root / '.cursor-plugin' / 'plugin.json')}: "
            f"logo must be a relative path without '..' (got {logo!r})"
        )
        return
    logo_path = (plugin_root / logo).resolve()
    if not logo_path.is_file():
        errors.append(f"{_rel(plugin_root)}: logo not found: {logo}")
        return
    mode = _git_ls_files_mode(logo_path)
    in_ci = bool(os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"))
    if mode is None and (REPO_ROOT / ".git").exists() and in_ci:
        # Allow untracked during local authoring; CI checkout is always tracked.
        errors.append(f"{_rel(logo_path)}: logo is not tracked by git")


def check_hook_events(
    hooks_path: Path,
    events: JsonObject,
    errors: list[str],
) -> None:
    """Reject unknown hook event names."""
    for event in events:
        if event not in KNOWN_HOOK_EVENTS:
            errors.append(
                f"{_rel(hooks_path)}: unknown hook event {event!r} "
                f"(known: {', '.join(sorted(KNOWN_HOOK_EVENTS))})"
            )


_INTERPRETERS = frozenset(
    {
        "bash",
        "sh",
        "python",
        "python3",
        "uv",
    }
)


def check_executable_bits(
    plugin_root: Path,
    events: JsonObject,
    errors: list[str],
) -> None:
    """Reject git ``100755`` hook files and require interpreter-prefixed commands.

    Repo convention: keep hooks as ``100644`` and invoke them with
    ``bash ./hooks/run-python.sh``. Action-Semver-Control can publish executable
    modes via a verified REST fallback, but this plugin still standardizes on
    non-executable hooks so Cursor does not depend on ``+x``.
    """
    hooks_dir = plugin_root / "hooks"
    if hooks_dir.is_dir():
        for path in sorted(hooks_dir.rglob("*")):
            if not path.is_file():
                continue
            mode = _git_ls_files_mode(path)
            if mode == "100755":
                errors.append(
                    f"{_rel(path)}: git mode 100755 (hooks stay non-executable; "
                    "invoke via bash ./hooks/run-python.sh)"
                )

    hooks_json = plugin_root / "hooks" / "hooks.json"
    for event, entries in events.items():
        if not isinstance(entries, list):
            continue
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                continue
            command = str(entry.get("command") or "").strip()
            if not command:
                continue
            parts = command.split()
            if parts[0] not in _INTERPRETERS:
                loc = f"hooks.{event}[{index}]"
                errors.append(
                    f"{_rel(hooks_json)}: {loc} must start with an interpreter "
                    "(bash/sh/python) so the script can stay non-executable"
                )


def check_reference_links(plugin_root: Path, errors: list[str]) -> None:
    """Fail when markdown relative links under skills/rules/agents are broken."""
    roots = [
        plugin_root / "skills",
        plugin_root / "rules",
        plugin_root / "agents",
    ]
    for root in roots:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix.lower() not in {".md", ".mdc", ".markdown"}:
                continue
            text = path.read_text(encoding="utf-8")
            for _label, target in MD_LINK_RE.findall(text):
                target = target.strip()
                if not target or target.startswith(
                    ("http://", "https://", "mailto:", "#")
                ):
                    continue
                # Strip anchors.
                file_part = target.split("#", 1)[0]
                if not file_part:
                    continue
                resolved = (path.parent / file_part).resolve()
                try:
                    resolved.relative_to(plugin_root.resolve())
                except ValueError:
                    errors.append(f"{_rel(path)}: link escapes plugin root: {target}")
                    continue
                if not resolved.exists():
                    errors.append(f"{_rel(path)}: broken link: {target}")


def _git_ignored(path: Path) -> bool:
    """Return True when git would ignore ``path`` (local caches are OK)."""
    if not (REPO_ROOT / ".git").exists():
        return False
    try:
        rel = str(path.relative_to(REPO_ROOT))
    except ValueError:
        # Paths outside the repo (unit-test fixtures) are never gitignored.
        return False
    try:
        result = subprocess.run(
            [
                "git",
                "check-ignore",
                "-q",
                "--",
                rel,
            ],
            cwd=REPO_ROOT,
            check=False,
            capture_output=True,
        )
    except OSError:
        return False
    return result.returncode == 0


def check_stray_artifacts(plugin_root: Path, errors: list[str]) -> None:
    """Reject cache / state / test paths that would ship (tracked / not gitignored)."""
    hooks_tests = plugin_root / "hooks" / "tests"
    if hooks_tests.is_dir():
        errors.append(
            f"{_rel(hooks_tests)}: hooks/tests must not ship — keep tests under "
            "repo tests/ only"
        )
    for path in plugin_root.rglob("*"):
        if _git_ignored(path):
            continue
        rel = path.relative_to(plugin_root).as_posix()
        if path.is_dir() and path.name in {"__pycache__", ".pytest_cache"}:
            errors.append(f"{_rel(path)}: stray cache directory must not ship")
        if rel.startswith("hooks/state/") or rel == "hooks/state":
            errors.append(f"{_rel(path)}: hooks/state must not ship")
        if path.is_file() and path.suffix in STRAY_SUFFIXES:
            errors.append(f"{_rel(path)}: stray bytecode must not ship")


def check_context_budget(plugin_root: Path, errors: list[str]) -> None:
    """Fail when always-applied rules exceed the soft context budget."""
    rules_dir = plugin_root / "rules"
    if not rules_dir.is_dir():
        return
    always: list[Path] = []
    total_bytes = 0
    for path in sorted(rules_dir.rglob("*.mdc")):
        text = path.read_text(encoding="utf-8")
        match = ALWAYS_APPLY_RE.search(text)
        if match and match.group(1).lower() == "true":
            always.append(path)
            total_bytes += len(text.encode("utf-8"))
    if len(always) > MAX_ALWAYS_APPLY_RULES:
        errors.append(
            f"{_rel(plugin_root)}: {len(always)} alwaysApply rules "
            f"(max {MAX_ALWAYS_APPLY_RULES})"
        )
    if total_bytes > MAX_ALWAYS_APPLY_BYTES:
        errors.append(
            f"{_rel(plugin_root)}: alwaysApply rules total {total_bytes} bytes "
            f"(max {MAX_ALWAYS_APPLY_BYTES})"
        )


def check_pep723_scripts(
    plugin_root: Path,
    events: JsonObject,
    errors: list[str],
) -> None:
    """Runnable hook entrypoints need PEP 723 metadata for ``uv run --script``.

    Library modules (``_*.py``) are imported by entrypoints and must NOT use
    isolated PEP 723 script mode — that breaks sibling imports under ``ty``.
    Always require metadata for ``hooks.json`` targets plus ``review_loop_init.py``.
    """
    hooks_dir = plugin_root / "hooks"
    required: set[Path] = set()
    if hooks_dir.is_dir():
        init_script = hooks_dir / "review_loop_init.py"
        if init_script.is_file():
            required.add(init_script.resolve())
        for script_path in hooks_dir.glob("*.py"):
            # Skip private library modules.
            if script_path.name.startswith("_"):
                continue
            required.add(script_path.resolve())
    for entries in events.values():
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            command = str(entry.get("command") or "").strip()
            parts = command.split()
            if len(parts) < 2:
                continue
            script_name = parts[-1]
            if not script_name.endswith(".py"):
                continue
            script_path = (plugin_root / "hooks" / script_name).resolve()
            if not script_path.is_file():
                errors.append(
                    f"{_rel(plugin_root / 'hooks' / script_name)}: "
                    "referenced in hooks.json but missing"
                )
                continue
            required.add(script_path)
    for script_path in sorted(required):
        text = script_path.read_text(encoding="utf-8")
        if "# /// script" not in text:
            errors.append(
                f"{_rel(script_path)}: missing PEP 723 script metadata "
                "(required for uv run --script)"
            )


def validate_plugin(plugin_root: Path, errors: list[str]) -> None:
    """Check one Cursor plugin directory."""
    manifest_path = plugin_root / ".cursor-plugin" / "plugin.json"
    try:
        manifest = _load_json(manifest_path)
    except ValueError as exc:
        errors.append(str(exc))
        return
    if not isinstance(manifest, dict):
        errors.append(f"{_rel(manifest_path)}: root must be an object")
        return

    name = str(manifest.get("name") or "")
    if not name or not KEBAB.match(name):
        errors.append(f"{_rel(manifest_path)}: name must be lowercase kebab-case")
    if not str(manifest.get("description") or "").strip():
        errors.append(f"{_rel(manifest_path)}: description is required")

    check_manifest_paths(_rel(manifest_path), manifest, errors)
    check_logo(plugin_root, manifest, errors)
    check_codex_manifest(plugin_root, errors)
    check_opencode_package(plugin_root, errors)

    skills_dir = plugin_root / "skills"
    skill_files = sorted(skills_dir.rglob("SKILL.md")) if skills_dir.is_dir() else []
    if not skill_files:
        errors.append(f"{_rel(plugin_root)}: no skills/**/SKILL.md found")
    for skill in skill_files:
        meta = _frontmatter(skill)
        if not meta.get("name"):
            errors.append(f"{_rel(skill)}: missing frontmatter name")
        if not meta.get("description"):
            errors.append(f"{_rel(skill)}: missing frontmatter description")
    check_skill_identity(skill_files, errors)
    check_no_hard_skill_deps(skill_files, errors)
    check_no_extends_in_description(skill_files, errors)

    rules_dir = plugin_root / "rules"
    rule_files = sorted(rules_dir.rglob("*.mdc")) if rules_dir.is_dir() else []
    if not rule_files:
        errors.append(f"{_rel(plugin_root)}: no rules/**/*.mdc found")
    for rule in rule_files:
        meta = _frontmatter(rule)
        if not meta.get("description"):
            errors.append(f"{_rel(rule)}: missing frontmatter description")

    agents_dir = plugin_root / "agents"
    agent_files: list[Path] = []
    if agents_dir.is_dir():
        for agent in sorted(agents_dir.glob("*.md")):
            agent_files.append(agent)
            meta = _frontmatter(agent)
            if not meta.get("name"):
                errors.append(f"{_rel(agent)}: missing frontmatter name")
            if not meta.get("description"):
                errors.append(f"{_rel(agent)}: missing frontmatter description")

    claim_files = [*skill_files, *rule_files, *agent_files]
    check_local_skill_claims(plugin_root, claim_files, errors)

    hooks_rel = str(manifest.get("hooks") or "").strip()
    if not hooks_rel:
        check_version_consistency(plugin_root, errors)
        check_reference_links(plugin_root, errors)
        check_stray_artifacts(plugin_root, errors)
        check_context_budget(plugin_root, errors)
        return
    hooks_path = (plugin_root / hooks_rel).resolve()
    if not hooks_path.is_file():
        errors.append(f"{_rel(plugin_root)}: hooks file missing ({hooks_rel})")
        check_version_consistency(plugin_root, errors)
        check_reference_links(plugin_root, errors)
        check_stray_artifacts(plugin_root, errors)
        check_context_budget(plugin_root, errors)
        return
    try:
        hooks_doc = _load_json(hooks_path)
    except ValueError as exc:
        errors.append(str(exc))
        return
    events = hooks_doc.get("hooks") if isinstance(hooks_doc, dict) else None
    if not isinstance(events, dict):
        errors.append(f"{_rel(hooks_path)}: hooks.hooks must be an object")
        return

    check_hook_events(hooks_path, events, errors)
    check_executable_bits(plugin_root, events, errors)
    check_pep723_scripts(plugin_root, events, errors)

    for event, entries in events.items():
        if not isinstance(entries, list):
            errors.append(f"{_rel(hooks_path)}: hooks.{event} must be a list")
            continue
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                loc = f"hooks.{event}[{index}]"
                errors.append(f"{_rel(hooks_path)}: {loc} must be an object")
                continue
            command = str(entry.get("command") or "").strip()
            if not command:
                loc = f"hooks.{event}[{index}]"
                errors.append(f"{_rel(hooks_path)}: {loc} missing command")
                continue
            parts = command.split()
            script = parts[0]
            if script in _INTERPRETERS:
                # e.g. bash ./hooks/run-python.sh … — resolve the script path.
                if len(parts) < 2:
                    loc = f"hooks.{event}[{index}]"
                    errors.append(
                        f"{_rel(hooks_path)}: {loc} missing script after {script}"
                    )
                    continue
                script = parts[1]
            script_path = (plugin_root / script).resolve()
            if not script_path.is_file():
                loc = f"hooks.{event}[{index}]"
                errors.append(f"{_rel(hooks_path)}: {loc} command not found: {script}")

    check_version_consistency(plugin_root, errors)
    check_reference_links(plugin_root, errors)
    check_stray_artifacts(plugin_root, errors)
    check_context_budget(plugin_root, errors)
    check_claude_manifest(plugin_root, errors)


def check_claude_manifest(plugin_root: Path, errors: list[str]) -> None:
    """Check the generated Claude manifest when it exists."""
    path = plugin_root / ".claude-plugin" / "plugin.json"
    if not path.is_file():
        return
    try:
        data = _load_json(path)
    except ValueError as exc:
        errors.append(str(exc))
        return
    if not isinstance(data, dict):
        errors.append(f"{_rel(path)}: root must be an object")
        return
    if str(data.get("name") or "") != plugin_root.name:
        errors.append(f"{_rel(path)}: name must match the directory")
    try:
        expected = _pyproject_version()
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
        return
    if str(data.get("version") or "") != expected:
        errors.append(f"{_rel(path)}: version must be {expected}")
    agents = data.get("agents")
    if agents is not None:
        if not isinstance(agents, list):
            errors.append(f"{_rel(path)}: agents must be a list")
            return
        for entry in agents:
            rel = str(entry)
            target = (plugin_root / rel).resolve()
            if not target.is_file():
                errors.append(f"{_rel(path)}: agent path not found: {rel}")


def check_claude_marketplace(errors: list[str]) -> None:
    """Check the root Claude marketplace entries resolve to plugin dirs."""
    path = REPO_ROOT / ".claude-plugin" / "marketplace.json"
    if not path.is_file():
        return
    try:
        data = _load_json(path)
    except ValueError as exc:
        errors.append(str(exc))
        return
    if not isinstance(data, dict):
        errors.append(f"{_rel(path)}: root must be an object")
        return
    plugins = data.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        errors.append(f"{_rel(path)}: plugins must be a non-empty list")
        return
    for index, entry in enumerate(plugins):
        if not isinstance(entry, dict):
            errors.append(f"{_rel(path)}: plugins[{index}] must be an object")
            continue
        source = str(entry.get("source") or "")
        if not source.startswith("./") or ".." in source:
            errors.append(
                f"{_rel(path)}: plugins[{index}].source must be a relative path"
            )
            continue
        if not (REPO_ROOT / source[2:]).is_dir():
            errors.append(f"{_rel(path)}: plugins[{index}].source not found: {source}")


def check_codex_manifest(plugin_root: Path, errors: list[str]) -> None:
    """Check the generated portable Codex manifest when it exists."""
    path = plugin_root / "plugin.json"
    if not path.is_file():
        return
    try:
        data = _load_json(path)
    except ValueError as exc:
        errors.append(str(exc))
        return
    if not isinstance(data, dict):
        errors.append(f"{_rel(path)}: root must be an object")
        return
    if str(data.get("name") or "") != plugin_root.name:
        errors.append(f"{_rel(path)}: name must match the directory")
    try:
        expected = _pyproject_version()
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
        return
    if str(data.get("version") or "") != expected:
        errors.append(f"{_rel(path)}: version must be {expected}")
    extensions = data.get("extensions")
    openai = extensions.get("com.openai") if isinstance(extensions, dict) else None
    if not isinstance(openai, dict):
        errors.append(f"{_rel(path)}: extensions.com.openai is required")
        return
    hooks_rel = openai.get("hooks")
    if hooks_rel is not None:
        if not isinstance(hooks_rel, str) or not hooks_rel.startswith("./"):
            errors.append(f"{_rel(path)}: hooks must be a ./-relative path")
            return
        if ".." in Path(hooks_rel).parts:
            errors.append(f"{_rel(path)}: hooks must stay inside the plugin root")
            return
        if not (plugin_root / hooks_rel[2:]).is_file():
            errors.append(f"{_rel(path)}: hooks path not found: {hooks_rel}")


def check_codex_marketplace(errors: list[str]) -> None:
    """Check the root Codex marketplace entries resolve to plugin dirs."""
    path = REPO_ROOT / ".agents" / "plugins" / "marketplace.json"
    if not path.is_file():
        return
    try:
        data = _load_json(path)
    except ValueError as exc:
        errors.append(str(exc))
        return
    if not isinstance(data, dict):
        errors.append(f"{_rel(path)}: root must be an object")
        return
    plugins = data.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        errors.append(f"{_rel(path)}: plugins must be a non-empty list")
        return
    for index, entry in enumerate(plugins):
        if not isinstance(entry, dict):
            errors.append(f"{_rel(path)}: plugins[{index}] must be an object")
            continue
        source = entry.get("source")
        rel = source.get("path") if isinstance(source, dict) else source
        if not isinstance(rel, str) or not rel.startswith("./") or ".." in rel:
            errors.append(
                f"{_rel(path)}: plugins[{index}].source.path must be a relative path"
            )
            continue
        if not (REPO_ROOT / rel[2:]).is_dir():
            errors.append(
                f"{_rel(path)}: plugins[{index}].source.path not found: {rel}"
            )
        policy = entry.get("policy")
        if not isinstance(policy, dict) or not policy.get("installation"):
            errors.append(
                f"{_rel(path)}: plugins[{index}].policy.installation is required"
            )


def check_opencode_package(plugin_root: Path, errors: list[str]) -> None:
    """Check the generated OpenCode package when it exists."""
    package_dir = REPO_ROOT / "dist" / "opencode" / plugin_root.name
    path = package_dir / "package.json"
    if not path.is_file():
        return
    try:
        data = _load_json(path)
    except ValueError as exc:
        errors.append(str(exc))
        return
    if not isinstance(data, dict):
        errors.append(f"{_rel(path)}: root must be an object")
        return
    if str(data.get("name") or "") != f"opencode-{plugin_root.name}":
        errors.append(f"{_rel(path)}: name must be opencode-{plugin_root.name}")
    try:
        expected = _pyproject_version()
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
        return
    if str(data.get("version") or "") != expected:
        errors.append(f"{_rel(path)}: version must be {expected}")
    exports = data.get("exports")
    entry = exports.get(".") if isinstance(exports, dict) else None
    if entry != "./index.ts":
        errors.append(f"{_rel(path)}: exports['.'] must be ./index.ts")
        return
    index_path = package_dir / "index.ts"
    if not index_path.is_file():
        errors.append(f"{_rel(index_path)}: generated entry point missing")
        return
    text = index_path.read_text(encoding="utf-8")
    if "Plugin.define" not in text:
        errors.append(f"{_rel(index_path)}: must use Plugin.define")
    if (plugin_root / "hooks" / "hooks.yaml").is_file() and not (
        package_dir / "hooks" / "run-python.sh"
    ).is_file():
        errors.append(
            f"{_rel(package_dir / 'hooks' / 'run-python.sh')}: "
            "bundled hook runner missing"
        )


def check_generated_drift(errors: list[str]) -> None:
    """Fail when committed generated files differ from the neutral tree."""
    import build_harness
    from harness.model import ModelError, load_marketplace

    try:
        marketplace = load_marketplace(REPO_ROOT)
        version = build_harness.project_version(REPO_ROOT)
        outputs = build_harness.build_outputs(marketplace, version, "all")
    except ModelError as exc:
        errors.append(f"neutral tree: {exc}")
        return
    drifted = build_harness.check_outputs(outputs)
    for path in drifted + build_harness.stale_outputs(outputs):
        errors.append(
            f"{_rel(path)}: generated file is stale; run "
            "`uv run python scripts/build_harness.py`"
        )


def main() -> int:
    """Validate marketplace.json and every plugin it lists."""
    errors: list[str] = []
    check_generated_drift(errors)
    check_claude_marketplace(errors)
    check_codex_marketplace(errors)
    check_readme(errors)
    try:
        marketplace = _load_json(MARKETPLACE_PATH)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    if not isinstance(marketplace, dict):
        print(f"{_rel(MARKETPLACE_PATH)}: root must be an object", file=sys.stderr)
        return 1
    if not KEBAB.match(str(marketplace.get("name") or "")):
        errors.append(f"{_rel(MARKETPLACE_PATH)}: name must be lowercase kebab-case")
    owner = marketplace.get("owner")
    if not isinstance(owner, dict) or not str(owner.get("name") or "").strip():
        errors.append(f"{_rel(MARKETPLACE_PATH)}: owner.name is required")

    check_manifest_paths(_rel(MARKETPLACE_PATH), marketplace, errors)

    metadata = marketplace.get("metadata")
    plugin_root = metadata.get("pluginRoot") if isinstance(metadata, dict) else None
    plugin_root_prefix = Path(str(plugin_root or "."))
    plugins = marketplace.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        errors.append(f"{_rel(MARKETPLACE_PATH)}: plugins must be a non-empty list")
    else:
        seen_names: set[str] = set()
        validated_plugin_dirs: list[Path] = []
        for index, entry in enumerate(plugins):
            if not isinstance(entry, dict):
                errors.append(
                    f"{_rel(MARKETPLACE_PATH)}: plugins[{index}] must be an object"
                )
                continue
            plugin_name = str(entry.get("name") or "").strip()
            if plugin_name:
                if not KEBAB.match(plugin_name):
                    errors.append(
                        f"{_rel(MARKETPLACE_PATH)}: plugins[{index}].name "
                        "must be lowercase kebab-case"
                    )
                if plugin_name in seen_names:
                    errors.append(
                        f"{_rel(MARKETPLACE_PATH)}: duplicate plugin name "
                        f"{plugin_name!r}"
                    )
                seen_names.add(plugin_name)
            if not str(entry.get("description") or "").strip():
                errors.append(
                    f"{_rel(MARKETPLACE_PATH)}: plugins[{index}].description "
                    "is required"
                )
            source = str(entry.get("source") or "").strip()
            if not source:
                errors.append(
                    f"{_rel(MARKETPLACE_PATH)}: plugins[{index}] missing source"
                )
                continue
            if _is_unsafe_path(source):
                errors.append(
                    f"{_rel(MARKETPLACE_PATH)}: plugins[{index}].source "
                    f"must be a relative path without '..' (got {source!r})"
                )
                continue
            plugin_dir = (REPO_ROOT / plugin_root_prefix / source).resolve()
            if not plugin_dir.is_dir():
                errors.append(
                    f"{_rel(MARKETPLACE_PATH)}: plugins[{index}] "
                    f"source not found: {source}"
                )
                continue
            validated_plugin_dirs.append(plugin_dir)
            validate_plugin(plugin_dir, errors)

        check_cross_plugin_skill_refs(validated_plugin_dirs, errors)

    if errors:
        for item in errors:
            print(item, file=sys.stderr)
        print(f"{len(errors)} plugin validation error(s)", file=sys.stderr)
        return 1
    print("plugin validation ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
