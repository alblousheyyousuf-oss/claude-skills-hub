# Maintaining & extending the studio

## Where to add things (one place each, no duplication)
| add | file | then |
|---|---|---|
| a camera move | studio/blender/camera.py (`move` branch) | document in templates/SPEC.md + cinematic-camera skill table |
| an action type | anim_character.py (`do_*` base or `layer` branch) | SPEC.md + character-animation skill |
| a VFX recipe | vfx.py function + RECIPES + event dict | mixer.py EVENT_MAP sound + vfx-director table |
| a sound generator | audio/sfx.py function (seed, intensity, **params) | auto-listed by `studio sfx --list` |
| a voice preset | audio/voice.py PRESETS (data only) | voice skill list |
| a grade | post/grade.py LOOKS (one line) | compositing skill table |
| a mood | lighting.py MOODS | SPEC.md |
| a QC check | qc_scene.py / image_qc.py | quality_control/THRESHOLDS.md |
| a researched tool | references/tool-registry.json (+ RESEARCH.md line) | `studio registry` shows it |

## Updating dependencies
Blender: bump `bpy==` in requirements.txt and install.sh; re-run the demo (`studio run demo_ruins --force`, `studio qc`) and the
retarget/autorig tests; record API changes in references/blender-5x-api-notes.md. three/iwer/gltf-transform: bump studio/xr/package.json, `studio xr demo_ruins --test`.

## Regression check (≈10 min CPU)
`studio run demo_ruins --force && studio xr demo_ruins --test` → expect QC WARN-only (accepted S03 clutter), audio −16 LUFS, sync within 1 frame, XR 0 errors + session presenting.

## Skill hygiene (token cost)
Descriptions load into every session: keep them ≤ ~300 chars, specific trigger words, no duplication. Detailed tables go in references/
(loaded only when needed). Install per project (`./install.sh --project DIR`) if you don't want the 26 descriptions in unrelated sessions.
Validate frontmatter: `for f in skills/*/SKILL.md; do head -3 $f; done`.
