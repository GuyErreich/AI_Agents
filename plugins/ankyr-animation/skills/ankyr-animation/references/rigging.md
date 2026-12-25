# Rigging and deformation

Skeleton, controls, kinematics and skin weights

In this section

- Build a skeleton for the poses
- Choose the space that matters
- Solve a limb without a pop
- Find the cause of a bad bend
- Restore volume selectively
- Make Blender edits reversible

## Build a skeleton for the poses

The useful bone count is the number of independent pivots, twists and deforming regions the performance needs. Animator controls, mechanical helpers and deform bones have different responsibilities.

| Region | Start with | Add only if the test exposes a need |
| --- | --- | --- |
| Body | World, travel root, pelvis, trunk, head | Lower ribs, neck base, eyes or a separate aim |
| Arm | Shoulder girdle, upper arm, forearm, hand | Twist distribution, shoulder blade or palm cup |
| Leg | Thigh, shin, ankle, ball and toe region | Tread markers, heel and edge pivots, twist |
| Hand | Thumb base, knuckle and tip, long finger joints | Pad targets, independent curl and splay |
| Gear | Anchors and rigid pieces | A hinge, sliding layer or limited follow control |

**Place centers under the surface**

Fit the pivot to the apparent joint center, then rotate it through its working range. Align local axes and roll consistently. Leave a small preferred bend for ambiguous limbs. Check mirror behavior and parent inverses. Preserve the rig's existing convention when extending it.

**Separate roles**

Keep global motion separate from pelvis suspension. Give animators readable shapes and spaces. Use helpers for mechanics and deform bones for skinning. Disable deformation on pure controls. Hide internals in collections and document where a user can safely key the result.

**Test**

Try a high reach, deep crouch, heel lift, forearm twist and loaded turn. Add a helper when it removes an observed failure or simplifies a recurring task.

Reading IDs  8, 10, 14, 24, 43, 50, 58

## Choose the space that matters

Forward kinematics rotates a chain from its parents. Inverse kinematics solves a chain toward an endpoint. The right choice depends on what must remain stable through the interval.

| Job | Useful first choice | Failure to watch |
| --- | --- | --- |
| Arm swinging freely | FK from shoulder through wrist | An elbow pinned to the ribs |
| Foot supporting the body | IK in the floor or platform frame | An ankle lock preventing a toe roll |
| Hand on a moving rail | IK target attached to the rail | Double transforms or an overextended elbow |
| Foot in recovery | FK arc or animated IK goal | A forced switch at an unnecessary moment |
| Both hands on a tool | Tool owns targets or one hand owns tool | Circular constraints and sliding secondary hand |

**Clarify ownership**

World space is useful for a static surface. A moving vehicle or prop needs a local reference. A gesture held against a chest can follow the chest. An FK limb can retain a plant through an accurate solve baked to rotations. IK is also capable of a free arc.

**Decide whether to switch**

If one mode already supplies the needed path and orientation, keep it. A switch is valuable when it simplifies control. Label each blend's direction and check whether the property affects the whole chain, only the endpoint, or both a constraint and a driver.

**Test**

Translate and rotate the body while the hand holds a rail. Move the rail alone. The hand should follow just the intended owner while the shoulder and elbow adapt.

Reading IDs  4, 12, 21, 24, 38, 57, 121, 122

## Solve a limb without a pop

A two-link chain has more than one possible bend direction. The pole chooses a plane. The incoming and outgoing solutions must agree in world space when ownership changes.

**Construct the solution**

Let H be the root, T the target, d their distance and a, b the link lengths. The reachable interval is abs(a - b) to a + b. For d > 0, set u = (T - H) / d. Project the pole direction perpendicular to u and normalize it to get n. The along-axis distance is x = (a² + d² - b²) / (2d).

**Find the hinge**

The joint is H + x u + sqrt(max(0, a² - x²)) n for a reachable target. Take the previous bend normal or an authored fallback near a straight or folded singularity. If the target is out of reach, move the parent, release the hold or declare designed stretch. A clamped number does not make a distant goal reachable.

**Match the new owner**

