# Timing and verification

Arcs, damping, measurement and review

In this section

- Design spacing between keys
- Use bounce to show a cause
- Measure movement in seconds
- Retime the whole event
- Measure the contact patch
- Debug in the right order
- Review the shot, then the file
- Use a small review team
- Run a contact check

## Design spacing between keys

Timing decides when a beat happens. Spacing decides how the body travels between beats. A smooth position curve can still produce an implausible stop.

**Place the breakdown**

Draw the desired path of the hand, hip or head before splining. At the midpoint, choose whether it has already traveled most of the distance or is still loading. Use a passing pose to decide which side of the body clears a prop. Preserve a moving hold when the character is ready.

**Use the right interpolation**

For t in [0, 1], lerp(a,b,t) = a + (b - a)t. Linear time gives constant vector velocity within the segment. Smoothstep uses 3t² - 2t³ and stops at both ends. Repeating that at every key makes a chain of tiny stops. Match slopes through continuous travel and shape changes of direction deliberately.

**Inspect rotations separately**

Unwrap Euler angles before comparing them. Watch for gimbal problems and preserve deliberate long spins. For quaternion interpolation, check sign continuity and choose the intended arc. A smooth local shoulder curve can still accelerate the wrist sharply because a parent is turning.

**Test**

Sample equal time steps. Clusters show slowing and gaps show speed. Inspect the whole chain at the first unexplained spacing change. Protect real impacts from indiscriminate smoothing.

Reading IDs  2, 16, 18, 40, 59, 105, 133

## Use bounce to show a cause

When a moving body stops, a free part may continue, reverse and settle. A planted palm, a steel plate and a loose cuff should not share one bounce curve.

**Choose the cause**

Separate leg compression during load from inertial motion after the stop. Drive the main action first. Let the forearm travel a little after the shoulder slows, or let a loose hem swing past the belt. Respect the hard stop at an actual collision.

**Model a small response**

For displacement x toward a fixed target r, use x'' = -2 z w x' - w² (x - r). Here w is angular frequency in radians per second and z is damping ratio. From rest, z = 1 gives critical damping. A value between zero and one can overshoot. Pick response time before amplitude.

**Keep it stable**

Use seconds, a stable analytic update or sufficiently small substeps. Carry velocity across keys. For an exponential follow without oscillation, a half-life H gives blend factor 1 - 2^(-dt/H) per step. Avoid feeding a fixed fraction each frame at every fps. Bake and compare at normal speed.

**Test**

Make a version with no response. Restore one layer. If it pulls a planted hand through the surface or makes every joint pulse together, change its driver or remove it.

Reading IDs  3, 17, 18, 39, 85

## Measure movement in seconds

Use the same coordinate frame, units, sample rate and event definition in every comparison. A number is a clue about where to look.

| Quantity | Computation for uniform samples | Interpretation |
| --- | --- | --- |
| Elapsed time | t = (frame - first frame) / fps | The first frame is time zero |
| Velocity | [p(i+1) - p(i-1)] / (2 dt) | Direction and speed near the middle sample |
| Acceleration | [p(i+1) - 2p(i) + p(i-1)] / dt² | Inspect the change around contact |
| Angular step | Relative rotation between two poses | Use an angle in radians or degrees consistently |
| Cadence | Contact intervals / elapsed seconds | State whether you counted steps or strides |
| Jerk | Change in acceleration / dt | Sensitive to sampling noise and genuine impacts |

**Choose a signal**

Use world position for travel, surface-local motion for a hold and screen position for composition. For Blender, effective fps is render fps divided by its fps base. A central estimate needs neighboring samples. Mark edge estimates separately.

**Interpret spikes**

Inspect the raw path first. A noisy derivative may need a light, time-scaled filter for analysis. Compare unfiltered contacts afterward. Report the frame, joint, direction and units of the peak. A lower peak can hide a weakened accent or a new flaw elsewhere.

**Test**

Double the sampling rate without changing duration. The number of frames doubles approximately. Speeds expressed per second should remain comparable. A raw per-frame threshold must change.

Reading IDs  25, 40, 59, 61, 114, 125

## Retime the whole event

