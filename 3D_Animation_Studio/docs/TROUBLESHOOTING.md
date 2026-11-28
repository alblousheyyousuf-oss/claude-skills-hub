# Troubleshooting

| symptom | cause / fix |
|---|---|
| `Blender not found` | `pip install bpy==5.3.0` (Python 3.13) or `export BLENDER=/path/blender` |
| `ModuleNotFoundError: bmesh` in a custom script | import `bpy` first (bpy module) |
| `'Action' object has no attribute 'fcurves'` | Blender 5.x slotted actions: use `bl_util.channelbag` / `set_keys` |
| EEVEE render crashes / libEGL missing | use Cycles/Workbench, or `apt install libegl1 libegl-mesa0 libgl1-mesa-dri` (software, slow) |
| character lying down / sideways after import | skeleton not Z-up: build normalises; for clips the retargeter measures axes — check `studio inspect` forward/rest |
| bones not mapped | `actors[].rig_map` overrides; check names in `studio inspect --json` |
| feet slide on mocap | source data; trim, pick cleaner takes; QC reports p95 |
| walk looks hurried / crouched | QC warning; give the walk more time or use run |
| subject occluded / out of frame | change `camera.angle`, `pos` distance, shot size; re-run `studio qc` |
| render too slow | lower tier, `--samples`, fewer volumes (`fog: false`), letterbox, `--max-seconds` slices, GPU/farm |
| ffmpeg "height not divisible by 2" | fixed in finishing (even-dimension scale) — update the studio |
| loudness off target | `studio audio <p> --lufs -16`; check music file levels |
| XR "VR NOT SUPPORTED" in tests | headless Chromium has a device-less navigator.xr → IWER `forceInstall` (built in for `?iwer=1`) |
| XR app blank on Quest | must be HTTPS or localhost (adb reverse); check console via chrome://inspect |
| `import 'playwright'` fails in .mjs | use `createRequire(import.meta.url)` (global install) |
| Unreal script errors | it is untested here — paste the UE output log line; API names differ slightly between 5.x versions |
