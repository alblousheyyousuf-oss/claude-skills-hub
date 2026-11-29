# VR / WebXR guidelines

## Budgets (Meta Quest 2/3, WebXR, conservative)
72–90 fps (11–13 ms/frame) · ≤ 750k triangles visible (Quest 3 can push ~1M) · ≤ 100–150 draw calls · textures ≤ 2048 (1024 for props), KTX2 for VRAM ·
≤ 1 real-time shadowed light · no screen-space volumetrics · GLB ≤ 40 MB for first load · foveation on, framebuffer scale 1.0 (0.7–0.8 if GPU-bound).

## Comfort
No camera motion the user didn't cause (no shake, no cuts, no forced turns) · teleport default, smooth locomotion optional (≤ 2 m/s, vignette) ·
snap turn 30–45° · keep the horizon level · scale things to real metres · avoid flashing > 3 Hz (lightning: single flashes, long gaps) ·
spawn facing the point of interest · audio cues to direct attention.

## Interaction patterns
gaze/ray + trigger select · grip grab (object follows controller, release on grip up) · hand tracking pinch = select ·
proximity triggers to start performances · diegetic feedback (light + sound + haptics).

## Platform matrix
WebXR: zero install, link sharing, Quest browser, fastest iteration (three.js) · Unity + OpenXR/Meta XR: store apps, MR/passthrough, richer hand interaction ·
Unreal: photoreal PC VR / high-end, Sequencer content · Test without headset: IWER (desktop emulator) — proves code paths, not comfort/perf.
