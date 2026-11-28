"""Scene-data QC (no rendering): framing, occlusion, camera clutter, camera motion, screen direction / jump cuts,
foot sliding, ground penetration. Cheap enough to run after every build.

job: {"blend", "events", "spec", "result", "samples_per_shot": 5}
"""
import json
import math

import bpy
import bl_util as U
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Quaternion, Vector

HEADROOM = {"close": (-0.12, 0.12), "medium_close": (-0.02, 0.16), "medium": (0.02, 0.2), "medium_wide": (0.03, 0.25), "full": (0.03, 0.3)}
MIN_HEIGHT = {"extreme_wide": 0.06, "wide": 0.25, "full": 0.5, "medium_wide": 0.6, "medium": 0.6, "medium_close": 0.6, "close": 0.6, "insert": 0.2}


def run(j):
    bpy.ops.wm.open_mainfile(filepath=j["blend"])
    sc = bpy.context.scene
    ev = json.load(open(j["events"]))
    spec = json.load(open(j["spec"]))
    fps = ev["fps"]
    issues = []
    def add(level, shot, msg, fix=None):
        issues.append({"level": level, "shot": shot, "msg": msg, **({"fix": fix} if fix else {})})
    actors = {a["id"]: bpy.data.objects.get(a["id"]) for a in spec.get("actors", [])}
    maps = {k: U.map_humanoid(o)[0] for k, o in actors.items() if o}
    actor_objs = {k: {o.name for o in bpy.data.collections[f"Actor_{k}"].all_objects} for k in actors if bpy.data.collections.get(f"Actor_{k}")}
    shots = {s["id"]: s for s in spec.get("shots", [])}
    dg = bpy.context.evaluated_depsgraph_get()
    stats = []
    prev = None
    for so in ev["shots"]:
        sid = so["id"]
        sh = shots[sid]
        cam = bpy.data.objects[so["camera"]]
        f0, f1 = so["frames"]
        n = j.get("samples_per_shot", 5)
        fr = sorted({int(f0 + (f1 - f0) * k / (n - 1)) for k in range(n)})
        subs = sh.get("subjects") or ([sh.get("subject")] if sh.get("subject") else [])
        occl, out_of_frame, small, head_bad, clutter = {}, 0, 0, 0, set()
        last_room = 0.0
        fg = {}
        subj_depth = []
        screen_x = []
        for f in fr:
            sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            cpos = cam.matrix_world.translation
            for s in subs:
                pts = {}
                if s in actors and actors[s]:
                    arm = actors[s]
                    mp = maps[s]
                    for k in ("head", "chest", "hips"):
                        if k in mp:
                            pts[k] = arm.matrix_world @ arm.pose.bones[mp[k]].head
                    if "head" in mp:
                        pts["head_top"] = arm.matrix_world @ arm.pose.bones[mp["head"]].tail
                    for k in ("foot.L", "foot.R"):
                        if k in mp:
                            pts[k] = arm.matrix_world @ arm.pose.bones[mp[k]].head
                    own = actor_objs.get(s, set())
                elif s in bpy.data.objects:
                    o = bpy.data.objects[s]
                    pts["center"] = o.matrix_world.translation.copy()
                    own = {o.name} | {c.name for c in o.children_recursive}
                else:
                    continue
                proj = {k: world_to_camera_view(sc, cam, p) for k, p in pts.items()}
                key = "head" if "head" in proj else "center"
                hx, hy, hz = proj[key]
                subj_depth.append(hz)
                if not (0.0 <= hx <= 1.0 and 0.0 <= hy <= 1.0) or hz <= 0:
                    out_of_frame += 1
                screen_x.append((f, s, hx))
                if "head" in proj and ("foot.L" in proj):
                    top = proj.get("head_top", proj["head"]).y
                    low = min(proj["foot.L"].y, proj["foot.R"].y)
                    size = sh.get("size", "medium")
                    span = top - max(0.0, low)
                    if span < MIN_HEIGHT.get(size, 0.3) * (0.35 if size in ("medium", "medium_close", "close") else 1.0):
                        small += 1
                    if size in HEADROOM and 0 <= hx <= 1:
                        lo, hi = HEADROOM[size]
                        room = 1 - proj.get("head_top", proj["head"]).y
                        if not (lo - 0.05 <= room <= hi + 0.1):
                            head_bad += 1
                            last_room = room
                # occlusion: ray camera -> each subject point
                for k, p in pts.items():
                    if k.startswith("foot") or k == "head_top":
                        continue
                    d = p - cpos
                    hit, loc, nrm, idx, obj, M = sc.ray_cast(dg, cpos, d.normalized(), distance=d.length - 0.25)
                    if hit and obj and obj.name not in own and not U.is_volume_only(obj) and not obj.name.startswith(("Rain", "DustMotes", "Embers")):
                        if obj.name in [x for v in actor_objs.values() for x in v] or obj.type == "MESH":
                            occl[obj.name] = occl.get(obj.name, 0) + 1
            # other actors dominating the frame (e.g. walking through an insert shot)
            for other, names in actor_objs.items():
                if other in subs:
                    continue
                for nm in names:
                    o = bpy.data.objects.get(nm)
                    if not o or o.type != "MESH" or o.hide_render:
                        continue
                    ev_o = o.evaluated_get(dg)
                    cs_ = [world_to_camera_view(sc, cam, ev_o.matrix_world @ Vector(c)) for c in ev_o.bound_box]
                    if all(c.z <= 0 for c in cs_):
                        continue
                    if subj_depth and sum(c.z for c in cs_) / 8 > subj_depth[-1]:
                        continue  # behind the subject: background, not blocking
                    xs = [min(1, max(0, c.x)) for c in cs_ if c.z > 0]
                    ys = [min(1, max(0, c.y)) for c in cs_ if c.z > 0]
                    area = (max(xs) - min(xs)) * (max(ys) - min(ys)) if xs else 0
                    if area > 0.3:
                        fg[other] = max(fg.get(other, 0), area)
            # clutter: big surfaces very close to the lens
            for o in bpy.data.objects:
                if o.type == "MESH" and o.visible_get() and not o.hide_render and o.name not in ("Ground", "Atmosphere") and o.data.polygons:
                    if o.name.startswith(("Rain", "DustMotes", "Embers", "Sparks", "Smoke", "Dust", "Fire")):
                        continue
                    lo_, hi_ = U.world_bbox([o])
                    c = (lo_ + hi_) / 2
                    r = (hi_ - lo_).length / 2
                    if (c - cpos).length - r < 0.6 and world_to_camera_view(sc, cam, c).z > 0:
                        clutter.add(o.name)
        nf = len(fr) * max(1, len(subs))
        if out_of_frame:
            add("FAIL" if out_of_frame > nf / 2 else "WARN", sid, f"subject out of frame in {out_of_frame}/{nf} samples",
                "adjust camera.angle/distance or use move 'pan'/'follow'")
        for o, c in sorted(occl.items(), key=lambda x: -x[1])[:3]:
            if c >= 2:
                add("FAIL" if c > nf else "WARN", sid, f"subject occluded by '{o}' in {c} samples", "change camera.angle (try +/-40 deg) or move the blocker")
        for o, a in fg.items():
            add("WARN", sid, f"'{o}' covers ~{a:.0%} of the frame (foreground blocking)", "re-angle the camera or retime the shot")
        if small > len(fr) / 2:
            add("WARN", sid, f"subject smaller than a '{sh.get('size', 'medium')}' framing should be", "reduce distance or use a longer lens")
        if head_bad > len(fr) / 2:
            add("WARN", sid, f"headroom {last_room:.2f} of frame height outside {HEADROOM[sh.get('size')]} for '{sh.get('size')}'", "raise/lower camera.height or aim (camera.aim_offset)")
        for o in list(clutter)[:3]:
            add("WARN", sid, f"'{o}' is within 0.6 m of the lens (foreground clutter)", "move camera or hide object for this shot")
        # camera motion
        tr = [r for r in ev["camera_track"] if f0 <= r[0] <= f1]
        maxang, maxv = 0.0, 0.0
        for a, b in zip(tr, tr[1:]):
            qa, qb = Quaternion(a[4:8]), Quaternion(b[4:8])
            ang = math.degrees(qa.rotation_difference(qb).angle) * fps
            v = (Vector(b[1:4]) - Vector(a[1:4])).length * fps
            maxang, maxv = max(maxang, ang), max(maxv, v)
        mv = sh.get("camera", {}).get("move", "static")
        if maxang > 60 and mv != "whip":
            add("WARN", sid, f"camera rotates {maxang:.0f} deg/s (strobing/judder risk at {fps} fps)", "slow the move, lengthen the shot, or use 'whip' deliberately")
        if maxv > 12:
            add("WARN", sid, f"camera travels {maxv:.1f} m/s", None)
        # screen direction across the cut
        if prev and subs and prev["subs"] == subs and screen_x and prev["sx"]:
            def drift(seq):
                xs = [x for _, _, x in seq]
                return xs[-1] - xs[0] if len(xs) > 1 else 0
            dp, dn = drift(prev["sx"][-2:]), drift(screen_x[:2])
            if abs(dp) > 0.05 and abs(dn) > 0.05 and (dp > 0) != (dn > 0):
                add("WARN", sid, f"screen direction flips across cut from {prev['id']} (180-degree rule)", "keep cameras on one side of the action line")
            psz, nsz = shots[prev["id"]].get("size"), sh.get("size")
            pa, na = shots[prev["id"]].get("camera", {}).get("angle"), sh.get("camera", {}).get("angle")
            if psz == nsz and pa is not None and na is not None and abs(pa - na) < 30:
                add("WARN", sid, f"possible jump cut from {prev['id']} (same size, <30 deg change)", "change size or angle by >30 deg")
        if (f1 - f0 + 1) / fps < 1.0:
            add("WARN", sid, "shot shorter than 1 s", None)
        stats.append({"shot": sid, "samples": len(fr), "max_cam_deg_s": round(maxang), "max_cam_m_s": round(maxv, 1)})
        prev = {"id": sid, "subs": subs, "sx": screen_x}
    # feet: sliding + penetration
    gs = None
    g = bpy.data.collections.get("Ground")
    if g:
        import anim_character as AC
        gs = AC.make_ground_sampler(list(g.objects))
    for k, arm in actors.items():
        if not arm:
            continue
        mp = maps[k]
        prevp = {}
        slide, pen = [], 0
        step = 2
        for f in range(sc.frame_start, sc.frame_end + 1, step):
            sc.frame_set(f)
            for sdd in ("L", "R"):
                if f"foot.{sdd}" not in mp:
                    continue
                p = arm.matrix_world @ arm.pose.bones[mp[f"foot.{sdd}"]].head
                gz = gs(Vector((p.x, p.y, 100))) if gs else 0.0
                gz = gz or 0.0
                ank = arm.data.bones[mp[f"foot.{sdd}"]].head_local.z * arm.matrix_world.to_scale().z
                if p.z < gz + ank * 0.6:
                    pen += 1
                if sdd in prevp:
                    q, qz = prevp[sdd]
                    if p.z < gz + ank + 0.01 and qz < gz + ank + 0.01:
                        slide.append((p.xy - q.xy).length * fps / step)
                prevp[sdd] = (p, p.z)
        if slide:
            s95 = sorted(slide)[int(0.95 * (len(slide) - 1))]
            stats.append({"actor": k, "planted_foot_speed_p95_m_s": round(s95, 3), "planted_samples": len(slide)})
            if s95 > 0.15:
                add("WARN", None, f"{k}: foot sliding (p95 {s95:.2f} m/s while planted)", "check clip root motion / enable foot lock")
        if pen:
            add("WARN", None, f"{k}: foot below ground in {pen} samples", "terrain changed after build? rebuild; or raise actor start z")
    for w in ev.get("warnings", []):
        add("WARN", None, w)
    lv = [i["level"] for i in issues]
    return {"verdict": "FAIL" if "FAIL" in lv else ("WARN" if lv else "PASS"), "issues": issues, "stats": stats}


if __name__ == "__main__":
    U.main(run)
