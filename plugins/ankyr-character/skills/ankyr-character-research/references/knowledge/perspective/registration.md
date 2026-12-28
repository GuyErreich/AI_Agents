# Register views before measuring edges

Topics: perspective orthographic light camera projection depth shadow occlusion bevel lens pigment silhouette registration

[Blender camera documentation](https://docs.blender.org/manual/en/4.4/render/cameras.html) explains foreshortening with distance and parallel projection. For a level pinhole camera, projected size is proportional to focal length divided by camera depth. A 40 mm feature at 900 mm appears about 11% larger than a parallel identical feature at 1,000 mm. The comparison assumes identical focal length, crop and image scale.

**Registration.** Trace at least two stable landmarks around the disputed area. Lock pose, crop and scale across variants. Compare a level orthographic section with a plausible perspective view. If a drawing has contradictory turns, use the strongest landmark per view and keep an uncertainty interval. Never stretch a single plate independently to force agreement.

**Edge test.** Compare the flat object mask, smooth neutral clay and reversed light. If the dark line changes sides, test a shading explanation. A stationary feature could still be pigment. Check occlusion in an oblique view and trace a section before adding a shell. A highlight can grow wider when an edge is rounded without any increase in the thickness of the sheet.

Record the original view and a withheld angle. Adjacent frames made from a single generated image share the same guess.
