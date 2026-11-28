---
name: rigging-and-retargeting
description: Rig unrigged humanoid meshes, map arbitrary skeletons (Mixamo, Rigify, Unreal, CC, VRM, BVH/CMU) to a canonical humanoid, and retarget motion-capture or existing animation clips (BVH, FBX, glTF) onto any character.
---
# Rigging & Retargeting

## Auto-rig (unrigged humanoid, T- or A-pose, standing)
`studio rig model.glb [-o out.glb]` → proportional 21-bone skeleton fitted to the mesh (arm span, hip width, A/T detection),
Blender heat weights (falls back to distance weights). Then `studio inspect out.glb` (expect animation_ready_humanoid) and a
storyboard with walk+kneel to check deformation (elbows/knees/shoulders). For hero characters recommend a pro rig
(Mixamo, AccuRig, Rigify, Auto-Rig Pro) — everything else in the studio works with those rigs too.

## Bone mapping
Automatic by name patterns + structure (Mixamo `mixamorig:`, Rigify DEF/ORG, Unreal `thigh_l`, Bip01, CC_Base, VRM `J_Bip`, BVH CMU).
Override: actors[].rig_map {"upperarm.L": "L_UpperArm", …}. Canonical names: hips, spine, chest, neck, head,
clavicle/upperarm/forearm/hand/thigh/shin/foot/toe .L/.R.

## Retarget clips
```json
"actors": [{"id": "hero", "asset": "knight.fbx", "clips": {"climb": {"bvh": "mocap/climb.bvh"}, "dance": {"file": "dance.fbx"}}}],
"actions": [{"actor": "hero", "type": "clip", "clip": "climb", "start": 3, "end": 9, "speed": 1.0, "root_motion": true}]
```
Math: source deltas → target axes (skeleton up/forward measured, so Y-up/Z-up/-Y-up all work) → rest-pose correction
per bone (T↔A) → parent-relative rotations → mixed with procedural layers (look_at etc. still apply). Root motion scaled
by leg-length ratio. Verified: retargeting reproduces source foot motion exactly (same p95 slide).

## Sources of motion (licences!)
CMU mocap (free, BVH conversions widespread), Mixamo (free with Adobe account; FBX), Bandai Namco Research Motiondataset (CC BY-NC 4.0 — non-commercial),
video-to-motion: FreeMoCap (AGPL), GVHMR/WHAM via ComfyUI wrappers (SMPL licence restrictions). Record the licence in `studio decide`.

## Known limits
No automatic foot-lock cleanup for noisy mocap yet (QC reports slide; trim or pick cleaner takes). Fingers: relaxed curl only.
Facial rigs: shape keys only (no bone-based face retarget).