At the switch, sample evaluated world matrices. For IK, place goal and pole and match end rotation. For FK, solve each parent before its child in the rig's local basis. Key both states and the switch. Compare the same pose on both sides and inspect neighbors and subframes for velocity jumps.

**Test**

Move a target close to full extension. Look for a pole flip, an elbow jumping sides or a shoe twist. Soften the reach only if the patch can stay where it belongs.

Reading IDs  12, 21, 24, 122, 125

## Find the cause of a bad bend

A skin weight describes how much a deform bone influences a vertex. Body weight is a question of load and motion. The fix depends on which of those has failed.

**Isolate the skeleton**

Hide clothing. Test a simple bend and a combined bend plus twist with bone shapes visible. If the hinge itself is misplaced, correct placement or kinematics first. If the center is sound and the mesh shears, inspect topology, rest pose, modifiers and influences.

**Audit the skin**

Look for unassigned vertices, tiny remote influences, opposing-limb bleed and abrupt changes across seams. Normalize intended deform groups together while respecting locks. Exclude pin masks, corrective masks and other data groups. Keep enough loops around a joint to describe compression and stretch. Mirror only a genuinely symmetric binding.

**Keep the right parts connected**

A continuous body needs continuous influence across a seam. Separate clothes need attachment and coverage. Rigid armor can remain separate. For a disappearing shoulder, inspect the underlying body with every accessory hidden, then reintroduce one layer at a time.

**Test**

Bend, twist and reach at the same time. Compare a neighboring neutral pose. If a cleaner elbow now pulls the side of the chest, inspect the influence map again.

Reading IDs  10, 13, 14, 19, 50, 134

## Restore volume selectively

A twisting forearm, a compressing knee and a shifting shoulder lose shape for different reasons. Pick the smallest intervention that explains the missing form.

| Symptom | First experiment | Regression test |
| --- | --- | --- |
| Forearm spirals thin | Distribute axial twist along helpers | Turn the hand while the elbow is bent |
| Inside elbow pinches | Check pivot, loop placement and weights | Test full extension and a folded reach |
| Shoulder caves in | Restore scapular travel and shoulder volume | Compare forward, high and crossed reaches |
| Thigh cuts into trunk | Check hip room and compound corrective | Turn the pelvis inside the crouch |
| Sleeve balloons | Compare skinning methods and corrective gain | Try neighboring poses with a soft bend |

**Compare skinning methods**

Linear blending of opposing rotations can lose volume. Blender's Preserve Volume uses a quaternion-based alternative that can retain shape but can introduce bulging. Test both on the same motion. Corrective Smooth can help local artifacts after a deformation, but broad smoothing can erase folds.

**Drive a correction**

Sculpt the difference in the problem pose. Ensure the shape is evaluated in the intended modifier space. Drive it from local bend and, when needed, twist or elevation. Ramp up and down across nearby poses. Keep the rigid layer outside the skin correction.

**Test**

Use a grid of three bend levels and three twist levels. A fix that works only in the central image needs a better driver, an additional shape or a simpler underlying deformation.

Reading IDs  7, 11, 13, 14, 19, 134

## Make Blender edits reversible

Use Blender to inspect the evaluated result. Constraint targets, action slots, layered actions, drivers and non-linear animation can all change what a control produces.

| Tool | Useful job | Before trusting the result |
| --- | --- | --- |
| Pose assets and markers | Save a neutral, stress poses and story beats | Check target rig, selected controls and side |
| Dope Sheet and NLA | Retime blocks and inspect strip ownership | Find repeated, scaled or blended strips |
| Graph Editor | Review channels, handles and unwanted extrema | Compare local curves to world trajectories |
| Motion Paths | Inspect arcs and spacing of heads or tails | Refresh paths after a change |
| Constraints and drivers | Bind target spaces and pose responses | Check order, influence, dependencies and locks |
| Evaluated geometry | Inspect final vertices, normals and props | Apply world matrices and track topology changes |

**Protect the input**

Save a version, duplicate the active animation data that will change and verify that editing it leaves the source alone. Record the active slot or strip and any shared scene users. Make a single reversible pass within a bounded range. Preserve boundary tangents.

**Check the output**

