"""Build a complete shot-based scene from sequence.json -> scene.blend + events.json.

job: {"spec": path, "out_blend": path, "events": path, "cache": dir, "result": path, "quality": "preview|draft|final"}
"""
import json
import math
import os
import sys

import bpy
import bl_util as U
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))


def builtin_asset(name, cache):
    os.makedirs(cache, exist_ok=True)
    path = os.path.join(cache, f"builtin_{name}.blend")
    if not os.path.exists(path):
        import test_character
        test_character.build({"out": path, "naming": "blender", "cape": name != "mannequin_nocape",
                              "color": (0.5, 0.45, 0.4) if name.startswith("mannequin") else (0.3, 0.3, 0.35),
                              "height": 3.2 if name == "giant" else 1.8})
    return path


def import_actor(spec, cache, idx):
    asset = spec.get("asset", "builtin:mannequin")
    if asset.startswith("builtin:"):
        asset = builtin_asset(asset.split(":", 1)[1], cache)
    new = U.import_asset(asset)
    arms = [o for o in new if o.type == "ARMATURE"]
    if not arms:
        raise RuntimeError(f"actor {spec['id']}: no armature in {asset} (run `studio rig` or use as prop)")
    arm = max(arms, key=lambda a: len(a.data.bones))
    arm.name = spec["id"]
    for o in {pb.custom_shape for a_ in arms for pb in a_.pose.bones if pb.custom_shape}:
        o.hide_render = o.hide_viewport = True  # glTF importer bone-display shapes must never render
    coll = U.collection(f"Actor_{spec['id']}")
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
    if arm.animation_data:
        arm.animation_data.action = None
    mp_, _ = U.map_humanoid(arm)
    if all(k in mp_ for k in ("hips", "foot.L", "foot.R")) and U.normalize_rig_up(arm, mp_):
        print(f"normalized {spec['id']} to Z-up")
    # unit sanity: centimetre rigs
    bpy.context.view_layer.update()
    lo, hi = U.world_bbox([o for o in new if o.type == "MESH"])
    h = hi.z - lo.z
    sc = spec.get("scale", 1.0)
    if h > 20:
        sc *= 0.01
    if spec.get("height"):
        sc *= spec["height"] / max(h * (0.01 if h > 20 else 1), 1e-3)
    if sc != 1.0:
        arm.scale = tuple(s * sc for s in arm.scale)
    arm.location = (0, 0, 0)
    arm.rotation_euler = (arm.rotation_euler.x, arm.rotation_euler.y, 0)
    if spec.get("tint"):
        for o in new:
            if o.type == "MESH":
                for slot in o.material_slots:
                    if slot.material:
                        b = U._bsdf(slot.material) if slot.material.node_tree else None
                        if b and not b.inputs["Base Color"].is_linked:
                            b.inputs["Base Color"].default_value = (*spec["tint"], 1)
    bpy.context.view_layer.update()
    return arm, new


def make_prop(p, objects, fps, ev):
    import vfx
    typ = p.get("type", "asset")
    if typ == "magic_orb":
        o = vfx.magic_orb({**p, "t": p.get("t", 0)}, fps, ev, objects)
        o.name = p["id"]
        objects[p["id"]] = o
        return o
    if typ == "asset":
        new = U.import_asset(p["asset"])
        roots = [o for o in new if o.parent is None]
        if len(roots) > 1:
            e = U.link(bpy.data.objects.new(p["id"], None), U.collection("Props"))
            for r in roots:
                r.parent = e
            o = e
        else:
            o = roots[0]
            o.name = p["id"]
    else:  # primitive placeholder
        import bmesh
        me = bpy.data.meshes.new(p["id"])
        bm = bmesh.new()
        if typ == "sphere":
            bmesh.ops.create_icosphere(bm, subdivisions=3, radius=p.get("size", 0.2))
        else:
            bmesh.ops.create_cube(bm, size=p.get("size", 0.4))
        bm.to_mesh(me)
        bm.free()
        o = U.link(bpy.data.objects.new(p["id"], me), U.collection("Props"))
        me.materials.append(U.mat_principled(f"{p['id']}_mat", p.get("color", (0.5, 0.45, 0.35)), 0.6, p.get("metal", 0.0)))
    o.location = p.get("at", (0, 0, 0))
    o.rotation_euler.z = math.radians(p.get("rotation", 0))
    if p.get("scale"):
        o.scale = (p["scale"],) * 3
    objects[p["id"]] = o
    return o


