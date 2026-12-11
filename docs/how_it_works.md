# How barrelreg works

barrelreg names the barrels of the mouse whisker barrel field (wS1) in a cleared light-sheet brain and gives every
voxel of the barrel field an Allen CCF coordinate. The coordinate comes from the barrels found in the brain's own
autofluorescence channel (ch0), not from the whole-brain registration.

## Why it is needed

- **A whole-brain registration has no barrel information.** It aligns the brain to the atlas by its overall shape and
  intensity, so it can place the cortex well and still put the atlas barrels in the wrong place.
- **The barrels are visible.** In L4 of ch0 they appear as bright patches separated by dark septa, so the atlas
  barrel map can be fitted onto them directly.

## The steps

**1. Whole-brain registration** (brainreg to any atlas with Allen region IDs, at 20 or 10 µm). It is used only to
find the hemisphere, the rough position of SSp-bfd, and the pia and white-matter surfaces. Its barrel placement is not
used.

**2. The brain's own flatmap**.
- A depth coordinate is solved between the registered pia (0) and white matter (1), a Laplace equation on a 20 µm
  crop.
- Every cortical voxel is followed along the depth gradient (its streamline) to the L4 level, and the L4 surface is
  laid flat (PCA plane, axes anterior and dorsal).
- So each voxel gets a flat position. Lines of constant flat position run along the columns and follow the curvature
  of this brain's cortex.
- Everything is then interpolated to 10 µm.

**3. The fixed template**, built once from the CCF.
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

**8. Back to 3D**.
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

## Profile default

The steps above are the method of profile `aster`. Profile `default` runs the same steps with a few settings changed,
fits several candidates per brain, and adds a check by eye with optional seeding.

| | `aster` | `default` |
|---|---|---|
| Image channel | ch0 | every channel present, one candidate each |
| Sharpening | no | each channel also fitted sharpened (`sharpen` amounts) |
| Search (step 6) | scale 0.7–1.4, rotation ±20°, shift ±600 µm, 5 placements | scale 0.6–1.5, rotation ±30°, shift ±800 µm, 8 placements, each polished on a fine local grid |
| Slab depth (step 4) | 2 offsets (contrast, pattern), most matched barrels wins | 11 offsets, −350 to +150 µm every 50 µm, highest barrel contrast wins |
| After matching | — | contrast refinement |
| Lesions | artefact cores masked | optional: whole lesions and their rims masked (`lesion_mask`) |
| Hemispheres | both | `[1]` (left) unless `hemispheres` is set |
| Fit chosen | the only fit | automatically by contrast over every channel, then checked by eye ([verification.md](verification.md)) |
| Seeded fit | — | clicked barrel centres replace the search |
| Time | ~9 min per hemisphere | ~1 hour per candidate and hemisphere; ~5 min per seeded candidate |

**Sharpening.** `I' = max(0, I + a · (I − G_σ * I))` with σ = 60 µm (about a quarter barrel) and amount a (1 by
default), on every image channel before the slab is taken. It boosts barrel-sized edges without changing the coarse
intensity, which helps blurred brains.

**Contrast refinement.** The search placements are ranked again by barrel contrast, and the atlas barrel landmarks are
moved to maximise it. The refined fit is kept only when its contrast beats the matched fit by more than 0.02. It is
skipped for seeded fits, where it could jump back to a wrong placement.

**Scoring on every channel.** Each fit is scored on every channel's slab at the same depth and mask
(`contrast_after_ch<c>`); their mean (`contrast_both`) makes fits on different channels comparable.

**Seeded fit.** At least 3 barrel centres clicked on the flat L4 image replace the search (step 6): the least-squares
similarity (scale, rotation, shift; Umeyama) from the atlas barrel centroids to the clicks gives the one starting
placement. Matching, warp and slab choice then run unchanged.

## Surface damage

The depth below the pia is the distance to the tissue edge in the image. Measured to the *nearest* edge, a notch, dent
or tear in the surface pulls everything around it upwards: the L4 slab and the layer boundaries bow into the damage, and
the columns under it get the wrong layers. barrelreg therefore measures depth from the surface after a morphological
closing with a 400 µm ball. Damage up to roughly 0.8 mm across is bridged, while the convex surface of intact cortex
does not move. This assumes the tissue in a notch was torn away, not pressed down. Tissue that is missing stays
missing; the columns there simply start lower, with the correct layer. `surface_bridged_frac` in the metrics is the
fraction of the L4 band whose depth changed by more than 30 µm; intact hemispheres are near 0.02–0.06, notched ones
above 0.1.

## References

- Bolaños-Puchet S, Teska A, Hernando JB, et al. (2024). Enhancement of brain atlases with laminar coordinate systems: Flatmaps and barrel column annotations. *Imaging Neuroscience* 2:1–23. doi:10.1162/imag_a_00209.
- Umeyama S (1991). Least-squares estimation of transformation parameters between two point patterns. *IEEE TPAMI* 13:376–380.
- Myronenko A, Song X (2010). Point set registration: Coherent Point Drift. *IEEE TPAMI* 32:2262–2275.
- Kuhn HW (1955). The Hungarian method for the assignment problem. *Naval Research Logistics Quarterly* 2:83–97.
- Bookstein FL (1989). Principal warps: thin-plate splines and the decomposition of deformations. *IEEE TPAMI*
  11:567–585.
