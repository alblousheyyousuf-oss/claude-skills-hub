---
name: vfx-and-simulation
description: Implement VFX and physics in Blender: analytic Geometry-Nodes particles (sparks, debris, dust, smoke puffs, embers, rain), volumetric fireballs, lightning bolts, magic orbs, shockwaves, Voronoi fracture with Bullet rigid bodies, Mantaflow smoke/fire, ocean, and cloth/hair options.
---
# VFX & Simulation (implementation)

All recipes live in `studio/blender/vfx.py`; you trigger them from sequence.json vfx[] (see $H/templates/SPEC.md).

## Techniques and why
| technique | used for | properties |
|---|---|---|
| Analytic GN particles (`gn_particles`) | sparks (velocity-aligned streaks), debris (tumbling cubes, ground clamp), dust/smoke puffs (volumetric spheres), embers, rain, orbiting motes | closed-form motion of scene time → no cache, any frame order, chunked renders safe, true motion blur, thousands of points |
| Animated volume primitives | fireball, orb aura, fog | Principled Volume + noise; emission keyed |
| Bullet rigid bodies → baked keys | fracture/destruction | real collisions, then exported as keyframes (glTF/UE safe), sim removed |
| Mantaflow (`smoke_sim`) | hero smoke/fire plumes | slow on CPU: preview res 32, draft 64, final 128; bakes to cache dir |
| Ocean modifier | open water | keyed time |
| Spring bones | capes/hair/tails | in character engine (cheap, exportable) |
| Cloth/hair sims | real cloth/hair dynamics | not automated yet — see vendored blender-clothing / blender-hair-grooming / blender-simulation skills |

## Adding a new effect
Write a function `name(e, fps, ev)` in vfx.py composed of the primitives (gn_particles, ico + volume mat, point_light + key_energy,
key_scale, key_visibility), append an event dict `{"t", "type", "pos", "intensity", "shake"?}` for audio/camera, register it in
RECIPES, add a sound mapping in audio/mixer.py EVENT_MAP. Test: build → storyboard (FX hidden) → look tier frames around t.

## Costs (CPU Cycles, 633×265, 16 spp): volumes and many emissive particles dominate. Use look tier on 2–3 frames per
effect, keep fog density low, prefer GN puffs over Mantaflow unless the plume is the hero.
