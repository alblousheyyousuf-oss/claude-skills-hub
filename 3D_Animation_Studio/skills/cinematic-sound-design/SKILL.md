---
name: cinematic-sound-design
description: Design cinematic sound effects: explosions, impacts, sword clashes, punches, sparks, lightning and thunder, magic hums and energy bursts, creature roars and growls, mechanical servos and gears, risers, braams, sub drops — procedural generators plus layering, processing and placement.
---
# Cinematic Sound Design

Generators: `studio sfx --list`; render one: `studio sfx explosion -o boom.wav -p distance=40 --seed 3 [--fx monster]`.
All are seeded (variation without repetition), 48 kHz, license-free (synthesised).

## Layering recipes (each sound = transient + body + tail + air)
| moment | layers |
|---|---|
| explosion | crack (close only) + sub drop + roar + crackle tail; distant → low-passed, delayed by distance/343 m/s (automatic) |
| sword clash | inharmonic metal partials + sizzle + short impact; pre-whoosh 0.16 s before contact (automatic on strike events) |
| punch / body hit | flesh impact + cloth |
| magic relic | magic_hum loop (follows the orb) + energy_burst on activation (boom + shimmer + whoosh) |
| storm | thunder (rolling swells, distance-coloured) + lightning_crack when < 150 m + rain/wind beds |
| creature | creature_roar/growl (source-filter: glottal saw + subharmonic + moving formants + distortion) → voice preset giant/monster/demon for extra size |
| trailer grammar | riser into hit, braam on reveal, sub_drop on cut to black (audio.score.hits) |

## Manual cue (anything not tied to an automatic event)
`"cues": [{"t": 14.3, "gen": "creature_roar", "params": {"dur": 2.4, "size": 2.2}, "actor": "giant", "voice_fx": "giant", "gain_db": 0}]`
## Processing toolbox (studio/audio/dsp.py)
EQ (peak/shelves), compression, look-ahead limiter, saturation/fold/bitcrush, ring mod, delay, chorus, convolution reverb
(room presets), pitch/time (rubberband), formant shift, swept filters. New generator = one function in sfx.py.
