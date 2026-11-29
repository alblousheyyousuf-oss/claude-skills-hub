"""Procedural, rig-agnostic character animation for humanoid armatures.

Design
- Own FK evaluator + analytic two-bone IK in armature space (no Blender constraints -> deterministic, fast,
  exportable). Everything is baked to quaternion fcurves on the mapped bones.
- Footstep planner: plants are scheduled against pelvis travel distance `q`, not time, so feet never slide
  whatever the speed curve (ease-in/out, stops). Hips height is solved from leg length so legs never overextend.
- Secondary motion: damped-spring simulation on non-humanoid chains (capes, tails, hair, straps).
- Emits frame-accurate events (footsteps, landings, strikes, grabs) used by VFX and audio.

Base actions (sequential): idle, walk, run, turn, jump, kneel, stand, fall, clip (mocap/existing action).
Layer actions (overlap base): look_at, reach, pickup, point, react, strike, gesture, face.
"""
import math
import random

import bpy
import bl_util as U
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

G = 9.81


# =============================================================================== rig model
class Rig:
    def __init__(self, arm, mapping_override=None):
        self.arm = arm
        self.map, self.missing = U.map_humanoid(arm)
        if mapping_override:
            self.map.update(mapping_override)
        need = ["hips", "thigh.L", "shin.L", "foot.L", "thigh.R", "shin.R", "foot.R"]
        miss = [n for n in need if n not in self.map]
        if miss:
            raise RuntimeError(f"rig {arm.name}: cannot find {miss}; pass actors[].rig_map")
        self.F, self.R = U.rig_frame(arm, self.map)  # forward / right in armature space
        self.Up = Vector((0, 0, 1))
        bones = arm.data.bones
        self.bones = bones
        self.rest = {b.name: b.matrix_local.copy() for b in bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in bones}
        self.order = []
        def walk(b):
            self.order.append(b.name)
            for c in b.children:
                walk(c)
        for b in bones:
            if b.parent is None:
                walk(b)
        self.scale = arm.matrix_world.to_scale().z
        g = lambda k: self.rest[self.map[k]].translation
        self.hip_h = g("hips").z
        self.leg = {}
        for s in "LR":
            hip, knee, ank = g(f"thigh.{s}"), g(f"shin.{s}"), g(f"foot.{s}")
            self.leg[s] = ((knee - hip).length, (ank - knee).length)
        self.leg_len = sum(self.leg["L"])
        self.ankle_h = (g("foot.L").z + g("foot.R").z) / 2
        self.hip_w = abs((g("thigh.L") - g("thigh.R")).dot(self.R))
        self.thigh_h = g("thigh.L").z
        fb = bones[self.map["foot.L"]]
        self.foot_len = (fb.tail_local - fb.head_local).length + (bones[self.map["toe.L"]].length if "toe.L" in self.map else 0)
        self.rest_heading = math.atan2(self.F.y, self.F.x)
        self.height = max((b.tail_local.z for b in bones), default=1.8)
        # arm rest correction (T/A pose -> relaxed hang) per side
        self.C = {}
        for s, sign in (("L", 1), ("R", -1)):
            if f"upperarm.{s}" in self.map:
                b = bones[self.map[f"upperarm.{s}"]]
                rest_dir = (b.tail_local - b.head_local).normalized()
                out = -self.R * sign  # character's left is -R
                hang = (out * math.cos(math.radians(78)) - self.Up * math.sin(math.radians(78)) + self.F * 0.06).normalized()
                self.C[s] = rest_dir.rotation_difference(hang)
        self.fingers = [b.name for b in bones if any(k in b.name.lower() for k in ("thumb", "index", "middle", "ring", "pinky", "finger"))]

    # ---- FK evaluation in armature space
    def evaluate(self, basis):
        pose = {}
        for n in self.order:
            B = basis.get(n)
            local = self.rest[n] if B is None else self.rest[n] @ B
            p = self.parent[n]
            pose[n] = local if p is None else pose[p] @ self.rest[p].inverted() @ local
        return pose

    def basis_for(self, n, pose, O_des, loc=None):
        """Basis matrix that gives bone n the armature-space orientation O_des (3x3), given parent pose."""
        p = self.parent[n]
        chain = self.rest[n] if p is None else pose[p] @ self.rest[p].inverted() @ self.rest[n]
        r = chain.to_3x3().inverted() @ O_des
        B = r.to_4x4()
        if loc is not None:
            B.translation = loc
        return B

    def local(self, canon, L):
        """Anatomical local rotation (rest-armature axes, relative to parent) -> basis matrix."""
        b = self.bones[self.map[canon]]
        return U.local_quat(b, L).to_matrix().to_4x4()

    # anatomical rotations
    def rot_up(self, yaw=0.0, pitch=0.0, roll=0.0):
        """For upward bones (spine/neck/head): pitch>0 bends forward, yaw>0 turns left, roll>0 leans right."""
        return Quaternion(self.Up, yaw) @ Quaternion(self.R, -pitch) @ Quaternion(self.F, roll)

    def arm_upper(self, s, swing, out, twist=0.0):
        sign = 1 if s == "L" else -1
        return Quaternion(self.R, swing) @ Quaternion(self.F, sign * out) @ Quaternion(self.Up, sign * twist) @ self.C.get(s, Quaternion())

    def arm_lower(self, s, flex):
        C = self.C.get(s, Quaternion())
        return C.inverted() @ Quaternion(self.R, flex) @ C


def two_bone(A, T, l1, l2, pole):
    """Return knee/elbow position for chain A->K->T with bend toward `pole` direction."""
    d_vec = T - A
    d = max(1e-4, min(d_vec.length, (l1 + l2) * 0.9995))
    u = d_vec.normalized()
    a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    perp = pole - u * pole.dot(u)
    if perp.length < 1e-6:
        perp = u.orthogonal()
    perp.normalize()
    return A + u * a + perp * h, A + u * d, perp


def frame_rot(u_from, n_from, u_to, n_to):
    """Rotation mapping orthonormal frame (u_from, n_from) to (u_to, n_to)."""
    def basis(u, n):
        u = u.normalized()
        n = (n - u * n.dot(u)).normalized()
        return Matrix((u, n, u.cross(n))).transposed()
    return basis(u_to, n_to) @ basis(u_from, n_from).inverted()


# =============================================================================== per-frame pose record
class Pose:
    __slots__ = ("root", "heading", "hip", "hip_rot", "spine", "chest", "neck", "head", "feet", "arms", "hand_ik",
                 "face", "lean", "clip", "clip_hip")

    def __init__(self):
        self.root = Vector((0, 0, 0))
        self.heading = 0.0
        self.hip = Vector((0, 0, 0))       # (lat(left+), fwd, up) offset in character frame
        self.hip_rot = Vector((0, 0, 0))   # yaw, pitch(fwd), roll(right)
        self.spine = Vector((0, 0, 0))
        self.chest = Vector((0, 0, 0))
        self.neck = Vector((0, 0, 0))
        self.head = Vector((0, 0, 0))
        self.feet = {}                    # s -> [world ankle Vector, yaw, pitch(toes up+)]
        self.arms = {"L": Vector((0, 0.08, 0.15)), "R": Vector((0, 0.08, 0.15))}  # swing, out, flex
        self.hand_ik = {}                 # s -> (world Vector, weight)
        self.face = {}
        self.clip = None                  # canonical -> anatomical Quaternion (mocap)
        self.clip_hip = None


