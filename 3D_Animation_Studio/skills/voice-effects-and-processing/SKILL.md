---
name: voice-effects-and-processing
description: Process voices and dialogue: cleanup and noise reduction, EQ/compression/de-essing, character voices (monster, giant, demon, robot, android, alien, ghost, elf, child), radio/walkie/telephone/helmet/megaphone, pitch and formant shifting, scratch TTS, lip-sync curves.
---
# Voice Effects & Processing

`studio voice in.wav --preset monster -o out.wav` · `studio voice --list` · `studio tts "Line" -o line.wav [--engine kokoro|piper|espeak-ng]`

## Presets (chains in studio/audio/voice.py PRESETS — add yours as data)
cleanup, broadcast · radio, walkie (squelch tail), telephone, helmet, megaphone · robot, android, alien · monster, giant, demon
(layered octave-down), ghost (reverse reverb), elf, child · cave_echo, whisper.
Building blocks: hp/lp/bp, eq, comp, limit, drive, crush, ring, pitch (rubberband, formant-preserving option), formant (independent formant shift), chorus, delay, reverb, reverse_reverb, sub (octave-down layer), vibrato, noise, squelch, denoise (spectral gate), deess.

## Dialogue workflow
1. Clean: `--preset cleanup` (or broadcast). 2. Character: second pass with a character preset, or put `fx` on the dialogue entry.
3. Place: audio.dialogue [{t, file, actor, fx}] → spatialised at the actor's head, music ducks under it.
4. Lip-sync: `studio lipsync <p>` (amplitude-driven jawOpen) → `studio build <p>`. Phoneme-accurate visemes: install Rhubarb Lip Sync (MIT) and map its mouth shapes to the asset's shape keys.
5. Multilingual: one dialogue entry per language file; render separate mixes by swapping the dialogue list (stems keep M&E separate: foley+sfx+ambience+music).

## TTS & consent
Kokoro (Apache-2.0, needs torch) > Piper (check each voice's licence) > espeak-ng (robotic, timing/scratch only). Never clone or imitate a real person's voice without documented consent; prefer actor recordings for finals.
