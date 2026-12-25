# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Fit corresponding landmarks from registered, level orthographic views.

Run python fit_views.py points.csv. Columns are point,yaw_deg,u,z,role.
Use one common scale and origin. Positive yaw rotates forward depth toward
image right. Horizontal u = X cos(yaw) + D sin(yaw). Z is positive up.
Reserve observations with role test for independent checks. No camera fitting.
"""

import argparse
import csv
import json
import math
from pathlib import Path

Row = tuple[float, float, float, float, str]


def estimate(rows: list[Row]) -> dict[str, object]:
    """Solve the two-column least squares system and test withheld views."""
    fit = [r for r in rows if r[-1] == "fit"]
    aa = sum(a * a for a, b, u, z, k in fit)
    ab = sum(a * b for a, b, u, z, k in fit)
    bb = sum(b * b for a, b, u, z, k in fit)
    det = aa * bb - ab * ab
    if len(fit) < 2 or det < 1e-12 * len(fit) ** 2:
        raise ValueError(
            "Need two distinct directions. Opposite views alone cannot recover depth."
        )
    high = (len(fit) + math.hypot(aa - bb, 2 * ab)) / 2
    cond = high / math.sqrt(det)
    au = sum(a * u for a, b, u, z, k in fit)
    bu = sum(b * u for a, b, u, z, k in fit)
    x, d = (bb * au - ab * bu) / det, (aa * bu - ab * au) / det
    height = sum(r[3] for r in fit) / len(fit)
    errors = [(a * x + b * d - u, height - z, k) for a, b, u, z, k in rows]
    rms = math.sqrt(
        sum(dx * dx + dz * dz for dx, dz, k in errors if k == "fit") / len(fit)
    )
    return {
        "x_depth_height": [x, d, height],
        "condition": cond,
        "fit_rms": rms,
        "caution": "Narrow angle range amplifies error" if cond > 10 else "",
        "predicted_minus_observed_in_input_order": errors,
    }


def read(path: Path) -> dict[str, dict[str, object]]:
    """Read the named points and reject invalid measurements."""
    groups: dict[str, list[Row]] = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = {"point", "yaw_deg", "u", "z", "role"}
        if set(reader.fieldnames or ()) != fields or len(reader.fieldnames or ()) != 5:
            raise ValueError("Expected CSV fields point,yaw_deg,u,z,role")
        for item in reader:
            if None in item or None in item.values():
                raise ValueError(f"Check the fields on line {reader.line_num}")
            key, role = item["point"].strip(), item["role"].strip()
            angle, u, z = (float(item[col]) for col in ("yaw_deg", "u", "z"))
            if (
                not key
                or role not in ("fit", "test")
                or not all(map(math.isfinite, (angle, u, z)))
            ):
                raise ValueError(
                    f"Check point, role and finite values on line {reader.line_num}"
                )
            t = math.radians(angle)
            groups.setdefault(key, []).append((math.cos(t), math.sin(t), u, z, role))
    if not groups:
        raise ValueError("No observations")
    return {key: estimate(group) for key, group in groups.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(read(args.csv_path), indent=2, allow_nan=False))
    except (OSError, csv.Error, ValueError, OverflowError) as error:
        parser.error(str(error))