# =============================================================================== path utilities
class Path2:
    def __init__(self, pts):
        pts = [Vector((p[0], p[1], 0)) for p in pts]
        dense = []
        if len(pts) == 2:
            dense = [pts[0].lerp(pts[1], i / 20) for i in range(21)]
        else:  # Catmull-Rom
            ext = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
            for i in range(1, len(ext) - 2):
                p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
                for k in range(16):
                    t = k / 16
                    dense.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
            dense.append(pts[-1])
        self.p = dense
        self.s = [0.0]
        for i in range(1, len(dense)):
            self.s.append(self.s[-1] + (dense[i] - dense[i - 1]).length)
        self.length = self.s[-1]

    def at(self, s):
        s = max(0.0, min(self.length, s))
        lo, hi = 0, len(self.s) - 1
        while hi - lo > 1:
            m = (lo + hi) // 2
            if self.s[m] <= s:
                lo = m
            else:
                hi = m
        seg = max(1e-9, self.s[hi] - self.s[lo])
        return self.p[lo].lerp(self.p[hi], (s - self.s[lo]) / seg)

    def heading(self, s, win=0.35):
        a, b = self.at(s - win), self.at(s + win)
        d = b - a
        if d.length < 1e-6:
            d = self.p[-1] - self.p[0]
        return math.atan2(d.y, d.x)


def ang_lerp(a, b, t):
    d = (b - a + math.pi) % (2 * math.pi) - math.pi
    return a + d * t


def heading_vecs(h):
    f = Vector((math.cos(h), math.sin(h), 0))
    left = Vector((-math.sin(h), math.cos(h), 0))
    return f, left


