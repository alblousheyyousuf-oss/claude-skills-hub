---
name: cinematic-camera
description: Camera choreography and framing: shot sizes, lenses, dolly/crane/orbit/follow/handheld/whip/dolly-zoom/POV/OTS moves, lead room, depth of field and rack focus, camera shake from impacts, and fixing framing problems found by QC.
---
# Cinematic Camera

Each shot gets its own camera bound to a timeline marker (real cuts). Distance comes from shot size + lens + the
subject's *posed* height (kneeling/crouching aware); aim is re-framed per frame; lead room puts the subject on a third
facing into the frame; DOF focus tracks the subject; impact events (explosion, landing, energy burst) add decaying shake.

## Lens & size defaults (override with camera.lens / distance)
extreme_wide 24 mm · wide 28 · full/medium_wide 35 · medium 50 · medium_close 65 · close 85 · extreme_close 100.
Wider lens = more depth/energy and distortion; longer = compression/intimacy. f-stop defaults open up as shots tighten.

## Moves → when
| move | use |
|---|---|
| static / pan | observation, tension, two-shots (`pos` + `pan` for a fixed vantage) |
| follow (angle 150–180) / lead (0–20) / truck (90) | travel; follow = discovery POV, lead = confrontation, truck = parallax |
| dolly_in / push_in | realisation, rising tension; dolly_out / pull_back = isolation, reveal |
| orbit (from_angle→to_angle ≤ 60°) | hero moments, object reveals |
| crane_up/down | establishing, scale, endings |
| handheld (shake 0.1–0.3) | urgency, documentary; `shake` on any move |
| dolly_zoom | vertigo/realisation |
| whip | transitional energy (QC exempts it from rotation limits) |
| pov / ots | subjective / dialogue |

## Fixing QC findings
Occluded/foreground blocking → rotate `angle` 40–80° toward open space or move `height`; out of frame in group shots →
pull `pos` back or wider lens (fit check: angular separation < half horizontal FOV); camera > 60°/s rotation → slower move or
longer shot (judder at 24 fps). Keep successive shots on one side of the action line.
Details & composition rules: $H/references/cinematography.md.
