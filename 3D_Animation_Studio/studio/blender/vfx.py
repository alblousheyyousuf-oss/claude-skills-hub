"""VFX recipes. Every effect is layered (light + volume + particles + debris + events for sound/shake).

Core primitive: ANALYTIC Geometry-Nodes particles. Position is a closed-form function of scene time
(ballistic + drag + buoyancy + turbulence + ground clamp), so effects are deterministic, need no cache,
render correctly in any frame chunk/order, get true motion blur, and scale to thousands of points.
Heavy hero sims (Mantaflow smoke/fire, Bullet fracture) are available and baked (fracture -> keyframes).
"""
import math
import random

import bpy
import bmesh
import bl_util as U
from mathutils import Vector, noise

SOUND_C = 343.0


# =============================================================================== node DSL
class NB:
    def __init__(self, name):
        self.ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
        self.ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        self.out = self.ng.nodes.new("NodeGroupOutput")
        self.seed = 0

    def node(self, t, **props):
        n = self.ng.nodes.new(t)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def _in(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.ng.links.new(v, sock)
        else:
            sock.default_value = v

    def m(self, op, a, b=None, c=None):
        n = self.node("ShaderNodeMath", operation=op)
        for s, v in zip(n.inputs, (a, b, c)):
            self._in(s, v)
        return n.outputs[0]

    def v(self, op, a, b=None, scale=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self._in(n.inputs[0], a)
        if b is not None:
            self._in(n.inputs[1], b)
        if scale is not None:
            self._in(n.inputs["Scale"], scale)
        return n.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else n.outputs["Vector"]

    def xyz(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        for s, val in zip(n.inputs, (x, y, z)):
            self._in(s, val)
        return n.outputs[0]

    def sep(self, vec):
        n = self.node("ShaderNodeSeparateXYZ")
        self._in(n.inputs[0], vec)
        return n.outputs

    def rnd(self, lo, hi, vector=False):
        self.seed += 1
        n = self.node("FunctionNodeRandomValue", data_type="FLOAT_VECTOR" if vector else "FLOAT")
        ins = [s for s in n.inputs if s.enabled]
        self._in(ins[0], lo)
        self._in(ins[1], hi)
        ins[3].default_value = self.seed * 7 + 3
        return [s for s in n.outputs if s.enabled][0]

    def time(self, fps):
        t = self.node("GeometryNodeInputSceneTime").outputs["Seconds"]
        return self.m("SUBTRACT", t, 1.0 / fps)  # spec t=0 is frame 1


def gn_particles(name, P, fps, material, shape="ico", coll="FX"):
    """P: dict(count, origin, radius, t0, emit (s), life=(a,b), speed=(a,b), dir, spread, gravity, drag, buoy,
    turb, turb_freq, size=(a,b), profile in {shrink, grow, puff, constant}, loop (continuous), ground, streak,
    orbit=(radius, rate, height))"""
    nb = NB(name + "_GN")
    t = nb.time(fps)
    n = P["count"]
    pts = nb.node("GeometryNodePoints")
    pts.inputs["Count"].default_value = n
    life = nb.rnd(*P.get("life", (1.0, 2.0)))
    r_birth = nb.rnd(0.0, 1.0)
    t0 = P.get("t0", 0.0)
    if P.get("loop"):
        # continuous emission between t0 and t1: age wraps over life
        rel = nb.m("SUBTRACT", t, nb.m("ADD", t0, nb.m("MULTIPLY", r_birth, life)))
        age = nb.m("FLOORED_MODULO", rel, life)
        alive = nb.m("MULTIPLY", nb.m("GREATER_THAN", t, t0), nb.m("LESS_THAN", t, P.get("t1", 1e6)))
    else:
        birth = nb.m("ADD", t0, nb.m("MULTIPLY", r_birth, P.get("emit", 0.05)))
        age = nb.m("SUBTRACT", t, birth)
        alive = nb.m("MULTIPLY", nb.m("GREATER_THAN", age, 0.0), nb.m("LESS_THAN", age, life))
    origin = Vector(P["origin"])
    off = nb.v("SCALE", nb.rnd((-1, -1, -1), (1, 1, 1), True), scale=P.get("radius", 0.1))
    if P.get("flat"):
        off = nb.v("MULTIPLY", off, (1, 1, 0.05))
    if "orbit" in P:  # motes orbiting a point
        rad, rate, hgt = P["orbit"]
        ph = nb.rnd(0.0, 6.2831)
        rr = nb.rnd(rad * 0.6, rad * 1.2)
        ang = nb.m("ADD", ph, nb.m("MULTIPLY", t, nb.rnd(rate * 0.6, rate * 1.4)))
        pos = nb.xyz(nb.m("MULTIPLY", rr, nb.m("COSINE", ang)), nb.m("MULTIPLY", rr, nb.m("SINE", ang)),
                     nb.m("MULTIPLY", hgt, nb.m("SINE", nb.m("ADD", nb.m("MULTIPLY", ang, 1.7), ph))))
        pos = nb.v("ADD", pos, tuple(origin))
        vel = nb.xyz(nb.m("MULTIPLY", -1.0, nb.m("SINE", ang)), nb.m("COSINE", ang), 0.0)
        age_n = nb.m("DIVIDE", age, life)
    else:
        d = Vector(P.get("dir", (0, 0, 1))).normalized()
        jitter = nb.v("SCALE", nb.rnd((-1, -1, -1), (1, 1, 1), True), scale=P.get("spread", 1.0))
        dirv = nb.v("NORMALIZE", nb.v("ADD", tuple(d), jitter))
        v0 = nb.v("SCALE", dirv, scale=nb.rnd(*P.get("speed", (1.0, 3.0))))
        k = max(0.02, P.get("drag", 0.5))
        e = nb.m("EXPONENT", nb.m("MULTIPLY", -k, age))
        one_e = nb.m("SUBTRACT", 1.0, e)
        gvec = (0, 0, -9.81 * P.get("gravity", 1.0) + P.get("buoy", 0.0))
        disp = nb.v("SCALE", v0, scale=nb.m("DIVIDE", one_e, k))
        gterm = nb.m("SUBTRACT", nb.m("DIVIDE", age, k), nb.m("DIVIDE", one_e, k * k))
        disp = nb.v("ADD", disp, nb.v("SCALE", gvec, scale=gterm))
        vel = nb.v("ADD", nb.v("SCALE", v0, scale=e), nb.v("SCALE", gvec, scale=nb.m("DIVIDE", one_e, k)))
        if P.get("turb", 0) > 0:
            ph = nb.rnd(0.0, 6.2831)
            fq = P.get("turb_freq", 1.5)
            tw = nb.xyz(nb.m("SINE", nb.m("ADD", nb.m("MULTIPLY", age, fq), ph)),
                        nb.m("COSINE", nb.m("ADD", nb.m("MULTIPLY", age, fq * 1.31), nb.m("MULTIPLY", ph, 1.7))),
                        nb.m("SINE", nb.m("ADD", nb.m("MULTIPLY", age, fq * 0.77), nb.m("MULTIPLY", ph, 2.3))))
            disp = nb.v("ADD", disp, nb.v("SCALE", tw, scale=nb.m("MULTIPLY", P["turb"], age)))
        pos = nb.v("ADD", nb.v("ADD", tuple(origin), off), disp)
        if P.get("ground") is not None:
            sx = nb.sep(pos)
            pos = nb.xyz(sx[0], sx[1], nb.m("MAXIMUM", sx[2], P["ground"] + P.get("size", (0.05, 0.1))[0] * 0.5))
        age_n = nb.m("DIVIDE", age, life)
    pts_link = nb.ng.links.new
    pts_link(pos, pts.inputs["Position"])
    # size over life
    size = nb.rnd(*P.get("size", (0.02, 0.05)))
    prof = P.get("profile", "shrink")
    an = nb.m("MINIMUM", nb.m("MAXIMUM", age_n, 0.0), 1.0)
    if prof == "shrink":
        f = nb.m("SUBTRACT", 1.0, an)
    elif prof == "grow":
        f = nb.m("ADD", 0.25, nb.m("MULTIPLY", 2.2, nb.m("POWER", an, 0.5)))
    elif prof == "puff":  # grow then fade
        f = nb.m("MULTIPLY", nb.m("ADD", 0.4, nb.m("MULTIPLY", 2.5, nb.m("POWER", an, 0.4))), nb.m("SUBTRACT", 1.0, nb.m("POWER", an, 3.0)))
    else:
        f = nb.m("SUBTRACT", 1.0, nb.m("POWER", an, 8.0))
    sc = nb.m("MULTIPLY", nb.m("MULTIPLY", size, f), alive)
    inst = nb.node("GeometryNodeInstanceOnPoints")
    if shape == "cube":
        sh = nb.node("GeometryNodeMeshCube")
        sh.inputs["Size"].default_value = (1, 0.7, 0.5)
        rot = nb.v("SCALE", nb.rnd((0, 0, 0), (6.28, 6.28, 6.28), True), scale=nb.m("ADD", 1.0, nb.m("MULTIPLY", age, 4.0)))
        nb._in(inst.inputs["Rotation"], rot)
        nb._in(inst.inputs["Scale"], sc)
    else:
        sh = nb.node("GeometryNodeMeshIcoSphere")
        sh.inputs["Radius"].default_value = 1.0
        sh.inputs["Subdivisions"].default_value = 2 if shape == "ico" else 1
        if P.get("streak"):
            al = nb.node("FunctionNodeAlignRotationToVector", axis="Z")
            nb._in(al.inputs["Vector"], vel)
            nb._in(inst.inputs["Rotation"], al.outputs[0])
            spd = nb.v("LENGTH", vel)
            ln = nb.m("MAXIMUM", 1.0, nb.m("MULTIPLY", spd, P["streak"]))
            nb._in(inst.inputs["Scale"], nb.xyz(sc, sc, nb.m("MULTIPLY", sc, ln)))
        else:
            nb._in(inst.inputs["Scale"], sc)
    nb.ng.links.new(pts.outputs["Points"], inst.inputs["Points"])
    nb.ng.links.new(sh.outputs["Mesh"], inst.inputs["Instance"])
    sm = nb.node("GeometryNodeSetMaterial")
    sm.inputs["Material"].default_value = material
    nb.ng.links.new(inst.outputs[0], sm.inputs["Geometry"])
    nb.ng.links.new(sm.outputs[0], nb.out.inputs[0])
    me = bpy.data.meshes.new(name)
    o = U.link(bpy.data.objects.new(name, me), U.collection(coll))
    mod = o.modifiers.new("Particles", "NODES")
    mod.node_group = nb.ng
    return o


# =============================================================================== materials
def mat_fire_volume(name, color=(1.0, 0.45, 0.12), emit=20.0, density=1.5):
    return U.mat_volume(name, (0.15, 0.12, 0.1), density, 0.2, emission=color, emit=emit, noise=1.2, noise_scale=3.0)


def mat_smoke(name, gray=0.12, density=1.0):
    return U.mat_volume(name, (gray, gray, gray), density, 0.35, noise=1.0, noise_scale=2.5)


# =============================================================================== helpers
def point_light(name, pos, color, energy, radius=0.2):
    ld = bpy.data.lights.new(name, "POINT")
    ld.color = color
    ld.energy = energy
    ld.shadow_soft_size = radius
    o = U.link(bpy.data.objects.new(name, ld), U.collection("FX"))
    o.location = pos
    return o


def key_energy(light, fps, pts):
    """pts: list of (t seconds, energy)."""
    U.set_keys(light.data, "energy", 0, [int(round(t * fps)) + 1 for t, _ in pts], [e for _, e in pts])


def key_visibility(o, fps, t_on, t_off):
    f_on, f_off = int(round(t_on * fps)) + 1, int(round(t_off * fps)) + 1
    frames = [1, f_on, f_off]
    vals = [1.0, 0.0, 1.0]
    U.set_keys(o, "hide_render", 0, frames, vals, "CONSTANT")
    U.set_keys(o, "hide_viewport", 0, frames, vals, "CONSTANT")


def key_scale(o, fps, pts, interp="BEZIER"):
    fr = [int(round(t * fps)) + 1 for t, _ in pts]
    for i in range(3):
        U.set_keys(o, "scale", i, fr, [s for _, s in pts], interp)


def ico(name, pos, r, mat, subdiv=3, coll="FX"):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    bm.to_mesh(me)
    bm.free()
    o = U.link(bpy.data.objects.new(name, me), U.collection(coll))
    o.location = pos
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    return o


# =============================================================================== recipes
def sparks(e, fps, ev):
    at, t = Vector(e["at"]), e["t"]
    n = int(e.get("count", 120) * e.get("intensity", 1.0))
    col = e.get("color", (1.0, 0.55, 0.15))
    mat = U.mat_emission(f"SparkMat_{id(e)}", col, e.get("glow", 40))
    gn_particles(f"Sparks_{e.get('id', len(ev))}", dict(count=n, origin=at, radius=0.03, t0=t, emit=0.06, life=(0.25, 0.9),
                 speed=(2.5, 7.0) if e.get("intensity", 1) >= 1 else (1.5, 4), dir=e.get("dir", (0, 0, 1)), spread=1.4, gravity=1.0,
                 drag=1.2, size=(0.006, 0.014), profile="shrink", streak=0.035, ground=e.get("ground", 0.0)), fps, mat)
    L = point_light(f"SparkLight_{len(ev)}", at, col, 0)
    key_energy(L, fps, [(t - 0.02, 0), (t, 300 * e.get("intensity", 1)), (t + 0.08, 120), (t + 0.35, 0)])
    ev.append({"t": t, "type": "sparks", "pos": list(at), "intensity": e.get("intensity", 1.0)})


def debris(e, fps, ev, mat=None):
    at, t = Vector(e["at"]), e["t"]
    mat = mat or U.mat_noise_stone("DebrisMat", (0.35, 0.32, 0.28), (0.18, 0.16, 0.14), 6)
    gn_particles(f"Debris_{len(ev)}", dict(count=int(e.get("count", 60)), origin=at, radius=e.get("radius", 0.3), t0=t, emit=0.03,
                 life=(2.5, 4.0), speed=e.get("speed", (3, 9)), dir=(0, 0, 1), spread=e.get("spread", 1.2), gravity=1.0, drag=0.3,
                 size=e.get("size", (0.03, 0.12)), profile="constant", ground=e.get("ground", 0.0)), fps, mat, shape="cube")
    ev.append({"t": t + 0.6, "type": "debris_fall", "pos": list(at), "intensity": e.get("intensity", 1.0)})


def dust_burst(e, fps, ev):
    at, t = Vector(e["at"]), e["t"]
    col = e.get("color", (0.55, 0.5, 0.42))
    mat = U.mat_volume(f"DustMat_{len(ev)}", col, e.get("density", 0.9), 0.4, noise=1.0, noise_scale=3.0)
    gn_particles(f"Dust_{len(ev)}", dict(count=int(e.get("count", 28)), origin=at + Vector((0, 0, 0.1)), radius=0.2, t0=t, emit=0.1,
                 life=(1.4, 2.6), speed=(1.0, 2.8) if e.get("ring", True) else (0.5, 1.5), dir=(0, 0, 0.15), spread=1.0, flat=True,
                 gravity=0.0, buoy=0.25, drag=2.2, turb=0.08, size=(0.18, 0.35) * 1, profile="puff", ground=at.z), fps, mat, shape="ico_low")
    ev.append({"t": t, "type": "dust", "pos": list(at), "intensity": e.get("intensity", 1.0)})


def smoke_plume(e, fps, ev):
    at, t0, t1 = Vector(e["at"]), e["t"], e.get("t_end", e["t"] + 6)
    mat = mat_smoke(f"SmokeMat_{len(ev)}", e.get("gray", 0.1), e.get("density", 0.8))
    gn_particles(f"Smoke_{len(ev)}", dict(count=int(e.get("count", 60)), origin=at, radius=e.get("radius", 0.3), t0=t0, t1=t1, loop=True,
                 life=(2.5, 4.5), speed=(0.3, 0.8), dir=(0, 0, 1), spread=0.3, gravity=0.0, buoy=e.get("rise", 0.6), drag=1.0,
                 turb=0.25, turb_freq=0.7, size=(0.35, 0.6), profile="puff"), fps, mat, shape="ico_low")


def fire(e, fps, ev):
    at, t0, t1 = Vector(e["at"]), e["t"], e.get("t_end", e["t"] + 8)
    s = e.get("size", 1.0)
    mat = mat_fire_volume(f"FireMat_{len(ev)}", e.get("color", (1.0, 0.42, 0.1)), 25 * e.get("intensity", 1), 2.0)
    gn_particles(f"Fire_{len(ev)}", dict(count=int(40 * s), origin=at, radius=0.18 * s, t0=t0, t1=t1, loop=True, life=(0.5, 1.0),
                 speed=(0.4, 1.0), dir=(0, 0, 1), spread=0.25, gravity=0.0, buoy=2.0 * s, drag=1.5, turb=0.3, turb_freq=4.0,
                 size=(0.12 * s, 0.25 * s), profile="shrink"), fps, mat, shape="ico_low")
    emb = U.mat_emission(f"EmberMat_{len(ev)}", (1.0, 0.4, 0.08), 30)
    gn_particles(f"FireEmbers_{len(ev)}", dict(count=int(30 * s), origin=at, radius=0.2 * s, t0=t0, t1=t1, loop=True, life=(1.0, 2.5),
                 speed=(0.5, 1.5), dir=(0, 0, 1), spread=0.5, gravity=0.0, buoy=1.0, drag=0.8, turb=0.5, turb_freq=2.0,
                 size=(0.006, 0.012), profile="shrink"), fps, emb)
    L = point_light(f"FireLight_{len(ev)}", at + Vector((0, 0, 0.5 * s)), (1.0, 0.5, 0.15), 600 * s * e.get("intensity", 1), 0.4 * s)
    from lighting import flicker
    flicker(L, (int(t0 * fps) + 1, int(t1 * fps) + 1), 600 * s * e.get("intensity", 1), 0.35, 11.0, len(ev))
    key_visibility(L, fps, t0, t1)
    ev.append({"t": t0, "t_end": t1, "type": "fire_loop", "pos": list(at), "intensity": e.get("intensity", 1.0)})


def embers(e, fps, ev):
    c, t0, t1 = Vector(e.get("at", (0, 0, 0))), e.get("t", 0), e.get("t_end", 1e4)
    mat = U.mat_emission("EmberAmb", e.get("color", (1.0, 0.45, 0.1)), 25)
    gn_particles("Embers", dict(count=int(e.get("count", 200)), origin=c, radius=e.get("radius", 8), t0=t0, t1=t1, loop=True, life=(3, 6),
                 speed=(0.2, 0.6), dir=(0.3, 0, 1), spread=0.6, gravity=0.0, buoy=0.15, drag=0.5, turb=0.25, turb_freq=0.9,
                 size=(0.006, 0.014), profile="constant", flat=False), fps, mat)


def dust_motes(e, fps, ev):
    c = Vector(e.get("at", (0, 0, 1.5)))
    mat = U.mat_emission("MoteMat", e.get("color", (1.0, 0.9, 0.7)), e.get("glow", 2.0))
    gn_particles("DustMotes", dict(count=int(e.get("count", 400)), origin=c, radius=e.get("radius", 6), t0=-10, t1=1e4, loop=True,
                 life=(6, 12), speed=(0.02, 0.08), dir=(0.2, 0.1, 0.1), spread=1.0, gravity=0.0, buoy=0.0, drag=0.1, turb=0.04,
                 turb_freq=0.4, size=(0.003, 0.007), profile="constant"), fps, mat)


def rain(e, fps, ev):
    c = Vector(e.get("at", (0, 0, 0)))
    r = e.get("radius", 12)
    mat = U.mat_principled("RainMat", (0.7, 0.75, 0.8), 0.05, 0, (0.5, 0.55, 0.6), 0.4)
    gn_particles("Rain", dict(count=int(e.get("count", 4000)), origin=c + Vector((0, 0, 9)), radius=r, t0=e.get("t", -5), t1=e.get("t_end", 1e4),
                 loop=True, life=(0.85, 1.0), speed=(8, 9), dir=e.get("dir", (0.15, 0.05, -1)), spread=0.02, gravity=0.0, drag=0.02,
                 size=(0.004, 0.006), profile="constant", streak=0.02), fps, mat)
    ev.append({"t": e.get("t", 0), "t_end": e.get("t_end", 1e4), "type": "rain_loop", "intensity": e.get("intensity", 1.0)})


def magic_orb(e, fps, ev, objects):
    at, t0, t1 = Vector(e["at"]), e.get("t", 0), e.get("t_end", 1e4)
    col = e.get("color", (0.3, 0.7, 1.0))
    r = e.get("radius", 0.12)
    core = ico(e.get("id", "MagicOrb"), at, r, U.mat_emission(f"OrbCore_{len(ev)}", col, e.get("glow", 25)), 3, coll="Props")
    objects[core.name] = core
    shell = ico(f"{core.name}_aura", (0, 0, 0), r * 2.2, U.mat_volume(f"OrbAura_{len(ev)}", col, 0.6, 0, emission=col, emit=4, noise=1.0, noise_scale=6), 2)
    shell.parent = core
    L = point_light(f"{core.name}_light", (0, 0, 0), col, e.get("light", 120), r)
    L.parent = core
    # pulse
    pts = []
    t = max(0.0, t0)
    while t < min(t1, 600):
        pts.append((t, e.get("light", 120) * (0.8 + 0.25 * math.sin(t * 5.0))))
        t += 0.25
    if pts:
        key_energy(L, fps, pts)
    motes = U.mat_emission(f"OrbMotes_{len(ev)}", col, 30)
    gn_particles(f"{core.name}_motes", dict(count=int(e.get("motes", 60)), origin=(0, 0, 0), orbit=(r * 4, 2.0, r * 2), t0=t0, t1=t1, loop=True,
                 life=(2, 3), size=(0.004, 0.009), profile="constant"), fps, motes).parent = core
    ev.append({"t": t0, "t_end": t1, "type": "magic_hum", "pos": list(at), "intensity": e.get("intensity", 1.0), "follow": core.name})
    for ta in e.get("activate", []):  # power surges
        key_energy(L, fps, [(ta - 0.05, e.get("light", 120)), (ta + 0.05, e.get("light", 120) * 12), (ta + 0.8, e.get("light", 120) * 1.5)])
        energy_burst({"at": list(at), "t": ta, "color": col, "intensity": 0.7}, fps, ev)
    return core


def energy_burst(e, fps, ev):
    at, t = Vector(e["at"]), e["t"]
    col = e.get("color", (0.4, 0.8, 1.0))
    k = e.get("intensity", 1.0)
    me = bpy.data.meshes.new("Shock")
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, segments=48, radius=1.0, cap_ends=False)
    bm.to_mesh(me)
    bm.free()
    ring = U.link(bpy.data.objects.new(f"Shockwave_{len(ev)}", me), U.collection("FX"))
    ring.location = at
    sk = ring.modifiers.new("skin", "SKIN")
    ring.modifiers.new("sub", "SUBSURF").levels = 1
    for v in me.skin_vertices[0].data:
        v.radius = (0.04, 0.04)
    me.materials.append(U.mat_emission(f"ShockMat_{len(ev)}", col, 30 * k))
    key_scale(ring, fps, [(t - 0.04, 0.01), (t, 0.05), (t + 0.5, 4.0 * k), (t + 0.7, 5.0 * k)])
    key_visibility(ring, fps, t - 0.02, t + 0.7)
    L = point_light(f"BurstLight_{len(ev)}", at + Vector((0, 0, 0.3)), col, 0, 0.3)
    key_energy(L, fps, [(t - 0.02, 0), (t + 0.02, 3000 * k), (t + 0.25, 600 * k), (t + 0.9, 0)])
    sparks({"at": list(at), "t": t, "count": 150, "color": col, "intensity": k, "glow": 60}, fps, ev)
    ev.append({"t": t, "type": "energy_burst", "pos": list(at), "intensity": k, "shake": 0.6 * k})


def explosion(e, fps, ev):
    """Fireball (animated emissive volume) + flash + smoke puffs + debris + sparks + shockwave + dust ring.
    Sound is delayed by distance (speed of sound) in the audio stage."""
    at, t, k = Vector(e["at"]), e["t"], e.get("intensity", 1.0)
    s = e.get("size", 1.5) * k
    fb = ico(f"Fireball_{len(ev)}", at + Vector((0, 0, s * 0.4)), 1.0, mat_fire_volume(f"FireballMat_{len(ev)}", (1.0, 0.5, 0.15), 60 * k, 3.0), 3)
    key_scale(fb, fps, [(t - 0.02, 0.01), (t + 0.08, s * 0.7), (t + 0.5, s * 1.25), (t + 1.2, s * 1.5), (t + 1.6, 0.01)])
    key_visibility(fb, fps, t - 0.02, t + 1.6)
    em = fb.data.materials[0].node_tree.nodes.get("Principled Volume")
    if em:
        nt = fb.data.materials[0].node_tree
        U.set_keys(nt, f'nodes["{em.name}"].inputs["Emission Strength"].default_value', 0,
                   [int((t + d) * fps) + 1 for d in (0, 0.15, 0.6, 1.3)], [80 * k, 50 * k, 10 * k, 0])
    flash = point_light(f"ExplosionFlash_{len(ev)}", at + Vector((0, 0, s)), (1.0, 0.6, 0.3), 0, s * 0.5)
    key_energy(flash, fps, [(t - 0.03, 0), (t + 0.02, 60000 * k), (t + 0.2, 20000 * k), (t + 1.0, 3000 * k), (t + 1.8, 0)])
    smoke = mat_smoke(f"ExplSmoke_{len(ev)}", 0.07, 1.4)
    gn_particles(f"ExplSmoke_{len(ev)}", dict(count=int(40 * k), origin=at + Vector((0, 0, s * 0.3)), radius=s * 0.4, t0=t + 0.2, emit=0.8,
                 life=(3, 6), speed=(1, 3), dir=(0, 0, 1), spread=0.8, gravity=0.0, buoy=1.2, drag=1.2, turb=0.3, turb_freq=0.6,
                 size=(s * 0.5, s * 0.9), profile="puff"), fps, smoke, shape="ico_low")
    debris({"at": list(at), "t": t, "count": int(90 * k), "radius": s * 0.3, "speed": (4 * k, 14 * k), "size": (0.04, 0.16)}, fps, ev)
    sparks({"at": list(at), "t": t, "count": int(300 * k), "intensity": 1.5 * k}, fps, ev)
    dust_burst({"at": [at.x, at.y, 0.0], "t": t + 0.05, "count": int(40 * k), "density": 1.2}, fps, ev)
    ev.append({"t": t, "type": "explosion", "pos": list(at), "intensity": k, "shake": 1.6 * k})


def lightning(e, fps, ev, flashes):
    t = e["t"]
    rnd = random.Random(int(t * 1000))
    top = Vector(e.get("from", (rnd.uniform(-30, 30), rnd.uniform(25, 45), 40)))
    bot = Vector(e.get("to", (top.x + rnd.uniform(-8, 8), top.y + rnd.uniform(-5, 5), 0)))
    def bolt(a, b, depth, disp):
        if depth == 0:
            return [a, b]
        mid = (a + b) / 2 + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.3, 0.3))) * disp
        return bolt(a, mid, depth - 1, disp / 2)[:-1] + bolt(mid, b, depth - 1, disp / 2)
    paths = [bolt(top, bot, 7, (top - bot).length * 0.18)]
    for _ in range(e.get("branches", 4)):
        i = rnd.randrange(5, len(paths[0]) - 10)
        a = paths[0][i]
        b = a + Vector((rnd.uniform(-8, 8), rnd.uniform(-8, 8), -rnd.uniform(4, 12)))
        paths.append(bolt(a, b, 5, (b - a).length * 0.2))
    cu = bpy.data.curves.new(f"Bolt_{len(ev)}", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.06
    for k, pth in enumerate(paths):
        sp = cu.splines.new("POLY")
        sp.points.add(len(pth) - 1)
        for p, v in zip(sp.points, pth):
            p.co = (*v, 1)
            p.radius = 1.0 if k == 0 else 0.5
    o = U.link(bpy.data.objects.new(f"Lightning_{len(ev)}", cu), U.collection("FX"))
    cu.materials.append(U.mat_emission("BoltMat", e.get("color", (0.75, 0.85, 1.0)), 200))
    f = int(t * fps) + 1
    U.set_keys(o, "hide_render", 0, [1, f, f + 2, f + 3, f + 4, f + 6], [1, 0, 1, 0, 1, 1], "CONSTANT")
    from lighting import lightning_flash
    flashes += lightning_flash(t, None, None, fps, e.get("intensity", 1.0), int(t * 100))
    dist = e.get("distance", (bot - Vector((0, 0, 0))).length)
    ev.append({"t": t, "type": "lightning", "pos": list(bot), "intensity": e.get("intensity", 1.0)})
    ev.append({"t": t + dist / SOUND_C, "type": "thunder", "pos": list(bot), "intensity": e.get("intensity", 1.0), "distance": round(dist, 1)})


def ground_impact(e, fps, ev):
    at = Vector(e["at"])
    k = e.get("intensity", 1.0)
    dust_burst({"at": list(at), "t": e["t"], "count": int(18 * k), "density": 0.7}, fps, ev)
    if k > 0.8:
        debris({"at": list(at), "t": e["t"], "count": int(25 * k), "radius": 0.2, "speed": (1.5, 4.0), "size": (0.015, 0.05)}, fps, ev)
    ev.append({"t": e["t"], "type": "ground_impact", "pos": list(at), "intensity": k, "shake": 0.5 * k})


# =============================================================================== fracture (Bullet, baked to keyframes)
def voronoi_pieces(obj, n, seed=0):
    rnd = random.Random(seed)
    lo, hi = U.world_bbox([obj])
    pts = [Vector((rnd.uniform(lo.x, hi.x), rnd.uniform(lo.y, hi.y), rnd.uniform(lo.z, hi.z))) for _ in range(n)]
    src = bmesh.new()
    src.from_mesh(obj.data)
    src.transform(obj.matrix_world)
    pieces = []
    mat = obj.data.materials[0] if obj.data.materials else None
    for i, p in enumerate(pts):
        bm = src.copy()
        for j, q in enumerate(pts):
            if i == j:
                continue
            nrm = (q - p).normalized()
            mid = (p + q) / 2
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=mid, plane_no=nrm, clear_outer=True)
            edges = [e for e in bm.edges if e.is_boundary]
            if edges:
                bmesh.ops.holes_fill(bm, edges=edges)
        if len(bm.verts) < 4:
            bm.free()
            continue
        c = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
        bmesh.ops.translate(bm, verts=bm.verts, vec=-c)
        me = bpy.data.meshes.new(f"{obj.name}_frag{i}")
        bm.to_mesh(me)
        bm.free()
        if mat:
            me.materials.append(mat)
        po = U.link(bpy.data.objects.new(f"{obj.name}_frag{i}", me), U.collection("FX"))
        po.location = c
        pieces.append(po)
    src.free()
    return pieces


