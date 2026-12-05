# scene.json and design.json - field reference

Contents: 1 coordinates - 2 room and openings - 3 finishes - 4 items - 5 item types - 6 lights -
7 other scene fields - 8 design.json - 9 common validate messages

## 1. Coordinates

Metres. Origin = south-west inner corner of the room. `x` runs west -> east, `z` south -> north, `y` up.
Walls: `S` (z = 0), `N` (z = d), `W` (x = 0), `E` (x = w). "North" is the plan's top, not the compass: when
the true orientation matters (sun, qibla), record it in `location.north_deg` (clockwise from plan-north to
true north) and say so in PROGRESS.md.

`pos` on a wall = centre of the thing, measured along the wall from its west end (S and N walls) or its
south end (W and E walls). A plan drawn from the room's photos must keep this convention or every opening
lands on the mirrored side.

## 2. Room and openings

```json
"room": {"id": "majlis", "label": "مجلس الرجال", "use": "majlis", "capacity": 12,
  "size": {"w": 5.0, "d": 4.2}, "ceiling": 3.0, "wall_thickness": 0.15, "tolerance_cm": 5,
  "sources": {"size": "tape 2026-12-01", "ceiling": "photo + door height reference, +/-6 cm"},
  "doors":   [{"id": "d1", "wall": "S", "pos": 0.8, "width": 0.9, "height": 2.2, "hinge": "start",
               "opens": "in", "kind": "swing", "main": true}],
  "windows": [{"id": "w1", "wall": "N", "pos": 2.5, "width": 1.6, "sill": 0.9, "head": 2.3, "operable": true}],
  "fixtures": [{"id": "col1", "type": "box", "x": 4.6, "z": 3.8, "w": 0.4, "d": 0.4, "h": 3.0}],
  "targets":  [{"name": "AC unit service", "x": 2.5, "z": 4.0}]}
```
- `use`: majlis | living | bedroom | dining | office | kids | hall | other (sets lighting targets).
- `capacity`: seats the brief asks for (CAP-01).
- door `hinge`: `start` = hinge at the lower-`pos` end of the opening, `end` = the other end. `opens`: in |
  out. `kind`: swing | slide | arch. `leaf`: open (default, drawn at 90 deg) | closed. One door has `main: true`
  (circulation routes start there).
- window `operable: false` skips the "reach the window" route.
- `fixtures`: things that cannot move (column, AC cabinet, built-in) - obstacles for every check.
- `targets`: points that must stay reachable from the main door (CIRC-01/03).

## 3. Finishes

```json
"finishes": {
  "floor":   {"finish": "porcelain", "color": "#d8cbb6", "tile": [0.6, 0.6], "grout": "#cfc8bd", "name": "", "code": ""},
  "walls":   {"default": {"finish": "paint", "color": "#efe9df", "name": "Jotun ...", "code": "1001"},
              "W": {"finish": "wallpaper", "pattern": "geometric", "color": "#e9dfcf", "color2": "#c9a46a",
                    "roll_w": 0.53, "roll_l": 10.05, "repeat_cm": 64, "match": "straight"}},
  "ceiling": {"color": "#f6f3ee", "cove": true, "cove_width": 0.4, "cove_drop": 0.25, "cove_kelvin": 3000},
  "skirting": {"h": 0.1, "color": "#d9cdb8"}}
```
- floor `finish`: porcelain | ceramic | tile | marble | stone (tiled, `tile` = size) | wood | parquet |
  laminate | vinyl (planks) | carpet.
- wallpaper quantities: `roll_w`, `roll_l` (m), `repeat_cm` and `match` (free | straight | half) from the
  roll label.
- wall `finish`: paint | wallpaper (`pattern`: stripes | grasscloth | geometric | damask) | panel | stone |
  tile | plaster | fabric | mirror. A per-wall entry overrides `default`. `name`/`code` (paint brand and
  code) go straight into the schedules.
