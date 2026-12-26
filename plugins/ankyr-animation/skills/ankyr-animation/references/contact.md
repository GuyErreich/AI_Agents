# Hands, cloth and equipment

From fingertip behavior to secondary motion

In this section

- Build a hand from its task
- Prepare the grip in flight
- Let the fingers rest, too
- Anchor cloth before adding drag
- Keep hard parts hard

## Build a hand from its task

Choose an open palm, hook, loose fist, pinch or wrap before setting individual rotations. The spaces between fingers often describe the action as clearly as the fingertips.

**Read the joints**

Each long finger has a knuckle at the palm (MCP), a middle hinge (PIP) and an end hinge (DIP). A bend at the knuckle carries the entire finger. The superficial flexor connects to the middle phalanx and the deep flexor reaches the last one. Small hand muscles contribute to spreading and shaping.

**Coordinate without cloning**

The joints and adjacent digits interact. Start with grouped curl and splay. Add an individual override for the working digit. A hook can keep the knuckles relatively open while the outer joints close. A broad wrap uses palm cupping and the knuckles as well.

**Make the palm flexible**

Allow the little-finger side of the palm to fold toward the thumb when needed. For a light touch, relax unused fingers in a coherent family of arcs. Test the shape from the thumb side and fingertips. Straight parallel fingers can be right for a deliberate flat brace.

**Test**

Pose the same wrist as a point, a hook and a relaxed reach. Check which joint changes the silhouette most. Keep that control easy to animate.

Reading IDs  35, 36, 41, 42, 43, 44, 48, 49

## Prepare the grip in flight

A hand already contains information about the object before it arrives. Reach, aperture, contact and load are related events with different timing.

| Beat | Hand and thumb | What must remain clear |
| --- | --- | --- |
| Approach | Rotate the forearm toward the task | An elbow route that leaves room for the grip |
| Preshape | Open to the object's width and orientation | Clearance for pads, nails and the far edge |
| Contact | Set intended pads as each arrives | Contact order that matches the grip |
| Load | Close remaining space and brace | A reaction through wrist, elbow and torso |
| Release | Unload, open and withdraw | No pop when the parent space changes |

**Let the thumb oppose**

Position the base across the palm with rotation that brings its pad toward the opposing digit. Then tune its knuckle and tip joint. For a cylindrical grip, allow the fingers to wrap at different depths. For a pinch, check the two facing pad surfaces from the side.

**Transfer a prop safely**

Decide who owns the prop before and after contact. Match the incoming hand or prop transform in its destination space before changing constraint influence. Preserve the world pose at the transfer. Keep a second hand relative to the held object if the first controls it. Avoid dependency loops.

**Test**

Compare contact, first lift and release with the hand mesh visible. Check the far side. A fingertip origin on the handle can still leave the actual pad floating.

Reading IDs  37, 38, 45, 46, 47, 112, 119, 120

## Let the fingers rest, too

An arm can help manage rotation. A fingertip can gather sensory information from a stable surface. This does not require continuous finger flutter in every walk or run.

**Use a hierarchy**

Begin with the hand's purpose and wrist angle. Relaxed wrist extension can encourage finger flexion through passive tendon tension. The effect varies and deliberate muscle activity can override it. Use a small coupled response that can be turned down during a precise grip.

**Choose contact strength**

For a brush, let one or two pads follow a surface while the trunk stays supported by the legs. For a load-bearing brace, route the reaction through the palm and shoulder and let the elbow accept it. For a free hand during running, reduce motion to a coherent loose shape and a little wrist follow-through.

**Protect the gesture**

Give a finger a distinct lead only if it searches, grips, points or anticipates impact. A shared action with one delayed release is often clearer than five independent oscillations. Keep a relaxed default pose available.

**Test**

Mute the digit animation. If the acting reads equally well, restore only movement tied to wrist rotation, effort, contact or release. Inspect the new result at the actual shot size.

Reading IDs  34, 51, 52, 53, 54, 55, 56, 79

