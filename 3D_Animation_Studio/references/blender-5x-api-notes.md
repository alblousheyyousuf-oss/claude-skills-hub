# Blender 5.3 Python API — verified pitfalls (bpy module, headless)

- `Action.fcurves` / `Action.groups` removed → slotted actions: `action.layers[0].strips[0].channelbag(slot, ensure=True).fcurves`.
  Helper: `bl_util.channelbag(id)` / `bpy_extras.anim_utils.action_get_channelbag_for_slot`. Vendored pre-5.0 scripts using `action.fcurves` break.
- bpy module: `import bpy` **before** `import bmesh` / `mathutils` submodules that need it.
- `scene.render.use_persistent_data` (not `scene.cycles.…`).
- AgX looks: `"AgX - Punchy"`, `"AgX - High Contrast"` (the bare names fail).
- Sky texture types: `SINGLE_SCATTERING`, `MULTIPLE_SCATTERING`, `PREETHAM`, `HOSEK_WILKIE` (Nishita name gone).
- Compositor: `scene.compositing_node_group` (node group), `scene.node_tree` gone; `Material/World.use_nodes` deprecated (always nodes).
- Engines: `BLENDER_EEVEE`, `BLENDER_WORKBENCH`, `CYCLES`. EEVEE headless needs libEGL; with Mesa llvmpipe it works but cold start ≈ 40 s.
- Random Value node exposes only the active data-type sockets (`[s for s in node.inputs if s.enabled]`).
- `FunctionNodeAlignRotationToVector` exists (Euler variant deprecated).
- Operators in background mode: wrap with `bpy.context.temp_override(active_object=…, selected_objects=[…], selected_editable_objects=[…])`
  — works for rigidbody.world_add/object_add, ptcache.bake, object.join, parent_set(ARMATURE_AUTO) (heat weights OK headless), transform_apply.
- glTF importer creates bone custom-shape meshes (Icosphere): exclude from bbox/stats and hide from render.
- BVH import/export round-trips may produce non-Z-up skeletons (here −Y up): measure the skeleton's up axis instead of assuming Z.
- Rendering in a fresh process: GN analytic particles and baked keys are frame-order safe; legacy particles/cloth need baked caches.
- WebXR test: headless Chromium has a device-less `navigator.xr`; IWER requires `installRuntime({forceInstall: true})`.
- ESM node scripts can't `import 'playwright'` from the global install; use `createRequire(import.meta.url)`.
- Never seed from Python `hash()` (randomised per process → non-reproducible builds); use `bl_util.stable_hash` (CRC32).
- Force-field empties must be created with `bpy.ops.object.effector_add` (data-API empties have `field = None`).
