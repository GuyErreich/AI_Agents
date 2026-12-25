# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Regression tests for the shipped character toolkit and its projection example."""

import json
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from harness.model import load_plugin
from harness.render import codex_agents, opencode_files

ROOT = Path(__file__).resolve().parents[2] / "plugins" / "ankyr-character"
STUDY = ROOT / "skills" / "ankyr-character-study"


def run_fit(source: Path) -> subprocess.CompletedProcess[str]:
    """Exercise the packaged command as a user would, without writing in the plugin."""
    return subprocess.run(
        [sys.executable, str(STUDY / "scripts/fit_views.py"), str(source)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_landmark_fit_holds_out_independent_observations() -> None:
    result = run_fit(STUDY / "assets/points.csv")
    assert result.returncode == 0, result.stderr
    points = json.loads(result.stdout)
    assert points["arch"]["x_depth_height"] == pytest.approx([30, 40, 18])
    hinge = points["hinge"]
    assert hinge["x_depth_height"] == pytest.approx([55, 14, 11])
    assert hinge["fit_rms"] == pytest.approx(0)
    du, dz, role = hinge["predicted_minus_observed_in_input_order"][-1]
    assert role == "test"
    assert (du, dz) == pytest.approx((0, 1), abs=1e-5)


@pytest.mark.parametrize(
    ("probe", "reason"),
    [
        ("180,-4,7,fit", "Opposite views"),
        ("90,2,7,test", "Need two distinct directions"),
        ("90,nan,7,fit", "finite values"),
        ("90,2,7,other", "role"),
        ("90,2,7", "fields"),
    ],
)
def test_invalid_or_ambiguous_views_fail_without_predictions(
    tmp_path: Path, probe: str, reason: str
) -> None:
    source = tmp_path / "samples.csv"
    source.write_text(f"point,yaw_deg,u,z,role\ntip,0,4,7,fit\ntip,{probe}\n")
    result = run_fit(source)
    assert result.returncode != 0
    assert reason in result.stderr
    assert not result.stdout


def test_bundle_keeps_fieldbook_and_reviewers() -> None:
    plugin = load_plugin(ROOT)
    agents = [tomllib.loads(data) for data in codex_agents(plugin).values()]
    assert {agent["name"] for agent in agents} == {
        "character-reference-reader",
        "character-anatomy-reviewer",
        "character-mesh-reviewer",
    }
    resources = opencode_files(plugin, "1.0.0")
    book = resources[
        "skills/ankyr-character-sculpt/assets/character-form-fieldbook.pdf"
    ]
    assert isinstance(book, Path) and book.read_bytes().startswith(b"%PDF-")
    for name, script in [("study", "fit_views"), ("review", "mesh_report")]:
        assert f"skills/ankyr-character-{name}/scripts/{script}.py" in resources
