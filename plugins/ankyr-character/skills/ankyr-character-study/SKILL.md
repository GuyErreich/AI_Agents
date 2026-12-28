---
name: ankyr-character-study
description: Turn concept art, photos or a turnaround into a pose-aware plan for a stylized 3D human or creature. Use for proportion analysis, camera fitting and separating shadow from shape before a sculpt.
---

# Study the reference

Use the current brief, approved art and any exclusions. Work in analysis mode unless modeling is part of the request. Distinguish a designed trait, an anatomical observation and a depth guess.

1. Name the version, presentation distance, stance, intentional exaggerations and features that must survive. Choose which view governs each decision. A close-up can govern gaze while a small turn governs the silhouette. Quarantine superseded art. A generated angle can suggest a hypothesis, never independently confirm one.
2. Choose a shared origin, axes, unit and feature definitions. Record crop, yaw, roll, pitch, projection and scale per view. With unknown cameras, align stable landmarks and compare ratios. Never force independently drawn views into exact agreement.
3. Trace a few outer contours, contact points and negative spaces. Separate hair from skull, beard from jaw, fabric from limb. Reserve a view or landmark as a check where feasible. Label the tempting alternative explanation for the most ambiguous boundary.
4. Deliver a compact plan with the three most consequential forms, supporting views, unresolved areas, a conservative first change and a way to disprove it. If asked for options, compare them against the same camera coverage, editability and cost.

For a hidden landmark, conflicting pose, garment or recurring problem, retrieve the relevant entry from `ankyr-character-research` when available. For anatomy, track persistent landmarks separately from sliding silhouettes. For garments, mark the support, layer order, held edges, unsupported spans and target outer contour before building inward. Record what is hidden. Ask for missing local evidence first. Take only unresolved factual questions to research.

## Working aids

Use [the brief](assets/brief.md) when this needs to persist. With registered level orthographic views only, [fit_views.py](scripts/fit_views.py) reads [example observations](assets/points.csv) and reports coordinates, fit error and held-out predictions. Run with ordinary Python and the CSV path. The example is synthetic. Never pass perspective pixels or silhouette extrema as corresponding points.

## Reference notes

- [Intent, evidence and conflicting views](references/design.md)
- [Depth estimates and light tests](references/camera.md)
