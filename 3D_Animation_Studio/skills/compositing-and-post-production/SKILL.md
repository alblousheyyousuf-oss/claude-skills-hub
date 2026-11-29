---
name: compositing-and-post-production
description: Finishing: color grading with generated .cube LUTs (teal-orange, cold night, warm film, bleach bypass, noir, day-for-night...), bloom, vignette, film grain, letterbox, fades, titles, encoding and muxing the mix into deliverables.
---
# Compositing & Post-Production

`studio finish <p> --tier draft|final [--pad] [--title] [--crf 18]` → deliver/<p>_<tier>.mp4:
LUT (look.grade) → bloom (look.bloom) → vignette → grain → (pad scope to 16:9) → fades → title card → H.264 + AAC 320k.
LUTs are written to deliver/luts/*.cube — portable to Resolve/Premiere/Nuke/OCIO for a pro colourist pass.

## Grades
| grade | when |
|---|---|
| teal_orange | blockbuster action, warm skin vs cool background |
| cold_night | night/storm/horror, desaturated blue shadows |
| warm_film | nostalgia, golden hour |
| bleach_bypass | war, gritty, high contrast low saturation |
| noir | black & white high contrast |
| day_for_night | shoot day, read as night |
| horror_green | unease |
| fantasy_glow | magic, soft highlights |
Add new looks in `studio/post/grade.py` LOOKS (lift/gamma/gain/sat/contrast/split-toning) — one line each.

## In-render effects (better than post)
Depth of field (per shot, focus tracks subject), motion blur (look.motion_blur shutter), volumetric light, AgX tone mapping.
## Masters
For pro conform: render PNG frames (renders/final) + stems (audio/stems) + mix → import into an NLE; or ProRes via
`ffmpeg -i renders/final/f%05d.png -c:v prores_ks -profile:v 3 master.mov`.
