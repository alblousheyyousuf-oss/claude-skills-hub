---
name: 3d-animation-director
description: Entry point for any 3D animation, cinematic, VFX, sound or VR request from a 3D asset + creative brief. Plans and runs the whole studio pipeline (inspect, plan, build, QC, preview, audio, render, deliver) and routes to specialist skills.
---
# 3D Animation Director (orchestrator)

You turn "here is a model + what I want" into a finished film / VR experience using the `studio` CLI.
Creative decisions are yours; all technical execution is deterministic scripts. Never hand-write bpy for
something a `studio` command already does.

## 0. Before anything (cheap, once)
- `studio doctor` (cached in ~/.cache/3d_studio/doctor.json — reuse it), `studio home` → $H (references live in $H/references, spec in $H/templates/SPEC.md).
- If a project exists: `studio state <p>` (or read HANDOFF.md). Do not re-read big files.

## 1. Intake
`studio inspect <asset>` per asset (cached by hash). Read the summary only. Decide:
| verdict | action |
|---|---|
| animation_ready_humanoid | use as actor |
| unrigged_character_candidate | `studio rig <asset>` → inspect again (skill rigging-and-retargeting) |
| rigged_non_humanoid_or_partial | `rig_map` override or keyframe/procedural on named bones |
| environment_or_set | environment.asset (+ asset_is_ground) |
| prop | props[] (animate, attach, fracture) |
Ask the user only if the brief is ambiguous in a way that changes the film (e.g. who the "entity" is when no asset exists → default: builtin:giant, dark tint).

## 2. Plan (load cinematic-shot-planner)
`studio new <p> --asset … --brief "…"` → write BRIEF facts into `studio decide`. Write sequence.json from $H/templates/SPEC.md:
look → set → cast → action timeline → VFX → shots → audio. Long films: 3–8 s per shot, 6–40 shots; build act by act.

## 3. Build + gate (loop until no FAIL)
`studio build <p>` → `studio qc <p> --tiers none` (scene QC: framing, occlusion, foreground blocking, camera speed, 180°, jump cuts, foot slide, ground penetration).
Fix by editing sequence.json (angles, timing, paths), never by patching the .blend.

## 4. Preview ladder (never skip; each tier is ~10x cheaper than the next)
1. `studio preview <p> --tier storyboard` → read ONE sheet image (renders/storyboard_sheet.jpg).
2. `studio audio <p>` → `studio preview <p> --tier animatic` (mp4 with sound) → `studio qc <p> --tiers animatic` (cuts, freezes, sync).
3. `studio preview <p> --tier look --frames <2-3 per shot>` → lighting/exposure review on the sheet; this also times the render.
4. `studio render <p> --tier final` prints an estimate; ask the user before multi-hour renders. Then `--yes` (resumable).
5. `studio finish <p> --tier final [--pad] [--title]` → deliver/…mp4 (grade LUT, grain, vignette, audio mux).

## 5. Routing (load only what the task needs)
| need | skill |
|---|---|
| shot list, coverage, pacing, continuity | cinematic-shot-planner |
| body motion, fights, interactions, faces | character-animation |
| mocap/BVH/FBX clips, unrigged meshes | rigging-and-retargeting |
| springs, noise, crowds of props, procedural motion | procedural-animation |
| lens, moves, framing fixes | cinematic-camera |
| light design, exposure, practicals | cinematic-lighting |
| what an effect should contain | vfx-director → vfx-and-simulation |
| wind/weather/water/foliage | environment-animation |
| custom bpy beyond the engine | blender-production |
| renders, time budgets | animation-rendering |
| grade, finishing, titles | compositing-and-post-production |
| sound (all) | audio-production-director |
| VR / WebXR | vr-experience-designer → webxr-production |
| Unreal Sequencer | unreal-cinematics |
| QC interpretation | animation-quality-control |
| long sessions, cost | token-efficiency-manager |

## 6. Report
Deliverables + QC verdicts + honest limitations (placeholder assets, scratch TTS, CPU-only renders). Keep it short.
