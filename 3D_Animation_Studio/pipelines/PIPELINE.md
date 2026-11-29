# Production pipeline (stage graph, commands, gates)

```
asset(s) + brief
   │ studio inspect / studio rig                       gate: verdict usable
   ▼
sequence.json (Claude: beats → blocking → actions → VFX → shots → audio)
   │ studio build            (skips if spec+engine unchanged)
   ▼
build/scene.blend + build/events.json ──────────────┐
   │ studio qc --tiers none      gate: no FAIL      │ (events drive VFX lights, camera shake, sound)
   ▼                                                │
storyboard (Workbench, 1 frame/shot) → sheet review │
   │                                                ▼
   │                      studio audio  → stems + mixes (stereo/binaural/5.1/FOA), cue sheet
   ▼                                                │
animatic (Workbench, all frames) + mix → mp4 ◄──────┘
   │ studio qc --tiers animatic   gate: cuts present, sync within 1 frame, loudness
   ▼
look (Cycles, sampled frames) → lighting review + time estimate
   │ studio render --tier final (estimate → user OK → --yes, resumable)
   ▼
final frames → studio qc --tiers final → studio finish --tier final [--pad --title] → deliver/
   │
   ├── studio xr <p> --test      → WebXR app (GLB + manifest + audio), headless Quest emulation test
   └── studio export-ue <p>      → FBX + ue_shots.json → unreal/ue_build_sequence.py (in UE)
```
Shortcut for the cheap end-to-end pass: `studio run <p>` (build → qc → storyboard → audio → animatic → qc).
State: `studio state <p>`; decisions `studio decide`; tasks `studio task`; fresh-session handoff `studio handoff`.
