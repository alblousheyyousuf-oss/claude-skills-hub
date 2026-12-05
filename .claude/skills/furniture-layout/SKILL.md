---
name: furniture-layout
description: >-
  يوزّع الأثاث والديكور والإضاءة داخل الغرفة المقاسة حسب التصميم المختار، ثم يفحص التوزيع آلياً: الممرات
  من الباب، فتح الأبواب، المسافات بين الجلسات والطاولات، التلفزيون، اللوحات، السجاد، النوافذ، الإضاءة وعدد
  المقاعد، ويرسم مخطط الأثاث. يُستدعى عند: «وزّع الأثاث في الغرفة»، «رتّب المجلس»، «وين أحط الكنبة
  والتلفزيون؟»، «هل يتسع المجلس لـ 12 شخصاً؟»، «افحص توزيع غرفتي». Places furniture, decor and lights in
  the measured room from the chosen design, then audits the layout automatically (routes from the door,
  door swings, seat-to-table gaps, TV distance, art height, rugs, windows, lighting level, seat count) and
  draws the furniture plan. Use for "lay out the furniture", "arrange the majlis", "where should the sofa
  and TV go", "will the majlis seat 12", "check my room layout". Not for choosing a style (decor-research)
  or building the 3D model (room-3d-vr).
---

# Furniture layout - place, check, draw

Output: `items` and `lights` in `scene.json`, a `check` with 0 errors, and `out/plan-furniture.png` (plus
the lighting plan). Why a checker: a layout that looks fine in a picture can still block a door, leave a
30 cm route or put the coffee table out of reach; numbers catch what the eye misses, and the same numbers
explain the plan to the owner.

```bash
RK="python3 ${CLAUDE_SKILL_DIR}/../room-makeover/scripts/roomkit.py"
```
Item fields, types and default sizes: `../room-makeover/references/scene-schema.md` sections 4-6.

## Workflow

1. **Start from valid inputs**: `$RK validate scene.json --design design.json` (room measured, option
   chosen). Read the chosen option's elements and their references: they decide what goes in the room.
2. **Read the room**: the main door and its swing, other doors, windows, AC grilles and fixtures; the
   route from the door to each window and door; the focal wall (the one you face when entering, or the TV
   wall); free wall lengths between openings. Draw it once: `$RK plan scene.json`.
3. **Place anchors first** (majlis seating or sofa group, bed, dining table), sized to the free walls and
   to the brief's capacity; then tables and the rug; then wall items (TV, art, panels, curtains, mirrors);
   then lights (ambient + task + accent, `references/layout-rules.md` section 4); then plants and objects.
   Why this order: anchors decide the routes; small things fit around them, not the reverse.
4. **Write items** with real sizes (from the reference or the `product` page), `facing` for anything not
   against a wall, and `ref` or `basis` on each. Floor footprint: `x`,`z` = south-west corner, `w` along x,
   `d` along z.
5. **Check**: `$RK check scene.json`. Fix every ERROR by moving or resizing. For each WARN either fix it or
   accept it with a reason you can tell the owner (record it in PROGRESS.md). Rerun until 0 errors. If an
   ERROR cannot be fixed by moving pieces, the anchor is too big for the room: go back to the option
   (smaller seating, fewer pieces) rather than shaving clearances.
6. **Draw and look**: `$RK plan scene.json` and `$RK plan scene.json --mode lighting`, then open the PNGs and
   look at them: symmetry about the focal wall, seats facing each other at conversation distance, nothing
   in the door swing, the rug under the front legs or the whole seating group, a clear walk from the door.
7. **Present**: the plan image, seats vs. the brief, the narrowest route, clear floor area, and the warnings
   accepted. The owner approves or asks for changes (minor ones loop here; others go back to research).

## Acceptance

- `check`: 0 errors; every remaining warning fixed or accepted with a written reason.
- Seats >= the brief's capacity (or the shortfall agreed); main routes >= 75-90 cm.
- Every item traced (`ref` or `basis`); real sizes where a product is chosen.
- Both plans opened and looked at, not just generated.

## References

- `references/layout-rules.md` - read when a check message needs explaining to the owner, when deciding
  whether a warning can be accepted, and for the parts the checker does not cover (proportions,
  conversation distance, majlis seating counts, lighting layers).
