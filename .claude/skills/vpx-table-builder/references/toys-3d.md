# Toys as 3D models: how, and what Elvira's first two taught

For a figure that no flat plate can stand in for (a gargoyle, a skull). Written 2026-12-22, looks step L7 of Elvira. No pictures here: photos,
comparison pictures and the finished models stay on SERVER in the title's work folder (`models\`), because they show or copy the maker's toys.

## What VPX takes (read in the source, 2026-12-22)

- A mesh is `meshes/<part>.glb` in the pack: meters, Y up, player side toward +Z. `gltf(x, y, z) = vpx(x, z, y) / 1852.7` (50 units = 1.0625 inch).
- `Mesh::LoadGLB` (`src/math/MeshGLTF.cpp`) reads **only** the first triangle primitive: POSITION, NORMAL, TEXCOORD_0, indices (8, 16 or 32 bit).
  Colours, materials, textures, nodes and their moves in the file are ignored without a word: apply every transform before writing.
- Colour comes from the image the part names, times the material's `base_color` (`fs_basic.sc`): keep that white.
- One `.glb` per part, even when four parts share a shape.
- A primitive is moved in this order (`Primitive::RecalculateMatrices`): size, `prim_trans` (TransX/Y/Z), `prim_rot1` (RotX/Y/Z), `prim_rot2` (ObjRotX/Y/Z), position.
  So one part can slide on a swinging part (Trans), swing with it (RotX) and stand turned on the table (`prim_rot2_z`). Turning about z goes the way a target's `rot` does.
- No play: `toy` true, `collidable` false, `hitEvent` false.

## The way that worked

1. **Cameras first** (`scripts/toy_cam.py`). Round inserts have a known place on p17, so each photo gives its camera. One figure that stands
   four times has one shape: all photos and all four copies are solved together. That gives landmarks to about +-1 unit, and each copy's place.
   Check: draw the known insert outlines over the photo. Read an insert at the edge the figure draws (the black rim, not the clear plastic).
2. **Shape from numbers** (`scripts/toy_mesh.py`). The recipe describes the toy as a distance field: ellipsoids, limbs, cuts, a bent sheet for a wing,
   placed at the measured landmarks. A change is one number, and the mesh is always closed.
3. **Compare every round** from the photo's own camera (`toy_render.splat`, seconds, no graphics card), with an outline traced on the photo.
   It reports the outline's mean distance in VPX units. Then look at close-ups of the face: a good outline says nothing about a face.
4. **Blender for the end** (`scripts/toy_blender.py`, headless): reduce the triangles with more kept on face, hands and feet, and render the finished
   `.glb` with its texture. The texture is computed place by place from the shape (folds dark, edges light), so no photo is in it.
5. **Place** (`scripts/place_models.py` + `titles/<set>/looks-models.json`): first `ready.py keep <work> <mesh> <picture>`, and the names it prints into the JSON (a finished file never changes: `looks-runbook.md`, rule 4). Then convert offline, convert back, compare the numbers.
6. **A shop's picture of the single part is the best check**: white background, so its outline is exact, and it shows sides no table photo does. Its camera
   comes from a few places read by eye, then from laying the model's outline on the photo's. A face alone is nearly flat and fits two directions:
   let the outline choose.

## Traps

| What happened | Why | Now |
|:--|:--|:--|
| One figure came out 5 units higher than its three brothers | Its two photos looked at it from similar directions | One straight front view fixed it: all four within 1.4. Two similar views don't fix a height |
| Two photos pulled the whole solve off (one camera ran away to infinity) | Little floor in view, nearly no perspective | Leave them out; fit their camera afterwards to the solved landmarks |
| The face looked wrong while the outline was 1.5 units off | Outlines don't see brows, eyes, mouth | Face close-ups from four sides each round |
| The finished gargoyle's forehead looked like a bare bottom to the player, though every close-up of the face fitted | The close-ups were at the figure's eye level. The cabinet view looks down on them at 51 to 57 degrees, and there the brow is most of the head | Two of the views of every round come from above: Stern's overhead photo from its own camera (52 to 60 degrees, nearly the player's), and `player_picture.py` |
| The same head still read wrong in VPX in the dark paint | One bright patch on the forehead with a dark line down its middle. On a sold machine seen from above (LE no. 358) the light lies in fine grain over the whole head, and nose and upper lip are as bright as the forehead | Judge paint in a VPX still at the size the player sees, beside an owner's picture from the same height |
| The figures came out a third too dark in VPX | The plates round them show a quarter of their colour without light (`LIT` in looks_build.py), the figures none | `"lit": 0.25` at the model. Measure the still against the photo's values |
| Blender stopped at 24,000 triangles instead of 3,000 | A vertex weight of 0 means "never touch" | Weights never reach 0 (`reduced`) |
| Smart UV Project cut a small rough figure into hundreds of pieces | Its angle limit breaks at every fold | `toy_mesh.atlas`: patches grow while they stay nearly flat; what would lie over itself becomes a patch of its own |
| A jagged line along the arms | The shadow estimate looked farther (8 units) than `within` reaches | Set `toy_mesh.WIDE` before colouring |
| Dark specks on a light arm | A hair-thin fold painted over its big neighbour | `bake` paints the large triangles first and never overpaints a covered place |
| Texture places that are not numbers | One triangle without area | It takes its neighbours' direction; `write_glb` refuses such numbers |
| Python took minutes for one mesh | Every point tested every part | `within` skips parts that are far away; `field` works only near the surface |
| Blender at low priority never finished | Game tests fill all cores | Normal priority, 3 threads. The helper uses the graphics card only while no VPinballX runs |

