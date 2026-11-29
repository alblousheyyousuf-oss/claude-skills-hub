---
name: cinematic-lighting
description: Film lighting design: moods (night storm, golden hour, moonlight, interior), key/fill/rim cheats per shot, motivated practicals, flicker, lightning and explosion flashes, exposure and AgX colour management, plus diagnosing over/under-exposure.
---
# Cinematic Lighting

## Layers
1. **Mood** (look.mood): world + sun + fog + rim colour (night_storm, moonlight, golden_hour, overcast, noon, interior_dark, dusk_fantasy, studio).
2. **Per-shot cheats** (default on): key (soft area, 45° off camera axis, `key_side`), rim (spot from behind, mood colour), fill (soft, cool). Lights exist only during their shot — classic cinematography, invisible across cuts. Tune per shot: `lighting {key, rim, fill, key_color}` in watts; close-ups usually key 120–180 W, rim 350–450 W at ~2.5 m.
3. **Motivated/practical**: lights[] (`light: point|spot|area|sun`, `flicker: true` for torches), magic_orb light, fire light (auto flicker), explosion/energy/spark flashes (auto), lightning (sun+sky flash pattern, auto).
4. **Exposure**: look.exposure (AgX). Night ≠ underexposed: keep faces at 40–60 % luminance, let backgrounds fall off. Contrast ratio key:fill 4:1 (drama) to 8:1 (noir).

## Process
`studio preview <p> --tier look --frames <2 per shot>` → sheet → judge: is the subject the brightest/most contrasted thing? separated from background (rim)? motivated (does light come from a visible/implied source)?
Then `studio qc <p>` on rendered tiers: clipped highlights → lower exposure/key; crushed blacks → raise fill or exposure; fireflies → samples/denoise (animation-rendering).

## Colour
AgX view transform, looks "AgX - Punchy"/"AgX - High Contrast" (5.x names). Final colour style comes from the grade LUT in finishing (compositing-and-post-production) — light for contrast and direction, grade for palette.