- `cove: true` draws a dropped gypsum perimeter with hidden LED (common in the Gulf).

## 4. Items

Floor item - `x`, `z` are the south-west corner of its footprint, `w` its size along x, `d` along z (the
footprint as drawn on the plan, whatever the item's orientation):
```json
{"id": "sofa1", "type": "sofa", "label": "كنبة ثلاثية", "x": 0.1, "z": 1.2, "w": 0.95, "d": 2.2, "h": 0.85,
 "facing": "E", "color": "#b9ad9b", "material": "fabric", "ref": "R2",
 "product": {"name": "...", "url": "https://...", "price": 1450, "currency": "OMR", "sku": "..."}}
```
Wall item - give `wall` and `pos` (no `x`): `w` along the wall, `d` projection, `h` height, `y0` bottom
height:
```json
{"id": "art1", "type": "wall-art", "wall": "S", "pos": 3.3, "y0": 1.15, "w": 1.2, "h": 0.8, "d": 0.04}
```
Common fields:
- `facing` N|S|E|W = the direction the front looks. Omitted: away from a wall closer than 25 cm; chairs and
  poufs near a table face the table; otherwise N. Always set it for sofas, beds and TVs that are not
  against a wall.
- `color` hex; `color2`/`color3` secondary colours; `material`: fabric | wood | lacquer | metal | brass |
  glass | stone | marble | leather | rattan | plastic | ceramic | mirror; `material2` for legs and frames.
  In the 3D model wood, fabric, leather, marble, paint and plaster get a photo-scanned surface
  (`assets/textures/`) tinted with `color`; a colour too light for grain stays smooth. Bed linen uses cotton.
  `surface` picks another set for an item, e.g. `pine_pale` (white-stained or pale solid pine, used by the
  `post-slat` bed); `paint` is a real painted wall (roller texture), `plaster` a trowelled one.
  Wall-panel slats: `slat_w` (0.04) and `slat_gap` (0.015) in m. Floors: porcelain, ceramic, tile, marble and
  stone get marble-look tiles with 3 mm joints (`grout` colour); wood, parquet, laminate and vinyl get planks.
- `pattern`: on majlis-seat `sadu`; on rug `sadu | stripes | moroccan | kilim | persian | blocks | plain`
  (`blocks` = colour-block patchwork, 4 `pattern_colors`: field, block, stripe, light); `pattern_colors`
  overrides the palette.
- `style`: tables `legs | plinth | round`; wall-panel `slats | mashrabiya | stone | frames`. Product forms
  (rk_models.py), drawn from the item box, which for a bought piece is the maker's published size:

  | type | style | form (example product) | extra fields (default) |
  |---|---|---|---|
  | bed | `box` (default) | upholstered base and panel headboard | `mattress_h` (0.22) |
  | bed | `post-slat` | solid-wood posts, slatted headboard, low footboard, slatted base (IKEA TARVA) | `foot_h` 0.32, `under` 0.20 (free height), `post` 0.055, `slats` 3, `mattress_h` 0.18, `surface` pine_pale |
  | desk | `panel-loop` | one panel leg, one steel loop leg, drawer, cable outlet (IKEA MICKE) | `loop` right/left as seated, `free_under` 0.63 |
  | wardrobe | `sliding` | two sliding doors over two drawers, bar handles (IKEA ANKARUDDEN) | `drawers_h` 0.36, `handle_y` [1.0, 1.15] |
  | chair | `office` | mesh back, padded seat, gas column, 5-star base on castors (IKEA FLINTAN) | `seat_h` 0.48, `base_r` 0.305, `back_h` 0.56 |
  | table-lamp | `task` | round base, stem bending forward, dome shade (IKEA SKURUP); faces `facing` | - |
  | box | `split-ac` | indoor unit of a split air-conditioner | - |

  Every bed gets the same soft bedding: fitted sheet on a rounded mattress, a duvet (`color`) draped over
  the sides and foot with its top turned back, a throw (`color3`) and pillows (`sheet_color`, or a lighter
  `color`). A wall-shelf is styled with books, a plant and a vase unless `"decor": false`.
- Seating: `seats` (overrides the per-metre count), `seat_h`, `arms` (true/false), `cushions` (true/false).
- Curtain: `sheer` (true = see-through), `closed` (true), `heading`: `tape` (on a slim track) or rod
  (default). Drawn as continuous pleats.
- TV: `diagonal_in` (TV-01 viewing distance).
- wall-art / mirror: `image` = PNG or JPG shown on the canvas (only images the owner may use; otherwise a
  generated abstract in the palette is drawn); `frame` = frame width in m.
- Rug: `wall_to_wall: true` silences RUG-01.
- Traceability: `ref` (reference id in design.json) or `basis` (`rule:...`, `user:...`, `room:...`).
- `product`: the real piece to buy; feeds the BOQ (name, url, price, currency, sku; `unit` for packs, e.g.
  "pair"). A curtain with a `product` is priced per pack, not per metre of fabric.
- `existing: true`: already in the room and stays (an AC, a beam, a kept bed): drawn and modelled, listed in
  the BOQ as "existing - keep and protect", never bought. The same flag on `finishes.floor` keeps the floor.
- `asset`: path to an uncompressed `.glb` of the real product (relative to scene.json); scaled to fit the
  item box (`fit: contain` keeps proportions, `fit: height` matches the height). Assets must face +Z in
  their own file (glTF convention). Draco/meshopt-compressed files are refused: re-export uncompressed.
- `qty`: repeated identical pieces in the BOQ (the model still draws one).
- `nestIn`: id of the item this one tucks under (stool under a console) - no overlap error between them.

## 5. Item types (default w x d x h in m, category)

| type | default | | type | default |
|---|---|---|---|---|
| sofa | 2.2 x 0.9 x 0.85 seat | | tv-unit | 1.8 x 0.45 x 0.5 storage |
| armchair | 0.85 x 0.85 x 0.85 seat | | sideboard | 1.8 x 0.45 x 0.8 storage |
| majlis-seat | 3.0 x 0.8 x 0.75 seat | | bookshelf | 1.0 x 0.35 x 2.0 storage |
| floor-cushion | 1.8 x 0.7 x 0.45 seat | | cabinet | 1.0 x 0.5 x 1.2 storage |
| chair | 0.5 x 0.55 x 0.9 seat | | wardrobe | 2.0 x 0.6 x 2.2 storage |
| bench | 1.4 x 0.4 x 0.45 seat | | bed | 1.8 x 2.1 x 1.0 bed |
| ottoman / pouf | 0.6 / 0.5 seat | | rug | 2.4 x 1.7 x 0.015 floor |
| coffee-table | 1.2 x 0.6 x 0.4 table | | plant | 0.5 x 0.5 x 1.4 decor |
| side-table | 0.5 x 0.5 x 0.55 table | | decor-object | 0.25 x 0.25 x 0.35 decor |
| dining-table | 1.8 x 0.9 x 0.75 table | | lantern | 0.35 x 0.35 x 0.6 decor |
| console | 1.2 x 0.35 x 0.8 table | | screen | 1.6 x 0.05 x 1.9 decor |
| desk | 1.2 x 0.6 x 0.75 table | | floor-lamp / table-lamp | 0.4 / 0.3 lamp |
| nightstand | 0.5 x 0.4 x 0.55 table | | tv / speaker | 1.45 x 0.06 x 0.84 / 0.25 electronics |
| wall-art | 1.0 x 0.04 x 0.7 wall (y0 1.2) | | mirror | 0.8 x 0.03 x 1.2 wall (y0 0.9) |
| wall-shelf | 1.2 x 0.25 x 0.04 wall (y0 1.5) | | wall-panel | 2.0 x 0.03 x 2.4 wall (y0 0) |
| curtain | 2.0 x 0.12 x 2.6 textile (y0 0) | | box | 0.5 x 0.5 x 0.5 anything else |

Anything not in the list: use `box` with a `label`, or the closest type, and a real `asset` if it matters.

## 6. Lights

```json
"lights": [
  {"id": "ch1", "type": "chandelier", "x": 2.5, "z": 2.1, "y": 2.3, "lumens": 1800, "kelvin": 3000, "ref": "R4"},
  {"id": "dl1", "type": "downlight", "x": 1.0, "z": 1.0, "lumens": 600, "kelvin": 3000},
  {"id": "cove", "type": "cove", "lumens": 1200, "kelvin": 3000}]
```
`type`: pendant | chandelier | downlight | spot | cove | wall | floor-lamp | table-lamp | lantern. `y` = the
bottom of the fitting (pendants: LUX-03/04); downlights sit on the ceiling. Lumens and Kelvin come from the
product sheet; the check estimates average lux as lumens x 0.36 / floor area.

## 7. Other scene fields

`project`, `location` {country, city, climate, north_deg - recorded for the designer, not used by the tools}, `palette` {dominant, secondary, accent} (60/30/10),
`contractor_notes` [strings] (printed on the pack's cover).

## 8. design.json

```json
{"brief": {"room_use": "majlis", "users": "family + guests, 10-12", "location": "Muscat, Oman",
           "budget": {"total": 2500, "currency": "OMR"}, "likes": [], "avoid": [], "must_keep": []},
 "references": [{"id": "R1", "title": "...", "url": "https://...", "source": "ArchDaily", "kind": "project",
                 "region": "Oman", "accessed": "2026-12-05",
                 "observed": ["low L-shaped majlis seating along two walls", "Sadu-pattern back cushions"]}],
 "options": [{"id": "A", "name": "...", "summary": "...", "refs": ["R1", "R3"],
              "scores": {"fit": 4, "function": 5, "culture": 5, "taste": 4, "budget": 3, "feasibility": 4},
              "evidence": {"fit": "...", "function": "...", "culture": "...", "taste": "...", "budget": "...", "feasibility": "..."}}],
 "selected": "A",
 "adaptation": {"level": "moderate", "base_refs": ["R1"],
                "changes": [{"what": "seating shortened to 3.4 m", "from_ref": "R1", "why": "N wall is 5.0 m with a 1.6 m window"}]},
 "palette": {"dominant": "#efe7da", "secondary": "#c8b89a", "accent": "#9b2d20"},
 "elements": [{"key": "seating", "description": "...", "refs": ["R1"]},
              {"key": "walkway", "description": "90 cm route door -> window", "basis": "rule:CIRC-01"}]}
```
- `kind`: project (built and photographed) | product | article | guide | discovery (Pinterest-type, must be
  traced to its origin) | user-photo (needs `path`).
- `validate` requires: >= 3 references, each with an http(s) `url` (or `path` for user photos) and
  `observed`; options built from reference ids; scores 1-5 for all six criteria; a valid `selected`;
  adaptation `level` minor | moderate | major. It warns when < 70% of elements are traced to a reference.

## 9. Common messages

| message | meaning / fix |
|---|---|
| `items[x].type: 'y' unknown` | not in the table above: use `box` + `label`, or the closest type |
| `doors[d1]: opening 4.6 +/- 0.45 runs past the S wall` | `pos` is the centre, measured from the west/south end |
| `items[x]: top 3.1 m is above the ceiling` | `h` or `y0` too large |
| `OUT-01 ... pokes N cm through a wall` (check) | floor item: `w`/`d` are along x/z, not the item's own width/depth; wall item: `d` too large |
| `OVL-01 ... interpenetrate` (check) | two solids share space; a stool that slides under a table: `"nestIn": "<table id>"` |
| `references: N found` | research needs at least 3 real, opened examples |
| `elements[k]: needs refs ... or basis` | trace the element to a reference id, or state `rule:`, `user:` or `room:` |
