# PROGRESS - room makeover (bedroom-1, owner's room)

| stage | status | output | approved by owner |
|---|---|---|---|
| 1 capture (room-capture) | provisional | scene.json room: 4.0 x 3.5 m from the owner; ceiling, window, door assumed | size given by owner 2026-12-05 |
| 2 research + select (decor-research) | provisional | research/notes.md, design.json (A 86, C 72, B 62), major adaptation | style delegated to designer |
| 3 layout (furniture-layout) | provisional | scene.json items; check: 0 errors, 0 warnings, 1 info; routes 76 cm | |
| 4 3D + VR (room-3d-vr) | provisional | out/room.glb (2.5 MB, 38.6k tris, product forms of the IKEA items, photo-scanned CC0 surfaces incl. painted walls, corner shading), out/viewer/, out/previews/ (emulated Quest 3 OK) | layout approved 2026-12-05 ("excellent"); after textures, product forms, walls and beds: 3D approved 2026-12-05 ("yes, I approve") |
| 5 execution pack (decor-execution-pack) | provisional | out/exec/index.html, boq.csv: 11 priced lines = OMR 473.5 | |

"Provisional" = built on the assumptions below (to measure on site). The owner saw the 3D and approved the layout.

## Orientation (from the owner's photos)
N = AC wall (3.5 m), W = window wall, S = door wall (door at the E end), E = wall with the switch panel.

## Decisions
- Option A "two facing study corners in clay and wood": twin TARVA beds along W and E, heads at N;
  MICKE desk at the foot of each bed (W desk under the window); two ANKARUDDEN sliding wardrobes;
  terracotta N wall; oak slats 90 cm along each bed; LACK shelf and reading light over each bed;
  4 downlights + 2 reading lights + 2 desk lamps, all 3500 K (~98 lux average).
- AC kept where it is (owner). Ceiling fan and single ceiling light removed (designer).
- Owner 2026-12-05: "excellent, but I want realistic textures" (minor change, stage 4 only): oak grain on
  wardrobes, nightstands and slats (real battens), linen curtains and chairs, cotton bedding with soft pillows
  and a draped duvet, plaster walls, marble-look porcelain floor with 3 mm joints, contact shadows,
  reflections. Pinboard over desk 2 became a fabric board (it read as a painting).
- Owner 2026-12-05: "install the real product models, make the walls and the beds realistic" (minor, stage 4;
  curtain length also touches stage 5): no licensed IKEA 3D files exist (research/notes.md), so each product
  is drawn from its published size and photos (TARVA, MICKE, ANKARUDDEN, FLINTAN, SKURUP, LACK, split AC).
  TARVA shown white-stained as sold in Oman; beds 3 cm off the walls; walls in a scanned matt paint with
  shading in the corners; soft bedding (fitted sheet, turned-back duvet, throw, pillow); rug in the
  ELSYSTEM block pattern; curtain on a ceiling track, shortened to 163 cm (sill length) so it clears the
  desk and the slat panel. Mattresses and slatted bases are modelled but still not priced.
- First layout failed CIRC-01 (desk 2 chair + plant at the door, < 50 cm): wardrobe 2 moved west,
  desk 2 and bed 2 moved north, plant dropped.

## To measure on site (before ordering anything made to measure)
- Ceiling height (assumed 2.90 m) - curtains, slat panels, AC clearance.
- Window: centre 1.7 m from the S wall +/-40 cm, size 1.0 x 1.2 m, sill 0.95 m - all assumed; desk 1 and the
  curtain depend on it.
- Door: width 0.90 m and hinge on the E side assumed; desk 2 must stay clear of the leaf.
- Pilaster in the NW corner (assumed 25 x 18 cm) - bed 1 stops 2 cm short of it.
- AC: centre ~0.9 m from the W wall, height ~2.2 m; ceiling beam size assumed 25 x 30 cm.
- Room 4.0 x 3.5 m: rounded figures; bed 2 + desk 2 + door swing use 3.97 of the 4.0 m E wall length.
- Floor tile size (assumed 80 x 80) - only matters if tiles must be replaced.

## Open questions for the owner
- Is the result the change they want? Colours (terracotta wall), wood slats, desk at the bed foot.
- Two students confirmed? Mattresses and slatted bases to add (not priced yet).

## Next step
3D approved. Owner opens it on the Quest (viewer zip + room.glb delivered; private route: adb reverse to
localhost, see room-3d-vr references/vr-delivery.md section 1). Then: measure the "to measure on site" items,
update scene.json and rerun; the pack (stage 5) is the last gate. Rebuild everything with:
`python3 ../../.claude/skills/room-makeover/scripts/roomkit.py all scene.json --design design.json`
