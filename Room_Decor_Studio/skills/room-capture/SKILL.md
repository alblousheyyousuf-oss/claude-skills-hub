---
name: room-capture
description: >-
  يقيس الغرفة من الصور أو المخطط ويكتب أبعادها في scene.json مع هامش الخطأ (+/- سم): الطول والعرض
  والارتفاع، والأبواب والنوافذ ومواقعها، والأعمدة والمكيفات. يحسب الأبعاد بالمنظور من مرجع معروف
  المقاس في الصورة (البلاط، سجادة، باب، ورقة A4) ويخبر متى لا تكفي الصور. يُستدعى عند: «قِس غرفتي
  من هذه الصور»، «كم أبعاد الغرفة؟»، «اقرأ هذا المخطط»، «ارفع مقاسات الغرفة». Measures a room from
  photos or a floor plan into scene.json with honest +/- uncertainty: size, ceiling, doors, windows,
  fixtures. Uses a known reference in the photo (floor tiles, a rug, a door, an A4 sheet) and a
  perspective homography, and says when photos are not enough. Use for "measure my room from these
  photos", "what are the room dimensions", "read this floor plan". Not for measuring furniture products,
  editing photos, or structural surveys.
---

# Room capture - measure the room

Output: the `room` block of `scene.json` (size, ceiling, doors, windows, fixtures) where every number has
a source and an uncertainty, plus a short "measure on site" list. Everything else in the project is built
on these numbers, so a measurement that is honest about its error beats one that looks precise.

```bash
RK="python3 ${CLAUDE_SKILL_DIR}/../room-makeover/scripts/roomkit.py"
```
No project yet: `$RK new <project> --use <use>` (see room-makeover). Pillow is needed for `grid`/`zoom`.

## Workflow

1. **Take stock of the inputs**, best first: tape measurements > a dimensioned plan > photos with a large
   reference > photos with a small reference. If the owner can measure **one** long wall with a tape, ask
   for it: it is the single biggest gain in accuracy and turns every photo measurement into a check.
2. **Photos**: if they can still take them, send the protocol in `references/measure-guide.md` section 2
   (one photo from each corner, phone at chest height, main 1x lens, the floor-wall lines in view, a
   reference flat on the floor near the middle). Otherwise work with what exists and say what is missing.
3. **Pick the reference** (measured accuracy in the guide, section 1): a grid of floor tiles (count and
   measure one tile) or a large known object (rug, mattress, a 2 m tape laid on the floor) for the floor;
   a door leaf or wall tiles for a wall. An A4 sheet or a card alone is **not** enough for room-scale
   distances: the tool will report a +/- of metres, and that number is correct.
4. **Read pixels**, never guess them:
   - `$RK grid photo.jpg --out g.jpg`: read approximate coordinates **from the grid labels** (the picture has
     a white margin and may be scaled down, so on-screen positions are not image pixels).
   - `$RK zoom photo.jpg --at NW:147,787 --at NE:1094,583 --r 30`: confirm each point on the enlarged crop and
     correct it. Click where the floor meets the skirting (the skirting stands 1-1.5 cm off the wall: add it back).
   - Keep points away from the photo edges (lens distortion) and prefer points inside or near the reference.
5. **Measure**: write a spec (format and examples in the guide, section 4) and run `$RK measure spec.json`.
   Each distance comes back with `+/-` and a 95% range. Door jambs and built-ins that touch the floor can
   be measured on the floor plane too.
6. **Decide on each number**: if `+/-` is larger than the tolerance the next stages need (guide, section 8),
   improve it: more reference points, a larger reference, a second photo, or one tape measurement. Measure
   the same wall from two photos when possible; they must agree within their `+/-`.
7. **Heights**: ceiling and sills need a reference on the wall plane (door leaf height, wall tiles) or a
   tape. Otherwise use a typical value, mark it `assumed`, and put it on the on-site list.
8. **From a plan**: dimensioned plan -> copy the numbers; scale bar only -> `segment` reference (valid for
   plans and photos taken square-on, never for perspective photos); check that the parts add up to the
   overall dimension.
9. **Write the room** into `scene.json`: size, ceiling, openings (`pos` = centre measured from the west /
   south end of the wall), fixtures, `tolerance_cm` = the worst +/- that matters, `sources` per number.
   Then `$RK validate scene.json` and `$RK plan scene.json`, and show the owner the empty-room plan with the
   numbers and their sources.

## Acceptance

- Every dimension in `room` has a source (tape / plan / photo + reference) and an uncertainty.
- `validate` passes; the empty-room plan is shown to the owner and the openings are on the right walls.
- The "measure on site" list names every assumed or weak number, and what it blocks (for example:
  "ceiling height assumed 3.0 m - confirm before ordering curtains and the gypsum cove").

## Check your work

- Measure one distance you already know (a tile count x tile size, the reference's other side) with the
  same spec: the error must fall inside the tool's `+/-`.
- Room area from the plan vs. the owner's or contract's area, if they have one.
- Openings against usual sizes (interior door leaf 0.8-0.9 x 2.0-2.2 m): far outside means a misread point.

## References

- `references/measure-guide.md` - read before the first measurement in a project, and when the `+/-` is
  too large or two photos disagree. Has the photo protocol to send the owner, reference sizes, the spec
  format, the tested accuracy, and the tolerances each later stage needs.
