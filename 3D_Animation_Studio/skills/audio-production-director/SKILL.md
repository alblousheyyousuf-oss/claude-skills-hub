---
name: audio-production-director
description: Plan and run the whole sound track for an animation or VR scene: sound design, foley, ambience, dialogue, voice effects, temp score, spatial mixing, loudness mastering and deliverables (stereo, binaural, 5.1, ambisonics), synchronized to animation events.
---
# Audio Production Director

Sound and picture are one pipeline: every animation/VFX event in build/events.json becomes sound automatically,
spatialised from the camera that is live at that frame (perspective changes on each cut).

## Run
1. Spec `audio` block (see $H/templates/SPEC.md): ambience, target_lufs, score or music, dialogue, manual cues.
2. Dialogue: record/supply WAVs (or `studio tts` for scratch) → `studio lipsync <p>` → rebuild if faces matter.
3. `studio audio <p> --modes stereo[,binaural,51,foa]` → audio/mix_*.wav, audio/stems/{dialogue,foley,sfx,ambience,music}.wav, cue_sheet.json.
4. `studio qc <p>` → loudness/true-peak/sync. `studio preview <p> --tier animatic` muxes the mix for review.

## Division of labour
| layer | skill |
|---|---|
| hard FX, impacts, magic, creatures, score elements | cinematic-sound-design |
| footsteps, cloth, handling, ambience beds, weather | foley-and-environmental-audio |
| dialogue cleanup, character/creature/radio voices, TTS, lip-sync | voice-effects-and-processing |
| binaural, 5.1, ambisonics, VR positional audio | spatial-audio-designer |
| event mapping, timing, beat-synced cuts, sync QC | audio-visual-synchronization |

## Mix architecture
Buses: dialogue / foley / sfx / ambience / music → reverb send (environment.acoustics) → bus compression → glue → loudness
normalisation (BS.1770 gated) → look-ahead limiter (-1 dBTP). Dialogue ducks music −9 dB and ambience −3 dB.
Targets: web/social −16 LUFS, streaming −14, broadcast EBU R128 −23, ATSC −24.

## Honesty
Procedural sounds are license-free and sync-perfect but stylised; for photoreal finals, swap/layer recorded libraries through
the same cue sheet (sources & licences: $H/references/audio-sources.md). TTS via espeak-ng is scratch only.
