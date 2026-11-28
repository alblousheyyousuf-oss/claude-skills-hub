"""Cinematic cameras: one camera per shot, bound to timeline markers (real cuts), moves computed per frame.

Shot sizes set the distance from lens + subject height. Moves: static, pan (locked position, tracks subject),
follow, lead, dolly_in, dolly_out, push_in, pull_back, truck, orbit, crane_up, crane_down, handheld, pov, ots,
dolly_zoom, whip. Composition: rule-of-thirds lead room toward the subject's facing direction.
"""
import math

import bpy
import bl_util as U
from mathutils import Euler, Quaternion, Vector

# visible vertical extent as a fraction of subject height (how much of the body fills the frame)
SIZES = {"extreme_wide": 6.0, "wide": 1.6, "full": 1.25, "medium_wide": 0.95, "medium": 0.62, "medium_close": 0.42,
         "close": 0.26, "extreme_close": 0.12, "insert": 0.5}
AIM_H = {"extreme_wide": 0.5, "wide": 0.55, "full": 0.55, "medium_wide": 0.62, "medium": 0.72, "medium_close": 0.82,
         "close": 0.86, "extreme_close": 0.9, "insert": 0.5}
LENS = {"extreme_wide": 24, "wide": 28, "full": 35, "medium_wide": 35, "medium": 50, "medium_close": 65,
        "close": 85, "extreme_close": 100, "insert": 85}
FSTOP = {"extreme_wide": 11, "wide": 8, "full": 5.6, "medium_wide": 4, "medium": 2.8, "medium_close": 2.2,
         "close": 1.8, "extreme_close": 1.8, "insert": 2.8}


def vfov(lens, sensor=36.0, aspect=16 / 9):
    return 2 * math.atan((sensor / aspect) / (2 * lens))


def damp(prev, target, k):
    return prev + (target - prev) * k