## Anchor cloth before adding drag

A hem can travel after the belt stops. The attachment has to explain that motion, and the cloth must have a route around the body.

**Choose a layer**

Use skinning for snug fabric, corrective shapes for repeated compression, articulated controls for directed loose panels and cloth simulation for complex interaction. Give each layer a distinct job. Two stacked systems driving the same displacement can double the motion.

**Build the test**

Separate locked, flexible and free zones. Fit the rest shape without starting intersections. Use a smooth pin gradient near seams, simple collision surfaces and adequate geometry for folds. Inspect scale and collision thickness before increasing quality steps. Add self-collision only where it solves a visible problem.

**Check reversal**

Run a step, a sudden turn and a stop. Trace the anchor and trailing edge. Look for stretch at the pin boundary, tunneling, cloth caught between legs and a hem that settles too mechanically. Recalculate from a valid pre-roll after changes to timing, colliders or topology.

**Test**

Hide everything below the first row of folds. The belt or shoulder attachment should stay connected during the largest twist. Then restore the panel and check the return to rest.

Reading IDs  17, 18, 85, 86, 87, 88, 89, 90

## Keep hard parts hard

A hard plate can follow a soft strap. Its silhouette should explain where it turns, where it stops and which edge can slide under its neighbor.

| Part | Attachment model | Stress test |
| --- | --- | --- |
| Shoulder plate | Strap and limited hinge following shoulder | Lift, reach across, drop and inspect the neck gap |
| Overlapping waist plates | Rigid pieces with shared sliding overlap | Deep fold, trunk turn and wide stance |
| Forearm guard | One rigid parent with controlled twist | Palm up to palm down with the wrist flexed |
| Satchel or sheath | Fastener, weight and restrained lag | Stop beside the hip, then reverse |
| Skin-tight garment | Skin weights and crease correctives | Compression under the rigid boundary |

**Design the clearance**

Draw the volume swept by the upper arm and thigh. Establish a plate pivot at the plausible mounting point. Let a mechanism lift, slide or rotate within a limit. If the hard part blocks a required pose, adjust its construction or the route. Bending metal to disguise a missing hinge usually reads as rubber.

**Check rigid transforms**

Avoid accidental nonuniform scale from a parent. Keep each plate rigid, with separate controls for articulated sections. Compare the silhouette of bare skin, garment and rigid layers in the same stress pose. Use a strap or lining to bridge a real gap.

**Test**

Measure the distance between two corners on one plate throughout the action. If it changes without design intent, inspect inherited scale, deformation weights and stacked constraints.

Reading IDs  10, 14, 18, 91, 92, 94

## Reading list

Use studies for scope-limited human evidence, lessons for craft and documentation for tool behavior. Check source access before reporting a viewing or result.