A single change in timing can disturb both legs, the gaze, a sound cue, a camera follow and cached cloth. Protect the event relationships first.

**Make a beat map**

Mark the last needed look, the launch, each foothold, the catch and the first useful hold after arrival. Allocate time in seconds. If the feet scramble, move time from a redundant pause into the crossing. Preserve the question and answer of the acting.

**Keep time increasing**

Map old event times to new times with a strictly increasing function. Avoid a zero derivative inside travel. Convert handles consistently or resample and refit with bounded error. Evaluate the pose at the new sample times. A retimed key may lie between rendered frames.

**Audit dependencies**

Retime affected rig channels and moving targets together. Keep independent world events independent. Align diegetic impacts to the new load cues, check camera velocity and re-evaluate switches. Refit fixed pads after interpolation. Regenerate dependent muscle, cloth, plate and physics responses.

**Test**

Compare two ways. First synchronize by playback time to judge pacing. Then align by touchdown, passing and release to judge the pose. A single matching frame number can be misleading.

Reading IDs  16, 40, 59, 89, 124, 126

## Measure the contact patch

A stationary ankle can hide a sliding ball of the foot. A moving ankle can also be completely correct when the foot rolls about a planted pad.

**Track one region at a time**

Define a contact interval and stable material points on the sole, fingertip or prop. Transform world positions into the supporting surface's rigid frame. Split rolling contact into heel, ball and toe intervals. Treat sliding and brushing as their own intentional modes.

**Measure what can fail**

Sum the lengths of tangential steps for path length. Compare last minus first for net displacement. Track maximum distance from the starting point as well. For a plane with unit normal n and point s, signed gap = dot(p - s, n). Check both penetration and excessive separation.

**Use the real surface**

An uneven floor needs nearby evaluated triangles or a suitable ray test. Filter irrelevant surfaces, handle ledges and check the normal. Vertex indices are useful only with stable topology. For a deforming surface, follow a material point or triangle coordinates. Unsigned proximity alone cannot establish pressure or exclude penetration.

**Test**

In a rotating-deck test, a point moved 8 mm out and 8 mm back. Net travel ended near zero, path length was 16 mm, and a separate sample dipped 2 mm below the plane. Compare all three measures.

Reading IDs  55, 71, 121, 122, 123, 125

## Debug in the right order

A visible fault can originate several joints upstream. Find the first frame where the motion departs from the intended task and isolate one possible cause at a time.

| What you see | Check first | Smallest discriminating test |
| --- | --- | --- |
| Robot-like stops | Tangents and contact timing | Remove easing from one passing key |
| Low run becomes upright | Reach, time, heel recovery | Shorten the step and protect head level |
| Knee or elbow pops | Reach limit, pole, IK blend | Freeze the target and move the parent slowly |
| Sliding foot or hand | Owner space and active patch | Track two contact regions separately |
| Shoulder separates | Pivot, mesh seam, weights | Hide equipment and rotate one joint |
| Rigid mirrored arms | Task, clearance and opposing phase | Give one hand a specific job |
| Fingers look busy | Unmotivated offsets | Mute additive motion during the hold |
| Cloth clips on turns | Pinning, rest fit, cache, thickness | Rebuild a short collision test |
| Camera feels clumsy | Subject lag, lens, occlusion | Review a fixed camera beside the moving one |

**Compare fairly**

Protect the baseline. Change one variable or one coherent group of dependent channels. If the fault remains, restore the baseline before the next test. Record both the improvement and any new cost. Avoid piling correctives onto an unresolved pivot error.

**Test**

Budget one test for the most visible failure. State what would disprove the suspected cause. Keep the change only if the shot reads better and its protected contacts survive.

Reading IDs  12, 13, 19, 40, 59, 121, 122, 124

## Review the shot, then the file

Use the camera to decide whether the performance reads and auxiliary angles to find out why. A turntable of a frozen pose cannot reveal motion between poses.

