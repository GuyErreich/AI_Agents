# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

from pathlib import Path

import pytest

from harness_doctor import (
    ProbeUnavailable,
    ResolvedSkill,
    _check_inventory,
    _codex_inventory,
)
from install_skills import Skill


def test_codex_inventory_preserves_duplicate_sources_and_skips_disabled(
    tmp_path: Path,
) -> None:
    first = tmp_path / "project" / "SKILL.md"
    second = tmp_path / "user" / "SKILL.md"
    metadata = {"name": "ankyr-example", "description": "Example"}
    inventory = _codex_inventory(
        {
            "data": [
                {
                    "cwd": str(tmp_path),
                    "errors": [],
                    "skills": [
                        {**metadata, "path": str(first), "enabled": True},
                        {**metadata, "path": str(second), "enabled": True},
                        {**metadata, "path": str(second), "enabled": False},
                    ],
                },
            ],
        },
        tmp_path,
    )

    assert [skill.path for skill in inventory] == [first, second]


def test_codex_inventory_reports_scan_errors_instead_of_empty_inventory(
    tmp_path: Path,
) -> None:
    with pytest.raises(ProbeUnavailable, match="reported errors"):
        _codex_inventory(
            {
                "data": [
                    {
                        "cwd": str(tmp_path),
                        "errors": [{"message": "scan failed"}],
                        "skills": [],
                    },
                ],
            },
            tmp_path,
        )


def test_comparison_reports_stale_skill_and_unexpected_ankyr_entry(
    tmp_path: Path,
) -> None:
    canonical = tmp_path / "canonical"
    canonical.mkdir()
    (canonical / "SKILL.md").write_text(
        "---\nname: ankyr-example\ndescription: Example\n---\n\nNew body.\n",
        encoding="utf-8",
    )
    installed = tmp_path / "SKILL.md"
    installed.write_text(
        "---\nname: ankyr-example\ndescription: Example\n---\n\nOld body.\n",
        encoding="utf-8",
    )
    extra = tmp_path / "extra" / "SKILL.md"

    sources, problems = _check_inventory(
        [Skill("ankyr-example", "ankyr", canonical)],
        [
            ResolvedSkill("ankyr-example", "Example", installed),
            ResolvedSkill("ankyr-extra", "Extra", extra),
            ResolvedSkill("user-skill", "User skill", extra),
        ],
        {"ankyr-example", "ankyr-extra"},
    )

    assert sources == [f"ankyr-example: {installed}"]
    assert problems == [
        f"unexpected ankyr-extra: {extra}",
        "skill body differs for ankyr-example",
    ]


def test_opencode_reports_the_runtime_body_and_checks_resolved_source(
    tmp_path: Path,
) -> None:
    from harness_doctor import _opencode_inventory

    source = tmp_path / "canonical"
    source.mkdir()
    installed = source / "SKILL.md"
    installed.write_text(
        "---\nname: ankyr-example\ndescription: Example\n---\n\nNew body.\n",
        encoding="utf-8",
    )
    entry = {
        "id": "ankyr-example",
        "name": "A display name",
        "description": "Example",
        "path": str(installed),
        "content": "Stale runtime body.",
    }
    resolved = _opencode_inventory(
        {
            "location": {"directory": str(tmp_path)},
            "data": [
                entry,
                {**entry, "id": "builtin", "path": "skill://builtin/SKILL.md"},
            ],
        },
        tmp_path,
    )
    _, problems = _check_inventory(
        [Skill("ankyr-example", "ankyr", source)],
        resolved,
        {"ankyr-example"},
        (tmp_path / "expected-source",),
    )

    assert [skill.name for skill in resolved] == ["ankyr-example"]
    assert problems == [
        f"unexpected source for ankyr-example: {installed}",
        "skill body differs for ankyr-example",
    ]