def build(j):
    spec = json.load(open(j["spec"]))
    cache = j.get("cache", "/tmp")
    quality = j.get("quality", "preview")
    meta = spec.get("meta", {})
    fps = meta.get("fps", 24)
    dur = meta.get("duration", max([s["end"] for s in spec.get("shots", [])] + [5]))
    N = int(round(dur * fps))
    # builtin assets must be generated before the scene is reset
    for a in spec.get("actors", []):
        if a.get("asset", "builtin:mannequin").startswith("builtin:"):
            builtin_asset(a.get("asset", "builtin:mannequin").split(":", 1)[1], cache)
    sc = U.reset_scene()
    sc.render.fps = fps
    sc.frame_start, sc.frame_end = 1, N
    rx, ry = meta.get("resolution", [1920, 1080])
    lb = spec.get("look", {}).get("letterbox")
    if lb and lb > rx / ry:  # render the scope frame directly: correct framing, fewer pixels; post pads to delivery
        ry = int(round(rx / lb / 2) * 2)
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    aspect = rx / ry
    import anim_character as AC
    import camera as CAM
    import environment as ENV
    import lighting as LIT
    import vfx as VFX
    look = spec.get("look", {})
    mood = look.get("mood", "overcast")
    m, bg, sun = LIT.world(mood, look.get("world_strength", 1.0))
    LIT.color_management({**look, "exposure": look.get("exposure", m.get("exposure", 0.0))})
    warnings = []
    events = []
    env = spec.get("environment", {})
    actions = spec.get("actions", [])
    # keep-out segments from all paths so set dressing never blocks action
    keep = []
    for a in spec.get("actors", []):
        st = a.get("start", [0, 0, 0])
        prev = Vector((st[0], st[1], 0))
        for ac in [x for x in actions if x.get("actor") == a["id"] and x.get("path")]:
            for p in ac["path"]:
                q = Vector((p[0], p[1], 0))
                keep.append((prev, q))
                prev = q
        keep.append((Vector((st[0], st[1], 0)), Vector((st[0], st[1], 0)) + Vector((0.01, 0, 0))))
    for p in spec.get("props", []):
        at = p.get("at", [0, 0, 0])
        keep.append((Vector((at[0], at[1], 0)), Vector((at[0] + 0.01, at[1], 0))))
    if env.get("ground", True):
        ENV.ground(env.get("size", 80), env.get("terrain", 0.0))
    if env.get("kit") == "ruins":
        ENV.ruins(keep, env.get("area", [[-12, -8], [24, 14]]), env.get("seed", meta.get("seed", 3)), env.get("density", 1.0))
    if env.get("asset"):
        new = U.import_asset(env["asset"])
        for o in new:
            if o.type == "MESH" and env.get("asset_is_ground", False):
                for c in list(o.users_collection):
                    c.objects.unlink(o)
                U.collection("Ground").objects.link(o)
    if env.get("water"):
        ENV.ocean(env["water"].get("size", 60), env["water"].get("z", -0.2), env["water"].get("wave", 1.0), (1, N), fps)
    if look.get("fog", True) and m.get("fog"):
        ENV.fog_volume(env.get("fog_center", (0, 0)), env.get("fog_size", 60), look.get("fog_density", m["fog_d"]), m["fog"], height=env.get("fog_height", 8))
    objects = {}
    for p in spec.get("props", []):
        make_prop(p, objects, fps, events)
    bpy.context.view_layer.update()
    gcoll = bpy.data.collections.get("Ground")
    ground_fn = AC.make_ground_sampler(list(gcoll.objects)) if gcoll else None
    actors = {}
    lipsync = {}
    if os.path.exists(j.get("lipsync", "")):
        lipsync = json.load(open(j["lipsync"]))
    actor_ids = [a["id"] for a in spec.get("actors", [])]
    # auto reactions for strikes that target another actor
    for a in list(actions):
        if a["type"] == "strike" and a.get("target") in actor_ids and a.get("auto_react", True):
            tc = a["start"] + a.get("anticipation", 0.22) + a.get("strike", 0.09)
            actions.append({"actor": a["target"], "type": "react", "start": tc, "end": tc + 0.9, "intensity": a.get("intensity", 1.0)})
    def resolve(name, t):
        if isinstance(name, (list, tuple)):
            return list(name)
        if name in objects:
            return list(objects[name].matrix_world.translation)
        if name in actors:
            A = actors[name]
            i = max(0, min(A.N - 1, int(t * fps)))
            P = A.poses[i] if A.poses[i] is not None else None
            if P is None:
                return list(A.state["root"] + Vector((0, 0, 1.6)))
            return list(P.root + Vector((0, 0, A.rig.height * A.s * 0.9 + P.hip.z)))
        if name == "camera":
            return [0, -10, 1.7]
        for a in spec.get("actors", []):
            if a["id"] == name:
                st = a.get("start", [0, 0, 0])
                return [st[0], st[1], 1.6]
        raise RuntimeError(f"unknown target '{name}'")
    ctx = {"resolve": resolve, "ground": ground_fn, "clips": {}, "auto_reacts": [], "actor_ids": actor_ids, "lipsync": lipsync,
           "surface": env.get("surface", "stone")}
    wind = env.get("wind")
    for i, a in enumerate(spec.get("actors", [])):
        arm, new = import_actor(a, cache, i)
        if a.get("clips"):
            import rigging
            for cname, csrc in a["clips"].items():
                ctx["clips"][cname] = rigging.load_clip(csrc, arm)
        A = AC.Actor(arm, a, fps, 1, N, ctx)
        A.build([x for x in actions if x.get("actor") == a["id"]])
        fr = A.bake(springs=a.get("secondary", True), wind=wind)
        AC.apply_attachments(A, fr, objects)
        AC.apply_face(arm, A, fr)
        actors[a["id"]] = A
        for e in A.events:
            if e["type"] == "qc_warning":
                warnings.append(f"{a['id']}: {e['msg']}")
            else:
                events.append(e)
    # VFX
    av = {"land_impact": True, "strike_sparks": True, "body_fall_dust": True, "footstep_dust": False, **spec.get("auto_vfx", {})}
    vfx_list = list(spec.get("vfx", []))
    for e in list(events):
        if e["type"] == "land" and av["land_impact"] and e.get("intensity", 0) > 0.9:
            vfx_list.append({"type": "ground_impact", "at": e["pos"], "t": e["t"], "intensity": min(1.5, e["intensity"] * 0.8)})
        if e["type"] == "body_fall" and av["body_fall_dust"]:
            vfx_list.append({"type": "dust", "at": e["pos"], "t": e["t"], "count": 16})
        if e["type"] == "footstep" and av["footstep_dust"]:
            vfx_list.append({"type": "dust", "at": e["pos"], "t": e["t"], "count": 4, "density": 0.4})
        if e["type"] == "strike_contact" and av["strike_sparks"] and e.get("weapon", "fist") != "fist":
            A = actors[e["actor"]]
            M = A.hand_mats[e["hand"]][min(len(A.hand_mats[e["hand"]]) - 1, int(e["t"] * fps))]
            e["pos"] = list(M.translation)
            vfx_list.append({"type": "sparks", "at": e["pos"], "t": e["t"], "count": 90, "intensity": 0.8})
    flashes = []
    for e in vfx_list:
        typ = e["type"]
        if typ == "lightning":
            VFX.lightning(e, fps, events, flashes)
        elif typ == "fracture":
            VFX.fracture(e, fps, events, objects, (1, N))
        elif typ == "smoke_sim":
            VFX.smoke_sim(e, fps, events, os.path.join(cache, "fluid"), quality)
        elif typ == "magic_orb":
            VFX.magic_orb(e, fps, events, objects)
        elif typ in VFX.RECIPES:
            VFX.RECIPES[typ](e, fps, events)
        else:
            warnings.append(f"unknown vfx type {typ}")
    if flashes:
        LIT.apply_flashes(flashes, sun, bg, sun.data.energy if sun else 0, bg.inputs["Strength"].default_value)
    # explicit lights
    for L in spec.get("lights", []):
        o = LIT.add_light(L)
        if L.get("flicker"):
            LIT.flicker(o, (1, N), L.get("energy", 300), L.get("flicker_amount", 0.3), L.get("flicker_speed", 9), U.stable_hash(L.get("id", "l")) % 50)
    # cameras / shots
    shake = [e for e in events if e.get("shake")]
    shots_out = []
    cam_track = {}
    def subject_fn_for(shot):
        subj = shot.get("subject") or (actor_ids[0] if actor_ids else None)
        subs = shot.get("subjects") or ([subj] if subj else [])
        def fn(frame):
            pos, hs, hds = [], [], []
            for s in subs:
                if s in actors:
                    A = actors[s]
                    i = max(0, min(A.N - 1, frame - 1))
                    P = A.poses[i]
                    pos.append(P.root.copy())
                    hs.append(max(0.3, A.head_top[i].z + 0.03 * A.s - P.root.z))  # real posed height: kneel/crouch/look aware
                    hds.append(P.heading)
                elif s in objects:
                    pos.append(objects[s].matrix_world.translation.copy() - Vector((0, 0, 0.5)))
                    hs.append(shot.get("subject_height", 1.0))
                    hds.append(math.radians(shot.get("subject_heading", 90)))
                elif isinstance(s, (list, tuple)):
                    pos.append(Vector(s))
                    hs.append(shot.get("subject_height", 1.7))
                    hds.append(math.radians(shot.get("subject_heading", 90)))
            if not pos:
                return Vector((0, 0, 0)), 1.7, math.pi / 2
            c = sum(pos, Vector()) / len(pos)
            spread = max(((p - c).length for p in pos), default=0)
            fn.spread = spread
            return c, max(hs), hds[0]
        fn.spread = 0.0
        return fn
    for shot in spec.get("shots", []):
        cam, (f0, f1), info = CAM.build_shot(shot, subject_fn_for(shot), fps, aspect, shake)
        if look.get("shot_lighting", True) and shot.get("lighting", {}) != "none":
            base, H, hd = subject_fn_for(shot)(f0)
            LIT.shot_rig(shot, cam.location if not cam.animation_data else Vector(info["cam_start"]), base + Vector((0, 0, H * 0.6)), (f0, f1), mood,
                         1 if shot.get("key_side", "left") == "left" else -1)
        shots_out.append({"id": shot["id"], "frames": [f0, f1], "camera": cam.name, **info, "subject": shot.get("subject")})
        for f in range(f0, f1 + 1):
            cam_track[f] = cam.name
        events.append({"t": round((f0 - 1) / fps, 4), "frame": f0, "type": "cut", "shot": shot["id"]})
    if shots_out:
        sc.camera = bpy.data.objects[shots_out[0]["camera"]]
    # camera transforms per frame for audio spatialisation (sampled from our keys via evaluation of fcurves only)
    cams = {}
    for name in set(cam_track.values()):
        cams[name] = bpy.data.objects[name]
    track = []
    for f in range(1, N + 1):
        name = cam_track.get(f)
        if not name:
            continue
        o = cams[name]
        cb = U.channelbag(o)
        loc = [cb.fcurves.find("location", index=i).evaluate(f) for i in range(3)]
        rot = [cb.fcurves.find("rotation_quaternion", index=i).evaluate(f) for i in range(4)]
        track.append([f] + [round(x, 4) for x in loc + rot])
    # render defaults (overridden by render tier)
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 32
    sc.cycles.use_denoising = True
    sc.cycles.volume_step_rate = 4.0
    sc.render.film_transparent = False
    for e in events:
        e.setdefault("frame", int(round(e["t"] * fps)) + 1)
    events.sort(key=lambda e: e["t"])
    actor_track = {k: [[round(v, 3) for v in A.head_top[i]] for i in range(0, A.N, 2)] for k, A in actors.items()}
    out = {"fps": fps, "frames": N, "duration": dur, "events": events, "shots": shots_out, "camera_track": track,
           "actor_track": {"step": 2, **actor_track},
           "actors": {k: {"bones_mapped": len(A.rig.map), "height": round(A.rig.height * A.s, 2)} for k, A in actors.items()},
           "acoustics": env.get("acoustics", "outdoor"), "warnings": warnings}
    json.dump(out, open(j["events"], "w"), indent=0)
    bpy.ops.wm.save_as_mainfile(filepath=j["out_blend"], compress=True)
    cnt = {}
    for e in events:
        cnt[e["type"]] = cnt.get(e["type"], 0) + 1
    return {"frames": N, "fps": fps, "shots": len(shots_out), "actors": list(actors), "objects": len(bpy.data.objects),
            "events": cnt, "warnings": warnings}


if __name__ == "__main__":
    U.main(build)
