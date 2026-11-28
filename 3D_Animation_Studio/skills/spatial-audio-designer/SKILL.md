---
name: spatial-audio-designer
description: Spatial and 3D audio: camera-relative panning, distance attenuation and air absorption, binaural (HRTF-style) headphone mixes, 5.1 surround, first-order ambisonics (AmbiX) for 360/VR, and positional HRTF audio in WebXR.
---
# Spatial Audio Designer

## Film mixes (`studio audio <p> --modes stereo,binaural,51,foa`)
Every placed sound gets azimuth/elevation/distance relative to the **live camera at that frame** (from events.json camera_track):
- stereo: equal-power pan (0.85 width) · binaural: ITD (Woodworth) + ILD + head-shadow low-pass + elevation notch (lightweight HRTF approximation)
- 5.1 (L R C LFE Ls Rs, SMPTE order): pairwise VBAP-style panning, LFE = < 120 Hz send
- FOA AmbiX (ACN W Y Z X, SN3D) for 360 video / VR players
- Distance: inverse-distance with per-type reference (explosion 25 m, thunder 150 m), air absorption low-pass > 8 m, reverb send grows with distance.
Better HRTFs: ffmpeg `sofalizer` with a SOFA file (e.g. SADIE II / MIT KEMAR), applied to the FOA or 5.1 mix.

## Interactive / VR
WebXR runtime uses three.js PositionalAudio with `panningModel = 'HRTF'` per source (orb hum follows the orb, fire loops at
fires, interaction sounds at the object), ambient beds non-positional. Set ref distances in manifest audio[].ref_distance.
Unity/Unreal: export stems + positions (cue_sheet.json) and recreate with native spatializers (Meta XR Audio SDK, Steam Audio, Resonance).

## Checks
Mono compatibility of the stereo mix (sum L+R, listen for phasing), LFE not carrying dialogue, ambisonic W level ≈ mix loudness.
