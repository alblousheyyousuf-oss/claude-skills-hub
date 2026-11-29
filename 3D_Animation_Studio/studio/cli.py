"""`studio` — one CLI for the whole production pipeline. Output is deliberately short (token budget);
details live in project files (build/, qc/, logs/, state.json). Run `studio <cmd> -h` for options.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import core
from .core import CACHE, STUDIO_HOME, Project, jdump, jload, run_blender, say, sha256_file, sha_obj

sys.path.insert(0, str(STUDIO_HOME / "studio" / "audio"))


# ------------------------------------------------------------------ helpers
def job(p: Project, name: str, **kw):
    path = p.d("logs") / f"{name}.job.json"
    kw.setdefault("result", str(p.d("logs") / f"{name}.result.json"))
    jdump(kw, path)
    return path, Path(kw["result"])


def stage_fresh(p: Project, stage: str, inputs: dict) -> bool:
    st = p.state()
    return st.get("stages", {}).get(stage, {}).get("hash") == sha_obj(inputs)


def fmt_issues(issues, n=8):
    out = []
    for i in issues[:n]:
        s = f"  {i['level']:4s} {i.get('shot') or '':4s} {i['msg']}"
        if i.get("fix"):
            s += f"  -> {i['fix']}"
        out.append(s)
    if len(issues) > n:
        out.append(f"  ... {len(issues) - n} more in the report file")
    return "\n".join(out)


# ------------------------------------------------------------------ commands
def cmd_doctor(a):
    rows = []
    def chk(name, ok, note=""):
        rows.append((name, "ok" if ok else "MISSING", note))
    try:
        import importlib.util
        bpy_ok = importlib.util.find_spec("bpy") is not None
    except Exception:
        bpy_ok = False
    chk("blender (bpy module or binary)", bpy_ok or core.have("blender") or bool(os.environ.get("BLENDER")), "pip install bpy==5.3.0 (py3.13) or set BLENDER")
    for mod, note in (("numpy", ""), ("scipy", ""), ("soundfile", "audio I/O"), ("PIL", "contact sheets")):
        try:
            __import__(mod)
            chk(mod, True)
        except Exception:
            chk(mod, False, note)
    for tool, note in (("ffmpeg", "encode/mux/loudness"), ("rubberband", "pitch/formant (optional)"), ("sox", "optional"),
                       ("node", "WebXR tooling"), ("espeak-ng", "scratch TTS (optional)"), ("rhubarb", "phoneme lip-sync (optional)")):
        chk(tool, core.have(tool), note)
    gpu = core.have("nvidia-smi")
    chk("GPU (CUDA/OptiX)", gpu, "CPU Cycles only: use preview tiers, budget final renders")
    for n, s, note in rows:
        say(f"{s:8s} {n:34s} {note if s != 'ok' else ''}")
    jdump({"rows": rows, "checked": time.strftime("%F %T")}, CACHE / "doctor.json")


def cmd_new(a):
    p = Project(a.name)
    if p.exists() and any(p.root.iterdir()):
        raise SystemExit(f"{p.root} exists (not overwriting)")
    p.root.mkdir(parents=True, exist_ok=True)
    tpl = json.loads((STUDIO_HOME / "templates" / "sequence.template.json").read_text())
    if a.asset:
        tpl["actors"][0]["asset"] = str(Path(a.asset).resolve())
    if a.title:
        tpl["meta"]["title"] = a.title
    p.spec.write_text(json.dumps(tpl, indent=1))
    (p.root / "BRIEF.md").write_text(f"# {a.title or a.name}\n\n{a.brief or '(paste the creative brief here)'}\n")
    st = p.state()
    st["created"] = time.strftime("%F %T")
    p.save_state(st)
    say(f"created {p.root}\nnext: inspect assets, then edit sequence.json (see templates/SPEC.md), then `studio run {a.name}`")


def cmd_inspect(a):
    asset = Path(a.asset).resolve()
    cache = core.asset_cache_path(asset)
    if cache.exists() and not a.force:
        rep = jload(cache)
        src = "cache"
    else:
        cache.parent.mkdir(parents=True, exist_ok=True)
        log = CACHE / "inspect" / "last.log"
        jp = CACHE / "inspect" / "job.json"
        jdump({"asset": str(asset), "result": str(cache)}, jp)
        rep = run_blender("inspect_asset.py", [str(jp)], log, result=cache)
        src = "fresh"
    if a.project:
        p = Project(a.project)
        shutil.copy(cache, p.d("build") / f"inspect_{asset.stem}.json")
    if a.json:
        print(json.dumps(rep, indent=1))
        return
    say(f"{asset.name} [{src}] {rep['format']} {rep['size_mb']} MB  verdict: {rep['verdict']}")
    say(f"  objects {rep['objects']}  tris {rep['tris_total']:,}  materials {rep['materials']}  textures {len(rep['textures'])}  dims {rep['bbox']['dims']}")
    for ar in rep.get("armatures", []):
        say(f"  rig '{ar['name']}': {ar['bones']} bones, humanoid {ar['humanoid_mapped']}/21, rest {ar['rest']}, forward {ar['forward']}, skinned {len(ar['skinned_meshes'])}"
            + (f", missing {ar['missing']}" if ar['missing'] else "") + (f", chains {ar['extra_chains'][:4]}" if ar['extra_chains'] else ""))
    shapes = sorted({k for m in rep["meshes"] for k in m["shape_keys"]})
    if shapes:
        say(f"  shape keys ({len(shapes)}): {shapes[:10]}{' ...' if len(shapes) > 10 else ''}")
    if rep["actions"]:
        say(f"  actions: {[x['name'] for x in rep['actions']][:8]}")
    for i in rep["issues"][:6]:
        say(f"  ! {i}")
    say(f"  -> {rep['recommendation']}")
    say(f"  full report: {cache}")


def cmd_rig(a):
    src = Path(a.asset).resolve()
    out = Path(a.out).resolve() if a.out else src.with_name(src.stem + "_rigged.glb")
    jp = CACHE / "rig_job.json"
    res = CACHE / "rig_result.json"
    jdump({"asset": str(src), "out": str(out), "result": str(res)}, jp)
    r = run_blender("rigging.py", [str(jp)], CACHE / "rig.log", result=res)
    say(f"rigged -> {r['out']}  (height {r['height']} m, {r['pose']}-pose, weights: {r['weights']})")
    say(f"next: studio inspect {r['out']}  then use it as actors[].asset; check deformation with a storyboard")


def cmd_build(a):
    p = Project(a.project)
    spec = p.load_spec()
    inputs = {"spec": spec, "code": sha_obj([sha256_file(f) for f in sorted(core.BL_SCRIPTS.glob("*.py"))])}
    if not a.force and stage_fresh(p, "build", inputs) and p.blend.exists():
        say("build: up to date (use --force)")
        return
    lip = p.root / "build" / "lipsync.json"
    jp, res = job(p, "build", spec=str(p.spec), out_blend=str(p.blend), events=str(p.events), cache=str(CACHE), quality=a.quality,
                  lipsync=str(lip))
    r = run_blender("build_scene.py", [str(jp)], p.d("logs") / "build.log", result=res)
    p.mark("build", hash=sha_obj(inputs), frames=r["frames"], shots=r["shots"])
    ev = ", ".join(f"{k}:{v}" for k, v in sorted(r["events"].items()))
    say(f"built {r['frames']} frames @ {r['fps']} fps, {r['shots']} shots, actors {r['actors']}, {r['objects']} objects")
    say(f"events: {ev}")
    for w in r["warnings"]:
        say(f"  ! {w}")


def cmd_qc(a):
    p = Project(a.project)
    spec = p.load_spec()
    out = {}
    verdicts = []
    if p.blend.exists():
        jp, res = job(p, "qc_scene", blend=str(p.blend), events=str(p.events), spec=str(p.spec), samples_per_shot=a.samples)
        r = run_blender("qc_scene.py", [str(jp)], p.d("logs") / "qc_scene.log", result=res)
        out["scene"] = r
        verdicts.append(r["verdict"])
        say(f"scene QC: {r['verdict']}")
        if r["issues"]:
            say(fmt_issues(r["issues"]))
    ev = jload(p.events)
    from .qc import image_qc
    for tier in (a.tiers or ["animatic", "draft", "final"]):
        d = p.root / "renders" / tier
        if d.exists() and any(d.glob("f*.png")):
            r = image_qc.analyse(d, ev, ev["fps"] if ev else 24)
            out[f"image_{tier}"] = r
            verdicts.append(r["verdict"])
            say(f"image QC [{tier}]: {r['verdict']}  frames {r['frames']} mean luma {r['mean_luma']} cuts {r['cuts']}")
            for i in r["issues"][:6]:
                say(f"  {i['level']} {i['msg']} {i['frames'][:4]}")
    mix = p.root / "audio" / "mix_stereo.wav"
    if mix.exists():
        import analysis
        import dsp
        x = dsp.load(mix)
        r = {"lufs": round(dsp.lufs(x), 1), "true_peak": round(dsp.true_peak_db(x), 1)}
        tgt = spec.get("audio", {}).get("target_lufs", -16)
        iss = []
        if abs(r["lufs"] - tgt) > 1.0:
            iss.append({"level": "WARN", "msg": f"loudness {r['lufs']} LUFS vs target {tgt}"})
        if r["true_peak"] > -0.9:
            iss.append({"level": "WARN", "msg": f"true peak {r['true_peak']} dBTP > -1"})
        stem = p.root / "audio" / "stems" / "foley.wav"
        if stem.exists() and ev:
            r["sync"] = analysis.sync_check(stem, ev["events"], ev["fps"])
            s = r["sync"]
            if s.get("checked") and s["within_tol"] < 0.8 * s["checked"]:
                iss.append({"level": "WARN", "msg": f"foley sync: only {s['within_tol']}/{s['checked']} events within 1 frame"})
        r["verdict"] = "WARN" if iss else "PASS"
        r["issues"] = iss
        out["audio"] = r
        verdicts.append(r["verdict"])
        say(f"audio QC: {r['verdict']}  {r['lufs']} LUFS, TP {r['true_peak']} dBTP, sync {r.get('sync')}")
        for i in iss:
            say(f"  {i['level']} {i['msg']}")
    v = "FAIL" if "FAIL" in verdicts else ("WARN" if "WARN" in verdicts else "PASS")
    out["verdict"] = v
    jdump(out, p.d("qc") / "qc.json")
    lines = [f"# QC {p.name} — {v}", ""]
    for k, r in out.items():
        if isinstance(r, dict) and "issues" in r:
            lines.append(f"## {k}: {r['verdict']}")
            lines += [f"- {i['level']} {i.get('shot') or ''} {i['msg']}" + (f" → {i['fix']}" if i.get("fix") else "") for i in r["issues"]]
    (p.d("qc") / "QC.md").write_text("\n".join(lines) + "\n")
    p.mark("qc", verdict=v)
    say(f"overall: {v}  (report: {p.root / 'qc' / 'QC.md'})")


def cmd_preview(a):
    p = Project(a.project)
    tier = a.tier
    out = p.root / "renders" / tier
    if a.clean and out.exists():
        shutil.rmtree(out)
    frames = [int(x) for x in a.frames.split(",")] if a.frames else None
    jp, res = job(p, f"render_{tier}", blend=str(p.blend), tier=tier, out=str(out), frames=frames, every=a.every, max_seconds=a.max_seconds)
    r = run_blender("render.py", [str(jp)], p.d("logs") / f"render_{tier}.log", result=res, timeout=36000)
    from .qc.contact import sheet
    pngs = sorted(out.glob("f*.png"))
    sheet_path = p.root / "renders" / f"{tier}_sheet.jpg"
    if pngs:
        step = max(1, len(pngs) // 18)
        sheet(pngs[::step][:18], sheet_path)
    msg = f"{tier}: {r['frames_rendered']} rendered, {r['skipped_existing']} reused, {r['sec_per_frame']} s/frame @ {r['resolution']} ({r['engine']})"
    if tier in ("animatic", "draft", "final") and r["complete"]:
        ev = jload(p.events)
        mp4 = p.root / "renders" / f"{tier}.mp4"
        audio = p.root / "audio" / "mix_stereo.wav"
        from .post import grade
        grade.finish(out / "f%05d.png", ev["fps"], mp4, audio=audio if audio.exists() else None, fade_in=0, fade_out=0, crf=23)
        msg += f"\nvideo: {mp4}"
    p.mark(f"preview_{tier}", sec_per_frame=r["sec_per_frame"], resolution=r["resolution"])
    say(msg + f"\nsheet: {sheet_path}  (look at this ONE image, not the frames)")


def cmd_render(a):
    p = Project(a.project)
    ev = jload(p.events)
    st = p.state()
    look = st.get("stages", {}).get("preview_look", {})
    if a.estimate or not a.yes:
        spf = look.get("sec_per_frame")
        if spf:
            lr = look.get("resolution", [640, 268])
            spec = p.load_spec()
            rx, ry = spec["meta"].get("resolution", [1920, 1080])
            scale = {"draft": 960 / rx, "final": 1.0}[a.tier]
            px = (rx * scale) * (rx * scale * lr[1] / lr[0]) / (lr[0] * lr[1])
            smp = (a.samples or {"draft": 24, "final": 128}[a.tier]) / 16
            est = spf * px * smp ** 0.8 * ev["frames"]
            say(f"estimate {a.tier}: ~{est / 3600:.1f} h CPU ({spf} s/frame at look tier x {px:.1f} pixels x {smp:.1f} samples, adaptive)")
        else:
            say("no look-tier timing yet: run `studio preview <p> --tier look --frames ...` first for an estimate")
        if not a.yes:
            say("re-run with --yes to start (resumable: existing frames are skipped)")
            return
    out = p.root / "renders" / a.tier
    jp, res = job(p, f"render_{a.tier}", blend=str(p.blend), tier=a.tier, out=str(out), samples=a.samples or None,
                  max_seconds=a.max_seconds, gpu=a.gpu)
    if a.samples is None:
        d = jload(jp)
        d.pop("samples", None)
        jdump(d, jp)
    r = run_blender("render.py", [str(jp)], p.d("logs") / f"render_{a.tier}.log", result=res, timeout=10 ** 6)
    p.mark(f"render_{a.tier}", complete=r["complete"], sec_per_frame=r["sec_per_frame"])
    say(f"{a.tier}: {r['frames_rendered']} new, {r['skipped_existing']} existing, complete={r['complete']}, {r['sec_per_frame']} s/frame")
    if not r["complete"]:
        say("incomplete (time budget): re-run the same command to resume")


def cmd_audio(a):
    p = Project(a.project)
    spec = p.load_spec()
    import mixer
    modes = tuple(a.modes.split(","))
    r = mixer.mix(p.events, spec, p.d("audio"), modes, a.lufs, root=p.root)
    p.mark("audio", **{k: v for k, v in r.items() if isinstance(v, dict)})
    say(f"audio: {r['cues']} cues placed -> {p.root / 'audio'}")
    for k, v in r.items():
        if isinstance(v, dict):
            say(f"  {k}: {v['lufs']} LUFS, TP {v['true_peak_db']} dBTP")


def cmd_finish(a):
    p = Project(a.project)
    spec = p.load_spec()
    ev = jload(p.events)
    look = spec.get("look", {})
    frames = p.root / "renders" / a.tier
    if not any(frames.glob("f*.png")):
        raise SystemExit(f"no frames in {frames}: render first")
    audio = p.root / "audio" / "mix_stereo.wav"
    out = p.d("deliver") / f"{p.name}_{a.tier}.mp4"
    from .post import grade
    grade.finish(frames / "f%05d.png", ev["fps"], out, look=look.get("grade"), lut_dir=p.d("deliver") / "luts",
                 audio=audio if audio.exists() else None, letterbox_to=(16 / 9) if look.get("letterbox") and a.pad else None,
                 grain=look.get("grain", 0.0) if a.tier != "animatic" else 0, vignette=look.get("vignette", 0.0), bloom=look.get("bloom", 0.0),
                 duration=ev["duration"], title=spec["meta"].get("title") if a.title else None, crf=a.crf, log=p.d("logs") / "finish.log")
    mb = out.stat().st_size / 1e6
    p.mark(f"finish_{a.tier}", file=str(out))
    say(f"delivered {out} ({mb:.1f} MB)")


def cmd_sfx(a):
    import dsp
    import sfx
    if a.list:
        say(" ".join(sorted(sfx.GEN)))
        return
    kw = {}
    for kv in a.param or []:
        k, v = kv.split("=", 1)
        try:
            v = json.loads(v)
        except Exception:
            pass
        kw[k] = v
    x = sfx.GEN[a.gen](seed=a.seed, **kw)
    if a.fx:
        import voice
        x = voice.process(x, a.fx)
    dsp.save(a.out, x)
    say(f"{a.out}: {len(x) / dsp.SR:.2f}s peak {dsp.db(abs(x).max()):.1f} dBFS")


def cmd_voice(a):
    import dsp
    import voice
    if a.list:
        say(" ".join(voice.PRESETS))
        return
    x = dsp.load(a.input, mono=True)
    y = voice.process(x, a.preset)
    dsp.save(a.out, y)
    say(f"{a.out}: preset {a.preset}, {len(y) / dsp.SR:.2f}s")


def cmd_tts(a):
    import voice
    r = voice.tts(a.text, a.out, a.voice, a.engine)
    say(f"{r['file']} via {r['engine']}")


def cmd_lipsync(a):
    p = Project(a.project)
    spec = p.load_spec()
    import dsp
    import voice
    ev = jload(p.events) or {"fps": spec["meta"].get("fps", 24)}
    out = {}
    for dl in spec.get("audio", {}).get("dialogue", []):
        if dl.get("actor") and dl.get("file"):
            f = Path(dl["file"]) if Path(dl["file"]).is_absolute() else p.root / dl["file"]
            x = dsp.load(f, mono=True)
            out.setdefault(dl["actor"], []).extend(voice.lipsync(x, ev["fps"], dl["t"]))
    jdump(out, p.d("build") / "lipsync.json")
    say(f"lipsync curves for {list(out)} -> build/lipsync.json (rebuild to apply)")


def cmd_beats(a):
    import analysis
    import dsp
    bpm, beats = analysis.tempo_beats(dsp.load(a.audio))
    say(f"{bpm} BPM; first beats {beats[:8]} ({len(beats)} total)")


def cmd_xr(a):
    p = Project(a.project)
    from .xr import build_xr
    r = build_xr.build(p, test=a.test, optimize=not a.no_opt)
    p.mark("xr", **{k: v for k, v in r.items() if k != "issues"})
    say(f"xr: {r['app']}  glb {r['glb_mb']} MB, tris {r['tris']:,}, draw calls ~{r['draw_calls']}, budget {r['budget']}")
    for i in r.get("issues", []):
        say(f"  ! {i}")
    if a.test:
        say(f"headless test: {r.get('test')}")


def cmd_export_ue(a):
    p = Project(a.project)
    jp, res = job(p, "export_ue", blend=str(p.blend), events=str(p.events), out_dir=str(p.d("ue_export")))
    r = run_blender("export_ue.py", [str(jp)], p.d("logs") / "export_ue.log", result=res)
    say(f"UE export: {len(r['files'])} FBX, {r['shots']} shots -> {r['out']}")
    say(f"in Unreal (Python plugin on): py \"{STUDIO_HOME / 'unreal' / 'ue_build_sequence.py'}\" \"{r['out']}/ue_shots.json\" /Game/Studio/{p.name}")
    say("note: the UE-side script has not been executed in this environment (no Unreal); report errors back")


def cmd_state(a):
    p = Project(a.project)
    st = p.state()
    say(f"{p.name}: stage={st.get('stage')} updated={st.get('updated')}")
    for k, v in st.get("stages", {}).items():
        short = {x: y for x, y in v.items() if x not in ("hash",)}
        say(f"  {k}: {json.dumps(short)[:150]}")
    for t in st.get("tasks", [])[-8:]:
        say(f"  [{'x' if t.get('done') else ' '}] {t['text']}")


def cmd_task(a):
    p = Project(a.project)
    st = p.state()
    if a.done is not None:
        st["tasks"][a.done]["done"] = True
    elif a.text:
        st.setdefault("tasks", []).append({"text": a.text, "done": False, "at": time.strftime("%F %T")})
    p.save_state(st)
    for i, t in enumerate(st.get("tasks", [])):
        say(f"{i:2d} [{'x' if t.get('done') else ' '}] {t['text']}")


def cmd_decide(a):
    p = Project(a.project)
    st = p.state()
    st.setdefault("decisions", []).append({"at": time.strftime("%F %T"), "text": a.text})
    p.save_state(st)
    say(f"decision #{len(st['decisions'])} recorded")


def cmd_handoff(a):
    p = Project(a.project)
    st = p.state()
    spec = p.load_spec()
    qc = jload(p.root / "qc" / "qc.json", {})
    lines = [f"# HANDOFF {p.name} ({time.strftime('%F %T')})", "",
             f"Brief: {(p.root / 'BRIEF.md').read_text()[:600] if (p.root / 'BRIEF.md').exists() else spec['meta'].get('logline', '')}", "",
             f"Stage: {st.get('stage')}  | shots {len(spec.get('shots', []))} | duration {spec['meta'].get('duration')} s", "",
             "## Decisions"] + [f"- {d['text']}" for d in st.get("decisions", [])] + ["", "## Open tasks"] + \
            [f"- {t['text']}" for t in st.get("tasks", []) if not t.get("done")] + ["", f"## Last QC: {qc.get('verdict', 'n/a')}"]
    for k, r in qc.items():
        if isinstance(r, dict):
            lines += [f"- {k}: {i['level']} {i['msg']}" for i in r.get("issues", [])[:5]]
    lines += ["", "## Resume", f"studio state {p.name}   # then continue with the next stage in pipelines/PIPELINE.md"]
    (p.root / "HANDOFF.md").write_text("\n".join(lines) + "\n")
    say(f"wrote {p.root / 'HANDOFF.md'} ({len(lines)} lines) — start a fresh session with it to drop context cost")


STAGES = ["build", "qc", "storyboard", "audio", "animatic", "finish_animatic"]


def cmd_run(a):
    """Cheap end-to-end pass: build -> scene QC -> storyboard -> audio -> animatic (+mux) -> QC. Stops on FAIL."""
    p = Project(a.project)
    stop = STAGES.index(a.to) if a.to else len(STAGES) - 1
    ns = argparse.Namespace
    for i, s in enumerate(STAGES[: stop + 1]):
        say(f"== {s}")
        if s == "build":
            cmd_build(ns(project=a.project, force=a.force, quality="preview"))
        elif s == "qc":
            cmd_qc(ns(project=a.project, samples=5, tiers=["none"]))
            if p.state().get("stages", {}).get("qc", {}).get("verdict") == "FAIL" and not a.force:
                say("stopping: fix FAIL items (edit sequence.json) and re-run")
                return
        elif s == "storyboard":
            cmd_preview(ns(project=a.project, tier="storyboard", frames=None, every=1, max_seconds=None, clean=True))
        elif s == "audio":
            cmd_audio(ns(project=a.project, modes="stereo", lufs=None))
        elif s == "animatic":
            cmd_preview(ns(project=a.project, tier="animatic", frames=None, every=1, max_seconds=None, clean=a.force))
        elif s == "finish_animatic":
            cmd_qc(ns(project=a.project, samples=5, tiers=["animatic"]))


def cmd_home(a):
    say(str(STUDIO_HOME))


def cmd_registry(a):
    reg = jload(STUDIO_HOME / "references" / "tool-registry.json", {"tools": []})
    q = (a.query or "").lower()
    for t in reg["tools"]:
        line = f"{t['status']:9s} {t['name']:32s} {t.get('use', '')}"
        if not q or q in json.dumps(t).lower():
            say(line[:160])


def main(argv=None):
    ap = argparse.ArgumentParser(prog="studio", description=__doc__)
    ap.add_argument("-v", "--verbose", action="store_true")
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("doctor"); s.set_defaults(f=cmd_doctor)
    s = sp.add_parser("new"); s.add_argument("name"); s.add_argument("--asset"); s.add_argument("--title"); s.add_argument("--brief"); s.set_defaults(f=cmd_new)
    s = sp.add_parser("inspect"); s.add_argument("asset"); s.add_argument("--project"); s.add_argument("--json", action="store_true"); s.add_argument("--force", action="store_true"); s.set_defaults(f=cmd_inspect)
    s = sp.add_parser("rig"); s.add_argument("asset"); s.add_argument("-o", "--out"); s.set_defaults(f=cmd_rig)
    s = sp.add_parser("build"); s.add_argument("project"); s.add_argument("--force", action="store_true"); s.add_argument("--quality", default="preview"); s.set_defaults(f=cmd_build)
    s = sp.add_parser("qc"); s.add_argument("project"); s.add_argument("--samples", type=int, default=5); s.add_argument("--tiers", nargs="*"); s.set_defaults(f=cmd_qc)
    s = sp.add_parser("preview"); s.add_argument("project"); s.add_argument("--tier", default="storyboard", choices=["storyboard", "animatic", "look", "draft"]); s.add_argument("--frames"); s.add_argument("--every", type=int, default=1); s.add_argument("--max-seconds", type=int); s.add_argument("--clean", action="store_true"); s.set_defaults(f=cmd_preview)
    s = sp.add_parser("render"); s.add_argument("project"); s.add_argument("--tier", default="draft", choices=["draft", "final"]); s.add_argument("--samples", type=int); s.add_argument("--estimate", action="store_true"); s.add_argument("--yes", action="store_true"); s.add_argument("--max-seconds", type=int); s.add_argument("--gpu", action="store_true"); s.set_defaults(f=cmd_render)
    s = sp.add_parser("audio"); s.add_argument("project"); s.add_argument("--modes", default="stereo", help="comma list: stereo,binaural,51,foa"); s.add_argument("--lufs", type=float); s.set_defaults(f=cmd_audio)
    s = sp.add_parser("finish"); s.add_argument("project"); s.add_argument("--tier", default="draft"); s.add_argument("--pad", action="store_true", help="pad scope to 16:9"); s.add_argument("--title", action="store_true"); s.add_argument("--crf", type=int, default=18); s.set_defaults(f=cmd_finish)
    s = sp.add_parser("sfx"); s.add_argument("gen", nargs="?"); s.add_argument("-o", "--out", default="sfx.wav"); s.add_argument("--seed", type=int, default=0); s.add_argument("--param", "-p", action="append"); s.add_argument("--fx"); s.add_argument("--list", action="store_true"); s.set_defaults(f=cmd_sfx)
    s = sp.add_parser("voice"); s.add_argument("input", nargs="?"); s.add_argument("--preset", default="cleanup"); s.add_argument("-o", "--out", default="voice_fx.wav"); s.add_argument("--list", action="store_true"); s.set_defaults(f=cmd_voice)
    s = sp.add_parser("tts"); s.add_argument("text"); s.add_argument("-o", "--out", default="line.wav"); s.add_argument("--voice"); s.add_argument("--engine", default="auto"); s.set_defaults(f=cmd_tts)
    s = sp.add_parser("lipsync"); s.add_argument("project"); s.set_defaults(f=cmd_lipsync)
    s = sp.add_parser("beats"); s.add_argument("audio"); s.set_defaults(f=cmd_beats)
    s = sp.add_parser("xr"); s.add_argument("project"); s.add_argument("--test", action="store_true"); s.add_argument("--no-opt", action="store_true"); s.set_defaults(f=cmd_xr)
    s = sp.add_parser("export-ue"); s.add_argument("project"); s.set_defaults(f=cmd_export_ue)
    s = sp.add_parser("state"); s.add_argument("project"); s.set_defaults(f=cmd_state)
    s = sp.add_parser("task"); s.add_argument("project"); s.add_argument("text", nargs="?"); s.add_argument("--done", type=int); s.set_defaults(f=cmd_task)
    s = sp.add_parser("decide"); s.add_argument("project"); s.add_argument("text"); s.set_defaults(f=cmd_decide)
    s = sp.add_parser("handoff"); s.add_argument("project"); s.set_defaults(f=cmd_handoff)
    s = sp.add_parser("run"); s.add_argument("project"); s.add_argument("--to", choices=STAGES); s.add_argument("--force", action="store_true"); s.set_defaults(f=cmd_run)
    s = sp.add_parser("home"); s.set_defaults(f=cmd_home)
    s = sp.add_parser("registry"); s.add_argument("query", nargs="?"); s.set_defaults(f=cmd_registry)
    a = ap.parse_args(argv)
    core.VERBOSE = a.verbose
    try:
        a.f(a)
    except RuntimeError as e:
        say(f"ERROR: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
