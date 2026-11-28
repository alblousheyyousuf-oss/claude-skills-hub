---
name: 3d-scene-optimization
description: Optimize 3D scenes for real-time, VR and faster renders: polycount and draw-call budgets, mesh merging, decimation/LODs, texture sizes and compression (WebP/KTX2), meshopt/Draco, baking procedural materials and lighting, culling, render-time reductions.
---
# 3D Scene Optimization

## Measure first
`studio inspect <asset>` (tris, materials, texture sizes, non-manifold) · `studio xr <p>` (exported tris, draw calls, GLB MB, budget verdict) ·
HUD in the WebXR app (live fps/draws/tris) · `studio preview --tier look` (s/frame for offline).

## Real-time / VR levers (in order of payoff)
1. Draw calls: merge static meshes per material (automatic in xr export), atlas materials, instancing for repeats.
2. Triangles: decimate set dressing (vendored blender-game-optimization make_lods.py), simplify far props, keep heroes detailed.
3. Textures: ≤ 2K (1K for props), WebP (default) or KTX2/Basis (GPU-compressed, best VRAM), drop unused maps.
4. Lighting: bake (vendored blender-texture-baking bake_maps.py), ≤ 1 shadowed light, no realtime volumetrics.
5. Particles: CPU Points ≤ 1.5k on Quest; avoid overdraw (additive, small sizes).
6. Animation: resample/dedupe keys (gltf-transform optimize does this).

## Offline render levers
Adaptive sampling + OIDN; letterbox scope rendering; fewer volume steps for previews; hide unseen objects per shot;
Workbench animatics for timing; GPU (`--gpu`) or farm.
Budgets & numbers: $H/references/vr-guidelines.md.
