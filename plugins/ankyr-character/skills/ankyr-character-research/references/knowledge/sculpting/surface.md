# Shape a transition without leaving a mask edge

Topics: sculpt mask falloff smooth banding brush sculpting loops bevel curvature patch curve crease nearest edge normals vertex spacing

**A brush narrows at a corner.** Equal loop counts cover unequal distances as the mesh turns. Define the guide in a stable local plane or on the connected surface. For a point p and segment a to b set `v = b − a`, clamp `t = ((p − a) · v) / (v · v)` to [0,1] and measure to `a + t v`. Skip zero-length segments or treat them as points. Minimize over the intended edge chain. Restrict the patch before measuring so a lip, adjacent finger or opposite side of a fold cannot win.

**A second dimple appears.** Plot signed movement against distance along an unchanged section. Give the supporting side and returning side separate widths and strengths. Let displacement and its slope settle before the mask ends. Broaden the return if a narrow trough survives raking light. If the stripe tracks the mask border when it moves, fix the mask. At open boundaries truncate the smoothing neighborhood and renormalize its weights. Wrapping an array index from the first row to the last can stamp a remote stripe under the chin.

**A crease reads as a cut.** Establish the envelope with Grab, build the raised plane with broad clay strokes and shorten only the compressed side. Add a local lip only where a return is visible. Leave a quiet plane beside it. For hard trim compare bevel widths at fixed edge selection, profile, scale and light. Then vary segments only if faceting survives at delivery size. Inspect corners and openings for overlap or clamping. Smooth shading changes highlights without repairing a broken outline.

**Stop or rebuild.** Compare the same profile and opposite oblique in neutral clay. If independent edits keep trading a ridge for a dent, return to the last sound version and replace the support patch on a separate copy. Preserve keyed topology. An extra subdivision level cannot repair a wrong attachment.
