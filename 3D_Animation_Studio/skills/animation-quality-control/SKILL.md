---
name: animation-quality-control
description: Automated review of animation, cameras, renders and sound: interprets studio qc reports (framing, occlusion, foot sliding, penetration, camera judder, 180-degree rule, jump cuts, exposure, flicker, fireflies, frozen frames, cut verification, loudness, A/V sync) and drives the fix-and-recheck loop before final render.
---
# Animation Quality Control

`studio qc <p> [--tiers animatic look final]` writes qc/qc.json + qc/QC.md and prints the top issues. Verdicts: PASS / WARN / FAIL.
Gate: no FAIL before audio/animatic; no unexplained WARN before final render; final render must pass image + audio QC.

## What is checked (no images sent to the model)
| layer | checks |
|---|---|
| scene data | subject in frame, size vs shot size, headroom (top of head), occlusion by set, other actors blocking the foreground (depth-aware), lens clutter < 0.6 m, camera rotation > 60°/s and speed, screen direction across cuts, jump cuts, planted-foot sliding (p95), feet below ground, physics warnings from the planner |
| rendered frames | black frames, clipped highlights, crushed blacks, fireflies, flicker (lightning/explosion/cut frames whitelisted), sustained frozen runs, planned cuts actually present (adaptive detector), unplanned pops |
| audio | integrated loudness vs target (BS.1770), true peak ≤ -1 dBTP, foley↔picture sync (onset within ±1 frame of each contact event) |

## Visual review (you): one contact sheet per tier
Rubric in $H/quality_control/RUBRIC.md: readability of the story beat, composition, silhouette/pose clarity, lighting direction,
continuity, FX integration, artefacts. Score 1–5; < 4 on any → fix before the next tier.

## Fix loop
Edit sequence.json → `studio build` (skips if unchanged) → `studio qc` → re-render only the affected tier/frames
(`--frames`), never everything. Record accepted WARNs: `studio decide <p> "accept S03 wall clutter: intentional foreground"`.
Thresholds: $H/quality_control/THRESHOLDS.md.
