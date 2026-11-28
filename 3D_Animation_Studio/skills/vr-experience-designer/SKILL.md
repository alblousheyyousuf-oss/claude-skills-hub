---
name: vr-experience-designer
description: Design immersive VR / interactive experiences from 3D scenes: choose platform (WebXR, Unity/OpenXR, Unreal), locomotion and comfort, interactions, triggered animations, spatial audio, performance budgets; turn a cinematic scene or environment asset into an explorable experience.
---
# VR Experience Designer

## Platform decision
| situation | choose |
|---|---|
| fastest path, share a link, Quest browser, no install | **WebXR** (this studio: `studio xr`) |
| store app, hand tracking depth, passthrough/MR, heavy scenes | Unity 6 + OpenXR/Meta XR (vendored unity-mcp, unity-quest-setup skills) |
| photoreal PC VR, cinematic Sequencer content | Unreal (unreal-cinematics) |
| no headset available | WebXR desktop mode + IWER emulation (tested headless), deliver link for later headset test |
State hardware limits honestly: this environment has no headset; emulated sessions prove the code path, not comfort/perf on device.

## Experience design checklist
- **Spawn & orientation:** start where the story reads (spec xr.spawn, default = first shot's camera position facing the action).
- **Locomotion:** teleport (default, comfort) + smooth stick (optional) + snap turn 30°. No camera-driven motion, no forced rotation, no camera shake in VR.
- **Scale:** real-world metres; eye height from device; giants feel huge only if correctly scaled.
- **Interactions:** select (trigger/pinch) on highlighted objects; grab with grip; proximity triggers start characters' performances (`play_timeline`).
- **Feedback:** every interaction = light + sound (+ haptics on device).
- **Audio:** HRTF positional sources at emitters, ambient beds, thunder delayed after flashes.
- **Performance budget (Quest, WebXR):** ≤ 750k tris, ≤ 150 draw calls (aim < 100), textures ≤ 2K, GLB ≤ 40 MB, 72–90 fps, foveation on; bake lighting for static sets.
Spec keys: xr {spawn, interactions [{object, on: select|proximity, do: grab|surge|play_timeline, sound, radius}], merge_static}.
Then hand over to webxr-production.