def fracture(e, fps, ev, objects, frame_range):
    """Shatter a named object (or a generated wall) at time t with an outward impulse; Bullet sim -> keyframes."""
    sc = bpy.context.scene
    tgt = objects.get(e.get("target")) if e.get("target") else None
    if tgt is None:
        import environment as ENV
        tgt = ENV._wall("FractureWall", e.get("length", 3.0), e.get("height", 2.2), 7, U.mat_noise_stone("RuinStone", (0.42, 0.39, 0.34), (0.2, 0.19, 0.17)))
        U.link(tgt, U.collection("Set"))
        tgt.location = e.get("at", (0, 4, 0))
        tgt.rotation_euler.z = math.radians(e.get("rotation", 0))
        bpy.context.view_layer.update()
    pieces = voronoi_pieces(tgt, e.get("pieces", 24), e.get("seed", 1))
    tgt.hide_render = True
    tgt.hide_viewport = True
    t = e["t"]
    fb = int(t * fps) + 1
    f0, f1 = frame_range
    if sc.rigidbody_world is None:
        with bpy.context.temp_override(scene=sc):
            bpy.ops.rigidbody.world_add()
    rw = sc.rigidbody_world
    rw.point_cache.frame_start, rw.point_cache.frame_end = f0, f1
    rw.substeps_per_frame = 20  # avoids fast fragments tunnelling through the ground
    if rw.collection is None:
        rw.collection = bpy.data.collections.new("RigidBodyWorld")
    def add_rb(o, kind):
        with bpy.context.temp_override(scene=sc, active_object=o, object=o, selected_objects=[o], selected_editable_objects=[o]):
            bpy.ops.rigidbody.object_add(type=kind)
    gnd = [o for o in bpy.data.objects if o.name.startswith("Ground")]
    for g in gnd:
        add_rb(g, "PASSIVE")
        g.rigid_body.collision_shape = "MESH"
    for p in pieces:
        add_rb(p, "ACTIVE")
        p.rigid_body.collision_shape = "CONVEX_HULL"
        p.rigid_body.mass = max(0.5, p.dimensions.x * p.dimensions.y * p.dimensions.z * 2400)
        p.rigid_body.friction, p.rigid_body.restitution = 0.7, 0.15
        p.rigid_body.kinematic = True
        p.keyframe_insert('rigid_body.kinematic', frame=fb - 1)
        p.rigid_body.kinematic = False
        p.keyframe_insert('rigid_body.kinematic', frame=fb)
    center = Vector(e.get("impact", tgt.matrix_world.translation + Vector((0, 0, 1.0))))
    before = set(bpy.data.objects)
    with bpy.context.temp_override(scene=sc):
        bpy.ops.object.effector_add(type="FORCE", location=center)
    fld = next(o for o in bpy.data.objects if o not in before)  # data-API empties have no field settings
    fld.name = "FractureForce"
    fld.field.falloff_type = "SPHERE"
    fld.field.use_max_distance = True
    fld.field.distance_max = e.get("radius", 4.0)
    st = e.get("force", 90000.0) * e.get("intensity", 1.0)  # N; dense stone pieces (2400 kg/m3) need tens of kN
    U.set_keys(fld, "field.strength", 0, [fb - 1, fb, fb + 2, fb + 3], [0, st, st, 0], "CONSTANT")
    # simulate & bake transforms to keys
    recs = {p.name: [] for p in pieces}
    frames = list(range(f0, f1 + 1))
    for f in frames:
        sc.frame_set(f)
        for p in pieces:
            recs[p.name].append(p.matrix_world.copy())
    for p in pieces:
        with bpy.context.temp_override(scene=sc, active_object=p, object=p, selected_objects=[p], selected_editable_objects=[p]):
            bpy.ops.rigidbody.object_remove()
        if p.animation_data:
            p.animation_data_clear()
        p.rotation_mode = "QUATERNION"
        locs, rots = [], []
        for M in recs[p.name]:
            l, r, _ = M.decompose()
            locs.append(tuple(l))
            rots.append(r)
        U.set_vec_keys(p, "location", frames, locs)
        U.set_vec_keys(p, "rotation_quaternion", frames, [tuple(q) for q in U.quat_continuity(rots)])
    for g in gnd:
        with bpy.context.temp_override(scene=sc, active_object=g, object=g, selected_objects=[g], selected_editable_objects=[g]):
            bpy.ops.rigidbody.object_remove()
    bpy.data.objects.remove(fld)
    with bpy.context.temp_override(scene=sc):
        bpy.ops.rigidbody.world_remove()
    dust_burst({"at": [center.x, center.y, 0], "t": t, "count": 30}, fps, ev)
    ev.append({"t": t, "type": "destruction", "pos": list(center), "intensity": e.get("intensity", 1.0), "shake": 1.0, "pieces": len(pieces)})
    return pieces


