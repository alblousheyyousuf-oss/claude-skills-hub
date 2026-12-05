# مثال كامل: مجلس رجال في مسقط — Example: a men's majlis in Muscat

Every stage of the six skills on one room, from two photos to an execution pack.
The two photos in `input/` are **renders of a synthetic empty room** (4.60 x 3.80 x 2.80 m, known exactly), so
the measuring could be scored against the truth. Budget, guests and tastes in `design.json` are assumptions.

| stage | skill | result | label |
|---|---|---|---|
| 1 measure from 2 photos | room-capture | 4.58 x 3.73 m (true 4.60 x 3.80): 2 and 7 cm off, inside the stated +/-9 cm | run |
| 2 research real examples | decor-research | 4 references + 3 IKEA Oman products, each with url, date and what was seen | run |
| 2 select + adapt | decor-research | option A 84/100, C 79, B 60; moderate adaptation, 5 changes, each with its reason | run |
| 3 layout | furniture-layout | 10 seats for 10 guests; routes 85-90 cm; 0 errors, 0 warnings | run |
| 4 3D + VR | room-3d-vr | room.glb 1.26 MB, 5.3k triangles, photo-scanned CC0 surfaces and corner shading; emulated Quest 3 session started, teleport OK | run (emulated, no headset) |
| 5 execution pack | decor-execution-pack | 7 sheets (plans, 4 elevations), BOQ: 3 priced lines = OMR 73.9, 21 lines to price | run |

## Files

```
input/                 two photos (synthetic renders)
research/measure/      measurement specs and results (stage 1)
research/notes.md      searches, pages opened and refused, method (stage 2)
design.json            brief, references, options, scores, selected option, adaptation
scene.json             the room and everything in it - the single source of truth
out/check.json         layout audit
out/room.glb           3D model (opens in any glTF viewer)
out/exec/              execution pack: index.html, 01-07 sheets (svg + png), boq.csv/md, contact sheet
out/previews/          contact sheet of five views + one emulated-VR frame
```

`out/viewer/` (the WebXR viewer) is not committed; build it and open it:

```bash
RK=../../skills/room-makeover/scripts/roomkit.py
python3 $RK all scene.json --design design.json      # check + plans + glb + viewer + pack
cd out/viewer && python3 -m http.server 8000           # then http://localhost:8000 (headset: see room-3d-vr)
```

## What this example found and fixed in the tools

- The route checker measured "front of the seat" at one point and reported 55 cm for gaps of 74-90 cm;
  it now measures the best point along the whole seat front.
- Side tables inside the U really did leave 37 cm (caught as an ERROR); the design moved them to the corners.
- Drawing fixes: depth dimension outside the wall, painter's order in elevations, see-through curtains,
  labels clear of nested items, one line per identical item in the BOQ.
