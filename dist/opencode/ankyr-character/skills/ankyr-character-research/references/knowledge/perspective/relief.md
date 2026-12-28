# Transfer a painted mark without carving a shadow

Topics: shadow shadows illumination illusion pigment color beard stubble reflected light MatCap normals clay depth wrinkles expression reprojection ray silhouette

**Name the alternatives.** An edge can be an outline, overlap, surface turn, cast shadow, pigment boundary or highlight. Mark the object on each side. Preserve an unlit mask, neutral clay and a fixed-pose render. Hide obstructing hair, armor or accessories for a second diagnostic set. Restore them before judging identity.

**One change per proof.** Reverse a single directional light with geometry and camera fixed. Check that the two captures actually differ. Then toggle cast shadows at one light direction if supported. A moving border on a smooth depth section suggests a cast shadow. A bright band following the view can be specular. A stationary edge still needs support from the mask, geometric normals, a section or occlusion in another angle. A smooth normal field may conceal a geometric corner. MatCap helps isolate planes but cannot reproduce a painted lighting setup.

**Keep useful shading.** Use the gradient around a bowl to propose a radius and the reach of a chin shadow to test projection. Compare two plausible shapes under similar light and reject one only if another view or section contradicts it. Painted shading alone cannot supply unique depth.

**Transfer a path.** With a fitted camera, cast rays through sampled points on the visible mark onto the intended surface. Reject back-side, obstructed, grazing and missed samples. Store the triangle and barycentric weights on the approved topology. Reproject the attached guide in a level front and both turns. Omit unsupported intervals instead of bridging a hidden corner. This borrows depth from the provisional sculpt. It estimates placement only. Refit if topology or pose changes before deciding on relief.

[Belhumeur, Kriegman and Yuille on shape ambiguity, figures 1–3](https://www.cs.jhu.edu/~ayuille/PubsJournal/J52BelhumeurKriegmanYuille99.pdf)
