---
name: character-animation
description: Animate humanoid characters: walking, running, turning, jumping, kneeling, falling, reaching, picking up and holding objects, looking, reacting, fighting, gestures, blinks and lip-sync, with weight, anticipation, follow-through and secondary motion.
---
# Character Animation

Engine: `studio/blender/anim_character.py` — rig-agnostic FK + analytic two-bone IK, footstep planner (feet never
slide: steps are scheduled on pelvis travel), inverted-pendulum pelvis (natural bob), spring chains (capes/tails/hair),
baked to keyframes (exportable to glTF/FBX/UE). You direct it through `actions[]` (spec: $H/templates/SPEC.md).

## Choosing actions
| intent | actions |
|---|---|
| travel | walk/run with `path` (curves OK) or `to` a target; speed comes from distance/time |
| discover object | walk `to` it (stop_short 0.8) → look_at it 1–2 s before arrival → kneel → pickup (raise) |
| startle / hit reaction | react (intensity 0.5–1.2) — auto-added to strike targets |
| fight beat | strike (anticipation 0.2–0.3, strike 0.08–0.12) + target actor; alternate attacker/defender every 0.6–1.2 s; add look_at between combatants |
| face threat | turn face:<id> → look_at <id> |
| fall / death | fall (direction) — body_fall sound + dust automatic |
| complex moves (climb, acrobatics, dance) | mocap clip (rigging-and-retargeting) |

## Animation principles → parameters
Anticipation = a 0.2–0.4 s preparatory action/look before the main one; Timing = action durations (see
$H/references/animation-principles.md for real-world speeds/cadences); Weight = actors[].weight (heavier = slower settle,
louder); Follow-through/overlap = springs + react decay; Arcs/ease = built in; Staging = shots.

## Physical plausibility gates
- Walk speed: QC warns above Froude 0.5 or > 2.7 steps/s → use run or more time.
- Jump: height ≤ 0.6 m for humans (giants scale); landing auto-triggers impact + camera shake.
- Kneel/fall hold until a `stand` (gaps hold the pose with breathing).
- Hand contact: pickup attaches the prop at grab time (no popping); reach targets must be within ~0.75 × height.

## Faces
Blinks automatic (2–5.5 s). `face` layer for expressions. Lip-sync: put dialogue in audio.dialogue → `studio lipsync <p>` → rebuild (drives jawOpen). For phoneme visemes install Rhubarb (MIT) — see voice skill.

## Verify
Scene QC foot-slide p95 < 0.15 m/s and no penetration; storyboard sheet for poses; animatic for timing.
