"""Shared helpers for studio Blender scripts (Blender 5.x, bpy module or blender -b).

Conventions
- Every script takes ONE argument after `--`: a JSON job file. It writes a JSON result file named in job["result"].
- On error a script prints STUDIO_FAILED and a traceback (the runner compacts it).
- Rotations for procedural animation are expressed in the armature REST frame, relative to the parent
  ("anatomical" FK). basis = Mrest^-1 * R * Mrest makes them rig-agnostic (works for any bone roll).
"""
import json
import math
import re
import sys
import traceback

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

UP = Vector((0, 0, 1))


# ------------------------------------------------------------------ job I/O
def job():
    argv = sys.argv
    a = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    if not a:
        raise SystemExit("usage: script.py -- job.json")
    with open(a[0]) as f:
        return json.load(f)


def main(fn):
    """Run fn(job) and write result json. Prints STUDIO_FAILED on any exception."""
    try:
        j = job()
        res = fn(j) or {}
        if j.get("result"):
            with open(j["result"], "w") as f:
                json.dump(res, f, indent=1, default=str)
        print("STUDIO_OK")
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        print("STUDIO_FAILED")
        sys.exit(1)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def collection(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    p = parent or bpy.context.scene.collection
    if c.name not in [x.name for x in p.children]:
        p.children.link(c)
    return c


# ------------------------------------------------------------------ import
def import_asset(path):
    """Import any supported asset. Returns list of new objects."""
    before = set(bpy.data.objects)
    ext = path.lower().rsplit(".", 1)[-1]
    if ext in ("glb", "gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == "fbx":
        bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=True)
    elif ext == "obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext in ("usd", "usda", "usdc", "usdz"):
        bpy.ops.wm.usd_import(filepath=path)
    elif ext == "abc":
        bpy.ops.wm.alembic_import(filepath=path)
    elif ext == "stl":
        bpy.ops.wm.stl_import(filepath=path)
    elif ext == "ply":
        bpy.ops.wm.ply_import(filepath=path)
    elif ext == "bvh":
        bpy.ops.import_anim.bvh(filepath=path)
    elif ext == "blend":
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = list(src.objects)
        for o in dst.objects:
            if o is not None and o.users_collection == ():
                bpy.context.scene.collection.objects.link(o)
    else:
        raise ValueError(f"unsupported asset format: .{ext}")
    return [o for o in bpy.data.objects if o not in before]


# ------------------------------------------------------------------ animation writing (slotted actions, 5.x)
def channelbag(idb, action_name=None):
    """Return a channelbag for an ID (object, light, material node tree...), creating action/slot/layer."""
    ad = idb.animation_data or idb.animation_data_create()
    act = ad.action
    if act is None:
        act = bpy.data.actions.new(action_name or f"{idb.name}_act")
        ad.action = act
    if ad.action_slot is None:
        slot = act.slots.new(id_type=idb.id_type, name=idb.name)
        ad.action_slot = slot
    if not act.layers:
        act.layers.new("Layer")
    lay = act.layers[0]
    if not lay.strips:
        lay.strips.new(type="KEYFRAME")
    return lay.strips[0].channelbag(ad.action_slot, ensure=True)


def set_keys(idb, data_path, index, frames, values, interp="LINEAR", group=None):
    """Write many keys at once (fast). Replaces an existing fcurve for (data_path,index)."""
    cb = channelbag(idb)
    fc = cb.fcurves.find(data_path, index=index)
    if fc is not None:
        cb.fcurves.remove(fc)
    fc = cb.fcurves.new(data_path, index=index)
    n = len(frames)
    fc.keyframe_points.add(n)
    co = [0.0] * (2 * n)
    co[0::2] = [float(f) for f in frames]
    co[1::2] = [float(v) for v in values]
    fc.keyframe_points.foreach_set("co", co)
    ip = {"LINEAR": 1, "BEZIER": 2, "CONSTANT": 0}[interp]
    fc.keyframe_points.foreach_set("interpolation", [ip] * n)
    fc.update()
    return fc


def set_vec_keys(idb, data_path, frames, vecs, interp="LINEAR"):
    k = len(vecs[0])
    for i in range(k):
        set_keys(idb, data_path, i, frames, [v[i] for v in vecs], interp)


def quat_continuity(quats):
    out, prev = [], None
    for q in quats:
        q = Quaternion(q)
        if prev is not None and prev.dot(q) < 0:
            q.negate()
        out.append(q)
        prev = q
    return out


# ------------------------------------------------------------------ materials
def _bsdf(mat):
    nt = mat.node_tree
    return next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")


def mat_principled(name, color=(0.8, 0.8, 0.8), rough=0.5, metal=0.0, emission=None, strength=0.0, alpha=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    b = _bsdf(m)
    b.inputs["Base Color"].default_value = (*color[:3], 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emission is not None:
        b.inputs["Emission Color"].default_value = (*emission[:3], 1)
        b.inputs["Emission Strength"].default_value = strength
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    return m


def mat_noise_stone(name, c1=(0.32, 0.30, 0.27), c2=(0.18, 0.17, 0.16), scale=4.0, bump=0.4, rough=0.85):
    """Procedural stone: noise-mixed albedo + bump. Cheap, tileable, renders in Cycles/EEVEE."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = _bsdf(m)
    b.inputs["Roughness"].default_value = rough
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 8
    vr = nt.nodes.new("ShaderNodeTexVoronoi")
    vr.inputs["Scale"].default_value = scale * 0.6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c2, 1)
    ramp.color_ramp.elements[1].color = (*c1, 1)
    mix = nt.nodes.new("ShaderNodeMath")
    mix.operation = "MULTIPLY"
    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = bump
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], vr.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], mix.inputs[0])
    nt.links.new(vr.outputs["Distance"], mix.inputs[1])
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(mix.outputs[0], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    return m


def mat_emission(name, color, strength):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color[:3], 1)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def mat_volume(name, color=(0.5, 0.5, 0.5), density=0.05, anisotropy=0.3, emission=None, emit=0.0, noise=0.0, noise_scale=2.0):
    """Principled Volume material; noise>0 modulates density with procedural noise (clouds, smoke puffs)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (*color[:3], 1)
    v.inputs["Density"].default_value = density
    v.inputs["Anisotropy"].default_value = anisotropy
    if emission is not None:
        v.inputs["Emission Color"].default_value = (*emission[:3], 1)
        v.inputs["Emission Strength"].default_value = emit
    if noise > 0:
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = noise_scale
        nz.inputs["Detail"].default_value = 6
        mp = nt.nodes.new("ShaderNodeMapRange")
        mp.inputs["From Min"].default_value = 0.45
        mp.inputs["From Max"].default_value = 0.75
        mp.inputs["To Min"].default_value = 0.0
        mp.inputs["To Max"].default_value = density * (1 + noise)
        nt.links.new(nz.outputs["Fac"], mp.inputs["Value"])
        nt.links.new(mp.outputs["Result"], v.inputs["Density"])
        m["noise_node"] = nz.name
    nt.links.new(v.outputs[0], out.inputs["Volume"])
    return m


def is_volume_only(o):
    if o.type != "MESH":
        return False
    mats = [s.material for s in o.material_slots if s.material]
    if not mats and o.modifiers:
        for m in o.modifiers:
            if m.type == "NODES" and m.node_group:
                for n in m.node_group.nodes:
                    if n.type == "SET_MATERIAL" and n.inputs["Material"].default_value:
                        mats.append(n.inputs["Material"].default_value)
    def vol(m):
        if not m.node_tree:
            return False
        out = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
        return out is not None and out.inputs["Volume"].is_linked and not out.inputs["Surface"].is_linked
    return bool(mats) and all(vol(m) for m in mats)


# ------------------------------------------------------------------ humanoid mapping
CANON = ["hips", "spine", "chest", "neck", "head",
         "clavicle.L", "upperarm.L", "forearm.L", "hand.L", "clavicle.R", "upperarm.R", "forearm.R", "hand.R",
         "thigh.L", "shin.L", "foot.L", "toe.L", "thigh.R", "shin.R", "foot.R", "toe.R"]

_PREFIX = re.compile(r"^(mixamorig\d*:|def[-_]|org[-_]|bip0?1[ _]|cc_base_|j_bip_[clr]_|bone_|b_|rig[-_:])", re.I)
_PATTERNS = [  # (canonical, regex on side-stripped normalized name). order matters.
    ("toe", r"(toe|ball)"), ("foot", r"(foot|ankle)"),
    ("shin", r"(shin|calf|knee|lower_?leg|^leg$|leg_?lower)"), ("thigh", r"(thigh|up_?leg|upper_?leg|leg_?upper)"),
    ("hand", r"(hand|wrist)$"), ("forearm", r"(fore_?arm|lower_?arm|elbow|arm_?lower)"),
    ("upperarm", r"(upper_?arm|^arm$|arm_?upper)"), ("clavicle", r"(clavicle|shoulder|collar)"),
    ("head", r"^head$"), ("neck", r"^neck"), ("hips", r"^(hips?|pelvis)$"),
]


def _side(name):
    n = name.lower()
    if re.search(r"([._ \-]l|left)$", n) or re.match(r"^(l[._ \-]|left)", n) or "left" in n:
        return "L"
    if re.search(r"([._ \-]r|right)$", n) or re.match(r"^(r[._ \-]|right)", n) or "right" in n:
        return "R"
    return None


def _norm(name):
    n = _PREFIX.sub("", name.strip())
    n = re.sub(r"(?i)(left|right)", "", n)
    n = re.sub(r"(?i)([._ \-][lr])$", "", n)
    n = re.sub(r"(?i)^([lr][._ \-])", "", n)
    n = re.sub(r"[ .\-]", "_", n).lower().strip("_")
    n = re.sub(r"_?fk$", "", n)
    return n


def map_humanoid(arm):
    """Map an armature's bones to canonical humanoid names. Returns (mapping, missing)."""
    bones = arm.data.bones
    m = {}
    spines = []
    for b in bones:
        if any(k in b.name.lower() for k in ("mch", "ik", "pole", "twist", "roll", "_end", "end_site", "tweak", "target")) and not b.use_deform:
            continue
        n = _norm(b.name)
        side = _side(b.name)
        if re.match(r"^(spine|chest|upper_?chest|torso)\d*", n):
            spines.append(b)
            continue
        for canon, pat in _PATTERNS:
            if re.search(pat, n):
                key = canon if side is None and canon in ("hips", "neck", "head") else (f"{canon}.{side}" if side else None)
                if key and key not in m:
                    m[key] = b.name
                break
    # spine chain ordered by height (head z)
    spines.sort(key=lambda b: b.head_local.z)
    if spines:
        m.setdefault("spine", spines[0].name)
        if len(spines) > 1:
            m.setdefault("chest", spines[-1].name if len(spines) < 3 else spines[-2].name)
    if "hips" not in m:  # structural: lowest-ancestor of both thighs
        th = [bones[m[k]] for k in ("thigh.L", "thigh.R") if k in m]
        if th and th[0].parent:
            m["hips"] = th[0].parent.name
    missing = [c for c in CANON if c not in m and not c.startswith(("toe", "clavicle", "chest"))]
    return m, missing


def rig_frame(arm, mapping):
    """Character forward/right/up in armature space. Forward from toes (or feet) relative to heels."""
    b = arm.data.bones
    fwd = None
    for s in ("L", "R"):
        f = mapping.get(f"foot.{s}")
        if f:
            v = b[f].tail_local - b[f].head_local
            v.z = 0
            if v.length > 1e-4:
                fwd = v.normalized() if fwd is None else (fwd + v.normalized()).normalized()
    if fwd is None or fwd.length < 0.5:
        fwd = Vector((0, -1, 0))
    # snap to the closest cardinal axis (assets are almost always axis aligned)
    cands = [Vector(v) for v in ((0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0))]
    fwd = max(cands, key=lambda c: c.dot(fwd))
    right = fwd.cross(UP).normalized()
    return fwd, right


def rig_axes(arm, mapping):
    """Forward/right/up of a humanoid measured from the skeleton itself (works for Y-up, Z-up, -Y-up imports)."""
    b = arm.data.bones
    feet = [b[mapping[k]].head_local for k in ("foot.L", "foot.R") if k in mapping]
    top = b[mapping["head"]].head_local if "head" in mapping else b[mapping["hips"]].tail_local
    base = sum(feet, Vector()) / len(feet) if feet else b[mapping["hips"]].head_local
    up = (top - base).normalized()
    cands = [Vector(v) for v in ((0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0))]
    up = max(cands, key=lambda c: c.dot(up))
    fwd = Vector()
    for s in ("L", "R"):
        f = mapping.get(f"foot.{s}")
        if f:
            v = b[f].tail_local - b[f].head_local
            fwd += (v - up * v.dot(up))
    if fwd.length < 1e-4:
        fwd = up.orthogonal()
    fwd = max([c for c in cands if abs(c.dot(up)) < 0.5], key=lambda c: c.dot(fwd))
    return fwd, fwd.cross(up).normalized(), up


def normalize_rig_up(arm, mapping):
    """Rotate an imported armature (and its skinned children) so its skeleton is Z-up in armature space."""
    F, R, Up = rig_axes(arm, mapping)
    if Up.dot(Vector((0, 0, 1))) > 0.99:
        return False
    q = Up.rotation_difference(Vector((0, 0, 1)))
    arm.matrix_world = q.to_matrix().to_4x4() @ arm.matrix_world
    kids = [o for o in bpy.data.objects if o.parent == arm]
    objs = [arm] + kids
    bpy.context.view_layer.update()
    with bpy.context.temp_override(active_object=arm, object=arm, selected_objects=objs, selected_editable_objects=objs):
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    return True


def local_quat(bone, R):
    """Anatomical rotation R (Quaternion in armature rest axes) -> pose basis quaternion for bone."""
    M = bone.matrix_local.to_3x3()
    return (M.inverted() @ R.to_matrix() @ M).to_quaternion()


def axis_rot(axis, angle):
    return Quaternion(axis, angle)


# ------------------------------------------------------------------ camera helpers
def look_rotation(eye, target, roll=0.0):
    d = (Vector(target) - Vector(eye))
    if d.length < 1e-6:
        d = Vector((0, 1, 0))
    q = d.to_track_quat("-Z", "Y")
    if roll:
        q = q @ Quaternion((0, 0, 1), roll)
    return q


def world_bbox(objs):
    pts = []
    shapes = {pb.custom_shape for o in bpy.data.objects if o.type == "ARMATURE" for pb in o.pose.bones if pb.custom_shape}
    for o in objs:
        if o in shapes:
            continue
        if o.type in ("MESH", "CURVE", "SURFACE", "FONT", "META", "VOLUME", "CURVES", "POINTCLOUD"):
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    if not pts:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def stable_hash(v):
    """Process-independent hash for seeds (Python's hash() is randomised per run -> non-reproducible builds)."""
    import zlib
    return zlib.crc32(str(v).encode())


def smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def ease_in_out(x):
    x = max(0.0, min(1.0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def value_noise(t, seed=0):
    """Smooth 1D noise in [-1,1] (sum of sines with irrational ratios; deterministic, cheap)."""
    s = seed * 12.9898
    return (math.sin(t * 1.0 + s) * 0.5 + math.sin(t * 2.17 + s * 1.3) * 0.3 + math.sin(t * 4.31 + s * 0.7) * 0.2)
