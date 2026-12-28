# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Look up character evidence offline or retain an approved, anonymized lesson."""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
CARDS = SKILL / "references" / "knowledge"
PERSONAL = Path.home() / ".ankyr" / "character" / "knowledge"
FIELDS = (
    "Topics",
    "Date",
    "Status",
    "Source",
    "Observation",
    "Alternative",
    "Trial",
    "Decision",
    "Limits",
    "Review",
)
LIMIT = 32_768


def read(path: Path) -> str:
    """Bound note size and avoid following a linked file."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError("expected a regular Markdown note up to 32 KiB")
    return path.read_text(encoding="utf-8-sig").strip()


def validate(text: str) -> None:
    """Check structure only. Evidence and consent require separate review."""
    if not text.startswith("# ") or not text.splitlines()[0][2:].strip():
        raise ValueError("use a Markdown title and the finding template")
    fields: dict[str, str] = {}
    template = read(SKILL / "assets" / "finding.md").splitlines()
    for line in text.splitlines():
        label, sep, value = line.partition(":")
        if sep and label in FIELDS:
            if label in fields or not value.strip() or line in template:
                raise ValueError(f"complete {label} once with reviewed evidence")
            fields[label] = value.strip()
    for field in FIELDS:
        if field not in fields:
            raise ValueError(f"missing {field}")
    if fields["Status"].casefold() != "accepted":
        raise ValueError("only accepted lessons belong in personal memory")
    date.fromisoformat(fields["Date"])
    source = fields["Source"]
    if not re.search(r"https?://\S+|experiment [\w.-]+", source, re.IGNORECASE):
        raise ValueError("Source needs a URL or an experiment ID")


def save(directory: Path, key: str, path: Path) -> Path:
    """Create one new personal lesson, never replacing an existing file."""
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key) or len(key) > 80:
        raise ValueError("expected a short lowercase lesson ID with hyphens")
    if directory.resolve().is_relative_to(SKILL):
        raise ValueError("choose a personal library outside the installed skill")
    body = read(path)
    validate(body)
    dest = directory / f"{key}.md"
    if re.fullmatch(r"con|prn|aux|nul|com[1-9]|lpt[1-9]", key):
        raise ValueError("reserved filename")
    if len((body + "\n").encode()) > LIMIT:
        raise ValueError("shorten the finding to 32 KiB")
    directory.mkdir(parents=True, exist_ok=True)
    with dest.open("x", encoding="utf-8", newline="\n") as out:
        out.write(body + "\n")
    return dest


def words(text: str) -> set[str]:
    """Match words in any order without interpolating a search expression."""
    return set(re.findall(r"[^\W_]+", text.casefold()))


def find(directory: Path, query: str, count: int) -> list[dict[str, str]]:
    """Rank topics first, with a bounded excerpt and a path for verification."""
    terms = words(query)
    if not terms:
        raise ValueError("supply at least one keyword")
    matches = []
    for root, pattern, origin in (
        (CARDS, "*/*.md", "bundled"),
        (directory, "*.md", "personal"),
    ):
        for path in sorted(root.glob(pattern)):
            try:
                body = read(path)
                if origin == "personal":
                    validate(body)
            except (OSError, ValueError) as exc:
                print(f"Skipped {path.name}: {exc}", file=sys.stderr)
                continue
            lines = body.splitlines()
            title = lines[0].removeprefix("# ")
            topics = next((s[7:] for s in lines if s.startswith("Topics:")), "")
            content = [s for s in lines[1:] if s and not s.startswith("Topics:")]
            score = (
                5 * len(terms & words(topics + " " + path.stem))
                + 3 * len(terms & words(title))
                + len(terms & words(" ".join(content)))
            )
            if not score:
                continue
            excerpt = max(content, key=lambda s: len(words(s) & terms), default="")
            if origin == "personal":
                excerpt = next(s for s in content if s.startswith("Decision:"))
            hit = {
                "id": f"{origin}/{path.relative_to(root).with_suffix('').as_posix()}",
                "title": title,
                "path": str(path.resolve()),
                "excerpt": excerpt[:320],
            }
            matches.append((score, origin == "personal", hit))
    matches.sort(key=lambda m: (m[0], m[1]), reverse=True)
    return [hit for _, _, hit in matches[:count]]


def main() -> None:
    """Keep search side-effect free and make saving a distinct operation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, default=PERSONAL)
    actions = parser.add_subparsers(dest="action", required=True)
    lookup = actions.add_parser("find", help="search the bundled and accepted notes")
    lookup.add_argument("terms", nargs="+")
    lookup.add_argument("--limit", type=int, choices=range(1, 11), default=4)
    retain = actions.add_parser("save", help="retain an authorized reviewed note")
    retain.add_argument("id")
    retain.add_argument("note", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "find":
            hits = find(args.library, " ".join(args.terms), args.limit)
            print(json.dumps(hits, indent=2))
        else:
            print(save(args.library, args.id, args.note))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