# =============================================================================== the actor timeline
class Actor:
    def __init__(self, arm, spec, fps, f0, f1, ctx):
        self.arm, self.spec, self.fps, self.f0, self.f1, self.ctx = arm, spec, fps, f0, f1, ctx
        self.rig = Rig(arm, spec.get("rig_map"))
        self.N = f1 - f0 + 1
        self.poses = [None] * self.N
        self.events = []
        self.id = spec["id"]
        st = spec.get("start", [0, 0, 0])
        self.ground = ctx.get("ground")
        h = math.radians(spec.get("heading", 90))  # degrees, 0 = +X, 90 = +Y (world)
        root = Vector((st[0], st[1], 0))
        root.z = self.ground_z(root)
        f, left = heading_vecs(h)
        w = self.rig.hip_w * 0.5 * self.s
        self.state = {"root": root, "heading": h,
                      "feet": {"L": [root + left * w + Vector((0, 0, self.ankle)), h, 0.0],
                               "R": [root - left * w + Vector((0, 0, self.ankle)), h, 0.0]},
                      "last": None}
        self.attach = []   # (prop object, side, frame)
        self.surface = spec.get("surface", ctx.get("surface", "stone"))
        self.weight = spec.get("weight", 1.0)

    # world-scale helpers (armature object scale)
    @property
    def s(self):
        return self.rig.scale

    @property
    def ankle(self):
        return self.rig.ankle_h * self.s

    def ground_z(self, p):
        if self.ground is None:
            return p.z if p.z else 0.0
        hit = self.ground(Vector((p.x, p.y, 100.0)))
        return hit if hit is not None else 0.0

    def t2i(self, t):
        return int(round(t * self.fps))

    def ev(self, t, kind, pos=None, **kw):
        e = {"t": round(t, 4), "frame": self.f0 + self.t2i(t), "type": kind, "actor": self.id}
        if pos is not None:
            e["pos"] = [round(x, 3) for x in pos]
        e.update(kw)
        self.events.append(e)

    # ----------------------------------------------------------------- base actions
    def stance_pose(self, t):
        P = Pose()
        st = self.state
        P.root, P.heading = st["root"].copy(), st["heading"]
        P.feet = {k: [v[0].copy(), v[1], v[2]] for k, v in st["feet"].items()}
        P.hip = Vector((0, 0, -0.02 * self.s))
        return P

    def do_idle(self, i0, i1, a):
        breathe = a.get("breathe", 0.25)
        amp = a.get("intensity", 1.0)
        seed = U.stable_hash(self.id) % 100
        for i in range(i0, i1):
            t = i / self.fps
            P = self.stance_pose(t)
            P.hip.x += 0.012 * self.s * math.sin(2 * math.pi * 0.09 * t + seed) * amp
            P.hip.z += -0.004 * self.s * (1 + math.sin(2 * math.pi * 0.09 * t * 2 + seed))
            P.chest.y = math.radians(1.2) * math.sin(2 * math.pi * breathe * t) * amp
            P.hip_rot.z = math.radians(1.5) * math.sin(2 * math.pi * 0.09 * t + seed) * amp
            P.head = Vector((math.radians(3) * U.value_noise(t * 0.4, seed), math.radians(2) * U.value_noise(t * 0.3, seed + 3), 0))
            for s in "LR":
                P.arms[s] = Vector((math.radians(2) * math.sin(2 * math.pi * breathe * t + (0 if s == "L" else 1)), 0.1, 0.18))
            self.poses[i] = P

    def do_locomotion(self, i0, i1, a, run=False):
        rig, s = self.rig, self.s
        st = self.state
        pts = a.get("path")
        if a.get("to") is not None and not pts:
            tgt = self.ctx["resolve"](a["to"], i0 / self.fps)
            stop = a.get("stop_short", 0.8)
            d = Vector((tgt[0], tgt[1], 0)) - Vector((st["root"].x, st["root"].y, 0))
            end = Vector((st["root"].x, st["root"].y, 0)) + d * max(0.0, (d.length - stop) / max(d.length, 1e-6))
            pts = [[st["root"].x, st["root"].y], [end.x, end.y]]
        pts = [list(p) for p in pts]
        if (Vector((pts[0][0], pts[0][1], 0)) - Vector((st["root"].x, st["root"].y, 0))).length > 0.05:
            pts = [[st["root"].x, st["root"].y]] + pts
        path = Path2(pts)
        S = path.length
        T = (i1 - i0) / self.fps
        pre, post = (0.15, 0.3) if run else (0.25, 0.4)
        Tm = max(0.3, T - pre - post)
        v_cruise = S / (0.8 * Tm) if S > 0 else 0
        if "speed" in a and S > 0:
            v_cruise = a["speed"]
        v_cruise = max(v_cruise, 0.05)
        # gait parameters
        if run:
            cad, duty, lift_h, bob, lat_w, lean, elbow, arm_amp = 2.8 + 0.12 * (v_cruise - 3.5), 0.36, 0.22, -0.045, 0.35, 11, 85, 50
        else:
            cad, duty, lift_h, bob, lat_w, lean, elbow, arm_amp = min(2.3, max(1.4, 1.75 + 0.3 * (v_cruise - 1.3))), 0.62, 0.11, 0.022, 0.9, 3, 18, 26
        heavy = a.get("weight", self.weight)
        L = rig.leg_len * s
        # humans shorten steps (raise cadence) instead of crouching: cap step so hips stay near standing height
        reach = (0.95 if run else 0.985) * L
        vert = rig.hip_h * s - (0.12 if run else 0.075) * L - rig.ankle_h * s  # deepest allowed pelvis drop
        half_max = math.sqrt(max(0.01, reach ** 2 - vert ** 2))
        step_max = half_max / duty
        if v_cruise / cad > step_max:
            cad = v_cruise / step_max
        froude = v_cruise ** 2 / (G * L)
        if not run and froude > 0.5:
            self.ev(i0 / self.fps, "qc_warning", None, msg=f"walk at {v_cruise:.2f} m/s exceeds walk-run transition for leg {L:.2f} m (Froude {froude:.2f}); use run or allow more time")
        elif cad > (2.7 if not run else 3.8):
            self.ev(i0 / self.fps, "qc_warning", None, msg=f"{'walk' if not run else 'run'} needs {cad:.1f} steps/s at {v_cruise:.2f} m/s (short-legged rig): looks hurried; slow down or allow more time")
        step = v_cruise / cad
        n = max(1, round(S / step)) if S > 0.05 else 0
        step = S / n if n else 0.0
        D = duty * 2 * step
        lw = rig.hip_w * 0.5 * s * lat_w
        # distance profile s(t): trapezoid velocity, eased
        acc = 0.22 if not run else 0.18
        def dist(t):
            """Trapezoidal velocity profile (accelerate, cruise, decelerate) integrated to distance."""
            if t <= pre:
                return 0.0
            if t >= pre + Tm:
                return S
            u = (t - pre) / Tm
            if u < acc:
                x = u * u / (2 * acc)
            elif u > 1 - acc:
                x = (1 - acc) - (1 - u) ** 2 / (2 * acc)
            else:
                x = acc / 2 + (u - acc)
            return S * x / (1 - acc)
        def q_of(t):
            q = dist(t)
            if t < pre:
                q -= 0.4 * step * (1 - t / pre)
            if t > pre + Tm:
                q += 0.55 * step * min(1.0, (t - pre - Tm) / post)
            return q
        # plants per foot: [q_land, q_lift, pos, yaw]; a foot is planted while pelvis progress q is in [land, lift]
        first = a.get("lead", "R")
        other = "L" if first == "R" else "R"
        def place(sq, side):
            c = path.at(sq)
            hh = path.heading(sq)
            f_, left_ = heading_vecs(hh)
            p = c + left_ * (lw if side == "L" else -lw)
            p.z = self.ground_z(p) + self.ankle
            return p, hh
        plants = {sd: [[-1e9, 1e9, st["feet"][sd][0].copy(), st["feet"][sd][1]]] for sd in "LR"}
        if n:
            plants[first][0][1] = -0.3 * step           # lead foot lifts during the pre-roll (weight shift)
            plants[other][0][1] = D / 2 if n > 1 else 0.0
            for k in range(1, n + 1):
                sd = first if k % 2 else other
                sq = k * step
                pos, hh = place(sq, sd)
                plants[sd].append([sq - D / 2, sq + D / 2, pos, hh])
            last_side = first if n % 2 else other
            close = other if last_side == first else first
            pos, hh = place(S, close)
            plants[close].append([S + 0.35 * step, 1e9, pos, hh])
            plants[last_side][-1][1] = 1e9
            for sd in "LR":
                pl = plants[sd]
                for j in range(1, len(pl)):
                    pl[j][0] = max(pl[j][0], pl[j - 1][1] + 0.15 * step)
        land_seen = {"L": 0, "R": 0}
        speed_prev = 0.0
        for i in range(i0, i1):
            t = (i - i0) / self.fps
            q = q_of(t)
            sd = dist(t)
            c = path.at(sd)
            c.z = self.ground_z(c)
            h = path.heading(min(max(sd, 0.3), max(S - 0.3, 0.3))) if S > 0.6 else st["heading"]
            if t < pre:
                h = ang_lerp(st["heading"], h, U.smoothstep(t / pre))
            P = Pose()
            P.root, P.heading = c, h
            f, left = heading_vecs(h)
            planted = {}
            rel = {}
            for side in "LR":
                pl = plants[side]
                j = max(k for k in range(len(pl)) if pl[k][0] <= q) if any(pp[0] <= q for pp in pl) else 0
                land, lift, pos, yaw = pl[j]
                if q <= lift:  # planted
                    planted[side] = 1.0
                    stance_u = (q - land) / max(1e-6, lift - land) if lift < 1e8 and land > -1e8 else 0.5
                    pitch, raise_ = 0.0, 0.0
                    if lift < 1e8 and stance_u > 0.78:
                        k = (stance_u - 0.78) / 0.22
                        pitch = -math.radians(22) * k
                        raise_ = rig.foot_len * s * 0.55 * math.sin(-pitch)
                    if land > -1e8 and stance_u < 0.12 and j > 0:
                        pitch = math.radians(12) * (1 - stance_u / 0.12)
                    P.feet[side] = [pos + Vector((0, 0, raise_)), yaw, pitch]
                    if j > land_seen[side] and land > -1e8:
                        land_seen[side] = j
                        self.ev(i / self.fps, "footstep", pos, side=side, surface=self.surface,
                                intensity=round(min(1.5, 0.45 + 0.18 * v_cruise) * heavy, 2), run=run)
                else:  # swing toward next plant
                    planted[side] = 0.0
                    nland, _, npos, nyaw = pl[j + 1] if j + 1 < len(pl) else pl[j]
                    u = (q - lift) / max(1e-6, nland - lift)
                    u = max(0.0, min(1.0, u))
                    e = U.ease_in_out(u)
                    p = pos.lerp(npos, e)
                    p.z += lift_h * s * math.sin(math.pi * min(1.0, u * 1.08)) * (0.6 + 0.4 * min(1, step / 0.6))
                    pitch = -math.radians(18) * (1 - u) ** 2 + math.radians(12) * U.smoothstep((u - 0.7) / 0.3)
                    P.feet[side] = [p, ang_lerp(yaw, nyaw, e), pitch]
                rel[side] = (P.feet[side][0] - c).dot(f) / max(step, 0.15)
            # pelvis
            sep = abs(rel["L"] - rel["R"])
            vel = (dist(t + 0.5 / self.fps) - dist(t - 0.5 / self.fps)) * self.fps
            accel = (vel - speed_prev) * self.fps
            speed_prev = vel
            gait = min(1.0, vel / max(v_cruise, 1e-3))
            # inverted-pendulum pelvis: as high as the planted legs can reach (natural bob emerges)
            stand = c.z + rig.hip_h * s - (0.07 if run else 0.015) * s
            hz = stand
            for side in "LR":
                if planted[side]:
                    hj = c + left * (rig.hip_w * 0.5 * s * (1 if side == "L" else -1))
                    ank = P.feet[side][0]
                    dh = (Vector((ank.x, ank.y, 0)) - Vector((hj.x, hj.y, 0))).length
                    hz = min(hz, ank.z + math.sqrt(max(0.0, reach ** 2 - dh * dh)) + (rig.hip_h - rig.thigh_h) * s)
            if run:
                both_off = 1.0 - max(planted.values())
                hz = hz - 0.03 * s * (1 - both_off) * gait + 0.025 * s * both_off * gait
            P.hip = Vector((0.018 * s * (planted.get("L", 0) - planted.get("R", 0)) * (0.5 if run else 1.0) * gait,
                            0.0, hz - (c.z + rig.hip_h * s)))
            P.hip_rot = Vector((-math.radians(7 if not run else 10) * (rel["L"] - rel["R"]) * 0.5,
                                math.radians(lean * 0.4) * gait,
                                math.radians(3) * (planted.get("R", 0) - planted.get("L", 0)) * gait))
            P.spine = Vector((-P.hip_rot.x * 0.5, math.radians(lean * 0.6) * gait + max(-0.1, min(0.15, accel * 0.012)), 0))
            P.chest = Vector((-P.hip_rot.x * 0.6, math.radians(lean * 0.3) * gait, -P.hip_rot.z * 0.5))
            P.head = Vector((0, -(P.spine.y + P.chest.y + P.hip_rot.y) * 0.7, -P.chest.z))
            for side, opp in (("L", "R"), ("R", "L")):
                sw = math.radians(arm_amp) * rel[opp] * gait
                P.arms[side] = Vector((sw + math.radians(3), 0.12, math.radians(elbow) * (0.6 + 0.4 * max(0, rel[opp])) * max(gait, 0.3) + 0.12))
            self.poses[i] = P
        # update state
        endP = self.poses[i1 - 1]
        st["root"], st["heading"] = endP.root.copy(), endP.heading
        st["feet"] = {k: [v[0].copy(), v[1], 0.0] for k, v in endP.feet.items()}

    def do_turn(self, i0, i1, a):
        st = self.state
        if "face" in a:
            tgt = Vector(self.ctx["resolve"](a["face"], i0 / self.fps))
            d = tgt - st["root"]
            target_h = math.atan2(d.y, d.x)
        else:
            target_h = st["heading"] + math.radians(a.get("angle", 90))
        h0 = st["heading"]
        T = (i1 - i0) / self.fps
        lead = "L" if ((target_h - h0 + math.pi) % (2 * math.pi) - math.pi) > 0 else "R"
        order = [(lead, 0.08, 0.55), ("R" if lead == "L" else "L", 0.45, 0.92)]
        w = self.rig.hip_w * 0.5 * self.s
        start_feet = {k: [v[0].copy(), v[1], v[2]] for k, v in st["feet"].items()}
        root = st["root"].copy()
        for i in range(i0, i1):
            u = (i - i0) / max(1, (i1 - i0 - 1))
            P = Pose()
            P.root = root.copy()
            P.heading = ang_lerp(h0, target_h, U.ease_in_out(min(1, u * 1.15)))
            f, left = heading_vecs(target_h)
            for side, a0, a1 in order:
                goal = root + (left * (w if side == "L" else -w))
                goal.z = self.ground_z(goal) + self.ankle
                p0, y0, _ = start_feet[side]
                k = U.smoothstep((u - a0) / (a1 - a0))
                p = p0.lerp(goal, k)
                p.z += 0.07 * self.s * math.sin(math.pi * k) if 0 < k < 1 else 0
                P.feet[side] = [p, ang_lerp(y0, target_h, k), 0.0]
                if a1 * 0.98 <= u and side + "_done" not in a:
                    a[side + "_done"] = True
                    self.ev(i / self.fps, "footstep", p, side=side, surface=self.surface, intensity=0.4 * self.weight)
            P.hip = Vector((0, 0, -0.03 * self.s * math.sin(math.pi * u)))
            P.chest = Vector(((target_h - P.heading) * 0.25, 0, 0))
            P.head = Vector(((target_h - P.heading) * 0.45, 0, 0))
            self.poses[i] = P
        st["heading"] = target_h
        st["feet"] = {k: [v[0].copy(), v[1], 0.0] for k, v in self.poses[i1 - 1].feet.items()}

    def do_jump(self, i0, i1, a):
        rig, s, st = self.rig, self.s, self.state
        height = a.get("height", 0.45) * s
        fwd = a.get("distance", 0.0)
        to = a.get("to")
        h = st["heading"]
        f, left = heading_vecs(h)
        start = st["root"].copy()
        if to is not None:
            end = Vector(self.ctx["resolve"](to, i0 / self.fps))
            end.z = 0
        else:
            end = start + f * fwd
        end.z = self.ground_z(end)
        t_ant, t_push = 0.32, 0.12
        t_air = 2 * math.sqrt(2 * max(height, 0.05) / G) + max(0.0, (end.z - start.z)) * 0.2
        t_land, t_rec = 0.12, 0.45
        T = (i1 - i0) / self.fps
        w = rig.hip_w * 0.5 * s
        crouch = 0.22 * rig.leg_len * s
        land_comp = min(0.3, 0.12 + 0.1 * height) * rig.leg_len * s
        t_takeoff = t_ant + t_push
        t_touch = t_takeoff + t_air
        sf = {k: [v[0].copy(), v[1], v[2]] for k, v in st["feet"].items()}
        ef = {"L": end + left * w + Vector((0, 0, self.ankle)), "R": end - left * w + Vector((0, 0, self.ankle))}
        self.ev(t_takeoff + i0 / self.fps, "jump_takeoff", start, intensity=1.0)
        self.ev(t_touch + i0 / self.fps, "land", end, intensity=round(min(2.0, 0.6 + height * 1.6) * self.weight, 2), surface=self.surface)
        for i in range(i0, i1):
            t = (i - i0) / self.fps
            P = Pose()
            P.heading = h
            if t < t_takeoff:
                P.root = start.copy()
                if t < t_ant:
                    k = U.ease_in_out(t / t_ant)
                    P.hip.z = -crouch * k
                    P.spine.y, P.chest.y = math.radians(18) * k, math.radians(10) * k
                    for sd in "LR":
                        P.arms[sd] = Vector((-math.radians(45) * k, 0.15, math.radians(20)))
                else:
                    k = (t - t_ant) / t_push
                    P.hip.z = -crouch * (1 - k) + 0.04 * s * k
                    P.spine.y = math.radians(18) * (1 - k) - math.radians(4) * k
                    for sd in "LR":
                        P.arms[sd] = Vector((-math.radians(45) + math.radians(160) * U.smoothstep(k), 0.2, math.radians(25)))
                P.feet = {k2: [v[0].copy(), v[1], -math.radians(25) * max(0, (t - t_ant) / t_push) if t > t_ant else 0.0] for k2, v in sf.items()}
            elif t < t_touch:
                u = (t - t_takeoff) / t_air
                P.root = start.lerp(end, u)
                apex = height * 4 * u * (1 - u)
                P.root.z = start.z + (end.z - start.z) * u
                P.hip.z = 0.04 * s * (1 - u) + apex
                tuck = math.sin(math.pi * u)
                for sd in "LR":
                    base = (start.lerp(end, u)) + (left * (w if sd == "L" else -w))
                    foot = base + Vector((0, 0, self.ankle + apex + 0.04 * s + 0.35 * rig.leg_len * s * tuck))
                    foot += f * (0.1 * s * tuck)
                    P.feet[sd] = [foot, h, math.radians(10) * tuck]
                    P.arms[sd] = Vector((math.radians(115) * (1 - u) + math.radians(20), 0.35 + 0.3 * tuck, math.radians(30)))
                P.spine.y = math.radians(-4 + 12 * u)
            else:
                P.root = end.copy()
                tl = t - t_touch
                if tl < t_land:
                    k = U.ease_in_out(tl / t_land)
                    comp = land_comp * k
                else:
                    k = min(1.0, (tl - t_land) / t_rec)
                    comp = land_comp * (1 - U.ease_in_out(k)) - 0.02 * s * math.sin(math.pi * k)  # overshoot
                P.hip.z = -comp
                P.spine.y = math.radians(20) * comp / max(land_comp, 1e-6)
                P.feet = {sd: [ef[sd].copy(), h, 0.0] for sd in "LR"}
                for sd in "LR":
                    P.arms[sd] = Vector((math.radians(25) * comp / max(land_comp, 1e-6) + 0.05, 0.4 * comp / max(land_comp, 1e-6) + 0.1, math.radians(40)))
            P.head = Vector((0, -P.spine.y * 0.6, 0))
            self.poses[i] = P
        st["root"] = end.copy()
        st["feet"] = {sd: [ef[sd].copy(), h, 0.0] for sd in "LR"}

    def do_kneel(self, i0, i1, a, rise=False):
        rig, s, st = self.rig, self.s, self.state
        side = a.get("knee", "R")
        front = "L" if side == "R" else "R"
        h = st["heading"]
        f, left = heading_vecs(h)
        root = st["root"].copy()
        w = rig.hip_w * 0.5 * s
        l1, l2 = rig.leg[side][0] * s, rig.leg[side][1] * s
        hip_k = l1 * 0.92 + 0.05 * s
        stand_feet = {k: [v[0].copy(), v[1], v[2]] for k, v in st["feet"].items()}
        kf = {front: [root + f * 0.42 * s + left * (w if front == "L" else -w) + Vector((0, 0, self.ankle)), h, 0.0],
              side: [root - f * (l2 * 0.9) + left * (w if side == "L" else -w) + Vector((0, 0, 0.07 * s + self.ground_z(root))), h, -math.radians(55)]}
        kf[front][0].z = self.ground_z(kf[front][0]) + self.ankle
        dur = a.get("down", 0.9)
        n = i1 - i0
        for i in range(i0, i1):
            t = (i - i0) / self.fps
            k = U.ease_in_out(min(1.0, t / dur))
            if rise:
                k = 1 - k
            P = Pose()
            P.root, P.heading = root.copy(), h
            for sd in "LR":
                a0, a1 = stand_feet[sd], kf[sd]
                kk = U.smoothstep(k * 1.6) if sd == front else U.smoothstep(k * 1.3 - 0.2)
                p = a0[0].lerp(a1[0], kk)
                if sd == front:
                    p.z += 0.08 * s * math.sin(math.pi * min(1, k * 1.6))
                P.feet[sd] = [p, h, a1[2] * kk]
            P.hip.z = (hip_k - rig.hip_h * s) * k
            P.hip.y = -0.05 * s * k
            P.spine.y, P.chest.y = math.radians(8) * k, math.radians(6) * k
            P.head.y = math.radians(10) * k
            for sd in "LR":
                P.arms[sd] = Vector((math.radians(10) * k, 0.12, math.radians(30) * k + 0.15))
            self.poses[i] = P
            if not rise and abs(t - dur) < 0.5 / self.fps:
                self.ev(i / self.fps, "knee_impact", kf[side][0], surface=self.surface, intensity=0.6)
        st["feet"] = {sd: [self.poses[i1 - 1].feet[sd][0].copy(), h, 0.0] for sd in "LR"}

    def do_fall(self, i0, i1, a):
        rig, s, st = self.rig, self.s, self.state
        h = st["heading"]
        f, left = heading_vecs(h)
        back = -1 if a.get("direction", "back") == "back" else 1
        root0 = st["root"].copy()
        dur = a.get("duration", 0.9)
        for i in range(i0, i1):
            t = (i - i0) / self.fps
            k = min(1.0, t / dur)
            kk = k * k  # gravity-like acceleration
            P = Pose()
            P.heading = h
            P.root = root0 + f * (back * 0.5 * s * kk)
            P.hip.z = -(rig.hip_h * s - 0.14 * s) * kk + (0.03 * s * math.sin(math.pi * min(1, (k - 0.85) / 0.15)) if k > 0.85 else 0)
            P.hip_rot.y = -back * math.radians(70) * U.smoothstep(k)
            P.spine.y = -back * math.radians(10) * k
            for sd in "LR":
                p = st["feet"][sd][0] + f * (-back * 0.45 * s * U.smoothstep(k))
                p.z = self.ground_z(p) + self.ankle
                P.feet[sd] = [p, h, math.radians(20) * k]
                P.arms[sd] = Vector((math.radians(60) * math.sin(math.pi * k), 0.5 * k + 0.1, math.radians(30)))
            self.poses[i] = P
            if abs(t - dur) < 0.5 / self.fps:
                self.ev(i / self.fps, "body_fall", P.root, surface=self.surface, intensity=1.3 * self.weight)
        st["root"] = self.poses[i1 - 1].root.copy()

    def do_clip(self, i0, i1, a):
        """Mocap / existing action played as base layer (anatomical rotations from rigging.retarget)."""
        data = self.ctx["clips"].get(a["clip"])
        if data is None:
            raise RuntimeError(f"clip {a['clip']} not loaded (actions[].clip must reference an entry in actors[].clips)")
        st = self.state
        h0 = st["heading"]
        speed = a.get("speed", 1.0)
        nfr = len(data["frames"])
        off0 = Vector(data["hips"][0])
        for i in range(i0, i1):
            k = min(nfr - 1, int((i - i0) * speed * data["fps"] / self.fps)) if not a.get("loop") else int((i - i0) * speed * data["fps"] / self.fps) % nfr
            P = self.stance_pose(0)
            P.hip = Vector((0, 0, 0))  # mocap supplies its own pelvis height
            P.heading = h0
            P.clip = {c: Quaternion(q) for c, q in data["frames"][k].items()}
            hp = Vector(data["hips"][k]) - Vector((off0.x, off0.y, 0))
            f, left = heading_vecs(h0)
            P.root = st["root"] + (f * hp.y + left * hp.x) * (1 if a.get("root_motion", True) else 0)
            P.clip_hip = Vector((0, 0, hp.z))
            P.feet = {}
            self.poses[i] = P
        st["root"] = self.poses[i1 - 1].root.copy()

    # ----------------------------------------------------------------- layers
    def envelope(self, t, t0, t1, fin=0.3, fout=0.4):
        if t < t0 or t > t1:
            return 0.0
        return U.smoothstep((t - t0) / fin) * U.smoothstep((t1 - t) / fout)

    def layer(self, a, i0, i1):
        typ = a["type"]
        T0, T1 = i0 / self.fps, i1 / self.fps
        if typ == "look_at":
            for i in range(i0, min(i1, self.N)):
                P = self.poses[i]
                t = i / self.fps
                w = self.envelope(t, T0, T1, a.get("fade", 0.35), a.get("fade", 0.35)) * a.get("weight", 1.0)
                tgt = Vector(self.ctx["resolve"](a["target"], t + self.f0 / self.fps * 0))
                eye = P.root + Vector((0, 0, self.rig.height * self.s * 0.93))
                d = tgt - eye
                f, left = heading_vecs(P.heading)
                yaw = math.atan2(d.dot(left), d.dot(f))
                pitch = -math.atan2(d.z, math.hypot(d.dot(f), d.dot(left)))  # forward(down)+
                yaw = max(-1.4, min(1.4, yaw)) * w
                pitch = max(-0.7, min(0.9, pitch)) * w
                P.chest.x += yaw * 0.2
                P.neck.x += yaw * 0.3
                P.head.x += yaw * 0.5
                P.neck.y += pitch * 0.4
                P.head.y = P.head.y * (1 - w) + pitch * 0.6
        elif typ in ("reach", "pickup", "point"):
            side = a.get("hand", "R")
            grab_t = T0 + a.get("reach_time", 0.6)
            obj_name = a.get("target")
            for i in range(i0, min(i1, self.N)):
                P = self.poses[i]
                t = i / self.fps
                tgt = Vector(self.ctx["resolve"](obj_name, t))
                if typ == "point":
                    sh = P.root + Vector((0, 0, self.rig.height * self.s * 0.8))
                    tgt = sh + (tgt - sh).normalized() * self.rig.leg_len * self.s * 0.75
                if typ == "pickup" and t >= grab_t:
                    raise_k = U.smoothstep((t - grab_t - 0.25) / 0.8) * a.get("raise", 1.0)
                    f, left = heading_vecs(P.heading)
                    up_pos = P.root + f * 0.35 * self.s + Vector((0, 0, self.rig.height * self.s * 0.78))
                    tgt = self.ctx["resolve"](obj_name, grab_t)
                    tgt = Vector(tgt).lerp(up_pos, raise_k)
                w = self.envelope(t, T0, T1 if typ != "pickup" else 1e9, 0.5, 0.5)
                P.hand_ik[side] = (tgt, w)
                low = max(0.0, (self.rig.height * self.s * 0.55 - (tgt.z - P.root.z)))
                P.spine.y += w * min(0.5, low * 0.6)
                P.chest.y += w * min(0.3, low * 0.4)
            if typ == "pickup":
                self.attach.append((obj_name, side, self.f0 + int(grab_t * self.fps)))
                self.ev(grab_t, "grab", self.ctx["resolve"](obj_name, grab_t), item=obj_name)
        elif typ == "react":
            amt = a.get("intensity", 1.0)
            for i in range(i0, min(i1, self.N)):
                P = self.poses[i]
                t = i / self.fps - T0
                atk = 0.12
                if t < atk:
                    k = U.smoothstep(t / atk) * 1.15
                elif t < atk + 0.1:
                    k = 1.15 - 0.15 * (t - atk) / 0.1
                else:
                    k = max(0.0, 1 - (t - atk - 0.1) / max(0.2, (T1 - T0) - atk - 0.1)) ** 0.7
                k *= amt
                P.hip.y -= 0.09 * self.s * k
                P.spine.y -= math.radians(10) * k
                P.chest.y -= math.radians(8) * k
                P.head.y -= math.radians(12) * k
                for s in "LR":
                    P.arms[s] = P.arms[s].lerp(Vector((math.radians(55), 0.35, math.radians(95))), min(1, k))
                P.face["browDownLeft"] = P.face["browDownRight"] = min(1, k)
                P.face["jawOpen"] = min(1, 0.6 * k)
            self.ev(T0, "react", None, intensity=amt)
        elif typ == "strike":
            side = a.get("hand", "R")
            weapon = a.get("weapon", "fist")
            ant, hit, hold, rec = a.get("anticipation", 0.22), a.get("strike", 0.09), 0.06, 0.4
            sgn = 1 if side == "L" else -1
            for i in range(i0, min(i1, self.N)):
                P = self.poses[i]
                t = i / self.fps - T0
                if t < ant:
                    k = U.ease_in_out(t / ant)
                    sw, fl, out, cy = -0.5 * k, 2.0 * k, 0.25, -0.35 * sgn * k
                elif t < ant + hit:
                    k = U.smoothstep((t - ant) / hit)
                    sw, fl, out, cy = -0.5 + (1.95 if weapon == "fist" else 2.4) * k, 2.0 - 1.85 * k, 0.25 - 0.1 * k, (-0.35 + 0.8 * k) * sgn
                elif t < ant + hit + hold:
                    sw, fl, out, cy = (1.45 if weapon == "fist" else 1.9), 0.15, 0.15, 0.45 * sgn
                else:
                    k = U.ease_in_out(min(1, (t - ant - hit - hold) / rec))
                    sw, fl, out, cy = (1.45 if weapon == "fist" else 1.9) * (1 - k), 0.15 + 0.1 * k, 0.15, 0.45 * sgn * (1 - k)
                if weapon != "fist":
                    sw = sw if t >= ant else 2.6 * U.ease_in_out(t / ant)  # overhead wind-up
                P.arms[side] = Vector((sw, out, fl))
                P.chest.x += cy * 0.6
                P.spine.x += cy * 0.4
                P.hip_rot.x += cy * 0.25
                P.spine.y += 0.15 if (ant <= t < ant + hit + hold) else 0.0
            self.ev(T0 + ant + hit, "strike_contact", None, hand=side, weapon=weapon, target=a.get("target"), intensity=a.get("intensity", 1.0))
            if a.get("target") in self.ctx.get("actor_ids", []):
                self.ctx["auto_reacts"].append({"actor": a["target"], "type": "react", "start": (i0 / self.fps) + ant + hit, "end": (i0 / self.fps) + ant + hit + 0.9, "intensity": a.get("intensity", 1.0)})
        elif typ == "face":
            for i in range(i0, min(i1, self.N)):
                t = i / self.fps
                w = self.envelope(t, T0, T1, 0.2, 0.3)
                for k, v in a.get("shapes", {}).items():
                    self.poses[i].face[k] = max(self.poses[i].face.get(k, 0), v * w)
        elif typ == "gesture":
            side = a.get("hand", "R")
            for i in range(i0, min(i1, self.N)):
                t = i / self.fps
                w = self.envelope(t, T0, T1, 0.3, 0.4)
                P = self.poses[i]
                P.arms[side] = P.arms[side].lerp(Vector((math.radians(70), 0.25, math.radians(60))), w)
        else:
            raise RuntimeError(f"unknown action type {typ}")

    # ----------------------------------------------------------------- build all
    def build(self, actions):
        base = [a for a in actions if a["type"] in ("idle", "walk", "run", "turn", "jump", "kneel", "stand", "fall", "clip")]
        layers = [a for a in actions if a not in base]
        base.sort(key=lambda a: a["start"])
        cur = 0
        last = {"type": None}
        def fill_idle(i0, i1):
            if i1 <= i0:
                return
            if last["type"] in ("kneel", "fall") and i0 > 0 and self.poses[i0 - 1] is not None:
                import copy
                src = self.poses[i0 - 1]
                for i in range(i0, i1):  # hold the low pose, keep it alive with breathing
                    P = copy.deepcopy(src)
                    P.chest.y += math.radians(1.2) * math.sin(2 * math.pi * 0.25 * i / self.fps)
                    self.poses[i] = P
            else:
                self.do_idle(i0, i1, {})
        for a in base:
            i0 = max(0, self.t2i(a["start"]))
            i1 = min(self.N, self.t2i(a.get("end", a["start"] + 2)) + 1)
            if i0 > cur:
                fill_idle(cur, i0)
            i0 = max(i0, cur)
            if i1 <= i0:
                continue
            typ = a["type"]
            if typ == "idle":
                self.do_idle(i0, i1, a)
            elif typ in ("walk", "run"):
                self.do_locomotion(i0, i1, a, run=(typ == "run"))
            elif typ == "turn":
                self.do_turn(i0, i1, a)
            elif typ == "jump":
                self.do_jump(i0, i1, a)
            elif typ == "kneel":
                self.do_kneel(i0, i1, a)
                self.state["kneel"] = a
            elif typ == "stand":
                self.do_kneel(i0, i1, self.state.get("kneel", {}), rise=True)
            elif typ == "fall":
                self.do_fall(i0, i1, a)
            elif typ == "clip":
                self.do_clip(i0, i1, a)
            cur = i1
            last["type"] = typ
        if cur < self.N:
            fill_idle(cur, self.N)
        # copy poses so layers can modify independently
        import copy
        self.poses = [copy.deepcopy(p) for p in self.poses]
        for a in layers:
            i0 = max(0, self.t2i(a["start"]))
            i1 = min(self.N, self.t2i(a.get("end", a["start"] + 1.5)) + 1)
            self.layer(a, i0, i1)
        self.auto_face()
        self.smooth()

    def auto_face(self):
        rnd = random.Random(U.stable_hash(self.id) & 0xffff)
        t, T = 1.0, self.N / self.fps
        while t < T:
            i = self.t2i(t)
            for k in range(-2, 4):
                if 0 <= i + k < self.N:
                    v = [0.3, 0.8, 1.0, 0.8, 0.4, 0.1][k + 2]
                    self.poses[i + k].face["eyeBlinkLeft"] = max(self.poses[i + k].face.get("eyeBlinkLeft", 0), v)
                    self.poses[i + k].face["eyeBlinkRight"] = max(self.poses[i + k].face.get("eyeBlinkRight", 0), v)
            t += rnd.uniform(2.2, 5.5)
        for t, v in self.ctx.get("lipsync", {}).get(self.id, []):
            i = self.t2i(t)
            if 0 <= i < self.N:
                self.poses[i].face["jawOpen"] = max(self.poses[i].face.get("jawOpen", 0), v)

    def smooth(self):
        """Light 3-tap smoothing of pelvis/spine channels to remove C1 discontinuities at segment joins."""
        for attr in ("hip", "hip_rot", "spine", "chest", "neck", "head"):
            for _ in range(2 if attr == "hip" else 1):
                vals = [getattr(p, attr).copy() for p in self.poses]
                for i in range(1, self.N - 1):
                    setattr(self.poses[i], attr, (vals[i - 1] + vals[i] * 2 + vals[i + 1]) / 4)

    # ----------------------------------------------------------------- bake
    def bake(self, springs=True, wind=None):
        rig, arm = self.rig, self.arm
        m = rig.map
        frames = list(range(self.f0, self.f1 + 1))
        obj_loc, obj_rot = [], []
        rot_keys = {n: [] for n in rig.order}
        loc_keys = []
        hips = m["hips"]
        objscale = arm.matrix_world.to_scale()
        S = Matrix.Diagonal((*objscale, 1.0))
        spring_state = {}
        chains = self.chains() if springs else []
        hand_mats = {}
        self.head_world, self.hips_world, self.head_top = [], [], []
        rest_h = rig.rest[hips]
        for idx, P in enumerate(self.poses):
            # object transform: ground point + heading
            yaw = P.heading - rig.rest_heading
            hipoff_world = Vector((0, 0, 0))
            Mo = Matrix.Translation(P.root) @ Matrix.Rotation(yaw, 4, "Z") @ S
            Mo_inv = Mo.inverted()
            obj_loc.append(P.root.copy())
            obj_rot.append(yaw)
            basis = {}
            # hips: translation offset in armature space
            off = rig.R * (-P.hip.x / rig.scale) + rig.F * (P.hip.y / rig.scale) + rig.Up * (P.hip.z / rig.scale)
            if P.clip_hip is not None:
                off += rig.Up * (P.clip_hip.z / rig.scale)
            hr = rig.rot_up(P.hip_rot.x, P.hip_rot.y, P.hip_rot.z)
            Bh = rig.local("hips", hr)
            Bh.translation = rest_h.to_3x3().inverted() @ off
            basis[hips] = Bh
            if P.clip:
                for c, q in P.clip.items():
                    if c in m and c != "hips":
                        basis[m[c]] = rig.local(c, q)
                    elif c == "hips":
                        B = rig.local("hips", q @ hr)
                        B.translation = Bh.translation
                        basis[hips] = B
            else:
                for c, v in (("spine", P.spine), ("chest", P.chest), ("neck", P.neck), ("head", P.head)):
                    if c in m:
                        basis[m[c]] = rig.local(c, rig.rot_up(v.x, v.y, v.z))
                for sd in "LR":
                    a = P.arms[sd]
                    if f"upperarm.{sd}" in m:
                        basis[m[f"upperarm.{sd}"]] = rig.local(f"upperarm.{sd}", rig.arm_upper(sd, a.x, a.y))
                    if f"forearm.{sd}" in m:
                        basis[m[f"forearm.{sd}"]] = rig.local(f"forearm.{sd}", rig.arm_lower(sd, a.z))
                    if f"clavicle.{sd}" in m:
                        sh = max(0.0, a.x - 1.2) * 0.25 + max(0.0, a.y - 0.5) * 0.2
                        basis[m[f"clavicle.{sd}"]] = rig.local(f"clavicle.{sd}", Quaternion(rig.F, sh * (1 if sd == "L" else -1)))
                for fn in rig.fingers:  # relaxed curl
                    b = rig.bones[fn]
                    basis[fn] = Quaternion(Vector((1, 0, 0)), 0.18 if "thumb" not in fn.lower() else 0.08).to_matrix().to_4x4()
            pose = rig.evaluate(basis)
            # legs IK
            for sd in "LR":
                if sd not in P.feet:
                    continue
                ank_w, fyaw, fpitch = P.feet[sd]
                T = Mo_inv @ ank_w
                th, sh, ft = m[f"thigh.{sd}"], m[f"shin.{sd}"], m[f"foot.{sd}"]
                A = pose[th].translation
                l1, l2 = rig.leg[sd]
                rel_yaw = fyaw - P.heading
                pole = Quaternion(rig.Up, rel_yaw) @ rig.F
                K, Tc, perp = two_bone(A, T, l1, l2, pole)
                knee_rest = rig.rest[sh].translation - rig.rest[th].translation
                ank_rest = rig.rest[ft].translation - rig.rest[sh].translation
                n_rest = knee_rest.cross(rig.F)
                n_des = (K - A).cross(perp)
                R1 = frame_rot(knee_rest, n_rest, K - A, n_des)
                basis[th] = rig.basis_for(th, pose, R1 @ rig.rest[th].to_3x3())
                pose = rig.evaluate(basis)
                R2 = frame_rot(ank_rest, ank_rest.cross(rig.F), Tc - K, (Tc - K).cross(perp))
                basis[sh] = rig.basis_for(sh, pose, R2 @ rig.rest[sh].to_3x3())
                pose = rig.evaluate(basis)
                Rf = Quaternion(rig.Up, rel_yaw).to_matrix() @ Quaternion(rig.R, fpitch).to_matrix()
                if fpitch < -0.2 and f"toe.{sd}" in m:  # toes stay on ground at heel-off / kneel
                    tn = m[f"toe.{sd}"]
                    basis[tn] = Quaternion(rig.bones[tn].matrix_local.to_3x3().inverted() @ rig.R, -fpitch * 0.8).to_matrix().to_4x4()
                basis[ft] = rig.basis_for(ft, pose, Rf @ rig.rest[ft].to_3x3())
            pose = rig.evaluate(basis)
            # hand IK (reach/pickup/point)
            for sd, (tw, w) in P.hand_ik.items():
                if w <= 1e-3 or f"upperarm.{sd}" not in m:
                    continue
                ua, fa, hd = m[f"upperarm.{sd}"], m[f"forearm.{sd}"], m[f"hand.{sd}"]
                A = pose[ua].translation
                l1 = (rig.rest[fa].translation - rig.rest[ua].translation).length
                l2 = (rig.rest[hd].translation - rig.rest[fa].translation).length
                Tt = Mo_inv @ tw
                cur_hand = pose[hd].translation
                Tt = cur_hand.lerp(Tt, w)
                sign = 1 if sd == "L" else -1
                pole = (-rig.R * sign * 0.4 - rig.Up * 0.8 - rig.F * 0.3)
                K, Tc, perp = two_bone(A, Tt, l1, l2, pole)
                up_rest = rig.rest[fa].translation - A if False else (rig.rest[fa].translation - rig.rest[ua].translation)
                lo_rest = rig.rest[hd].translation - rig.rest[fa].translation
                # rest frames: use current (FK) pose as reference so twist stays plausible
                cur_K = pose[fa].translation
                R1 = frame_rot(cur_K - A, (cur_K - A).cross(rig.F), K - A, (K - A).cross(perp))
                basis[ua] = rig.basis_for(ua, pose, R1 @ pose[ua].to_3x3())
                pose = rig.evaluate(basis)
                cur_K, cur_H = pose[fa].translation, pose[hd].translation
                R2 = frame_rot(cur_H - cur_K, (cur_H - cur_K).cross(rig.F), Tc - K, (Tc - K).cross(perp))
                basis[fa] = rig.basis_for(fa, pose, R2 @ pose[fa].to_3x3())
                pose = rig.evaluate(basis)
            # secondary chains
            for ch in chains:
                self.spring_step(ch, pose, basis, Mo, spring_state, idx, wind)
            pose = rig.evaluate(basis) if chains else pose
            for sd in "LR":
                if f"hand.{sd}" in m:
                    hand_mats.setdefault(sd, []).append(Mo @ pose[m[f"hand.{sd}"]])
            hb = m.get("head", m.get("neck", hips))
            self.head_world.append(Mo @ pose[hb].translation)
            self.head_top.append(Mo @ (pose[hb] @ Vector((0, rig.bones[hb].length, 0))))
            self.hips_world.append(Mo @ pose[hips].translation)
            for n in rig.order:
                B = basis.get(n)
                rot_keys[n].append(B.to_quaternion() if B is not None else Quaternion())
            loc_keys.append(basis[hips].translation.copy())
        # write fcurves
        arm.rotation_mode = "XYZ"
        U.set_vec_keys(arm, "location", frames, obj_loc)
        U.set_keys(arm, "rotation_euler", 2, frames, obj_rot_unwrap(obj_rot))
        for n, qs in rot_keys.items():
            if all(abs(q.w - 1) < 1e-6 for q in qs):
                continue
            pb = arm.pose.bones[n]
            pb.rotation_mode = "QUATERNION"
            qs = U.quat_continuity(qs)
            U.set_vec_keys(arm, f'pose.bones["{n}"].rotation_quaternion', frames, [tuple(q) for q in qs])
        U.set_vec_keys(arm, f'pose.bones["{hips}"].location', frames, [tuple(v) for v in loc_keys])
        self.hand_mats = hand_mats
        return frames

    # ----------------------------------------------------------------- springs
    def chains(self):
        rig = self.rig
        mapped = set(rig.map.values()) | set(rig.fingers)
        out = []
        for n in rig.order:
            p = rig.parent[n]
            if n in mapped or p is None or p not in mapped:
                continue
            lname = n.lower()
            if any(k in lname for k in ("eye", "jaw", "teeth", "tongue", "twist", "ik", "pole", "weapon", "prop")):
                continue
            chain = [n]
            cur = n
            while True:
                kids = [c.name for c in rig.bones[cur].children if c.name not in mapped]
                if len(kids) != 1:
                    break
                cur = kids[0]
                chain.append(cur)
            cfg = self.spec.get("springs", {})
            out.append({"bones": chain, "stiff": cfg.get("stiffness", 35.0), "damp": cfg.get("damping", 6.0),
                        "grav": cfg.get("gravity", 1.0), "back": "cape" in lname or "cloak" in lname})
        return out

    def spring_step(self, ch, pose, basis, Mo, state, idx, wind):
        rig = self.rig
        dt = 1.0 / self.fps
        Mo_inv = Mo.inverted()
        for k, n in enumerate(ch["bones"]):
            pose = rig.evaluate(basis) if k else pose
            b = rig.bones[n]
            parent = rig.parent[n]
            chain_m = pose[parent] @ rig.rest[parent].inverted() @ rig.rest[n] if parent else rig.rest[n]
            head_w = Mo @ chain_m.translation
            goal_w = Mo @ (chain_m @ Vector((0, b.length, 0)))
            key = (n,)
            if key not in state:
                state[key] = [goal_w.copy(), Vector((0, 0, 0)), goal_w.copy()]
            p, v, prev_goal = state[key]
            v_goal = (goal_w - prev_goal) / dt
            L = (goal_w - head_w).length
            sub = 4
            for _ in range(sub):
                h = dt / sub
                force = (goal_w - p) * ch["stiff"] - (v - v_goal) * ch["damp"] - v * 0.8 + Vector((0, 0, -G * 0.25 * ch["grav"]))
                if wind:
                    t = (self.f0 + idx) / self.fps
                    gust = 0.6 + 0.4 * math.sin(t * 1.7) * math.sin(t * 0.63 + 1)
                    force += Vector(wind["dir"]) * wind["strength"] * 1.6 * gust * (0.5 + 0.5 * k / max(1, len(ch["bones"]) - 1))
                v = v + force * h
                p = p + v * h
                dvec = p - head_w
                p = head_w + dvec.normalized() * L if dvec.length > 1e-6 else goal_w
            if ch["back"]:  # keep capes behind the torso
                fwd_w = (Mo.to_3x3() @ rig.F).normalized()
                chest = Mo @ pose[rig.map.get("chest", rig.map["hips"])].translation
                behind = (p - chest).dot(fwd_w)
                lim = -0.12 * self.s
                if behind > lim:
                    p = p - fwd_w * (behind - lim)
                    p = head_w + (p - head_w).normalized() * L
            state[key] = [p, v, goal_w.copy()]
            gd = Mo_inv.to_3x3() @ (goal_w - head_w)
            ad = Mo_inv.to_3x3() @ (p - head_w)
            R = gd.rotation_difference(ad).to_matrix()
            basis[n] = rig.basis_for(n, pose, R @ chain_m.to_3x3())


