# How barrelreg works

barrelreg names the barrels of the mouse whisker barrel field (wS1) in a cleared light-sheet brain and gives every
voxel of the barrel field an Allen CCF coordinate. The coordinate comes from the barrels found in the brain's own
autofluorescence channel (ch0), not from the whole-brain registration.

The figures are in [figures/](figures/). They are drawn from a registered brain by `scripts/make_doc_figures.py`.
The mathematics of the matching (search, CPD, Hungarian matching, leave-one-out, thin-plate splines) is explained in
[methods_explained.md](methods_explained.md).

## Why it is needed

- **A whole-brain registration has no barrel information.** It aligns the brain to the atlas by its overall shape and
  intensity, so it can place the cortex well and still put the atlas barrels in the wrong place.
- **The barrels are visible.** In L4 of ch0 they appear as bright patches separated by dark septa, so the atlas
  barrel map can be fitted onto them directly.

## The steps

![Pipeline](figures/0_pipeline.png)

**1. Whole-brain registration** (brainreg to any atlas with Allen region IDs, at 20 or 10 µm). It is used only to
find the hemisphere, the rough position of SSp-bfd, and the pia and white-matter surfaces. Its barrel placement is not
used.

**2. The brain's own flatmap** ([figure](figures/1_own_flatmap.png)).
- A depth coordinate is solved between the registered pia (0) and white matter (1), a Laplace equation on a 20 µm
  crop.
- Every cortical voxel is followed along the depth gradient (its streamline) to the L4 level, and the L4 surface is
  laid flat (PCA plane, axes anterior and dorsal).
- So each voxel gets a flat position. Lines of constant flat position run along the columns and follow the curvature
  of this brain's cortex.
- Everything is then interpolated to 10 µm.

**3. The fixed template** ([figure](figures/2_template.png)), built once from the CCF.
- The atlas L4 barrels (`allen_mouse_bluebrain_barrels_10um`) are drawn in the Blue Brain flatmap of the CCF and
  mapped linearly onto an L4 plane with the same convention and origin as step 2.
- The template therefore starts at the same place as the brain's flatmap, and the fit only has to correct the
  difference.
- It also stores the atlas cortical thickness and the atlas L4 bottom per flat pixel.
- It stores an inverse lookup: (flat position, atlas depth) → CCF voxel.
- The Blue Brain flatmap covers one CCF hemisphere; the right brain hemisphere is mirrored onto it (the annotation is
  symmetric).

**4. L4 slab.** Depth is measured below the *image* pia, not the registered one. The image surface is first closed
with a 400 µm ball, so the depth under a notch or tear is measured from where the surface would be (see "Surface
damage").
- **L4 bottom.** The bottom of the barrel row (the L4/L5 boundary) is found in ch0 for every column of the own
  flatmap. Columns are grouped into 100 µm patches and pooled over 200 µm. In each pooled ch0 profile against
  normalised depth, the slow pia-to-white-matter trend is removed; the bottom is where the barrel peak has fallen
  halfway to the trough below it. Patches without a peak are filled from their neighbours.
- **Slab.** It is sampled at a fixed offset above that bottom, so it follows the brain's own L4 instead of a fixed
  depth.
- **Two candidate offsets** are tried: best band-pass contrast, and best match to the barrel pattern. The whole fit
  runs at both, and the one that matches more barrels wins.

**5. Image barrels.** Lesions, vessels and debris are masked. The slab is band-passed and split into blobs by local
maxima and watershed. The blob centres are the landmarks; at this point they have no names.

**6. Search and matching.**
- **Search:** every scale (0.7–1.4) × rotation (±20°) × shift (±600 µm) of a synthetic barrel pattern (barrels
  bright, septa dark) is scored against the slab, and the 5 best placements are kept.
- **Matching:** from each placement, the template barrels are matched one-to-one to image barrels (CPD affine, then
  non-rigid, Hungarian matching, re-pairing, leave-one-out cleaning).
- **Choosing a candidate:** once the template is pinned onto the blobs, a naming shifted by one row can correlate with
  the image as well as the right one. So among candidates within 0.02 of the best correlation, the one whose matches
  an affine map explains best is kept. A naming error forces rows to shift against each other, which an affine map
  cannot do.

**7. Warp.** A thin-plate spline through the matched barrel centres, with stiffness chosen by leave-one-out. Outside
the barrel field it blends into a near-affine fit.

**8. Back to 3D** ([figure](figures/3_depth_mapping.png)).
- Each voxel takes the template barrel whose convex hull in the flat plane contains its corrected flat position, so
  the columns follow the streamlines. This is how the Blue Brain barrel annotation defines a column; where two hulls
  overlap, the nearest barrel wins.
- Depth is mapped piecewise linearly with three anchors per column:
  - image pia → atlas pia;
  - image L4 bottom (found in ch0) → atlas L4 bottom (the deepest barrel L4 voxel per template pixel);
  - the brain's white matter → atlas white matter.
- The brain's white matter per column is the deeper of two estimates from the whole-brain registration: the deepest
  registered isocortex below the image pia, and the registered cortical thickness. The first moves with any shift of
  the registered cortex against the image; the second does not. Taking the deeper one means a shifted registration
  cannot cut the columns short; the overshoot is at most the surface offset (typically 20–60 µm).
- Columns run from the image pia down to that depth.

**9. Into CCF.** (Corrected flat position, mapped atlas depth) → inverse lookup → CCF voxel. The result is stored like
brainreg's deformation fields (`ccf_field_{0,1,2}.tif`, mm), so points can be mapped exactly as brainreg maps them.

## Surface damage

The depth below the pia is the distance to the tissue edge in the image. Measured to the *nearest* edge, a notch, dent
or tear in the surface pulls everything around it upwards: the L4 slab and the layer boundaries bow into the damage, and
the columns under it get the wrong layers. barrelreg therefore measures depth from the surface after a morphological
closing with a 400 µm ball. Damage up to roughly 0.8 mm across is bridged, while the convex surface of intact cortex
does not move. This assumes the tissue in a notch was torn away, not pressed down. Tissue that is missing stays
missing; the columns there simply start lower, with the correct layer. `surface_bridged_frac` in the metrics is the
fraction of the L4 band whose depth changed by more than 30 µm; intact hemispheres are near 0.02–0.06, notched ones
above 0.1.

## Example result

![Overview of one registered brain](figures/example_overview.png)

![Flat L4 view of one hemisphere: initial placement, matches, corrected barrels](figures/example_flat_fit.png)

## Limits

- **No ground truth for the names.** Barrel names come from the matching criterion. Whisker responses recorded on
  probe tracks through the registered barrels are the best independent check.
- **CCF coordinates only in and around the barrel field.** Elsewhere the fields are NaN.
- **Some fits fail.** Lesions, tears, or a whole-brain registration more than ~600 µm off can make a fit fail; these
  show up as low contrast after the fit.
- **Layer boundaries are partly approximate.** The L4/L5 boundary is seen in the image (barrel bottom); the others
  come from the three-anchor mapping.
