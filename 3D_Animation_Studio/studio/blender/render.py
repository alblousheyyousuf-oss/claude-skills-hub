"""Tiered, resumable rendering. Never spend final-render time before cheap tiers pass review.

job: {"blend", "tier": storyboard|animatic|look|draft|final, "out": dir, "frames": [..] | null, "every": n,
      "engine": auto|CYCLES|BLENDER_EEVEE, "samples": n, "scale": 0..1, "result"}
Existing frames are skipped (resume after interruption). Reports seconds/frame for budget estimates.
"""
import os
import time

import bpy
import bl_util as U

TIERS = {
    "storyboard": dict(engine="BLENDER_WORKBENCH", width=640, samples=1, fx=False, mblur=False),
    "animatic": dict(engine="BLENDER_WORKBENCH", width=480, samples=1, fx=False, mblur=False),
    "look": dict(engine="CYCLES", width=640, samples=16, fx=True, mblur=False, vol=6.0),
    "draft": dict(engine="CYCLES", width=960, samples=24, fx=True, mblur=True, vol=4.0),
    "final": dict(engine="CYCLES", width=None, samples=128, fx=True, mblur=True, vol=1.0),
}


def setup(j):
    bpy.ops.wm.open_mainfile(filepath=j["blend"])
    sc = bpy.context.scene
    T = dict(TIERS[j.get("tier", "look")])
    eng = j.get("engine", "auto")
    if eng != "auto":
        T["engine"] = eng
    sc.render.engine = T["engine"]
    rx = sc.render.resolution_x
    w = T["width"] or rx
    scale = j.get("scale")
    sc.render.resolution_percentage = int(round(100 * (scale if scale else min(1.0, w / rx))))
    sc.render.use_motion_blur = sc.render.use_motion_blur and T["mblur"]
    if T["engine"] == "CYCLES":
        sc.cycles.device = "GPU" if j.get("gpu") else "CPU"
        sc.cycles.samples = j.get("samples", T["samples"])
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.use_denoising = True
        sc.cycles.volume_step_rate = T.get("vol", 1.0)
        sc.cycles.max_bounces = 6 if j.get("tier") == "final" else 4
        sc.render.use_persistent_data = True
    elif T["engine"] == "BLENDER_WORKBENCH":
        sh = sc.display.shading
        sh.light = "STUDIO"
        sh.color_type = "MATERIAL"
        sh.show_shadows = True
        sh.show_cavity = True
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.exposure = 0
    if not T["fx"]:
        for o in bpy.data.objects:
            if o.type == "MESH" and U.is_volume_only(o):
                o.hide_render = True
                if o.animation_data:
                    cb = U.channelbag(o)
                    fc = cb.fcurves.find("hide_render")
                    if fc:
                        cb.fcurves.remove(fc)
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    return sc


def frames_for(sc, j, events=None):
    if j.get("frames"):
        return j["frames"]
    if j.get("tier") == "storyboard":
        fs = []
        for m in sorted(sc.timeline_markers, key=lambda m: m.frame):
            fs.append(m.frame)
        ends = [m.frame - 1 for m in sorted(sc.timeline_markers, key=lambda m: m.frame)][1:] + [sc.frame_end]
        return sorted({(a + b) // 2 for a, b in zip(fs, ends)})
    every = j.get("every", 1)
    return list(range(sc.frame_start, sc.frame_end + 1, every))


def render(j):
    sc = setup(j)
    out = j["out"]
    os.makedirs(out, exist_ok=True)
    fs = frames_for(sc, j)
    times, done, skipped = [], [], 0
    budget = j.get("max_seconds")
    t_all = time.time()
    for f in fs:
        path = os.path.join(out, f"f{f:05d}.png")
        if os.path.exists(path) and os.path.getsize(path) > 0:
            skipped += 1
            continue
        if budget and time.time() - t_all > budget:
            break
        sc.frame_set(f)
        sc.render.filepath = path
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        times.append(time.time() - t0)
        done.append(f)
    spf = sum(times) / len(times) if times else None
    return {"tier": j.get("tier"), "engine": sc.render.engine, "frames_rendered": len(done), "skipped_existing": skipped,
            "requested": len(fs), "sec_per_frame": round(spf, 2) if spf else None, "out": out,
            "resolution": [int(sc.render.resolution_x * sc.render.resolution_percentage / 100), int(sc.render.resolution_y * sc.render.resolution_percentage / 100)],
            "samples": sc.cycles.samples if sc.render.engine == "CYCLES" else None, "complete": len(done) + skipped >= len(fs)}


if __name__ == "__main__":
    U.main(render)
