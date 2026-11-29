---
name: asset-intake-and-prep
description: Inspect and prepare user-provided 3D models (glb/gltf/fbx/obj/usd/blend/abc/stl/ply/bvh): format, geometry, materials, textures, rig, bones, shape keys, animations, scale; judges animation-readiness and fixes or rigs assets.
---
# Asset Intake & Preparation

`studio inspect <file>` — cached by content hash (re-inspection is free). `--json` only if you need a field; prefer
`python3 -c "import json;print(json.load(open('<cache>'))['armatures'][0]['mapping'])"` to pull one item.

## Readiness checklist (what the report tells you)
- **Format/units:** height > 20 m → centimetre file (builder auto-scales ×0.01); tiny → wrong units.
- **Rig:** humanoid_mapped/21, missing bones, rest pose (T/A/arms-down — all supported), forward axis, constraints (control rigs: animate FK bones only).
- **Skinning:** skinned_meshes empty → mesh not bound (`studio rig` or bind manually).
- **Face:** shape keys (ARKit names like jawOpen/eyeBlinkLeft drive lip-sync/blinks automatically).
- **Extra chains:** capes, tails, hair, straps → automatic spring secondary motion.
- **Materials/textures:** missing textures, >4K maps (VR cost), no UVs (procedural only).
- **Mesh integrity:** non-manifold, zero-area faces, loose verts (affect sims/fracture).

## Fixes
| problem | fix |
|---|---|
| unrigged humanoid | `studio rig <file>` (proportional skeleton + heat weights, distance fallback) → re-inspect → storyboard to check deformation |
| odd bone names | actors[].rig_map {"thigh.L": "Bip01 L Thigh", …} |
| wrong scale | actors[].height (metres) or scale |
| Y-up / rotated skeleton | handled at import (normalize to Z-up) |
| non-humanoid (quadruped, mech) | animate via clips/keyframes; springs for tails; see procedural-animation |
| photoreal character needed | recommend Mixamo/AccuRig/Rigify externally; this studio can then retarget clips onto it |

Record the decision: `studio decide <p> "hero = knight.glb, auto-rigged, A-pose"`.