After keying, set the scene time again and inspect evaluated bones or mesh points. In Python, use the evaluated dependency graph, release temporary meshes and restore the frame. Reopen the saved copy in a clean session and check any external script, add-on or simulation dependency.

**Test**

Move one control on the copy. Confirm that the intended mesh follows and the source remains unchanged. Label any required add-on or driver that a clean session will need.

Reading IDs  12, 13, 19, 24, 40, 57, 58, 59, 60, 89, 125, 133

## Reading list

Use studies for scope-limited human evidence, lessons for craft and documentation for tool behavior. Check source access before reporting a viewing or result.

- 4. [Joseph White / Pushing and pulling](https://www.animationmentor.com/blog/tutorial-animating-pushing-and-pulling-motions/)
- 7. [Chumanov, Heiderscheit & Thelen / Hamstrings](https://pmc.ncbi.nlm.nih.gov/articles/PMC3057086/)
- 8. [Neumann & Camargo / Serratus anterior](https://pmc.ncbi.nlm.nih.gov/articles/PMC6849091/)
- 10. [Jahirul Amin / Rigging shoulders and arms](https://caveacademy.com/wiki/post-production-assets/rigging/rigging-training/introduction-to-rigging-course/04-rigging-the-shoulders-and-the-arms/)
- 11. [OpenStax / Muscle tension](https://openstax.org/books/anatomy-and-physiology-2e/pages/10-4-nervous-system-control-of-muscle-tension)
- 12. [Blender / IK constraint](https://docs.blender.org/manual/en/4.5/animation/constraints/tracking/ik_solver.html)
- 13. [Blender / Weight Paint options](https://docs.blender.org/manual/en/4.3/sculpt_paint/weight_paint/tool_settings/options.html)
- 14. [Blender / Armature modifier](https://docs.blender.org/manual/en/4.3/modeling/modifiers/deform/armature.html)
- 19. [Blender / Shape keys](https://docs.blender.org/manual/en/4.3/animation/shape_keys/introduction.html)
- 21. [Doodley / Animating Arms, FK vs. IK](https://www.youtube.com/watch?v=JnkAlwMjalc)
- 24. [Blender / Rigify generated controls](https://docs.blender.org/manual/en/4.5/addons/rigging/rigify/rig_features.html)
- 38. [Animation Mentor / Animating a Character Holding a Prop](https://www.animationmentor.com/blog/how-to-animate-your-character-when-hes-holding-a-prop/)
- 40. [Blender / F-Curve properties](https://docs.blender.org/manual/en/4.1/editors/graph_editor/fcurves/properties.html)
- 43. [StatPearls / Hand compartments](https://www.ncbi.nlm.nih.gov/books/NBK532942/)
- 50. [Blender / Rigify bone positioning guide](https://docs.blender.org/manual/en/latest/addons/rigify/bone_positioning.html)
- 57. [Blender / Copy Rotation constraint](https://docs.blender.org/manual/en/4.3/animation/constraints/transform/copy_rotation.html)
- 58. [Blender / Bone Collections](https://docs.blender.org/manual/en/4.3/animation/armatures/properties/bone_collections.html)
- 59. [Blender / Motion Paths](https://docs.blender.org/manual/en/4.3/animation/motion_paths.html)
- 60. [Blender / Pose Library](https://docs.blender.org/manual/en/4.3/animation/armatures/posing/editing/pose_library.html)
- 89. [Blender / Cloth cache](https://docs.blender.org/manual/en/4.3/physics/cloth/settings/cache.html)
- 121. [Kovar, Schreiner & Gleicher / Footskate cleanup](https://graphics.cs.wisc.edu/Papers/2002/KSG02/)
- 122. [Daniel Holden / IK and foot locking](https://theorangeduck.com/page/inverse-kinematics-foot-locking)
- 125. [Blender / Evaluated objects and geometry](https://docs.blender.org/api/4.5/bpy.types.Depsgraph.html)
- 133. [Blender / Graph Editor smoothing tools](https://docs.blender.org/manual/en/4.5/editors/graph_editor/fcurves/editing.html)
- 134. [Blender / Corrective Smooth modifier](https://docs.blender.org/manual/en/4.5/modeling/modifiers/deform/corrective_smooth.html)
