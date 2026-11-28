---
name: procedural-animation
description: Procedural and secondary motion: springs/jiggle on capes, tails, hair and straps, noise-driven idle, orbiting/levitating objects, analytic particle motion, keyframe generation via Python for props, machines and non-humanoids.
---
# Procedural Animation

## Built in (configure, don't code)
| need | how |
|---|---|
| cape/tail/hair/strap follow-through | any bone chain hanging off a mapped bone → spring sim (actors[].springs stiffness 15–60, damping 3–8, gravity 0.5–1.5); environment.wind drives it; capes are kept behind the torso |
| breathing, weight shift, micro head motion | idle (automatic between actions) |
| blinking | automatic |
| orbiting motes / levitation glow | magic_orb (motes orbit analytically) |
| particle motion (sparks, debris, dust, embers, rain) | vfx (analytic Geometry-Nodes particles: deterministic, cache-free) |
| rigid debris with collisions | vfx fracture (Bullet, baked to keys) |

## Custom procedural motion (props, machines, creatures)
Write a small script using `bl_util.set_keys / set_vec_keys` (fast fcurve writer for Blender 5.x slotted actions):
```python
import bl_util as U, math
fr = list(range(1, 241)); o = bpy.data.objects["gear"]
U.set_keys(o, "rotation_euler", 2, fr, [f * 0.05 for f in fr])           # constant spin
U.set_keys(o, "location", 2, fr, [1 + 0.1 * U.value_noise(f / 24, 3) for f in fr])  # smooth noise bob
```
Run it on the built scene: `python3 -c` or a script with `bpy.ops.wm.open_mainfile(...)` then save. Keep it in
projects/<p>/scripts/ so rebuilds re-apply it. Prefer analytic functions of time (frame-order independent).
Non-humanoid rigs: drive named bones the same way (`pose.bones["tail_03"].rotation_quaternion`).
