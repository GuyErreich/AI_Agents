# Blender operations, deformation and handoff

## Choose the least disruptive tool

Match the operation to the size of the change and the state of the mesh.

**Broad changes**

For silhouette, try Grab, Pose or a lattice with a generous falloff. For a plane, build volume and flatten selectively. For a narrow turn, adjust the support loops or smooth across the edge. Inspect a light sweep for a ridge at the mask boundary.

**Topology**

A relative shape key stores a change on matching vertices. Keep a protected base. Remesh and dynamic topology alter connectivity. Test them on a separate copy before relying on keys or UVs. Multiresolution can separate large forms from fine detail on a stable base.

**Automation**

Prefer built-in tools. Automate repeated camera framing, isolation, overlays, sections and counts. Check add-on provenance, maintenance, compatibility and permissions. Test unfamiliar code on an isolated copy. A file-access test proves neither live control nor GPU rendering.

[Shape key workflow](https://docs.blender.org/manual/en/latest/animation/shape_keys/workflow.html) · [Multiresolution](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/multiresolution.html) · [Script safety](https://docs.blender.org/manual/en/latest/advanced/scripting/security.html)

## Test the mesh in motion

Topology, appearance and performance are separate acceptance decisions.

**Geometry**

Check boundaries, winding, collapsed faces and self-contact. Interpret boundaries by part. An open eye patch can be intentional if its border remains covered. Inspect loops around openings and across bends. Test a gap with a section or a view through it.

**Deformation**

For an editable pass, inspect zero, partial and full influence, then likely combinations. Try a blink, smile, jaw opening, grip and elbow or knee bend where supported. Check the hidden side. Confirm that restoring zero recovers the baseline.

**Budget**

Count evaluated triangles per visible part and state exclusions. Include modifiers and instances in the delivery estimate. Compare candidate reductions at the intended camera. Keep density near contacts and bends. Test UVs, bakes and exported deformation separately.

[Blender retopology](https://docs.blender.org/manual/en/latest/modeling/meshes/retopology.html) · [Shape key workflow](https://docs.blender.org/manual/en/latest/animation/shape_keys/workflow.html)

## Run a controlled review

Save the reason for a change as carefully as the changed file.

**Compare**

Lock camera, pose, light, exposure and crop before making a change. Check the front, portrait and profile cheaply. For a full turn use eight evenly spaced angles. Inspect the silhouette, both obliques, the rear attachment and the dressed result at play size.

**Diagnose**

If two views disagree, retest registration and occlusion. If a correction trades one defect for another, separate the controls. Rebuild a small region on a copy when the topology fights the desired form. Keep a rejected trial only if it teaches something useful.

**Resume**

Reopen the candidate and confirm the intended controls, visibility and protected files. Record the evidence, one remaining mismatch and one next test. A new session should be able to reproduce that decision without reloading an entire conversation.

[Blender Studio workflow](https://studio.blender.org/training/stylized-character-workflow/3-full-body-sculpting/) · [Camera geometry](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html)
