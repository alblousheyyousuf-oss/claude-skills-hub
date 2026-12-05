# Layout rules - what `check` tests, and what it does not

Contents: 1 how the checker works - 2 rule table - 3 rules to apply by judgement - 4 lighting -
5 explaining findings to the owner - sources

## 1. How the checker works

- The floor is a 5 cm raster. An item blocks walking if it occupies the band 0.05-1.2 m above the floor
  (rugs and curtains never block; a wall shelf at 1.5 m does not; a console at 0.8 m does).
- Routes: from just inside the main door to every other door, every operable window (45 cm in front),
  every `target`, and the front of every seat. The width of a route is its narrowest point (widest-path
  search over a distance transform), so one tight spot is reported even if the rest is wide.
- Door swings are quarter circles of radius = door width on the hinge side, inside or outside per `opens`.
- Severity: ERROR = does not work or is unsafe; WARN = works but below the recommended value.

## 2. Rule table

| id | checks | ERROR | WARN / target | source |
|---|---|---|---|---|
| OUT-01 | item inside the room | pokes through a wall | - | geometry |
| OVL-01 | solids do not interpenetrate | overlap (except `nestIn`) | - | geometry |
| WALL-01 | wall items vs doors/windows | covers an opening | - | geometry |
| DOOR-01 | door swing clear | anything solid in the arc | - | Karlen |
| DOOR-02 | doorway clear | item in the opening | - | Karlen |
| RUG-02 | rug in a door swing | - | check the door clears the pile | practice |
| CIRC-00 | entry clear | floor inside the main door occupied | - | Karlen |
| CIRC-01 | routes exist and are passable | no route, or < 50 cm | - | Lifetime Homes 900 mm; Karlen |
| CIRC-02 | route width | - | 50-75 cm (75-90 recommended, 90 main) | Karlen; Panero & Zelnik |
| CIRC-03 | target / seat front reachable | - | target or seat front occupied | - |
| SEAT-01 | seat front to coffee table | < 30 cm (no knee room) | 30-35 or > 50 cm (35-46 ideal) | Panero & Zelnik |
| BED-01 | bed side strip (each free side) | < 60 cm | 60-75 cm | Panero & Zelnik; Karlen |
| BED-02 | bed foot strip if a passage | - | 15-60 cm (60-90) | Panero & Zelnik |
| DIN-01 | dining table edge to obstacle | < 60 cm | 60-75 cm (75 to pull out, 90 to walk behind) | NKBA; Panero & Zelnik |
| TV-01 | seat distance / screen diagonal | ratio < 1.0 | ratio outside 1.2-2.5 | RTINGS/THX guidance |
| TV-02 | screen centre vs seated eyes | - | > 35 cm above eyes (0.75 m majlis, 1.05 m sofa) | ergonomics |
| ART-01 | art above furniture | - | gap outside 15-30 cm | decorating practice |
| ART-02 | art width / furniture below | - | outside 50-75 % | decorating practice |
| ART-03 | art centre height | - | outside 1.45-1.60 m (standing eye level) | gallery practice |
| RUG-01 | rug border to walls | - | < 12 cm (20-45 cm of floor) | decorating practice |
| WIN-01 | tall item in front of a window | - | blocks light / opening | Panero & Zelnik; Karlen |
| LUX-01 | average light level | - | outside the use's range (section 4), or no lights | residential guidance |
| LUX-02 | colour temperature mix | - | > 500 K spread | practice |
| LUX-03 | pendant over dining table / desk | - | outside 60-90 cm above the top | NKBA |
| LUX-04 | hanging light over walking floor | bottom < 1.9 m | 1.9-2.0 m | head height |
| CAP-01 | seat count | - | below the brief's capacity | brief |

Seat counting: sofa 0.60 m per seat, majlis-seat 0.65 m, floor cushion 0.70 m, bench 0.50 m, unless the
item states `seats`.

## 3. Rules to apply by judgement (not checked)

- Proportion: a sofa or seating run about 2/3 of its wall (60-75%); a coffee table about 2/3 of the
  sofa's length (55-75%) - Apartment Therapy "2/3 rule".
- Conversation: seats facing each other within about 3 m (above 3.6 m people raise their voices) -
  Panero & Zelnik. In a large majlis, two U-shaped groups beat one long one.
- Majlis: keep the centre open for serving; give every seat a surface within reach (small tables between
  seat runs); the host's seat faces the entrance.
- Balance: the heaviest piece on the focal wall; mirror pairs (lamps, side tables) around the axis of the
  focal wall or the window.
- Rugs: under at least the front legs of every seat in the group, or under the whole group; in a dining
  room 60 cm beyond the table on every side.
- Entry sight line: what you see first from the door should be the best view, not the back of a sofa or a
  TV's cables - Karlen.
- Daylight: do not put the TV opposite a window (glare) or the seating with its back to the only window
  when there is a view.

## 4. Lighting

Three layers: ambient (cove, downlights, chandelier), task (reading lamps, pendant over a table), accent
(art lights, lanterns, LED in panels). Same colour temperature in one room (2700-3000 K warm for living
and majlis; 3000-4000 K for work).

Average light levels used by LUX-01 (typical residential guidance; lumens x 0.36 / floor area):

| use | lux |
|---|---|
| majlis, dining, kids | 150-300 |
| living, other | 100-200 |
| bedroom | 50-150 |
| office | 300-500 |
| hall | 100-150 |

Example: a 5.0 x 4.2 m majlis (21 m2) at 200 lux needs about 200 x 21 / 0.36 = 11,700 lm in total; a
1,800 lm chandelier is a decorative centre, not the whole lighting.

## 5. Explaining findings to the owner

Say the consequence, not the code: "the sofa is 28 cm from the coffee table, so your knees touch it;
moving the table 10 cm gives 38 cm, which is comfortable" (SEAT-01). Keep the rule id in PROGRESS.md for
the record.

## Sources

Numbers and source attributions for CIRC, SEAT, DIN, BED, TV, DOOR, WIN, LIGHT/LUX-03 and the proportion
rules follow the cited rule table of pepuscz/planhaus (`scripts/rules/clearances.yaml`, MIT): Karlen,
*Space Planning Basics*; Panero & Zelnik, *Human Dimension & Interior Space*; NKBA Kitchen and Bath
Planning Guidelines; Lifetime Homes standards; RTINGS/THX viewing-distance guidance. The audit method
(raster, routes, door arcs) follows gitkvash/home-design-toolkit clash-audit (MIT). Where our thresholds
differ (CIRC-01 error below 50 cm instead of 60), it is a deliberate choice for small Gulf apartments;
the WARN still asks for 75-90 cm.