## Elvira: which pictures show the gargoyles and the skull

All 58 files of `source\stern-site` were looked at on contact sheets (4 are tiny icons). In the cabinet photos (whole machine from outside) both toys are too small to use.

| Picture | Gargoyles | Skull |
|:--|:--|:--|
| `8188e163` (LE; a 1600 px copy is in web-ref) | both crypt ones from the front, sharp; right house one, small | whole face from the front, top hidden by the gate |
| `fececb95` | both house ones, front and **their left side** | - |
| `cfec19ed` | both crypt ones from front right and above, very sharp; both house ones, one cut off | from above and its right |
| `0109e8ae` | both house ones, **their right side**, above | - |
| `cf9b4a57`, `ff1cb4de` (same camera) | all four from above | from above, forehead partly hidden |
| `d0617d71` (Premium), `be72b5bc` (other edition) | all four from above | hidden: the gate plate is up |
| `c635fa5a`, `b81c37e7` (other edition, dark metal paint) | crypt pair; house pair, front right and front | hidden |
| Manual p56, drawings 5.33 and 5.35; p55, 5.32 | - | **the whole skull as a wire mesh**, from the front right and from behind |
| `web-ref\gargoyle` (references only) | straight front, exact side view, left side, inside of the wings; `PART_*`: the single part from the left and below, from the front and below, from its right | - |
| `web-ref\skull` (references only) | - | `PART_skull-on-scoop`: the whole head with its seams, from the front and its left; `plate1` to `plate6`: the order of the crypt door's moves |

- **"Four alike" is right**, and measured: one shape fits all four with a misfit of 1.13 (1 = the reading error alone). None is mirrored: every one leans on
  its own left hand, and its right hand hangs over the right knee.
- **"The manual shows only a part number" is right for the gargoyle, wrong for the skull**: 5.35 is a true projection (seven points fit within 3 units).
- Each gargoyle is turned 4 to 6 degrees to its left against its bracket, all four the same way.
- **Two paints exist.** Stern's own photos and film show lilac grey. Every machine in owners' and shops' pictures (seven) and the spare part are dark pewter
  with light brushed on. So the table uses `gargoyle_dark.png`; `gargoyle.png` (lilac) has the same layout.

## Elvira: measured sizes (VPX units, 47.06 = 1 inch)

| What | Value | How sure |
|:--|:--|:--|
| Gargoyle: sole to horn tip | 64 (1.36 in) | measured, +-1 |
| Gargoyle: wing tips above the soles, apart | 63; 24.5 | measured, +-1 |
| Gargoyle: feet, outer toe to outer toe | 24 | measured, +-0.6 |
| Bracket tops (where they stand) | 66.7 above the playfield | measured, +-1.5: four soles 66.0 to 67.4, front edges 64.1 to 69.3 |
| Skull: height, width, depth | 57, 40, 61 | measured: face from photos, back from 5.35, both checked on the picture of the single part (0.9 off on average) |
| Skull: how far it slides on the scoop | 17.9 back and 4.0 up from where it is shown | measured by the crypt's worker on two pictures; here on one: 14.5 and 5.2, +-3 |
| Skull: between the pupils | 17.9 | measured, +-1.5 |
| Skull: chin above the playfield when shown | about 3.5 | measured, +-1.8 |
| Gargoyle's underside | soles and seat level | measured: two pictures from below, outline 1.4 and 1.5 off on average |
| Gargoyle's back | - | estimated from two side views; no picture shows it straight on |
