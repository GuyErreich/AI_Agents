# Find a leak even when nothing intersects

Topics: visibility occlusion object masks ID colors gap seam hidden silhouette pixel opening lining leak notch exposure overlapping folds

**Does the object affect the image?** Hold geometry, pose, crop, resolution, projection and light fixed. Compare neutral clay with and without the item, then compare unlit silhouette masks. Changed clay inside an unchanged outline can indicate a visible interior object or its lighting contribution. Identify which with object IDs. A matching exterior cannot certify a hidden palm, fastening or lining.

**How much shows?** In each view count the pixels of the same named parts in the assembled ID mask and the isolated mask. Divide visible by isolated at identical framing and threshold. For example 60 of 240 pixels means one quarter of this projection is exposed. A tiny edge can score 100%. Report width and location too. A zero denominator is unavailable. A fraction outside [0,1] warrants checking crop, evaluated geometry, part membership and masking. Keep occluders out of the denominator and preserve modifier targets.

**What fills the opening?** Mark expected openings separately from forbidden gaps. In a face-on buckle or collar, trace the first visible surface inside the opening. Label backing, lining, skin, gear or background. Compare the largest connected patch inside each disputed join. Keep the crop and sample density constant. If a dark crease stays on one surface, test light and depth. If IDs switch, inspect the physical join before adding a crease.

**An exterior notch can evade a hole search.** Scan the outer boundary for jumps between adjacent columns, then inspect the actual contour. Slanted cuts and intentional gaps also create jumps. Check opposite obliques at equal elevation and distance. For a full turnaround include level views and raised and lowered views where the edge can open. Reserve an angle for a final test. Fix the hidden return before changing the visible opening. Repeat the original failure view and the opposite side. Check collisions independently.
