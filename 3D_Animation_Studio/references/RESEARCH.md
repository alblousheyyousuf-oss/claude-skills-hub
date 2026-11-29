# Research log (check here and `studio registry <q>` before searching again)

Date: 2026-11-28. Method: targeted web searches + direct testing in this container. Verdicts per tool are in tool-registry.json.

## Key findings
1. **Blender is pip-installable as `bpy` 5.3 (cp313)** → the whole studio runs headless with no GUI/GPU; Cycles CPU + Workbench verified, EEVEE needs EGL.
2. **Claude-skill ecosystem for Blender** is mostly MCP bridges to a GUI Blender (ahujasid/blender-mcp, kevinbadi/blender-skills, RobLe3 blender-animation plugin)
   and prompt-only skills. None provides a shot-based cinematic pipeline, event-synced audio or automated QC → built here; MCP bridges stay optional for live GUI work.
3. **Unreal**: Sequencer + Movie Render Queue are fully scriptable via editor Python; several community MCP servers exist (ChiR24/Unreal_mcp lists Sequencer tools; runreal/unreal-mcp; uemcp; unreal-engine-mcp); an engine-native MCP is reported for recent UE but unverified.
4. **WebXR testing without a headset**: Meta's IWER emulates Quest devices in-browser (MIT); combined with Playwright it enables automated immersive-session tests (needs `forceInstall` in headless Chromium).
5. **Mocap**: free BVH (CMU), Mixamo FBX, Bandai Namco dataset (NC); video→mocap via FreeMoCap (AGPL, GPU) or GVHMR/WHAM wrappers (SMPL licence) — integrated as BVH/FBX inputs, not installed.
6. **TTS licensing**: Kokoro Apache-2.0 (safe), Piper engine moved to GPL-3 (voices vary), XTTS-v2 weights non-commercial → rejected.
7. **Token tools**: rtk filters Bash output only (vendor claims 60–90 %, independent analyses lower); ccusage = visibility. The studio's own compact CLI + file state already removes most noise.

## Sources
- Blender as a Python module (5.3 docs): https://docs.blender.org/api/5.3/info_advanced_blender_as_bpy.html · PyPI bpy: https://pypi.org/project/bpy/
- Blender MCP: https://github.com/ahujasid/blender-mcp · kevinbadi/blender-skills: https://github.com/kevinbadi/blender-skills
- Snyk overview of Claude 3D skills: https://snyk.io/articles/top-claude-skills-3d-modeling-game-dev-shader-programming
- Unreal MCP: https://github.com/chir24/unreal_mcp · https://github.com/runreal/unreal-mcp · https://pypi.org/project/uemcp/ · https://pypi.org/project/unreal-engine-mcp/
- IWER: https://developers.meta.com/horizon/blog/immersive-web-emulation-runtime-iwer-webxr-meta-quest-developer/ · https://meta-quest.github.io/immersive-web-emulation-runtime/getting-started.html · https://npmjs.com/package/iwer
- FreeMoCap: https://www.cgchannel.com/2021/07/the-freemocap-project-markerless-mocap-for-under-100 · ComfyUI-MotionCapture (GVHMR): https://github.com/PozzettiAndrea/ComfyUI-MotionCapture · video2bvh: https://github.com/KevinLTT/video2bvh
- rtk analyses: https://blog.jetbrains.com/ai/2026/07/rtk-claude-code-token-savings/ · https://www.wearedevelopers.com/magazine/746-6-open-source-tools-to-reduce-your-token-usage
- TTS licences: https://www.promptquorum.com/power-local-llm/piper-vs-kokoro-tts · https://localaimaster.com/blog/xtts-coqui-commercial-license · Kokoro: https://github.com/hexgrad/kokoro
- three.js https://threejs.org · glTF-Transform https://gltf-transform.dev · Playwright https://playwright.dev · FFmpeg filters https://ffmpeg.org/ffmpeg-filters.html
- ITU-R BS.1770-4 loudness (implemented in studio/audio/dsp.py) · EBU R128.
Previously vendored hub sources (with licences) are listed in ../../CATALOG.md.
