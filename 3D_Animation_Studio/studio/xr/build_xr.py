"""Cinematic scene -> self-contained WebXR app (projects/<p>/xr/app): GLB + manifest + audio + vendored three.js.

Budgets follow Meta Quest guidance for WebXR (conservative): <= ~750k triangles, <= ~150 draw calls, textures <= 2048,
GLB <= 40 MB. Headless test: Chromium + IWER (Meta's WebXR emulator) enters an emulated Quest 3 session.
"""
from __future__ import annotations

import http.server
import json
import re
import shutil
import socketserver
import subprocess
import sys
import threading
from pathlib import Path

from ..core import STUDIO_HOME, jdump, jload, run_blender

XR = STUDIO_HOME / "studio" / "xr"
NM = XR / "node_modules"
BUDGET = {"tris": 750_000, "draw_calls": 150, "glb_mb": 40}
THREE_ENTRY = ["loaders/GLTFLoader.js", "libs/meshopt_decoder.module.js", "webxr/VRButton.js", "webxr/XRControllerModelFactory.js"]


def ensure_node():
    if not (NM / "three").exists():
        subprocess.run(["npm", "install", "--no-audit", "--no-fund", "--loglevel=error"], cwd=XR, check=True)


def copy_three(dst: Path):
    src = NM / "three"
    (dst / "build").mkdir(parents=True, exist_ok=True)
    for f in ("three.module.js", "three.core.js"):
        if (src / "build" / f).exists():
            shutil.copy(src / "build" / f, dst / "build" / f)
    todo, seen = list(THREE_ENTRY), set()
    jsm = src / "examples" / "jsm"
    while todo:
        rel = todo.pop()
        if rel in seen:
            continue
        seen.add(rel)
        p = jsm / rel
        out = dst / "examples" / "jsm" / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(p, out)
        for m in re.findall(r"""from\s+['"](\.{1,2}/[^'"]+)['"]""", p.read_text()):
            todo.append(_norm((Path(rel).parent / m).as_posix()))
    return len(seen)


def _norm(path):
    parts = []
    for part in path.split("/"):
        if part == "..":
            parts.pop()
        elif part not in (".", ""):
            parts.append(part)
    return "/".join(parts)


def make_audio(app: Path, man: dict):
    sys.path.insert(0, str(STUDIO_HOME / "studio" / "audio"))
    import dsp
    import sfx
    names = {a["sound"] for a in man.get("audio", [])} | {i.get("sound") for i in man.get("interactions", []) if i.get("sound")}
    if man.get("lightning"):
        names.add("thunder")
    (app / "audio").mkdir(exist_ok=True)
    made = []
    for n in sorted(x for x in names if x):
        gen = {"rain": "rain", "wind": "wind", "room": "room_tone", "fire": "fire_loop"}.get(n, n)
        if gen not in sfx.GEN:
            continue
        loop = gen in ("rain", "wind", "room_tone", "fire_loop", "magic_hum", "drone")
        x = sfx.GEN[gen](dur=20.0, seed=3) if loop else sfx.GEN[gen](seed=3)
        if loop:  # crossfade the tail into the head for a seamless loop
            k = dsp.secs(1.0)
            x[:k] = x[:k] * dsp.np.linspace(0, 1, k) + x[-k:] * dsp.np.linspace(1, 0, k)
            x = x[:-k]
        wav = app / "audio" / f"{n}.wav"
        dsp.save(wav, x)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libvorbis", "-q:a", "5", str(wav.with_suffix(".ogg"))], check=True)
        wav.unlink()
        made.append(n)
    return made


def serve(root: Path):
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(s, *a, **k):
            super().__init__(*a, directory=str(root), **k)
        def log_message(s, *a):
            pass
    httpd = socketserver.TCPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def headless_test(app: Path):
    httpd = serve(app)
    port = httpd.server_address[1]
    script = XR / "xr_test.mjs"
    try:
        p = subprocess.run(["node", str(script), f"http://127.0.0.1:{port}/index.html", str(app / "test_screenshot.png")],
                           capture_output=True, text=True, timeout=240, cwd=str(XR))
        out = p.stdout.strip().splitlines()
        return json.loads(out[-1]) if out else {"error": p.stderr[-400:]}
    except Exception as e:
        return {"error": str(e)}
    finally:
        httpd.shutdown()


def build(p, test=False, optimize=True):
    ensure_node()
    app = p.d("xr/app")
    raw = p.d("xr") / "scene_raw.glb"
    man_path = app / "xr_manifest.json"
    job = p.d("logs") / "xr.job.json"
    res = p.d("logs") / "xr.result.json"
    jdump({"blend": str(p.blend), "spec": str(p.spec), "events": str(p.events), "out_glb": str(raw), "manifest": str(man_path), "result": str(res)}, job)
    r = run_blender("export_xr.py", [str(job)], p.d("logs") / "xr_export.log", result=res)
    glb = app / "scene.glb"
    if optimize:
        cmd = [str(NM / ".bin" / "gltf-transform"), "optimize", str(raw), str(glb), "--compress", "meshopt", "--texture-compress", "webp",
               "--texture-size", "2048", "--simplify", "false", "--join", "false", "--instance", "false", "--flatten", "false", "--palette", "false"]
        q = subprocess.run(cmd, capture_output=True, text=True)
        if q.returncode:
            shutil.copy(raw, glb)
            r.setdefault("issues", []).append("gltf-transform optimize failed; shipped unoptimized GLB: " + q.stderr[-200:])
    else:
        shutil.copy(raw, glb)
    for f in ("index.html", "app.js"):
        shutil.copy(XR / "template" / f, app / f)
    n = copy_three(app / "vendor" / "three")
    (app / "vendor" / "iwer").mkdir(parents=True, exist_ok=True)
    shutil.copy(NM / "iwer" / "build" / "iwer.module.js", app / "vendor" / "iwer" / "iwer.module.js")
    man = jload(man_path)
    sounds = make_audio(app, man)
    mb = glb.stat().st_size / 1e6
    issues = list(r.get("issues", []))
    if r["tris"] > BUDGET["tris"]:
        issues.append(f"{r['tris']:,} triangles > {BUDGET['tris']:,} Quest budget: decimate set dressing / LODs")
    if r["draw_calls"] > BUDGET["draw_calls"]:
        issues.append(f"~{r['draw_calls']} draw calls > {BUDGET['draw_calls']}: merge more static meshes / atlas materials")
    if mb > BUDGET["glb_mb"]:
        issues.append(f"GLB {mb:.1f} MB > {BUDGET['glb_mb']} MB: KTX2 textures, lower texture size")
    out = {"app": str(app / "index.html"), "glb_mb": round(mb, 2), "raw_mb": round(raw.stat().st_size / 1e6, 2), "tris": r["tris"],
           "draw_calls": r["draw_calls"], "three_modules": n, "sounds": sounds, "removed": r["removed"], "merged": r["merged"],
           "budget": "OK" if not issues else "OVER", "issues": issues}
    if test:
        out["test"] = headless_test(app)
    return out