| Review | Inspect | Evidence to retain |
| --- | --- | --- |
| Real time, first muted | Thought, cadence, anticipation, weight | One sentence about what the actor did |
| Hero camera with sound | Framing, look direction and impact sync | Native-speed clip and exact event frame |
| Side, front and rear | Lean, stance width, elbow clearance | Same interval and scale across versions |
| Top, low and oblique | Foot crossing, depth, penetration | Matched-event stills and a short moving view |
| Orbit a few extremes | Hidden seams and form | Labeled frames, with camera motion identified |
| Reopen and decode | Assets, controls, caches, seeks and sound | Version, frame count and failed checks |

**Stage the camera**

Follow a stable body anchor. Let the head move inside the frame. Introduce lag, orbit or lens changes to reveal information. If a cloak hides a knee, use a clean comparison view. Evaluate motion with the camera frozen to separate actor from camera faults.

**Protect playback**

Compare decoded frames and presentation times to the shot. At 48 fps a 20 s film has 960 frames. H.264 with yuv420p, AAC when audio is present and fast-start MP4 are practical review choices. Test seeks, the last frame and sound on the intended player.

**Test**

Run the complete clip after the final export. Verify preset, fps, initiating frame and duration separately. A successful encoder exit alone cannot confirm a readable shot.

Reading IDs  59, 103, 104, 105, 106, 124, 126

## Use a small review team

Use one lead animator and request a focused second opinion when useful. All six specialist briefs can also be read as checklists. The lead keeps the working version and makes the edits.

| Reviewer | Give them | Ask for |
| --- | --- | --- |
| motion-reference | Task and matching source material | One transferable observation and its limit |
| motion-acting | Muted clip, neutral pose and lens | The first unclear beat and a restrained option |
| motion-balance | Views, fps, contact log and scale | The earliest suspect transfer and a test |
| motion-rig | Rest axes, constraints and stress pose | A test separating solve from skinning |
| motion-materials | Bare and costumed poses | A seam, collision or inertia check |
| motion-review | Baseline and candidate, native deliverable | A verdict with missing checks listed |

**Set up locally**

Run python motion_workbench.py init ./shot --preview to see the proposed files. Remove --preview to create them. Use --host codex or --host cursor for one client. Existing files are retained. If AGENTS.md is present, reference the generated motion/animation-rules.md from it when appropriate.

**Keep context small**

Fill in motion/shot.md, log the contacts and carry a short decision record between versions. Supply only relevant frames and constraints to one reviewer. Codex roles inherit session permissions. A brief asking a reviewer to avoid edits is a workflow convention.

**Test**

Try asking “Review the departure from a low seat. Keep the parcel level. Check frames 30-62 at 24 fps and give the first bad transfer, a possible cause and one test.”

Reading IDs  135, 136, 137

## Run a contact check

Use the companion Python file to measure one marker on a declared contact interval. This is a read-only diagnostic for a rigid reference frame. It does not solve IK or run a physics simulation.

| Input | Meaning | How to choose it |
| --- | --- | --- |
| Pad | Tracking Empty or Rig:Bone | Place it at the region under review |
| Deck | Optional rigid reference | Use unit scale and local +Z out of the surface |
| 18 to 24 | Inclusive range | Use one patch and one intended hold |
| Plane height | Optional local z in scene units | Omit on uneven or unknown geometry |
| Output | New CSV of raw scene coordinates | Give each new run a fresh filename |

**Sample inside Blender**

blender -b --disable-autoexec shot.blend --python-exit-code 1 -P motion_workbench.py -- sample --marker Pad --space Deck --start 18 --end 24 --plane-z 0 --out hold.csv

**Read the result**

Run python motion_workbench.py summarize hold.csv --plane-z 0. Look at path_xy, net_xy, max_from_start_xy and min_plane_gap. Distances are in millimeters when a scale is known, otherwise Blender units. Set --meters-per-unit explicitly if the scene scale is not meaningful. Check driver warnings under disabled auto-execution.

**Test**

Use Python 3.11+ for the project commands. The Blender probe was exercised in 4.3.2. A bone head or marker can miss deforming soles. Check the evaluated surface separately.

Reading IDs  121, 125

## Reading list

Use studies for scope-limited human evidence, lessons for craft and documentation for tool behavior. Check source access before reporting a viewing or result.

