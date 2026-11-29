---
name: webxr-production
description: Build, optimize, test and deploy WebXR apps (three.js) from studio scenes: GLB export with animations, meshopt/WebP optimization, manifest-driven interactions, locomotion, particles, HRTF audio, desktop fallback, headless IWER testing, and hosting for Meta Quest.
---
# WebXR Production

`studio xr <p> [--test]` → projects/<p>/xr/app/ (index.html, app.js, scene.glb, xr_manifest.json, audio/*.ogg, vendor/three, vendor/iwer).

## Pipeline
1. export_xr.py: drops film-only items (cameras, per-shot cheat lights, volumes, GN particles, bolts) and re-describes them in
   the manifest (fog, particles, lightning schedule, light list); merges static set meshes per material; flattens procedural
   materials to PBR colours; exports skinned + animated GLB (actors, picked-up props).
2. gltf-transform optimize: meshopt + WebP, textures ≤ 2048, names/hierarchy preserved (interactions & clips depend on them).
3. Runtime (three.js 0.187, vendored subset): teleport + smooth + snap turn, controller rays, grab/surge/play_timeline,
   hand tracking (pinch), proximity triggers, HRTF PositionalAudio, rain/dust/ember Points, lightning flashes + delayed thunder,
   AgX tone mapping, foveation, desktop WASD/mouse fallback, HUD (fps/draws/tris, key H).
4. Budget check (tris, draw calls, MB) and `--test`: Playwright Chromium (SwiftShader) loads the page, runs scripted
   interactions, then enters an emulated Meta Quest 3 immersive session via IWER (forceInstall) and reports fps/draws/errors.
   Demo result: 0 console errors, 6/6 interactions, XR session presenting (stereo, 18 draws).

## Deploy to a headset
WebXR needs HTTPS (or localhost). Options: any static host (GitHub Pages, Netlify, Cloudflare Pages), or local:
`python3 -m http.server` + `adb reverse tcp:8000 tcp:8000` then open http://localhost:8000 in the Quest browser.
Hub skills `webxr-quest-art`, `quest-alpha-release` cover Quest specifics.

## Photoreal VR
Bake lighting/procedural materials to textures before export (vendored blender-texture-baking: bake_maps.py) and use KTX2
(`--texture-compress ktx2` needs `toktx`); use LOD/decimation (vendored blender-game-optimization make_lods.py).
