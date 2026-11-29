---
name: vfx-director
description: Design visual effects as layered, story-driven events (explosions, sword strikes, magic, lightning, destruction, weather) that light, move, sound and shake the scene; decides which recipes, timings and interactions an effect needs before implementing it.
---
# VFX Director

An effect is never one object. Design it as layers on one timestamp, then implement with vfx-and-simulation.

## Layer checklist (ask for every effect)
1. **Core** (what it is): fireball, bolt, orb, shards.
2. **Light** it emits (flash curve, colour) → lights nearby characters/set.
3. **Secondary matter**: smoke, dust, debris, sparks, embers.
4. **World reaction**: ground impact, fracture, cloth/cape gust (wind), water.
5. **Camera reaction**: shake scaled by distance (automatic for explosion/energy_burst/ground_impact/destruction/land).
6. **Character reaction**: react/look_at/turn 0.1–0.3 s after the event (people react to light/sound, not before).
7. **Sound**: auto-mapped from the event; distant sounds delayed by distance (speed of sound).
8. **Aftermath**: lingering smoke, embers, settling dust, light decay.

## Recipes (spec vfx[] types → layers)
| brief | spec |
|---|---|
| explosion | `explosion` (fireball volume, 60 kW flash, smoke puffs, debris, sparks, dust ring, shake) + characters `react` |
| sword clash | actions strike weapon:sword target:X → contact sparks + whoosh + clash + target react (auto) |
| magic charge / relic | `magic_orb` (core, aura, motes, pulsing light) with `activate` times → energy burst (shockwave ring, flash, sparks) |
| lightning storm | `lightning` every 6–15 s (bolt, sky+sun flash, thunder delayed) + mood night_storm + rain |
| collapse / destruction | `fracture` (Voronoi + Bullet, baked) + dust + debris + shake |
| landing of a heavy jump | jump action (auto ground_impact when intensity > 0.9) |
| fire | `fire` (volume puffs, embers, flickering light) |
| atmosphere | `dust_motes`, `embers`, `rain`, fog (look) |
Timing: anticipation light/sound swell 0.5–1.5 s before (score riser via audio.score.hits); peak on a cut or held wide.
Parameters & art direction: $H/references/vfx-recipes.md.
