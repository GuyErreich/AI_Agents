# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Exercise the portable contact probe and its review profiles without Blender."""

import runpy
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[2] / "plugins/ankyr-animation"
SCRIPT = PLUGIN / "skills/ankyr-animation/scripts/motion_workbench.py"


def test_motion_reviewers_match_project_templates() -> None:
    """Keep standalone reviewer prompts aligned with bundled agent instructions."""
    kit = runpy.run_path(str(SCRIPT))
    agents = {path.stem: path for path in (PLUGIN / "agents").glob("*.md")}
    assert len(agents) == 6
    assert agents.keys() == kit["ROLES"].keys()
    for name, (_, body) in kit["ROLES"].items():
        assert agents[name].read_text().endswith(kit["REVIEW"] + "\n" + body + "\n")
    rule = PLUGIN / "rules/ankyr/games/animation.mdc"
    assert rule.read_text().endswith(kit["RULES"])


def test_return_to_start_does_not_hide_slip() -> None:
    """Detect an eight millimeter slide and return during a planted interval."""
    kit = runpy.run_path(str(SCRIPT))
    point = kit["Point"]
    samples = [point(1, 0, 0, 0), point(2, 0.008, 0, -0.002), point(3, 0, 0, 0)]
    result = kit["summarize"](samples=samples, fps=24, scale=1, plane=0)
    assert result["net_xy"] == 0
    assert result["path_xy"] == pytest.approx(16)
    assert result["max_from_start_xy"] == pytest.approx(8)
    assert result["min_plane_gap"] == pytest.approx(-2)
    with pytest.raises(ValueError, match="consecutive"):
        kit["summarize"](samples=samples[::2], fps=24, scale=1, plane=0)
