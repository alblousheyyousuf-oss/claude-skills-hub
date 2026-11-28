---
name: audio-visual-synchronization
description: Synchronize sound with picture: the event timeline that links animation contacts, VFX, camera cuts and score hits to sound at frame accuracy; speed-of-sound delays; cutting picture to music beats; measuring and fixing A/V sync.
---
# Audio-Visual Synchronization

## The contract: build/events.json
The builder emits every event with exact time/frame/position: footstep (per planted foot), knee_impact, grab, react,
jump_takeoff, land, body_fall, strike_contact, sparks, energy_burst, explosion, lightning, thunder (already delayed by
distance/343 m/s), debris_fall, dust, ground_impact, destruction, magic_hum (loop, follows object), fire_loop, cut. Plus the
per-frame live camera (camera_track) and actor head tracks (actor_track). VFX lights, camera shake and sounds are all derived
from the same events, so they cannot drift.

## Mapping (studio/audio/mixer.py EVENT_MAP)
event → [(generator, params, bus, time offset, gain)]. Offsets encode craft: strike whoosh −0.16 s (pre-lap), explosion
`$sound_delay` (distance-based). Add a mapping when you add an event type.

## Music-driven edits
`studio beats music.wav` → BPM + beat times → place shot boundaries / impacts on beats (edit shots[].start/end and action
times), or set `audio.score.hits` to story beats for the temp score (riser lands exactly on the hit).

## Verify
`studio qc <p>`: onset detection on the foley stem vs picture events (±0.25 s window) → median offset and % within 1 frame;
unmatched = masked/quiet events (not errors). Animatic mp4 for a human check of lip-sync and hits.
Measured on the demo: 21/21 contact events within 1 frame (max 0.36 frames).
