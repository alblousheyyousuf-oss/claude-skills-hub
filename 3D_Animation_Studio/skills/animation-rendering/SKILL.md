---
name: animation-rendering
description: Render planning and execution: preview tiers (storyboard, animatic, look, draft, final), time/cost estimates, Cycles/EEVEE/Workbench settings, sampling, denoising, motion blur, resumable chunked renders, GPU vs CPU, and fixing noise/fireflies.
---
# Animation Rendering

## Tiers (`studio preview` / `studio render`)
| tier | engine | size | use | measured here (CPU, 4 cores) |
|---|---|---|---|---|
| storyboard | Workbench | 640 w, 1 frame/shot | composition | 0.7 s/frame |
| animatic | Workbench | 480 w, all frames → mp4 + mix | timing, sync | 0.7 s/frame |
| look | Cycles 16 spp, denoise | 640 w, chosen frames | lighting, exposure, FX | 7–10 s/frame (fog + volumes) |
| draft | Cycles 24 spp, mblur | 960 w | client review | ~25 s/frame est. |
| final | Cycles 128 spp adaptive, mblur | full | delivery | estimate printed first |
Volumes (fog, smoke) are hidden in Workbench tiers. Explosion/fire volume frames cost far more (≈ 6 min/frame at 640 px on 4 CPU cores): sample them sparingly in look tier and budget finals on GPU or a farm.

## Budget before spending
`studio render <p> --tier final` (without --yes) prints an estimate from the look-tier timing. Ask the user before multi-hour runs.
Options: lower samples (adaptive + OIDN denoise is strong), smaller resolution, letterbox scope (fewer pixels), fewer volumes,
`--max-seconds` to slice work into sessions (resumable — existing frames are skipped), `--gpu` on CUDA/OptiX machines,
or move the .blend to a GPU box / render farm (Flamenco, SheepIt) — the .blend is self-contained.

## Quality fixes
fireflies → more samples, clamp indirect (bpy: scene.cycles.sample_clamp_indirect = 10), denoise on; noisy volumes →
volume_step_rate lower (final=1.0); motion blur artefacts on cuts → none (markers switch cameras between frames);
banding in dark grades → render 16-bit PNG/EXR (edit render.py image_settings) and grade from that.
