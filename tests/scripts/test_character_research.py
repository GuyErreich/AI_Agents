# Copyright (c) 2026 Guy Erreich
#
# SPDX-License-Identifier: MIT

"""Exercise the installed contract with synthetic inputs and a private test folder."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from harness.model import load_plugin
from harness.render import opencode_files

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "ankyr-character"
SKILL = PLUGIN / "skills" / "ankyr-character-research"
HEADER = "sample,layer,inner_mm,outer_mm,target_min_mm,target_max_mm\n"
NOTE = """# Tighten a test panel
Topics: shoulder synthetic-test-arch
Status: accepted
Date: 2026-12-28
Source: Experiment two-shells-v1
Observation: The layers each occupied one unit on the outward ray.
Alternative: Thin the panels.
Trial: Held both spans fixed and reduced only the gap by one unit.
Decision: Moving the outer panel removed one unit of buildup.
Limits: One flat section. No material or motion conclusion.
Review: Independent evaluator accepted the arithmetic only.
"""


def invoke(script: str, *args: str | Path) -> subprocess.CompletedProcess[str]:
    """Run each operation in a new process to test persistence across sessions."""
    return subprocess.run(
        [sys.executable, "-B", str(SKILL / "scripts" / script), *map(str, args)],
        check=False,
        capture_output=True,
        text=True,
    )


def test_example_discriminates_spacing_from_gauge() -> None:
    result = invoke("layers.py", SKILL / "assets/shoulders.csv")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    a, b = data["A"], data["B"]
    assert a["occupied_mm"] == b["occupied_mm"] == 6.8
    assert a["space_mm"] - b["space_mm"] == pytest.approx(4.2)
    assert [a["envelope"], b["envelope"]] == ["above", "inside"]
    assert not (a["overlap"] or b["overlap"])


def test_overlap_and_missing_targets_are_independent(tmp_path: Path) -> None:
    path = tmp_path / "rays.csv"
    path.write_text(
        HEADER + "A,outer,1,6,6,7\nA,join,2,4,6,7\nA,lip,5,7,6,7\n"
        "B,open,0,8,,\nC,thin,0,1,2,3\nD,touch,0,2,2,2\nD,rim,2,3,2,2\n"
    )
    result = invoke("layers.py", path)
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["A"]["occupied_mm"] == 6
    assert data["A"]["space_mm"] == 1
    assert data["A"]["overlap"] and data["A"]["envelope"] == "inside"
    assert data["B"]["envelope"] == "unknown"
    assert data["C"]["envelope"] == "below"
    assert not data["D"]["overlap"]


@pytest.mark.parametrize(
    "bad",
    [
        "x,b,nan,5,1,6",
        "x,b,4,inf,1,6",
        "x,b,-1,4,1,6",
        "x,b,4,2,1,6",
        "x,b,4,4,1,6",
        "x,b,4,6,,6",
        "x,b,4,6,1,7",
        "x,a,5,6,1,6",
        "x,b,1,2,1,6",
        "x,b,4,6,1",
        "x,,4,6,1,6",
    ],
)
def test_bad_ray_produces_no_partial_report(tmp_path: Path, bad: str) -> None:
    path = tmp_path / "bad.csv"
    path.write_text(HEADER + "x,a,2,3,1,6\n" + bad + "\n")
    result = invoke("layers.py", path)
    assert result.returncode != 0
    assert "line 3" in result.stderr and not result.stdout


def test_lookup_and_accepted_lesson_roundtrip(tmp_path: Path) -> None:
    library = tmp_path / "personal"
    cli = ("library.py", "--library", library)
    result = invoke(*cli, "find", "hood", "facing")
    assert result.returncode == 0, result.stderr
    assert "construction/garments" in json.loads(result.stdout)[0]["id"]
    assert not library.exists()
    path = tmp_path / "lesson.md"
    path.write_text(NOTE)
    saved = invoke(*cli, "save", "flat-panel", path)
    assert saved.returncode == 0, saved.stderr
    path.write_text(NOTE.replace("one unit", "two units"))
    assert invoke(*cli, "save", "flat-panel", path).returncode != 0
    hits = json.loads(invoke(*cli, "find", "synthetic-test-arch").stdout)
    assert hits[0]["id"] == "personal/flat-panel"
    assert "one unit" in hits[0]["excerpt"]
    assert (library / "flat-panel.md").read_text() == NOTE
    archive = library / "archive"
    archive.mkdir()
    (library / "flat-panel.md").rename(archive / "flat-panel.md")
    assert not json.loads(invoke(*cli, "find", "nonexistentkeyword").stdout)
    assert all(
        hit["id"] != "personal/flat-panel"
        for hit in json.loads(invoke(*cli, "find", "synthetic-test-arch").stdout)
    )


@pytest.mark.parametrize(
    ("key", "note"),
    [
        ("../escape", NOTE),
        ("con", NOTE),
        ("bad", NOTE.replace("accepted", "draft")),
        ("bad", NOTE.replace("Experiment two-shells-v1", "unverified")),
        ("bad", NOTE.replace("Trial:", "Other:")),
        ("bad", NOTE.replace("2026-12-28", "unknown")),
    ],
)
def test_rejects_incomplete_or_unsafe_notes(
    tmp_path: Path, key: str, note: str
) -> None:
    path = tmp_path / "lesson.md"
    path.write_text(note)
    result = invoke("library.py", "--library", tmp_path / "kb", "save", key, path)
    assert result.returncode != 0
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize(
    ("query", "lesson"),
    [
        ("jaw ear neck attachment", "anatomy/cranial-base"),
        ("cheek mouth hollow", "anatomy/cheek-mouth"),
        ("nose tip nostrils", "anatomy/nose"),
        ("gaze eyelids iris", "anatomy/gaze"),
        ("muscle belly contraction", "anatomy/muscle"),
        ("relaxed elbow forearm", "anatomy/arm"),
        ("fingers webbing glove", "anatomy/hand"),
        ("pelvis leg length knee", "anatomy/pelvis"),
        ("hip slant chest balance", "proportions/balance"),
        ("hock wing membrane", "anatomy/creature"),
        ("camera yaw projection fit", "perspective/registration-trials"),
        ("shadow beard crease", "perspective/relief"),
        ("eight views conflicting angles", "perspective/turnaround"),
        ("waist taper shirt", "construction/waist"),
        ("trouser rise inseam tuck", "construction/trousers"),
        ("shoulder armor yoke anchors", "construction/shoulders"),
        ("armhole sleeve keeper", "construction/sleeve"),
        ("pouch holster belt", "construction/carriers"),
        ("leather panel hem gravity", "construction/panels"),
        ("lowered hood lining", "construction/cowl"),
        ("boot foot axis", "anatomy/foot"),
        ("mask falloff banding", "sculpting/surface"),
        ("rough hair clumps", "sculpting/stylization"),
        ("visibility gap leak", "validation/visibility"),
        ("shape key triangle flips", "validation/controls"),
        ("saved file reopen handoff", "validation/handoff"),
    ],
)
def test_find_character_lesson(tmp_path: Path, query: str, lesson: str) -> None:
    """Find a relevant field test without saving a note or seeing a real project."""
    personal = tmp_path / "personal"
    result = invoke("library.py", "--library", personal, "find", query, "--limit", "2")
    assert result.returncode == 0, result.stderr
    hits = {hit["id"]: hit for hit in json.loads(result.stdout)}
    match = hits[f"bundled/{lesson}"]
    assert Path(match["path"]).is_file()
    assert match["excerpt"].strip()
    assert not personal.exists()


def test_skill_resources_resolve_after_packaging() -> None:
    output = opencode_files(load_plugin(PLUGIN), "1.0.0")
    entry = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    links = set(re.findall(r"\]\((?!https?://)([^)]+)\)", entry))
    for path in SKILL.rglob("*"):
        if not path.is_file() or path.suffix not in {".md", ".txt", ".csv", ".py"}:
            continue
        if path.name != "SKILL.md":
            assert path.relative_to(SKILL).as_posix() in links
        assert path.relative_to(PLUGIN).as_posix() in output
    assert (SKILL / "LICENSE-Matt-Pocock.txt").stat().st_size > 1000