- 2. [Alan Becker / 12 Principles of Animation](https://www.youtube.com/watch?v=uDqjIdI4bF4&t=554s)
- 3. [Alejandro Garcia / Weight gain and loss](https://www.animatorisland.com/physics-in-animation-weight-gain-and-loss/)
- 12. [Blender / IK constraint](https://docs.blender.org/manual/en/4.5/animation/constraints/tracking/ik_solver.html)
- 13. [Blender / Weight Paint options](https://docs.blender.org/manual/en/4.3/sculpt_paint/weight_paint/tool_settings/options.html)
- 16. [Animator Island / Breakdowns](https://www.animatorisland.com/breakdowns-how-to-define-motion/)
- 17. [Aaron Blaise / Overlap and drag](https://www.youtube.com/watch?v=i0i36AlJciI)
- 18. [Animation Mentor / Follow-through](https://www.animationmentor.com/blog/tutorial-animate-overlap-and-follow-through/)
- 19. [Blender / Shape keys](https://docs.blender.org/manual/en/4.3/animation/shape_keys/introduction.html)
- 25. [Center of mass in human walking and running](https://pubmed.ncbi.nlm.nih.gov/9866878/)
- 39. [The Orange Duck / Spring-It-On](https://theorangeduck.com/page/spring-roll-call)
- 40. [Blender / F-Curve properties](https://docs.blender.org/manual/en/4.1/editors/graph_editor/fcurves/properties.html)
- 55. [Jeka / Light touch as a balance aid](https://pubmed.ncbi.nlm.nih.gov/9149759/)
- 59. [Blender / Motion Paths](https://docs.blender.org/manual/en/4.3/animation/motion_paths.html)
- 61. [Hof, Gazendam and Sinke / The condition for dynamic stability](https://pubmed.ncbi.nlm.nih.gov/15519333/)
- 71. [Walking / Heel lift and big-toe extension](https://pmc.ncbi.nlm.nih.gov/articles/PMC3666239/)
- 85. [Toon Boom / Follow-through](https://learn.toonboom.com/modules/animation-principles/topic/follow-through-principle)
- 89. [Blender / Cloth cache](https://docs.blender.org/manual/en/4.3/physics/cloth/settings/cache.html)
- 103. [AnimSchool / Crafting the Perfect Animated Pose](https://blog.animschool.edu/2024/04/08/crafting-the-perfect-animated-pose/)
- 104. [Animation Mentor / Building Appealing Character Poses](https://www.animationmentor.com/blog/tutorial-building-appealing-character-poses-for-animation/)
- 105. [Animation Mentor / Arc](https://www.animationmentor.com/blog/arc-the-12-basic-principles-of--animation/)
- 106. [Systematic review / Two-dimensional video gait analysis](https://pubmed.ncbi.nlm.nih.gov/32507049/)
- 114. [OpenStax / Projectile motion](https://openstax.org/books/university-physics-volume-1/pages/4-3-projectile-motion)
- 121. [Kovar, Schreiner & Gleicher / Footskate cleanup](https://graphics.cs.wisc.edu/Papers/2002/KSG02/)
- 122. [Daniel Holden / IK and foot locking](https://theorangeduck.com/page/inverse-kinematics-foot-locking)
- 123. [Cascadeur / Fulcrum points](https://cascadeur.com/help/tools/physics_tools/fulcrum_points)
- 124. [Animation Mentor / How to polish animation](https://www.animationmentor.com/blog/tutorial-how-to-polish-your-animation/)
- 125. [Blender / Evaluated objects and geometry](https://docs.blender.org/api/4.5/bpy.types.Depsgraph.html)
- 126. [J. Cooper / Animation principles in video games](https://www.gameanim.com/2019/05/15/the-12-principles-of-animation-in-video-games/)
- 133. [Blender / Graph Editor smoothing tools](https://docs.blender.org/manual/en/4.5/editors/graph_editor/fcurves/editing.html)
- 135. [Codex / Custom subagents](https://developers.openai.com/codex/subagents/)
- 136. [Cursor / Project rules](https://cursor.com/docs/context/rules)
- 137. [Cursor / Subagents](https://cursor.com/docs/subagents)
