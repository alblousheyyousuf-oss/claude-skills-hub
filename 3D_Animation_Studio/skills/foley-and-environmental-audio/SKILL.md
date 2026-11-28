---
name: foley-and-environmental-audio
description: Foley and environment sound: surface-aware footsteps (stone, gravel, dirt, wood, metal, grass, snow, water) with armor and weight, cloth movement, grabs and scrapes, body falls, knee impacts, plus ambience beds (wind, rain, room tone, fire) and acoustic spaces.
---
# Foley & Environmental Audio

Automatic from animation events (no manual spotting):
| event | foley |
|---|---|
| footstep (each planted foot, frame-exact) | heel+toe transients, surface crunch, body thump scaled by actors[].weight, armor clinks (if weight high / metal surface), run variant |
| knee_impact / grab / react / jump / land / body_fall | impact+cloth / scrape / cloth whoosh / push / earth impact / layered fall |
Surface = environment.surface (stone, gravel, dirt, wood, metal, grass, water, snow); per actor `surface` overrides.

## Ambience
audio.ambience: wind (gusting band-pass with howl), rain (bed + droplets), room_tone, fire — decorrelated L/R, full length,
under dialogue they duck slightly. Acoustic space = environment.acoustics → shared convolution reverb (ruins_open, cave,
hall, cathedral, forest, small_room, metal_corridor, outdoor) — distant sounds get more reverb automatically.

## Improving realism
Layer recorded foley (licensed) via cues with `"gen"` replaced by a file (put WAVs in audio/src and use dialogue-style entries
with `fx` none), or extend sfx.footstep with recorded one-shots (round-robin). Keep footsteps −6 dB under dialogue,
ambience −18…−24 LUFS-equivalent.
