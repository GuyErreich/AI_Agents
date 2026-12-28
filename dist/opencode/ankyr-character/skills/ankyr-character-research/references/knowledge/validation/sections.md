# Validate one section and the whole garment

Topics: validation clearance thickness section layered armor overlap contact air spacing target envelope silhouette

[Rendering thickness](https://support.clo3d.com/hc/en-us/articles/44177925839897-Rendering-Thickness) and [collision thickness](https://support.clo3d.com/hc/en-us/articles/115002798068-Adjust-Collision-Thickness) are separate properties in CLO. Treat this as a diagnostic distinction. A simulator's clearance value cannot certify a dressed shape.

## Capture

- Set the outer target from registered views before measuring the candidate. Use an interval reflecting scale and pose uncertainty. Keep it blank when unknown. A guessed value in millimeters cannot turn uncalibrated artwork into a measurement.
- Cut the evaluated geometry at a loaded support, an overlap and a free span. Record object names, pose, transforms, units, ray direction and origin. One sample is a single outward ray from a known support at zero. Record each occupied interval along that ray after all visible modifiers. Verify entry and exit on closed shells. Treat ambiguous, missing and grazing hits as missing evidence. A folded solid proxy may enclose air. Report its occupied span as modeled.
- A ray measures projected buildup. A parallel-faced slab of normal thickness t crosses a ray at length t / |n · d| for unit normal n and ray direction d. A 3 mm sheet at 60° to the normal spans 6 mm along the ray. Measure gauge along a local normal through paired faces away from edges. Do not apply the slab formula at curved folds or near tangency.

## Analyze

Run `python scripts/layers.py assets/shoulders.csv` from the research skill directory. CSV uses the supplied header. Order each sample from support outward, with a unique name per span. Use a different suffix for a returning fold. The two target fields must agree throughout the sample. Blank both for an uncalibrated sample. Supply finite millimeters. Invalid inputs fail the command. Valid input always returns a JSON report, including deviations and overlap flags.

The example is synthetic. A and B each occupy 6.8 mm of their ray. A spans 12.6 mm, B spans 8.4 mm. Reducing 4.2 mm of spacing brings B into the fictional 8–9.5 mm range. No leather gauge was changed. This tests arithmetic only. Check for compression, missing backing and lost contact before accepting B visually.

The report counts the union of intervals once, including overlaps, and includes the initial support gap. Overlap is a flag for inspection, even if the envelope fits. An intentional join can occupy the same interval. A single sample cannot certify the whole surface.

## Review

| Check | Evidence for the requested scope |
| --- | --- |
| Outline | Matched art and candidate, isolated and assembled. For a turnaround check all supplied directions and identify the held-out view. |
| Behavior | Anchors, overlap order, loaded compression, free edges and a prediction tested under another light or angle. |
| Static integrity | Evaluated geometry, layer contact at both ends, gaps, clipping, reversed faces and any intended joins. |
| Motion | Only if requested, separate posed extremes and transitions. Otherwise report untested. |

A contradicted target calls for REVISE. Missing evidence calls for NEED_EVIDENCE. Reserve PASS for supported conclusions in the requested scope. An in-range ray cannot override a visible failure. State unresolved items instead of averaging scores.
