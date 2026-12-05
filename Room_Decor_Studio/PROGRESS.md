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
- [x] roomkit core, measure, check+plan, glb+viewer+preview, exec pack (all run on the smoke scene)
- [x] 6 SKILL.md + 8 references; README, SOURCES, plugin.json, licences of three.js and IWER
- [x] tests/check_structure.py: OK (6 skills, 15/15 commands)
- [x] tests/test_measure_synthetic.py: OK (tiles median 1.3-1.7 cm, rug 3.0-3.4 cm, A4 flagged); by-eye read 1.8 cm off
- [x] preview --xr on smoke scene: 0 JS errors, emulated Quest 3 session + teleport OK
- [ ] end-to-end example (examples/majlis-muscat) with real WebSearch references
- [ ] trigger tests (claude -p if available, else estimate by reading)
- [ ] install to .claude/skills, bundle `room` in install.sh, marketplace + README + CATALOG, commit + push

## Fixes made while testing
- lighting units in the viewer (lights were ~60x too bright), sky backdrop and hidden-wall items in cut-away,
  door threshold/corridor, elevation dimension chains below the floor, panels drawn behind wall items,
  setting-out tag collisions, new rule WALL-01 (wall item over an opening), pack notes on tolerance/sources,
  grid output now states how to read coordinates (margin bug found by the by-eye test).

## Next step
End-to-end example: Omani majlis 5.0 x 4.2 m, research real references, design.json, scene, all outputs.
