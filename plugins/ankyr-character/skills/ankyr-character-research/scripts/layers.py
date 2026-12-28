# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Report occupied spans and intervening spaces along measured garment rays."""

import argparse
import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path

HEADER = ["sample", "layer", "inner_mm", "outer_mm", "target_min_mm", "target_max_mm"]
type Target = tuple[float, float] | None


@dataclass(frozen=True)
class Span:
    """One entry and exit along the same outward ray, in millimeters."""

    layer: str
    start: float
    end: float
    target: Target


def parse(row: list[str]) -> tuple[str, Span]:
    """Check one interval, allowing a missing target only as a pair of blanks."""
    if len(row) != len(HEADER):
        raise ValueError("expected six fields")
    sample, layer, inner, outer, lo, hi = map(str.strip, row)
    if not sample or not layer:
        raise ValueError("sample and layer names are required")
    start, end = float(inner), float(outer)
    if not 0 <= start < end < math.inf:
        raise ValueError("need finite coordinates with 0 <= inner < outer")
    target = None
    if lo or hi:
        if not (lo and hi):
            raise ValueError("provide both target limits or neither")
        target = (float(lo), float(hi))
        if not 0 <= target[0] <= target[1] < math.inf:
            raise ValueError("target range must be finite, nonnegative and ordered")
    return sample, Span(layer, start, end, target)


def measure(spans: list[Span]) -> dict[str, object]:
    """Count occupied depth once even for nested intersections.

    Args:
        spans: Valid intervals sorted by their entry coordinate.

    Returns:
        The envelope classification and independent flags for occupied overlap.
    """
    edge = occupied = 0.0
    parts = []
    overlap = False
    for span in spans:
        gap = max(0.0, span.start - edge)
        common = max(0.0, min(edge, span.end) - span.start)
        overlap |= common > 0
        occupied += max(0.0, span.end - max(edge, span.start))
        edge = max(edge, span.end)
        parts.append(
            {
                "layer": span.layer,
                "span_mm": round(span.end - span.start, 6),
                "gap_before_mm": round(gap, 6),
                "overlap_mm": round(common, 6),
            }
        )
    target = spans[0].target
    result = "unknown"
    if target is not None:
        low, high = target
        result = "below" if edge < low else "above" if edge > high else "inside"
    return {
        "outer_mm": edge,
        "occupied_mm": round(occupied, 6),
        "space_mm": round(max(0.0, edge - occupied), 6),
        "target_mm": target,
        "envelope": result,
        "overlap": overlap,
        "layers": parts,
    }


def report(path: Path) -> dict[str, dict[str, object]]:
    """Load measurements and reject malformed input before producing any result."""
    groups: dict[str, list[Span]] = {}
    seen: set[tuple[str, str]] = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if next(rows, None) != HEADER:
            raise ValueError("expected header " + ",".join(HEADER))
        for row in rows:
            try:
                sample, span = parse(row)
                key = (sample, span.layer)
                if key in seen:
                    raise ValueError("duplicate layer name in sample")
                seen.add(key)
                group = groups.setdefault(sample, [])
                if group and group[-1].start > span.start:
                    raise ValueError("order spans by entry from the support outward")
                if group and group[0].target != span.target:
                    raise ValueError("inconsistent target for sample")
                group.append(span)
            except ValueError as exc:
                raise ValueError(f"line {rows.line_num}: {exc}") from exc
    if not groups:
        raise ValueError("no samples")
    return {key: measure(spans) for key, spans in groups.items()}


def main() -> None:
    """Write JSON to standard output without changing a file or Blender scene."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(report(args.csv), allow_nan=False, indent=2))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
