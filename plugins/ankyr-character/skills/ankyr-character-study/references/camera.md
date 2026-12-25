# Depth estimates and light tests

## Recover depth with two views

Use a common scale, remove roll and estimate pose before comparing sides.

**Register**

For level orthographic views, subtract the same anatomical origin in each image. Divide by pixels per unit. Flip vertical image coordinates so up is positive. Use X across the head, D forward and Z up. Define positive yaw so forward depth moves screen-right.

**Predict**

For a fixed point, horizontal position u = X cos(theta) + D sin(theta). A front view gives X. A signed 90-degree view gives D for positive yaw. With X = 30 and D = 40, predict 49.5 at 45 degrees. Compare a withheld point before moving the surface.

**Know the limit**

Dividing by sin(theta) amplifies error near the front. At 10 degrees, a one-unit horizontal error alone can shift depth by 5.8 units. Fit several separated views or keep a depth range. For a pitched or perspective camera, fit camera and pose in 3D first.

[OpenCV projection and pose](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html) · [Lindeberg on scale selection](https://www.csc.kth.se/cvap/abstracts/cvap191.html)

## Read a shadow as a clue

The light can reveal a plane, hide a gap or draw a false contour across the skin.

**Classify**

An outline against empty space constrains projection. A cast edge can cross unrelated forms. A beard or fabric dye can darken a flat patch. Blurring an image at several scales helps locate persistent edges, but even a crisp edge can be paint.

**Test**

Lock the camera. Compare plain clay with the key light on opposite sides. Hide nearby hair, collars or straps for a second pair. For diffuse light the direct contribution follows reflectance times max(0, N dot L) times visibility, with light intensity held fixed.

**Decide**

If a stripe moves, trace the occluder. If it remains, rotate to inspect the contour and a physical section. A MatCap may light the inside of a recess. Disable cavity and shadows for a control, then use a real shaded render before deepening it.

[Heal et al. on shading](https://vision.seas.harvard.edu/papers/ShadingProcessor_CVPR2020.pdf) · [PBRT on radiometry](https://www.pbr-book.org/4ed/Radiometry,_Spectra,_and_Color/Radiometry)
