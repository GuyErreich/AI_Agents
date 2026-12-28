# Pick a reversible construction trial

Topics: sculpting prototype mask extract shell solidify modifier shrinkwrap thickness duplicate hybrid Blender geometry

[Blender's Mask Extract documentation](https://docs.blender.org/manual/nb/5.3/sculpt_paint/sculpting/editing/mask.html#mask-extract) describes a separate mesh and optional Solidify modifier. [Solidify documentation](https://docs.blender.org/manual/en/5.0/modeling/modifiers/generate/solidify.html) explains scale and corner limitations. Verify against the installed Blender version before scripting.

| Evidence | Candidate | Failure to check |
| --- | --- | --- |
| Fitted yoke or close vest | Extract a mask or duplicate selected faces on a disposable mesh. Edit the neckline and armhole independently. | An inherited crease follows anatomy where the panel should bridge it. |
| Hanging hood, sleeve or skirt | Construct a sheet from anchors and free edges. Pin only the supported area. | A uniform surface projection hugs the leg or neck. |
| Hidden undershirt | Keep a reversible fit proxy and model visible returns through openings. | A missing layer appears on a high angle or in a required outfit change. |
| Rigid piece and binding | Shape the main arc, then form the folded rim locally. | A thick bevel on the entire plate doubles the apparent bulk. |

Inspect existing modifiers before adding thickness. Compare evaluated inner and outer surfaces in the same world units. Use a copy for scale or topology changes, especially with keys. Record which side grows. Compare three small spacing variants under identical light. Keep material, attachment, camera and support unchanged until one cause is established.

A successful proxy does not authorize deleting a layer. Check silhouette, visibility, required variation and reversibility before choosing final geometry.
