# Catalog

## Own skills (`skills/`)
| Skill | What for |
|---|---|
| session-economy | cut cost/latency in long sessions (+ `session_cost.py`) |
| brief-lock | lock the creative core before building; options always keep it |
| honest-preview | previews that match the device; calibrate first |
| unity-quest-setup | Unity 6 LTS + Meta XR + dev mode + deploy, beginner troubleshooting |
| unity-vfx-lightshow | glowing organic GPU particle show on Quest (VFX Graph, bloom) |
| webxr-quest-art | three.js WebXR pages for Quest, hosting, record mode |
| openbrush-lua-plugins | Open Brush Lua API facts, looks, performance |
| headless-preview-capture | Playwright/ffmpeg previews, contact sheets |
| cowork-handoff | prompts for computer-use agents to do GUI work |
| procedural-3d-glb | drawings → GLB with numpy/trimesh |
| beginner-step-guide | step guides for beginners (Arabic RTL) |
| art-research-sprint | bounded research → decisions (incl. Oman notes) |
| unity-remote-build | file-triggered compile/build on the user's PC, no screen control |
| unity-arabic-text | Arabic text in Unity via pre-rendered PIL+raqm images |
| quest-alpha-release | auto-updating headsets through a Meta ALPHA channel |

## 3D Animation Studio (`3D_Animation_Studio/skills/`, bundle `studio`)
26 skills on top of the `studio` CLI: 3d-animation-director (entry), token-efficiency-manager, asset-intake-and-prep, cinematic-shot-planner,
character-animation, rigging-and-retargeting, procedural-animation, cinematic-camera, cinematic-lighting, vfx-director, vfx-and-simulation,
environment-animation, blender-production, animation-rendering, compositing-and-post-production, animation-quality-control,
audio-production-director, cinematic-sound-design, foley-and-environmental-audio, voice-effects-and-processing, spatial-audio-designer,
audio-visual-synchronization, vr-experience-designer, webxr-production, 3d-scene-optimization, unreal-cinematics.
Evaluated tools and verdicts: `3D_Animation_Studio/references/tool-registry.json`.

## Contemporary Art Studio (`Contemporary_Art_Studio/`, bundles `art`, `art-extra`)
16 own skills for fine-art ideation: art-idea-director (entry + shared library), seed-excavation, object-art-strategies (+ art_dice.py),
concept-development, material-thinking, precedent-and-cliche-check, theory-lenses, art-movement-lens (56-movement library), installation-and-site,
performance-and-time, gulf-arab-art-context, studio-crit, titles-and-wall-text, art-proposal, concept-mockup, idea-bank (+ idea_bank.py).
26 vendored (MIT / CC0 / CC BY-NC-SA): lateral-thinking toolkit, generative-thinking, art-critique (Carroll), paks art methods, artist statement,
exhibition planning, fine-artist/curator judgment, Valeria curatorial skills. Classified catalog: `Contemporary_Art_Studio/CATALOG.md`.

## Room Decor Studio (`Room_Decor_Studio/`, bundle `room`)
6 own skills, empty room to decorated 3D/VR room: room-makeover (entry, stage gates, shared `roomkit` CLI and scene schema),
room-capture (measure from photos or a plan, with stated uncertainty), decor-research (real references, weighted selection, adaptation level),
furniture-layout (placement + clearance/circulation/lighting audit), room-3d-vr (GLB + WebXR viewer, emulated Quest 3 test),
decor-execution-pack (setting-out, lighting plan, elevations, BOQ). Knowledge adapted with attribution (MIT): gitkvash/home-design-toolkit,
pepuscz/planhaus; three.js (MIT) reused. Worked example: `Room_Decor_Studio/examples/majlis-muscat/`. Sources: `Room_Decor_Studio/SOURCES.md`.

## Vendored (copied with licence, see each `SOURCE.md`)
| Source | Licence | Skills | Why |
|---|---|---|---|
| gomesgustavoo/vr-dev-skills | MIT | 4 | Quest: headless APK build/deploy, sim loop, Horizon OS MCP, Blender CLI VR assets |
| CoplayDev/unity-mcp | MIT | 3 | drive the Unity Editor from Claude via MCP; Blender→Unity handoff |
| EL4CTEO/blender-skills | MIT | 28 | professional Blender 5.3 workflows |
| arjun988/blender-skills | MIT | 94 | Blender specialists incl. art-direction styles (some niche) |
| scenario-labs/skills (subset) | MIT | 97 | Unity/Godot/Unreal/Roblox expert skills, Blender DCC, AI 3D (Rodin, Sparc3D, Meshy — need a Scenario account) |
| kanaworksai-hue/effekseer-vfx-skill | MIT | 2 | VFX as code + **vfx-review** (score renders against a rubric) |
| laurentvv/godot-skill-quality | MIT | 5 | Godot 4 lighting/post/perf (if we pick Godot) |
| viettranx/3dviz-pro-max | MIT | 1 | expressive three.js/Blender scenes |
| egorfedorov/claude-context-optimizer | MIT | 6 | token check, fresh-start handoff, doc digest, sharpen prompt |
| anthropics/skills (subset) | Apache-2.0 | 9 | algorithmic art, canvas design, webapp testing, MCP builder, skill-creator… |
| KINGSTAR-OMEGA/claude-token-optimizer | MIT | 3 | **optional, review first**: "always-on" rules that conflict with normal tool use |

## Link only (tools, no licence, or too large)
| Link | Why not copied | Use |
|---|---|---|
| https://github.com/IvanMurzak/Unity-MCP | 700 MB tool | alternative Unity MCP + CLI |
| https://github.com/ahujasid/mcp-for-blender | tool (MIT) | Claude controls Blender (needs local install) |
| https://github.com/meta-quest/Unity-MCP-Extensions | licence unclear | Meta XR tools for Unity MCP |
| https://github.com/Kulaxyz/token-diet | no licence | read for ideas only |
| https://github.com/multica-ai/andrej-karpathy-skills | no licence | CLAUDE.md behaviour ideas |
| https://github.com/Donchitos/Claude-Code-Game-Studios | very large | game-dev agent studio |
| https://github.com/shi3z/sparkjs-skill | no licence | Gaussian splats in the browser |
| https://github.com/mordor-forge/trident-mcp | tool | Tripo text/image → 3D |
| https://github.com/ComposioHQ/awesome-claude-skills · https://github.com/VoltAgent/awesome-agent-skills · https://github.com/hesreallyhim/awesome-claude-code | lists | discover more |
