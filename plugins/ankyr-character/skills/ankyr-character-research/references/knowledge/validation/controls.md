# Check combinations and the triangles that get drawn

Topics: shape key keys controls mixes blend relative basis triangles triangulation diagonal triangle flips normals inversion subdivision solidify self-intersections crossings mesh topology clearance

**Record the dependency.** Keep object names, reference keys, values, masks, drivers, transforms, modifier order and viewport versus render levels. Zeroing a child key need not restore a prior stage. A lid and lash, or a boot upper and overlay, may share one adjustment. Restore the whole group with the required parents. A topology change belongs on a separate copy. Keep coarse proportions accessible. Establish the replacement topology before adding expression keys or fine Multires levels.

**Try a small matrix.** For two independent controls try every pair from {0, 0.5, 1} at each relevant subdivision level. Include opposing settings. For many controls prioritize dependency boundaries, likely conflicts, all-off, isolated, combined and intermediate states. If only matched values work, test and label the coupled control. Keep unsupported combinations explicit. No finite sample proves all blends.

**Inspect the same state in three ways.**

1. Compare original polygon loops and vertex correspondence where stable. Carry the original triangle indices through the displacement to detect collapsed or flipped local patches. Use a consistent local frame for orientation so a whole-limb rotation is not called a flip.
2. Recompute tessellation. A nonplanar quad can choose another diagonal. Inspect current triangle area and orientation against the local parent surface. A changed diagonal alone is a prompt to inspect. If a thin patch doubles back, try a common displacement across neighbors and fade it into the larger edit.
3. Evaluate the final stack. A topology-changing modifier requires fresh geometry tests, not source indices. Check self-crossings, pairwise crossings, local clearance and intended attachments separately. Use bounds to reject distant pairs, then inspect triangle hits and adjacency. Test containment as well as crossings for nested solids. A nearest vertex or an edge flag is insufficient.

**Report the failure.** Name object, setting, level, space, first bad region, detection method, exclusions and remaining risk. Recheck the repaired state in the opposite view. Static coverage says nothing about continuous motion. Reserve rig deformation for its own request.

[Blender Mesh API, calc_loop_triangles](https://docs.blender.org/api/current/bpy.types.Mesh.html) · [Shape key controls](https://docs.blender.org/manual/en/5.0/animation/shape_keys/shape_keys_panel.html) · [Solidify and object scale](https://docs.blender.org/manual/en/5.0/modeling/modifiers/generate/solidify.html)
