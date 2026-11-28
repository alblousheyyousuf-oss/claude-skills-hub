# User guide — how to ask for things

You provide: a model (glb/gltf/fbx/obj/usd/blend/abc), a description, optionally references (images/video/mood words),
duration/resolution/fps/format. Claude inspects, plans, builds, reviews and renders; it asks only when a choice changes the film.
Put assets anywhere readable (e.g. `assets/`), or attach them in the session.

## Animation from your character
> "Here is `assets/knight.fbx`. 20 seconds: he walks out of a misty forest clearing, stops, draws attention to a sound on his left, kneels to inspect tracks, then stands and runs off camera right. Golden hour, warm film grade, 2.39 scope."

## Cinematic sequences
> "Using `hero.glb`, create a 45-second cinematic: the character walks through a ruined environment, discovers an ancient object, reacts to it, and encounters a threatening entity. Dramatic lighting, choreographed camera, environmental effects, realistic motion, cinematic pacing. Plan the shots, show me the storyboard and animatic before final render."
> "Cut this sequence to `music/theme.wav` — put the reveal on the big hit."
> "Two characters (`a.glb`, `b.glb`) — a 12-second sword fight: three exchanges, the last one disarms B, sparks on every clash, handheld energy."

## VFX & simulation
> "Add an explosion behind the tower at 8 s that knocks the hero back, with debris, smoke and a delayed boom."
> "Make the wall shatter when the giant hits it (Voronoi fracture), dust everywhere, camera shake."
> "Storm: rain, lightning every ~8 s with thunder, wind in the cape."
> "The relic should glow blue, light up his face, and surge when he lifts it."

## Sound
> "Design the full soundtrack: Foley for every step on gravel, cloth, the giant's footsteps heavier and delayed echoes, creature roar, dark drone with a braam on the reveal. Deliver stereo and binaural, −16 LUFS."
> "Process `voice/line1.wav` into a radio transmission / monster / robot voice and sync his mouth."
> "Make a 5.1 mix and an ambisonic version for a 360 player."

## VR
> "Turn this environment (`city_block.glb`) into a WebXR experience: walk around, grab the lanterns, touching the statue plays its animation, spatial rain ambience. Keep it Quest-friendly."
> "Make a VR version of the demo film where I can stand in the ruins and trigger the relic."
Note: without a headset here, Claude tests in an emulated Quest (IWER); you test on device (instructions in the webxr-production skill).

## Unreal
> "Export this sequence to Unreal 5 with cameras and animation so I can relight it with Lumen." (UE-side script untested here — report errors.)

## Useful commands you can run yourself
`studio state <p>` · `studio preview <p> --tier animatic` · `studio qc <p>` · `studio render <p> --tier final` (estimate) · `studio sfx --list` · `studio voice --list`