def obj_rot_unwrap(vals):
    out = [vals[0]]
    for v in vals[1:]:
        d = (v - out[-1] + math.pi) % (2 * math.pi) - math.pi
        out.append(out[-1] + d)
    return out


def make_ground_sampler(objs):
    trees = []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if o.type == "MESH":
            trees.append((BVHTree.FromObject(o, dg, deform=True), o.matrix_world.copy()))
    if not trees:
        return None
    def sample(p):
        best = None
        for tree, M in trees:
            Mi = M.inverted()
            o = Mi @ p
            d = (Mi.to_3x3() @ Vector((0, 0, -1))).normalized()
            hit = tree.ray_cast(o, d, 500)
            if hit[0] is not None:
                z = (M @ hit[0]).z
                best = z if best is None else max(best, z)
        return best
    return sample


def apply_face(arm, actor, frames):
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.data.shape_keys and any(m.type == "ARMATURE" and m.object == arm for m in o.modifiers)]
    used = set(k for p in actor.poses for k in p.face)
    n = 0
    for me in meshes:
        kb = me.data.shape_keys.key_blocks
        for k in used:
            if k in kb:
                vals = [p.face.get(k, 0.0) for p in actor.poses]
                U.set_keys(me.data.shape_keys, f'key_blocks["{k}"].value', 0, frames, vals)
                n += 1
    return n


def apply_attachments(actor, frames, objects):
    bpy.context.view_layer.update()
    for name, side, frame in actor.attach:
        o = objects.get(name)
        mats = actor.hand_mats.get(side)
        if o is None or not mats:
            continue
        i = frame - actor.f0
        offset = mats[i].inverted() @ o.matrix_world
        locs, rots = [], []
        base = o.matrix_world.copy()
        for k, M in enumerate(mats):
            W = base if k < i else M @ offset
            loc, rot, _ = W.decompose()
            locs.append(loc)
            rots.append(rot)
        o.rotation_mode = "QUATERNION"
        U.set_vec_keys(o, "location", frames, [tuple(v) for v in locs])
        U.set_vec_keys(o, "rotation_quaternion", frames, [tuple(q) for q in U.quat_continuity(rots)])
