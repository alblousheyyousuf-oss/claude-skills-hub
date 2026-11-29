# 3D Animation Studio for Claude Code

Give Claude a 3D model and a creative brief; get a planned, animated, lit, effects-driven, sound-designed, quality-checked
film — and an explorable WebXR version — produced by deterministic scripts that Claude directs.

- **26 skills** (`skills/`) — director/orchestrator, token-efficiency manager, shot planning, character animation, rigging & retargeting,
  procedural motion, camera, lighting, VFX design & simulation, environment, Blender engine, rendering, post, QC, six audio skills,
  VR design, WebXR production, scene optimization, Unreal cinematics.
- **`studio` CLI** (`bin/studio`) — one engine for everything: `inspect rig build qc preview render audio finish sfx voice tts lipsync beats xr export-ue state decide task handoff run registry`.
- **Blender 5.3 headless** (bpy module) for asset inspection, auto-rigging, procedural/IK character animation, mocap retargeting, cameras,
  lighting, analytic GN particles, volumetrics, Bullet fracture, Mantaflow, Cycles/Workbench rendering.
- **Event-synced audio**: every footstep, impact, flash and cut becomes spatialised sound (stereo/binaural/5.1/ambisonics), mastered to LUFS targets.
- **Automated QC**: framing/occlusion/continuity/foot-slide from scene data; exposure/flicker/fireflies/cuts from frames; loudness and A/V sync from audio.
- **WebXR export** with interactions, locomotion and HRTF audio, tested headlessly in an emulated Quest 3 (IWER).

## Quick start
```bash
./install.sh                    # deps (bpy, numpy/scipy, npm tools), `studio` CLI, skills -> ~/.claude/skills
studio doctor
studio run demo_ruins           # build -> QC -> storyboard -> audio -> animatic (+mp4 with sound) -> QC
studio xr demo_ruins --test     # WebXR app + headless emulated-Quest test
```
Then in Claude Code: *"Here is `knight.glb`. Make a 45-second dark-fantasy sequence where …"* — see docs/USER_GUIDE.md for prompts.

## Demo (projects/demo_ruins — 16 s, 6 shots, 2 characters)
A wanderer crosses storm-lit ruins, kneels to lift a glowing relic, it surges, and a giant wakes. Deliverables in
`projects/demo_ruins/`: `renders/*_sheet.jpg`, `renders/animatic.mp4` (with mix), `deliver/*.mp4` (Cycles look-tier, graded), `audio/mix_*.wav` (stereo, binaural, 5.1, FOA),
`qc/QC.md`, `xr/app/` (WebXR), `sequence.json` (the whole film in 42 lines). Characters are the built-in mannequins — bring your own models for real productions.

## Docs
docs/USER_GUIDE.md (how to ask) · docs/ARCHITECTURE.md · docs/CAPABILITIES.md (what works / limits) · templates/SPEC.md · pipelines/PIPELINE.md ·
docs/TROUBLESHOOTING.md · docs/MAINTENANCE.md · references/ (cinematography, animation data, VFX recipes, Blender 5.x API notes, VR, audio sources, research + tool registry).
