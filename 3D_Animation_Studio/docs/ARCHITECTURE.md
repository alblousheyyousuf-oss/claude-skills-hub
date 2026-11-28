# Architecture

```
Claude (creative + judgement)                     Deterministic engine (no tokens)
──────────────────────────────                    ─────────────────────────────────────────────
skills/3d-animation-director  ──routes──►  specialist skills (load on demand, short SKILL.md + shared references)
        │ writes
        ▼
projects/<p>/sequence.json  ──►  studio build ─► Blender (bpy 5.3, headless)
                                     │   build_scene.py: world/look, set kit, props, actors (anim_character: FK+IK, footsteps,
                                     │   springs; rigging: retarget), vfx (GN analytic particles, volumes, Bullet→keys),
                                     │   cameras (per-shot, markers), lights (moods, per-shot cheats, flashes)
                                     ├─► build/scene.blend
                                     └─► build/events.json  (THE sync contract: events, shots, camera track, actor tracks)
                                                 │
            ┌────────────────────────────────────┼───────────────────────────────┬──────────────────────────┐
            ▼                                    ▼                               ▼                          ▼
   qc_scene.py (scene data QC)        audio/mixer.py (event→sound,         render.py tiers →          xr/build_xr.py → WebXR app
   render.py → image_qc.py            spatial, buses, loudness)            post/grade.py finish       export_ue.py → Unreal
            └──────────────► qc/qc.json + QC.md ◄─────────────── analysis.sync_check ◄──┘
state.json (stages+hashes, decisions, tasks) · logs/ (full logs) · HANDOFF.md (fresh-session resume)
```

## Design choices
- **Spec-driven**: the film is data (sequence.json). Rebuilds are deterministic; edits are small diffs; history is reviewable.
- **One event timeline** drives VFX lights, camera shake, foley/SFX, score hits and QC → sound and picture cannot drift.
- **Rig-agnostic animation**: anatomical rotations in armature rest space (basis = M⁻¹ R M), skeleton axes measured (Y-up/Z-up imports), analytic IK, so any humanoid (Mixamo, Rigify, Unreal, CC, VRM, auto-rigged) works.
- **Cache-free effects**: particles are closed-form functions of time (Geometry Nodes); sims are baked to keys → chunked/resumed renders and glTF export are safe.
- **Cheap-first ladder**: storyboard (0.7 s/f) → animatic (0.7 s/f) → look (≈8 s/f sampled) → final (estimated before starting).
- **Token efficiency by construction**: compact CLI output, JSON state, content-hash caches (asset inspection, build stage), one contact sheet per tier, registry of evaluated tools.

## Code map
studio/core.py (paths, state, cache, Blender runner, compact errors) · studio/cli.py (commands) ·
studio/blender/{bl_util, inspect_asset, test_character, anim_character, rigging, camera, lighting, environment, vfx, build_scene, render, qc_scene, export_xr, export_ue}.py ·
studio/audio/{dsp, sfx, mixer, voice, analysis}.py · studio/post/grade.py · studio/qc/{contact, image_qc}.py · studio/xr/{build_xr.py, template/, xr_test.mjs} · unreal/ue_build_sequence.py
