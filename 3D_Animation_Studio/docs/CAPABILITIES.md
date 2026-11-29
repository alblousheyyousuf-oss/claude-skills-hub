# Capabilities — tested status (this container: 4 CPU cores, no GPU, no headset, no Unreal/Unity)

## Working and tested end-to-end
| area | what was verified |
|---|---|
| Asset intake | glb/fbx import, bone mapping (Blender & Mixamo naming), readiness verdicts, cache by hash |
| Auto-rig | unrigged T-pose mesh → 21-bone rig, heat weights headless, walk/kneel deformation checked on storyboard |
| Character animation | walk/run (planted feet, p95 slide 0.017 m/s), turn, jump, kneel/stand, fall, reach/pickup (prop attached), look_at, react, strike, blinks, amplitude lip-sync, springs (cape) |
| Retargeting | BVH (non-Z-up skeleton) → Mixamo-named rig, root motion; reproduces source foot motion exactly |
| Cameras | 17 moves, shot sizes, posed-height framing, lead room, DOF, event shake, marker cuts |
| Lighting | moods, per-shot cheats, flicker, lightning flash pattern, AgX |
| VFX | analytic GN particles (sparks, debris, dust, smoke, embers, rain, motes), magic orb + surge, energy burst, lightning, fog — in the demo; explosion (fireball, flash, smoke, debris, sparks), fire, Voronoi fracture (Bullet → keys, 16 pieces), sword-strike sparks + auto reactions — rendered in an FX test (projects/_test_fx, gitignored). Cost: explosion/fire frames ≈ 6 min each at 640 px on 4 CPU cores (volumes) |
| Rendering | Workbench storyboard/animatic 0.5–0.7 s/f; Cycles look tier ≈ 7–10 s/f @ 633×265 16 spp with fog (full 384-frame demo rendered, resumed after an interruption); estimates before final |
| QC | scene QC (caught & fixed: occlusion, foreground blocking, out-of-frame, headroom, kneel pop); image QC (cuts 5/5, freeze runs); audio QC |
| Audio | 28 procedural generators, event→sound mapping, camera-relative spatialisation, stereo/binaural/5.1/FOA, BS.1770 loudness (−16.0 LUFS, −1.2 dBTP), voice presets (18), scratch TTS (espeak-ng), A/V sync 21/21 within 1 frame |
| Post | LUT generation (9 looks), finishing chain, mux |
| WebXR | GLB+manifest export, optimisation, three.js runtime, headless test: 0 errors, interactions fire, emulated Quest 3 session presents |
| Unreal export (Blender side) | FBX + per-shot UE camera tracks |

## Implemented but not executed here
Unreal-side Sequencer/MRQ script (no UE) · Mantaflow `smoke_sim` (bake path written; CPU-slow) · Kokoro/Piper TTS paths (not installed) · GPU rendering flag.

## Limits / not yet automated
- Cloth and hair *simulation* (capes/hair use spring bones; real cloth via vendored skills/manual setup).
- Facial animation beyond shape keys (no bone-face retarget, no phoneme visemes without Rhubarb).
- Mocap cleanup (foot locking), climbing/acrobatics procedurally (use mocap clips).
- Procedural materials export to VR as flat colours unless baked.
- Physically accurate HRTF (approximation built in; SOFA via ffmpeg sofalizer optional).
- Built-in characters are mannequins; photoreal results need your production assets.
- Real headset comfort/performance must be tested on device.
