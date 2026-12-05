# PROGRESS — Room Decor Studio (skills-architect run, 2026-12-05)

## Goal
Empty room (photos / floor plan) -> measured room -> real-reference decor research, selection, adaptation ->
furniture & decor layout -> 3D model (GLB) -> VR/WebXR viewer -> execution drawings + BOQ. Later: an app.

## Decisions (approved by user)
- Build 6 own skills + one stdlib-only Python CLI `roomkit.py` (in room-makeover/scripts). No third-party code
  installed, no hooks, no MCP. Specialist skills call `${CLAUDE_SKILL_DIR}/../room-makeover/scripts/roomkit.py`.
- Knowledge adapted with attribution (MIT): gitkvash/home-design-toolkit (survey method, clearance audit method,
  quantities reserves), pepuscz/planhaus (clearance rules with sources, concept/research protocol).
- three.js r187 (MIT) reused from this repo's 3D_Animation_Studio vendored copy for the viewer.
- Running third-party downloaded code was denied by the safety classifier: candidates judged by reading only.
- Install: source in Room_Decor_Studio/skills, copied to .claude/skills; bundle `room` in install.sh.

## Status
- [x] roomkit core, measure, check+plan, glb+viewer+preview, exec pack, refsheet (16 commands)
- [x] 6 SKILL.md + 8 references; README, SOURCES, plugin.json, licences of three.js and IWER
- [x] tests/check_structure.py: OK (6 skills, 16/16 commands), also on the installed copy
- [x] tests/test_measure_synthetic.py: OK (tiles median 1.3-1.7 cm, rug 3.0-3.4 cm, A4 flagged); by-eye read 1.8 cm off
- [x] preview --xr: 0 JS errors, emulated Quest 3 session + teleport OK (smoke scene and example)
- [x] end-to-end example examples/majlis-muscat: real references, A 84/100, 0 errors 0 warnings, pack + BOQ
- [x] trigger tests with `claude -p` in a fresh project holding only these skills: 20/20 (10 hits, 10 near-misses)
- [x] installed to .claude/skills (copy), bundle `room` in install.sh, marketplace + README + CATALOG

## Fixes made while testing
- lighting units in the viewer (lights were ~60x too bright), sky backdrop and hidden-wall items in cut-away,
  door threshold/corridor, elevation dimension chains below the floor, panels drawn behind wall items,
  setting-out tag collisions, new rule WALL-01 (wall item over an opening), pack notes on tolerance/sources,
  grid output now states how to read coordinates (margin bug found by the by-eye test).
- Example run: seat-front route measured at one point (55 cm reported for 74-90 cm gaps) -> best point along
  the whole front; windows reached across a low seat -> INFO; elevation painter's order was reversed; depth
  dimension drawn inside the room; duplicate one-segment chains; rug/table labels under other items;
  see-through curtains; identical items and lights grouped in the BOQ.

## Open
- Real headset not tested (emulated only). Furniture models are blocks; real products as GLB are future work.
- Trigger test ran once per prompt, first turn only.

## Next step
None for this run. Future: the app (photo capture -> scene.json), real product models, more regions.
