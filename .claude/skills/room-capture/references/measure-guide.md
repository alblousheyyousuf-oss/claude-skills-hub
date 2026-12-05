# Measuring a room from photos - guide

Contents: 1 tested accuracy - 2 photo protocol (send to the owner) - 3 reference objects - 4 spec format -
5 reading pixels - 6 walls and heights - 7 plans and sketches - 8 tolerances by stage - 9 for the future app

## 1. Tested accuracy

Synthetic test (`tests/test_measure_synthetic.py`): an empty 4.60 x 3.80 m room rendered as two
1600 x 1200 "phone photos" from the corners, eye height 1.5 m; true pixel positions from the renderer, then
200 trials with clicks off by up to +/-2 px (95%). Distances measured: the far wall (4.58 m) and the side
wall (3.78 m) along the skirting line.

| reference on the floor | exact clicks | median error, +/-2 px clicks | 95% of trials within | tool's own +/- |
|---|---|---|---|---|
| 10 tile-joint crossings (60 cm tiles) | 0.0 cm | 1.3-1.7 cm | 3.8-4.9 cm | 4.1-4.7 cm |
| rug 2.00 x 1.40 m (4 corners) | 1.0-1.2 cm | 3.0-3.4 cm | 8.3-8.9 cm | 9.2 cm |
| A4 sheet (4 corners) | 0.5-0.6 cm | 69-76 cm | 6.7-18 m | 7-56 m |

Reading the same photo by eye with `grid` + `zoom` (rug reference): 4.558 m against 4.576 m true (1.8 cm off,
tool +/- 8.9 cm).

What this means: the maths is exact; the error comes from the clicks, and it grows with how far the
measured points are from the reference relative to its size. A small reference cannot measure a room, and
the tool says so through its +/-. Real photos add lens distortion and blur, so expect real errors to be
larger than these; trust the tool's +/- more than these numbers.

## 2. Photo protocol (send to the owner)

Arabic text to send:
> صوّر الغرفة وهي فارغة قدر الإمكان:
> 1. صورة من كل زاوية من زوايا الغرفة الأربع، والهاتف بالعرض (أفقي) على ارتفاع الصدر، بالعدسة العادية 1x، ويظهر فيها خط التقاء الأرضية بالجدران.
> 2. ضع على الأرض في منتصف الغرفة شيئاً تعرف مقاسه بدقة: سجادة أو مرتبة، أو افرد شريط قياس 2 متر. إذا كانت الأرضية بلاطاً فقِس بلاطة واحدة بالمسطرة مع الفاصل.
> 3. صورة مستقيمة (مواجهة) لكل جدار فيه باب أو نافذة، ويظهر الباب كاملاً.
> 4. إن أمكن: قِس بشريط القياس طول جدار واحد طويل، وارتفاع السقف.
> 5. لا تستخدم وضع البانوراما ولا البورتريه ولا الفلاتر.

Why each point: corners show two walls each, so every wall is seen twice (a cross-check); the 1x lens has
the least distortion; the reference must be large and near the middle, because accuracy falls with the
distance from the reference; the straight-on wall photos give the openings and the heights.

## 3. Reference objects

| reference | size | plane | use |
|---|---|---|---|
| floor tiles | measure one tile + joint (60x60, 80x80, 120x60 cm are common) | floor | best: many points spread over the floor |
| rug, mattress, mat | owner measures it, or the product page states it | floor | good |
| tape measure laid straight | 2-3 m (use two points of it plus a second line, or as a check) | floor | good as a check |
| interior door leaf | commonly 0.8-0.9 x 2.0-2.2 m - measure, do not assume | wall | heights, openings on that wall |
| wall tiles | measure one | wall | kitchens, bathrooms |
| A4 sheet | 0.297 x 0.210 m | floor / wall | small local distances only (a skirting height, a socket offset) |
| ID-1 card (bank card) | 85.6 x 53.98 mm | any | close-ups only |

