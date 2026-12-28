# Fit a turned drawing and predict a view you did not use

Topics: reference registration perspective orthographic yaw tilt pitch roll camera lens fit foreshortening landmark projection math triangulation depth frontalizing

**Fit the view before the anatomy.** Choose stable anchors spread across both axes and depths. For a portrait use eye corners, nose base, lip center and chin, downweighting soft or expressive marks. For the body use the planted feet, visible limb sections and rigid features. Record image origin, handedness, crop and scale. Under a scaled orthographic hypothesis rotate around one center, then solve one scale and two image offsets. Reduce the weight of outliers and refit while omitting each anchor in turn. Report the range. A nominal front can have yaw.

**A small depth exercise.** In level registered orthographic views define positive depth so that a positive 90° turn takes it toward screen right. A material point has horizontal offset `u = x cos θ + d sin θ`. Front and 90° offsets 6 and 2 predict 5.66 at 45°. Two almost identical headings are unstable because the determinant is `sin(θ₂ − θ₁)`. Use well-separated headings. Predict a third without shifting the object. Silhouette extrema, sliding highlights and the midpoint of a partly hidden bag are different samples.

**Same framing, different distance.** Keep a fixed target height H at distance D on the optical axis. For effective vertical sensor size S use focal length `f = S D / H` in consistent units. At depth z toward the lens, scale each transverse offset from the axis by `D / (D − z)` relative to the target plane, with z below D. Project both ends before measuring a segment. At D = 10 a point two units nearer scales by 1.25. Even orthographic views shorten a tilted limb. Check the saved camera separately from the viewport projection toggle.

**Try to break the fit.** Fit the forearms, predict the shins and reserve a rear turn. If one camera helps the arms but hurts the legs, record both residuals in source pixels. Ignore rows merged with another object. A gain smaller than edge uncertainty is weak evidence. Keep the cameras locked for before and after. Do not bake disagreement between drawings into different limb lengths.

[MIT Vision Book, sections 5.3.1 and 5.3.2](https://visionbook.mit.edu/imaging.html)
