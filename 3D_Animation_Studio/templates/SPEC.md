# sequence.json — the production spec

One JSON file per project describes the whole film: look, set, cast, action timeline, effects, shots, sound.
Claude writes the creative decisions here; the studio engine executes them deterministically.
Times are **seconds** (frame = round(t × fps) + 1). Positions are Blender world metres, Z up.
Headings are degrees: 0 = +X, 90 = +Y. Start from `templates/sequence.template.json` or `projects/demo_ruins/`.

## meta
`title, fps (24), duration (s), resolution [w,h], seed, logline`

## look
| key | values | notes |
|---|---|---|
| mood | night_storm, moonlight, golden_hour, overcast, noon, interior_dark, dusk_fantasy, studio | world + sun + fog + rim colour |
| exposure | -2..2 | scene exposure (AgX) |
| view_transform / look | AgX / "AgX - Punchy", "AgX - High Contrast" … | |
| motion_blur | shutter 0..1 (0 = off) | 0.5 = 180° |
| fog, fog_density | bool, ~0.003–0.02 | volumetric cube; costs render time |
| grade | neutral, teal_orange, cold_night, warm_film, bleach_bypass, noir, day_for_night, horror_green, fantasy_glow | .cube LUT applied in finishing |
| letterbox | 2.39, 2.0, 1.85 | renders the scope frame directly; `finish --pad` adds bars |
| grain, vignette, bloom | 0..0.1, 0..0.5, 0..0.5 | finishing |
| shot_lighting | true | per-shot key/rim/fill cheats (see shots[].lighting) |

## environment
`kit: ruins|null`, `asset: path` (your set; `asset_is_ground: true` to walk on it), `area [[x0,y0],[x1,y1]]`,
`density`, `terrain` (0–1 noise height), `water {size, z, wave}`, `surface` (stone, gravel, dirt, wood, metal, grass, water, snow — drives footsteps),
`acoustics` (outdoor, ruins_open, forest, small_room, hall, cathedral, cave, metal_corridor), `wind {dir, strength}` (capes/hair springs).
Set dressing never blocks the action: everything keeps clear of actor paths and props.

## actors[]
`id, asset (path | builtin:mannequin | builtin:giant), start [x,y,z], heading, scale, height (m, rescale), weight (heavier = louder, slower settle), tint [r,g,b]`,
`rig_map {canonical: bone}` (override auto mapping), `springs {stiffness, damping, gravity}` (capes, tails, hair chains),
`secondary: true`, `clips {name: {"bvh": path} | {"file": fbx/glb, "action": name} | {"action": name}}`.

## props[]
`{id, type: box|sphere|asset|magic_orb, asset, at, size, scale, rotation, color, metal}`; magic_orb also: `radius, color, light, glow, motes, activate [t…]`.

## actions[] (per actor)
Base layer (sequential; gaps are filled with idle, or the held pose after kneel/fall):
| type | keys |
|---|---|
| idle | start, end, intensity, breathe |
| walk / run | start, end, path [[x,y]…] or to: target (+stop_short), speed (optional; otherwise from path length & time), lead: L/R, weight |
| turn | start, end, angle (deg) or face: target |
| jump | start, end, height (m), distance or to |
| kneel / stand | start, end, knee: L/R, down (s) |
| fall | start, end, direction: back/forward, duration |
| clip | start, end, clip (name in actors[].clips), speed, loop, root_motion |
Layers (overlap anything):
| type | keys |
|---|---|
| look_at | target (actor id, prop id, [x,y,z], "camera"), weight, fade |
| reach / pickup / point | target, hand L/R, reach_time; pickup: raise (0–1) — the prop is attached to the hand |
| react | intensity (startle/flinch: hips back, arms up, brows, jaw) |
| strike | hand, weapon fist/sword/blade/staff, target (actor → auto react), anticipation, strike, intensity |
| gesture | hand |
| face | shapes {jawOpen: 0.6, browDownLeft: 1 …} (ARKit-style names if the asset has them) |
Targets: actor ids resolve to the actor's head over time; prop ids to their position.

## vfx[]
| type | keys (t = start) |
|---|---|
| explosion | at, t, intensity, size — fireball + flash + smoke + debris + sparks + dust + shake; sound delayed by distance |
| lightning | t, from, to, branches, intensity — bolt + sky/sun flash; thunder delayed by distance/343 m/s |
| sparks / debris / dust / ground_impact / energy_burst | at, t, count, intensity, color |
| fire / smoke | at, t, t_end, size, intensity |
| rain / embers / dust_motes | at, radius, count, t, t_end |
| magic_orb | like props.magic_orb |
| fracture | target (prop id) or generated wall {at, length, height, rotation}, t, pieces, force, impact, radius — Bullet sim baked to keys |
| smoke_sim | at, t, t_end, fire: bool — Mantaflow (slow on CPU; resolution follows quality) |
`auto_vfx {land_impact, strike_sparks, body_fall_dust, footstep_dust}` adds effects from animation events.

## shots[]
`{id, start, end, size, subject | subjects [..], camera {...}, lighting {...}, key_side: left|right}`
Sizes: extreme_wide, wide, full, medium_wide, medium, medium_close, close, extreme_close, insert.
camera: `move` static | pan | handheld | whip | follow | lead | truck | dolly_in | push_in | dolly_out | pull_back | orbit | crane_up | crane_down | dolly_zoom | pov | ots,
`angle` (deg around subject: 0 front, 90 subject's left, 180 behind), `distance`, `height`, `level` low|high, `lens`, `fstop`, `dof`,
`shake` (0–1), `lag` / `aim_lag` (0–1 smoothing), `from` / `to` (dolly ratios), `from_angle` / `to_angle` (orbit), `rise` (crane m),
`dutch` (deg), `pos` [x,y,z] (static/pan only), `lead_room` (true), `reframe` (true), `aim_offset` (m, vertical), `look_at_pos` (ots).
lighting: `{key, rim, fill}` watts (0 disables), `key_color`; `"none"` disables the shot rig.

## audio
`ambience [wind, rain, room_tone, fire]`, `target_lufs` (-16 web, -14 streaming, -23 EBU broadcast, -24 ATSC, -27 cinema-ish dialog),
`speed_of_sound: true`, `music: path` + `music_gain_db` **or** `score {style: dark_drone|light, hits [t…]}` (temp score: drone + riser + braam),
`dialogue [{t, file (relative to project), actor, fx (voice preset), gain_db, text}]`,
`cues [{t, gen (studio sfx --list), params, actor|pos, gain_db, bus, voice_fx}]`.
Animation/VFX events are mapped to sound automatically (see skills/audio-visual-synchronization).

## xr
`spawn {pos, look_at}`, `interactions [{object, on: select|proximity, do: grab|surge|play_timeline, sound, radius}]`, `merge_static: true`.
