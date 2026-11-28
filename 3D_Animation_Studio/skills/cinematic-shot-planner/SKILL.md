---
name: cinematic-shot-planner
description: Plan cinematic sequences: story beats, shot lists, coverage, pacing, continuity and the action timeline written into sequence.json; use for any multi-shot film, trailer or scene longer than a few seconds.
---
# Cinematic Shot Planner

Output = an edited, QC-clean sequence.json (spec: $H/templates/SPEC.md; grammar: $H/references/cinematography.md).

## Procedure
1. **Beats.** Logline → 3–7 beats (setup, discovery, turn, threat, release). Give each a duration from the brief.
2. **Blocking first.** Place actors/props in a top-down plan (metres). Draw the action line for each beat (who looks/moves where). Keep the camera on one side unless you show the crossing.
3. **Action timeline.** Base actions sequential per actor; layers (look_at, reach, react, strike) overlap. Leave 0.2–0.4 s anticipation before big actions and 0.5–1 s settle after.
4. **Shots.** 1 shot per story idea. Coverage pattern per beat: establish (wide/extreme_wide) → relate (medium/OTS) → reveal (close/insert) → react (close). Vary size by ≥2 steps or angle by ≥30° between cuts (no jump cuts).
5. **Pacing.** Calm 4–8 s shots; tension 1.5–3 s; impacts cut on action (cut 2–4 frames after motion starts). Audio hits (score.hits) on the turn beats.
6. **Continuity.** Screen direction kept across cuts; eyelines match (look_at targets); props stay where they were (pickups attach).
7. **Long films (> 60 s).** Split into acts of ≤ 60 s each in one spec or separate projects; build/QC act by act.

## Validate
`studio build <p> && studio qc <p> --tiers none`. Typical fixes:
| QC message | edit |
|---|---|
| occluded by X / foreground blocking | change camera.angle ±40–80°, or retime the shot |
| out of frame / too small | closer size, `pan` instead of `static`, check `pos` distance vs lens |
| headroom | size/height, or `reframe: true` (default) |
| 180-degree / screen direction | keep angles on one side of the action line |
| jump cut | change size two steps or angle > 30° |
| walk too fast | longer action or `run` |
Then storyboard sheet → judge composition, then animatic for timing.
