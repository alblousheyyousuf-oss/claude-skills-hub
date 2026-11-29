---
name: environment-animation
description: Sets and living environments: procedural ruins kit, terrain, user environment assets, wind, rain, storms, fog, dust motes, embers, water/ocean, time-of-day moods, and keeping set dressing clear of the action.
---
# Environment & Environmental Animation

## Set
- `environment.kit: "ruins"` — colonnades along the main path, broken/fallen columns, ruined walls, arch, rubble; seeded; never placed on actor paths or props (keep-out margins).
- Your own set: `environment.asset` (+ `asset_is_ground: true` so feet follow it — footsteps raycast the Ground collection).
- `terrain` 0–1 for uneven ground (feet adapt per step).
- Water: `environment.water {size, z, wave}` (ocean modifier, animated).

## Living layers
| element | how |
|---|---|
| wind | environment.wind {dir, strength} → capes/hair springs; rain slant via vfx rain.dir |
| storm | mood night_storm + rain + periodic lightning (vfx) + ambience [wind, rain] |
| atmosphere | look.fog (+fog_density), dust_motes in light shafts, embers for fire/war |
| time of day | look.mood (golden_hour, noon, overcast, dusk_fantasy, moonlight) |
| foliage motion, flags | not procedural yet: animate with procedural-animation keys or vendored blender-weather-fx / blender-environment-kits skills |

## Acoustics follow the set
environment.acoustics (ruins_open, cave, hall, cathedral, forest, small_room, metal_corridor) sets reverb for the whole mix;
environment.surface sets footstep material.