def build_shot(shot, subject_fn, fps, aspect, shake_events, heading_fn=None, name=None):
    """subject_fn(frame) -> (Vector position of subject base, height, heading rad). Returns camera object."""
    f0, f1 = int(round(shot["start"] * fps)) + 1, int(round(shot["end"] * fps))
    cs = shot.get("camera", {})
    size = shot.get("size", shot.get("type", "medium"))
    if size not in SIZES:
        size = "medium"
    lens = cs.get("lens", LENS[size])
    cd = bpy.data.cameras.new(name or f"CAM_{shot['id']}")
    cd.lens = lens
    cd.sensor_width = 36
    cd.clip_end = 500
    cam = U.link(bpy.data.objects.new(name or f"CAM_{shot['id']}", cd), U.collection("Cameras"))
    move = cs.get("move", "static")
    side_deg = cs.get("angle", 35)  # azimuth relative to subject facing: 0 = front, 90 = subject's left, 180 = behind
    height = cs.get("height")       # camera height above ground (m); default ~ eye level of framing
    roll = math.radians(cs.get("dutch", 0))
    frames = list(range(f0, f1 + 1))
    base0, H, hd0 = subject_fn(f0)
    vf = vfov(lens, 36, aspect)
    vis = SIZES[size] * H
    spread = getattr(subject_fn, "spread", 0.0)  # group shots: fit everyone horizontally
    hf = 2 * math.atan(math.tan(vf / 2) * aspect)
    dist = cs.get("distance", max((vis / 2) / math.tan(vf / 2), (spread * 1.25) / math.tan(hf / 2)))
    aim_h = AIM_H[size] * H
    if height is None:
        height = {"low": 0.4, "high": H * 1.6}.get(cs.get("level"), aim_h + (0.1 if size in ("wide", "extreme_wide") else 0.0))
    lead_room = cs.get("lead_room", spread < 0.5)
    locs, rots, lenses, focus = [], [], [], []
    cam_pos = None
    aim_s = None
    anchor = base0.copy()
    anchor_hd = hd0
    for k, f in enumerate(frames):
        u = k / max(1, len(frames) - 1)
        ue = U.ease_in_out(u)
        base, H, hd = subject_fn(f)
        target = base + Vector((0, 0, (AIM_H[size] * H if cs.get("reframe", True) else aim_h) + cs.get("aim_offset", 0.0)))
        az = math.radians(side_deg)
        def around(hd_, az_, d_, h_):
            dirv = Vector((math.cos(hd_ + az_), math.sin(hd_ + az_), 0))
            return Vector((0, 0, 0)) + dirv * d_ + Vector((0, 0, h_))
        L = lens
        if move in ("static", "pan", "handheld", "whip"):
            pos = anchor + around(anchor_hd, az, dist, height) if "pos" not in cs else Vector(cs["pos"])
            if move == "static" and "pos" not in cs:
                target = anchor + Vector((0, 0, aim_h))
        elif move in ("follow", "lead", "truck"):
            a = {"follow": math.radians(cs.get("angle", 160)), "lead": math.radians(cs.get("angle", 10)), "truck": math.radians(cs.get("angle", 90))}[move]
            want = base + around(hd, a, dist, height)
            pos = want if cam_pos is None else cam_pos.lerp(want, cs.get("lag", 0.12))
        elif move in ("dolly_in", "push_in", "dolly_out", "pull_back"):
            d0, d1 = (dist * cs.get("from", 1.6), dist) if move in ("dolly_in", "push_in") else (dist, dist * cs.get("to", 1.8))
            d = d0 + (d1 - d0) * ue
            pos = (anchor if move.startswith("dolly") else base) + around(anchor_hd, az, d, height + (cs.get("rise", 0) * ue))
        elif move == "orbit":
            a0, a1 = math.radians(cs.get("from_angle", side_deg - 40)), math.radians(cs.get("to_angle", side_deg + 40))
            pos = base + around(anchor_hd, a0 + (a1 - a0) * ue, dist, height)
        elif move in ("crane_up", "crane_down"):
            h0, h1 = (height * 0.4, height + cs.get("rise", 3.0)) if move == "crane_up" else (height + cs.get("rise", 3.0), height * 0.6)
            pos = anchor + around(anchor_hd, az, dist * (1 + 0.3 * ue), h0 + (h1 - h0) * ue)
        elif move == "dolly_zoom":
            d0, d1 = dist, dist * cs.get("to", 2.2)
            d = d0 + (d1 - d0) * ue
            pos = anchor + around(anchor_hd, az, d, height)
            L = lens * d / d0  # keep subject size constant, background warps
        elif move == "pov":
            f_ = Vector((math.cos(hd), math.sin(hd), 0))
            pos = base + Vector((0, 0, H * 0.93)) + f_ * 0.12
            target = pos + f_ * 5 + Vector((0, 0, -0.3))
        elif move == "ots":
            other = Vector(cs.get("look_at_pos", (base + Vector((math.cos(hd), math.sin(hd), 0)) * 3)))
            f_ = Vector((math.cos(hd), math.sin(hd), 0))
            sidev = Vector((-f_.y, f_.x, 0)) * (1 if cs.get("shoulder", "R") == "L" else -1)
            pos = base - f_ * 0.7 + sidev * 0.35 + Vector((0, 0, H * 0.95))
            target = other + Vector((0, 0, H * 0.85))
        else:
            raise RuntimeError(f"unknown camera move {move}")
        cam_pos = pos
        # lead room: shift aim so subject sits on a third, with space in front of its facing
        aim = target
        if lead_room and move not in ("pov", "ots"):
            view = (target - pos)
            view.z = 0
            if view.length > 1e-3:
                view.normalize()
                right = Vector((view.y, -view.x, 0))
                face = Vector((math.cos(hd), math.sin(hd), 0))
                side = face.dot(right)
                hf = 2 * math.atan(math.tan(vf / 2) * aspect)
                off = math.tan(hf / 2) * (target - pos).length * 0.33 * max(-1, min(1, side * 1.5))
                aim = target + right * off
        aim_s = aim if aim_s is None or move == "static" else aim_s.lerp(aim, cs.get("aim_lag", 0.25))
        q = U.look_rotation(pos, aim_s, roll)
        # handheld + event shake (low frequency sway + higher frequency jitter)
        amp = cs.get("shake", 0.25 if move == "handheld" else 0.0)
        t = f / fps
        for ev in shake_events:
            dt = t - ev["t"]
            if 0 <= dt < 1.5:
                d = max(1.0, (Vector(ev.get("pos", pos)) - pos).length) if ev.get("pos") else 5.0
                amp += ev.get("intensity", 1.0) * math.exp(-dt * 3.5) * min(1.5, 8.0 / d)
        if amp > 0:
            jit = Euler((math.radians(0.8) * amp * U.value_noise(t * 2.1, 1) + math.radians(0.25) * amp * U.value_noise(t * 11, 5),
                         math.radians(0.6) * amp * U.value_noise(t * 1.7, 2) + math.radians(0.2) * amp * U.value_noise(t * 13, 6),
                         math.radians(0.4) * amp * U.value_noise(t * 1.3, 3)))
            q = q @ jit.to_quaternion()
        if move == "whip" and u > 0.75:
            q = q @ Quaternion((0, 1, 0), math.radians(160) * U.smoothstep((u - 0.75) / 0.25))
        locs.append(pos.copy())
        rots.append(q)
        lenses.append(L)
        focus.append((pos - target).length)
    # write keys
    cam.rotation_mode = "QUATERNION"
    U.set_vec_keys(cam, "location", frames, [tuple(v) for v in locs])
    U.set_vec_keys(cam, "rotation_quaternion", frames, [tuple(q) for q in U.quat_continuity(rots)])
    if len(set(round(x, 3) for x in lenses)) > 1:
        U.set_keys(cd, "lens", 0, frames, lenses)
    dof = cs.get("dof", True)
    if dof:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = cs.get("fstop", FSTOP[size])
        U.set_keys(cd, "dof.focus_distance", 0, frames, focus)
    m = bpy.context.scene.timeline_markers.new(shot["id"], frame=f0)
    m.camera = cam
    return cam, (f0, f1), {"size": size, "lens": lens, "move": move, "dist": round(dist, 2), "height": round(height, 2),
                           "cam_start": [round(x, 2) for x in locs[0]], "cam_end": [round(x, 2) for x in locs[-1]]}
