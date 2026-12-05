---
name: decor-execution-pack
description: >-
  يُخرج حزمة تنفيذ الديكور للمنفّذ والنجار والمورّد من scene.json: مخطط الأثاث، مخطط المواقع بالأبعاد
  والأرقام، مخطط الإضاءة، واجهات الجدران الأربعة بسلاسل الأبعاد، جدول التشطيبات، جدول الكميات
  والمشتريات (BOQ) مع الأسعار والروابط، وملاحظات التحقق في الموقع، في صفحة واحدة قابلة للطباعة (A3)
  وملفات CSV. يُستدعى عند: «أرسل المخططات للتنفيذ»، «جهّز مخططات الديكور للمقاول»، «كم أحتاج ورق جدران
  وطلاء؟»، «اعمل جدول كميات ومشتريات»، «اطبع الواجهات». Produces the decor execution pack for the
  contractor, carpenter and suppliers from scene.json: furniture plan, numbered setting-out plan,
  lighting plan, four wall elevations with dimension chains, finishes schedule, bill of quantities with
  prices and links, and site-verification notes, as one printable A3 page plus CSV. Use for "send the
  drawings for execution", "prepare the drawings for the contractor", "how much wallpaper and paint",
  "make a shopping list / BOQ", "print the elevations". Not for structural, electrical or plumbing design.
---

# Decor execution pack

Output: `out/exec/index.html` (opens in a browser, prints on A3 landscape) with the drawings as SVG and PNG,
`boq.csv` / `boq.md`, and a contact sheet image. Why a pack: the design only becomes a room when the
people building it get unambiguous numbers; one page with every dimension, quantity and source avoids the
phone calls and the "I thought you meant..." on site.

```bash
RK="python3 ${CLAUDE_SKILL_DIR}/../room-makeover/scripts/roomkit.py"
```

## Workflow

1. **Preconditions**: `$RK check scene.json` with 0 errors; the owner approved the layout (and the 3D, if
   it was built). Fill what the trades need into `scene.json`: paint brand, name and code on each wall
   finish; tile size; wallpaper roll size and pattern repeat; `product` (name, url, price, currency) on
   furniture and lights; `room.sources` and `tolerance_cm`; extra `contractor_notes`. Mark what stays
   (an AC, a beam, the floor) `"existing": true`, so the BOQ lists it to protect instead of to buy; a
   ready-made curtain gets a `product` with `unit` ("pair") and is priced per pack, not per metre.
2. **Generate**: `$RK pack scene.json --design design.json` (all drawings, schedules and BOQ), or the
   single pieces: `$RK plan scene.json --mode setting-out`, `$RK elevation scene.json --wall N`,
   `$RK boq scene.json`.
3. **Review every sheet** (open `out/exec/contact-sheet.jpg`, then single PNGs where needed): numbers
   readable and not overlapping, every wall item dimensioned from a corner and from the floor, openings
   on the right walls, tags on the setting-out plan match the schedule, BOQ quantities plausible (section
   2 of the reference). Fix the scene, not the drawings, and regenerate.
4. **Site verification list**: the pack prints the survey tolerance, the source of each dimension and
   which values must be measured on site. Read it aloud to the owner: anything made to measure (gypsum
   cove, panels, built-in seating, curtains, wallpaper) waits for a tape check on site.
5. **Hand over**: tell the owner which sheet goes to whom (reference, section 3). Sending it by email or
   sharing online only with the owner's explicit approval; a draft for them to send is the safer default.

## Acceptance

- The pack opens; all seven drawings present; the contact sheet was looked at.
- BOQ: every purchased item has a quantity and unit, products have a link or "to source", reserves noted.
- Site-verification notes present and every assumed dimension listed.
- Nothing sent or published without the owner's approval.

## References

- `references/execution-notes.md` - read at step 3 (how to read and check each sheet, BOQ reserves and
  formulas) and step 5 (who needs which sheet, wording for the hand-over message, limits of the pack).