# =============================================================================== Mantaflow hero sim (optional, slow on CPU)
def smoke_sim(e, fps, ev, cache_dir, quality="preview"):
    at, t0, t1 = Vector(e["at"]), e["t"], e.get("t_end", e["t"] + 4)
    res = {"preview": 32, "draft": 64, "final": 128}.get(quality, 32)
    dom = ico("SmokeDomain", at + Vector((0, 0, 2.5)), 1, mat_smoke("SimSmoke", 0.1, 5.0), 1)
    bpy.data.meshes.remove(dom.data)
    me = bpy.data.meshes.new("dom")
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bm.to_mesh(me); bm.free()
    dom.data = me
    me.materials.append(mat_fire_volume("SimFire", (1, 0.4, 0.1), 10, 3) if e.get("fire") else mat_smoke("SimSmoke", 0.1, 5.0))
    dom.scale = (3, 3, 5)
    m = dom.modifiers.new("Fluid", "FLUID")
    m.fluid_type = "DOMAIN"
    ds = m.domain_settings
    ds.domain_type = "GAS"
    ds.resolution_max = res
    ds.cache_directory = cache_dir
    ds.cache_frame_start, ds.cache_frame_end = int(t0 * fps) + 1, int(t1 * fps) + 1
    ds.use_adaptive_domain = True
    src = ico("SmokeSource", at, 0.3, U.mat_principled("hid", (0, 0, 0)), 2)
    src.hide_render = True
    fm = src.modifiers.new("Fluid", "FLUID")
    fm.fluid_type = "FLOW"
    fm.flow_settings.flow_type = "BOTH" if e.get("fire") else "SMOKE"
    fm.flow_settings.flow_behavior = "INFLOW"
    with bpy.context.temp_override(scene=bpy.context.scene, active_object=dom, object=dom):
        bpy.ops.fluid.bake_all()
    ev.append({"t": t0, "t_end": t1, "type": "fire_loop" if e.get("fire") else "smoke_loop", "pos": list(at), "intensity": 1.0})


RECIPES = {"sparks": sparks, "debris": debris, "dust": dust_burst, "smoke": smoke_plume, "fire": fire, "embers": embers,
           "dust_motes": dust_motes, "rain": rain, "energy_burst": energy_burst, "explosion": explosion, "ground_impact": ground_impact}