## 4. Spec format

```json
{"image": "input/corner-sw.jpg", "plane": "floor",
 "reference": {"type": "rect", "px": [[1030.5, 1101], [1494, 816], [1120, 675], [704.5, 801]],
               "size": [2.0, 1.4], "note": "rug 200 x 140, owner's tape"},
 "points": {"NW": [147, 787], "NE": [1094.5, 583.5], "d1a": [1210, 640]},
 "distances": [["NW", "NE", "north wall"], ["NE", "d1a", "NE corner to door jamb"]],
 "pixel_error": 2}
```
- `rect`: the four corners in order around the object (either direction), starting anywhere; `size[0]` is
  the length of the first side (corner 1 -> corner 2), `size[1]` the next. Jumping across the diagonal
  gives a twisted homography and nonsense, and swapping the sizes stretches every result.
- `points`: >= 4 reference points with known plane coordinates, solved by least squares (tile joints):
  `{"type": "points", "px": [[x, y], ...], "m": [[0, 0], [0.6, 0], [1.2, 0.6], ...]}`.
- `segment`: two points and a `length`: uniform scale, **only** for plans or square-on photos.
- `pixel_error`: how far off your clicks may be (95%). 2 px after zooming; 4-6 px for blurry or small photos.
- Output: each distance with `m`, `plus_minus_m`, `range95_m`, and warnings (points far outside the
  reference, +/- above 5%).

## 5. Reading pixels

- `grid` prints `margin_px` and `display_scale`: coordinates come from the labels, not from where a point
  sits in the picture. A misread margin shifted every point by ~46 px in our own test.
- Zoom every point (`--r 30` for corners): the crop has a 10 px grid with labels.
- Which pixel: for a floor corner, the corner of the visible floor polygon (bottom of the skirting); for a
  rug, the outer corner of its top face; for a door, the bottom of the jamb where it meets the floor.
- Avoid the outer 10% of a wide-angle photo: lines bend there. If straight walls look curved, the photo is
  from an ultra-wide lens: use only points near the centre or ask for a 1x photo.
- Something hidden behind furniture: measure what is visible, add the hidden part from another photo, and
  say so.

## 6. Walls and heights

- A wall is a plane: a reference on that wall (door leaf, tiles) measures widths, sill and head heights
  and the ceiling line on that wall. The floor plane cannot measure heights.
- Ceiling height without a wall reference: ask for a tape measurement. Typical values only as an
  `assumed` placeholder (many Gulf villas 3.0-3.3 m, apartments 2.7-3.0 m).
- Window: width and position from the straight-on wall photo; sill height from the floor line.

## 7. Plans and sketches

- Dimensioned plan: copy the numbers; check that the chain of dimensions adds up to the overall size.
- Scale bar only: `segment` reference on the bar, then measure; check against a door (0.8-1.0 m).
- Hand sketch without numbers: proportions only; ask for at least one length.
- Plan is from the developer, room is built: say that built rooms often differ by a few cm from the plan.

## 8. Tolerances by stage

| stage | needs | consequence when wrong |
|---|---|---|
| concept, mood, option choice | +/-15 cm | none |
| furniture layout, 3D model | +/-5-10 cm | a sofa that does not fit, a narrow route |
| curtains, rugs, ready-made furniture order | +/-2-3 cm | returns |
| built-ins, gypsum cove, wall panels, wallpaper | tape on site, +/-0.5-1 cm | carpentry that does not fit |

Photos alone serve the first two rows. The execution pack states which numbers must be checked on site.

## 9. For the future app

Better inputs exist on phones: LiDAR depth and room scanning on recent iPhone Pro / iPad Pro (Apple
RoomPlan produces walls, doors and windows as a 3D model), ARCore depth on many Android phones, and
monocular depth / room-layout models for ordinary photos. They remove the reference object and the
clicking; their accuracy should be tested the same way as section 1 before relying on it.
