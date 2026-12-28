---
name: ankyr-character-review
description: Review a character sculpt or turnaround for likeness, silhouette, attachment, lighting ambiguity, topology or game-readiness. Use for critique, Blender mesh checks and verifying a saved revision.
---

# Review character form

Start read-only. Establish which art, version and output scale count. Read the current render or viewport and the reference before inferring a failure. If a correction is also authorized, separate the baseline, proposed change and retest.

1. Compare equal crop, camera and light. Use a black silhouette and neutral clay at screen size. Inspect the isolated region and the dressed, posed version. For a full turn inspect all supplied views. State which you actually saw.
2. Give every issue a view, landmark, direction of error, plausible confound and smallest discriminating test. Prioritize identity and motion over surface finish. A clean mesh may still seal a finger gap. A bright recess in MatCap may still be deep.
3. For a local Blender file, [mesh_report.py](scripts/mesh_report.py) reports evaluated counts and edge flags in a background process. Run from this skill directory against a trusted file with Blender on PATH. Scripted drivers may be inactive and the evaluated viewport mesh can differ from a final render. Scope the name to the actual object. Open sheets, disconnected pieces and interior surfaces need interpretation. It does not check intersections or likeness. Use pose and collision tests when relevant.
4. Return up to three high-value findings by default, evidence for accepted changes, remaining uncertainty and a repeatable next test. [Record a handoff](assets/resume.md) for longer work. Avoid invented similarity percentages. Leave editing to the authorized editor.

```sh
blender --background --factory-startup --disable-autoexec scene.blend --python-exit-code 1 --python scripts/mesh_report.py -- "Mesh Name"
```

On a garment, judge the assembled outline and material behavior from the pictures before reading the proposed explanation. Consult the relevant `ankyr-character-research` entry when available. Compare the predicted fold or edge in a reserved view. Ask for sections through supports and free spans when bulk is disputed. Report silhouette, behavior, static integrity and any motion evidence separately. A clean contact report alone cannot approve a fit.

For a recurring defect, use the relevant `ankyr-character-research` entry to test an alternative after the initial visual read. Check which surface appears inside openings, which controls were tested together and whether the proof represents the reopened revision. State which checks are missing.

## Review aids

- [Blender operations, deformation and handoff](references/verification.md)
- [Twelve recurring failures and tests](references/diagnosis.md)