- 10. [Jahirul Amin / Rigging shoulders and arms](https://caveacademy.com/wiki/post-production-assets/rigging/rigging-training/introduction-to-rigging-course/04-rigging-the-shoulders-and-the-arms/)
- 14. [Blender / Armature modifier](https://docs.blender.org/manual/en/4.3/modeling/modifiers/deform/armature.html)
- 17. [Aaron Blaise / Overlap and drag](https://www.youtube.com/watch?v=i0i36AlJciI)
- 18. [Animation Mentor / Follow-through](https://www.animationmentor.com/blog/tutorial-animate-overlap-and-follow-through/)
- 34. [Animation Mentor / Animating Hand Gestures for Dialogue](https://www.animationmentor.com/blog/tutorial-how-to-animate-hand-gestures/)
- 35. [Häger-Ross and Schieber / Independence of finger movements](https://pmc.ncbi.nlm.nih.gov/articles/PMC6773164/)
- 36. [Proko / Five Hand Rhythms Every Sculptor Should Know](https://www.proko.com/course-lesson/5-hand-rhythms-every-sculptor-should-know)
- 37. [The Teleology of the Thumb](https://pmc.ncbi.nlm.nih.gov/articles/PMC5841599/)
- 38. [Animation Mentor / Animating a Character Holding a Prop](https://www.animationmentor.com/blog/how-to-animate-your-character-when-hes-holding-a-prop/)
- 41. [StatPearls / Flexor digitorum superficialis](https://www.ncbi.nlm.nih.gov/books/NBK539723/?report=reader)
- 42. [StatPearls / Flexor digitorum profundus](https://www.ncbi.nlm.nih.gov/sites/books/NBK526046/)
- 43. [StatPearls / Hand compartments](https://www.ncbi.nlm.nih.gov/books/NBK532942/)
- 44. [Leijnse, Quesada and Spoor / Finger joint coupling](https://pubmed.ncbi.nlm.nih.gov/20483414/)
- 45. [Thumb opposition in three dimensions](https://pubmed.ncbi.nlm.nih.gov/28888568/)
- 46. [Gradual molding of the hand to object contours](https://pubmed.ncbi.nlm.nih.gov/9497412/)
- 47. [Reilmann, Gordon and Henningsen / Fingertip forces](https://pubmed.ncbi.nlm.nih.gov/11685397/?dopt=Abstract)
- 48. [AnimSchool / Hand Posing 101](https://blog.animschool.edu/2018/07/17/hand-posing-101/)
- 49. [Kelly Vawter / Posing Hands for Animation](https://www.youtube.com/watch?v=pD_Lf-dryiE)
- 51. [Pontzer and colleagues / Arm swing in walking and running](https://pubmed.ncbi.nlm.nih.gov/19181900/)
- 52. [Kuhtz-Buschbeck and Jing / Upper limb activity during gait](https://pubmed.ncbi.nlm.nih.gov/21945656/)
- 53. [Su and colleagues / Finger motion induced by the wrist](https://www.sciencedirect.com/science/article/abs/pii/S0268003305000185)
- 54. [Binder-Markey and Murray / Passive forces across the wrist](https://pmc.ncbi.nlm.nih.gov/articles/PMC5597339/)
- 55. [Jeka / Light touch as a balance aid](https://pubmed.ncbi.nlm.nih.gov/9149759/)
- 56. [Kodesh and colleagues / Light touch during short walks](https://pubmed.ncbi.nlm.nih.gov/25450148/)
- 79. [Boström and colleagues / Balancing on a beam](https://www.frontiersin.org/journals/human-neuroscience/articles/10.3389/fnhum.2018.00008/full)
- 85. [Toon Boom / Follow-through](https://learn.toonboom.com/modules/animation-principles/topic/follow-through-principle)
- 86. [Blender / Shape and pinning](https://docs.blender.org/manual/en/4.3/physics/cloth/settings/shape.html)
- 87. [Blender / Physical properties of cloth](https://docs.blender.org/manual/en/4.3/physics/cloth/settings/physical_properties.html)
- 88. [Blender / Cloth collisions](https://docs.blender.org/manual/en/4.3/physics/cloth/settings/collisions.html)
- 89. [Blender / Cloth cache](https://docs.blender.org/manual/en/4.3/physics/cloth/settings/cache.html)
- 90. [Baraff and Witkin / Large Steps in Cloth Simulation](https://publications.ri.cmu.edu/large-steps-in-cloth-simulation)
- 91. [Fitzwilliam Museum / Articulated armor](https://data.fitzmuseum.cam.ac.uk/id/object/17733)
- 92. [Royal Armouries / Right pauldron](https://royalarmouries.org/collection/object/object-54731)
- 94. [The scapula during initial acceleration](https://pmc.ncbi.nlm.nih.gov/articles/PMC4899390/)
- 112. [Adobe Live / Thumb offsets, 17:47](https://www.youtube.com/watch?v=4U4iNytMxUc&t=1067s)
- 119. [Hand shaping](https://pmc.ncbi.nlm.nih.gov/articles/PMC6757566/)
- 120. [Grip timing](https://pubmed.ncbi.nlm.nih.gov/16217646/)
