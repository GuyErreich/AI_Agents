#!/usr/bin/env python3
# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Shared YAML frontmatter parsing for repository scripts.

Both ``validate_plugin.py`` and ``build_catalog.py`` read the same skill, rule,
and agent files. Keeping the parser in one place prevents a description that
one script sees and another misses.
"""

from __future__ import annotations

import re

_KEY_RE = re.compile(r"^([A-Za-z0-9_-]+):[ \t]*(.*)$")
_BLOCK_MARKERS = frozenset({">", ">-", ">+", "|", "|-", "|+"})


def parse_frontmatter(text: str) -> dict[str, str]:
    """Return top-level ``key: value`` pairs from YAML frontmatter.

    Folded and literal block scalars (``>-``, ``|``) are joined onto one line.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    fields: dict[str, str] = {}
    index = 1
    while index < len(lines) and lines[index].strip() != "---":
        match = _KEY_RE.match(lines[index])
        index += 1
        if match is None:
            continue
        key = match.group(1)
        value = match.group(2).strip()
        if value in _BLOCK_MARKERS:
            parts: list[str] = []
            while index < len(lines) and (
                not lines[index].strip() or lines[index][:1] in {" ", "\t"}
            ):
                parts.append(lines[index].strip())
                index += 1
            value = " ".join(part for part in parts if part)
        elif len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        fields[key] = value
    return fields
