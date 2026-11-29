---
name: unreal-cinematics
description: Move studio sequences into Unreal Engine 5 for real-time cinematics: export actors (FBX with baked animation), set and per-shot cameras, rebuild them as a Level Sequence with camera cuts via UE Python, render with Movie Render Queue; Unreal MCP options.
---
# Unreal Cinematics (Sequencer / Movie Render Queue)

Status: the Blender export side is tested; the UE-side script **has not been executed here** (no Unreal in this environment). Expect to fix small API differences on first run; report the error text back.

## Steps
1. `studio export-ue <p>` → projects/<p>/ue_export/: <actor>.fbx (skeletal + baked animation), set.fbx, ue_shots.json
   (per-shot camera keys converted to UE space: cm, X forward / Y right / Z up, roll/pitch/yaw, focal length, focus, f-stop, sensor).
2. In UE 5.4+ (Python Editor Script Plugin + Sequencer Scripting enabled):
   `py "$H/unreal/ue_build_sequence.py" "<p>/ue_export/ue_shots.json" /Game/Studio/<p> [--render]`
   → imports FBX, creates SEQ_Main with CineCameraActor per shot, Camera Cut track, skeletal animation tracks; `--render` queues MRQ (deferred pass, PNG, 8 temporal samples).
3. Re-light in UE (Lumen), add Niagara for VFX equivalents of the event list (events.json has every effect time/position), and use the studio mix (audio/mix_stereo.wav or stems) on an audio track.

## Driving Unreal from Claude (optional MCP)
Candidates (not installed here; evaluate before use): ChiR24/Unreal_mcp (Sequencer tools, UE 5.0–5.6), runreal/unreal-mcp
(Python remote execution), Epic's experimental built-in MCP in recent UE versions (unverified). The CLI path above needs none of them.
