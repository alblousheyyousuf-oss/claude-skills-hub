---
name: blender-production
description: Blender 5.x headless automation for this studio: running bpy scripts via the bpy module or blender -b, the studio job/result convention, fast keyframe writing with slotted actions, materials, importers/exporters, and Blender 5.x API pitfalls. Use when extending the engine or writing custom bpy.
---
# Blender Production (engine & bpy)

## Runtime
Blender runs headless as the **bpy module** (`pip install bpy==5.3.0`, Python 3.13) or a binary (`BLENDER=/path/blender`).
Cycles CPU always works; Workbench works; EEVEE needs EGL/GPU (works with Mesa llvmpipe but slow). `studio doctor` checks.

## Convention for studio scripts (studio/blender/*.py)
- One arg after `--`: a JSON job file; write a JSON result; print STUDIO_OK / STUDIO_FAILED (`bl_util.main(fn)` does this).
- Called through `core.run_blender(script, [job], log, result=...)`: output → log file, compact error on failure.
- Guard entry with `if __name__ == "__main__": U.main(fn)` so modules can be imported by others.

## Helpers (bl_util)
`set_keys / set_vec_keys` (bulk fcurve creation via channelbags — 100× faster than keyframe_insert), `channelbag(id)`,
`mat_principled / mat_emission / mat_volume / mat_noise_stone`, `import_asset` (glb fbx obj usd abc stl ply bvh blend),
`map_humanoid`, `rig_axes`, `local_quat`, `look_rotation`, `world_bbox`, `is_volume_only`.

## Blender 5.x pitfalls (verified) → $H/references/blender-5x-api-notes.md
`Action.fcurves` is gone (slotted actions: layers→strips→channelbag), import `bpy` before `bmesh`, `scene.render.use_persistent_data`,
AgX looks are named "AgX - Punchy", sky types SINGLE/MULTIPLE_SCATTERING, compositor is `scene.compositing_node_group`,
`Material.use_nodes` deprecated (always nodes), operators need `bpy.context.temp_override(...)` in background mode.

## Vendored deep-dive skills (in this repo, install bundle `blender`): blender-rendering, blender-simulation,
blender-character-rigging, blender-texture-baking, blender-geometry-nodes, blender-lighting-lookdev, blender-weather-fx, …
They predate 5.3 in places (e.g. some use `action.fcurves`) — check against the API notes.
