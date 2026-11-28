"""Retargeting (BVH / FBX / glTF / existing actions -> any humanoid rig) and auto-rigging of unrigged humanoid meshes.

Retarget math: source armature-space deltas D_s are re-expressed in target axes (A), corrected for rest-pose
differences (T vs A pose) per bone (C_b), then converted to parent-relative anatomical rotations L used by
anim_character (so mocap clips mix with procedural actions on one timeline). Root motion is scaled by leg length.
"""
import math

import bpy
import bl_util as U
from mathutils import Matrix, Quaternion, Vector

PARENT = {"spine": "hips", "chest": "spine", "neck": "chest", "head": "neck",
          "clavicle.L": "chest", "upperarm.L": "clavicle.L", "forearm.L": "upperarm.L", "hand.L": "forearm.L",
          "clavicle.R": "chest", "upperarm.R": "clavicle.R", "forearm.R": "upperarm.R", "hand.R": "forearm.R",
          "thigh.L": "hips", "shin.L": "thigh.L", "foot.L": "shin.L", "toe.L": "foot.L",
          "thigh.R": "hips", "shin.R": "thigh.R", "foot.R": "shin.R", "toe.R": "foot.R"}


def canon_parent(c, have):
    p = PARENT.get(c)
    while p and p not in have:
        p = PARENT.get(p)
    return p


def leg_len(arm, mp):
    b = arm.data.bones
    s = arm.matrix_world.to_scale().z
    return ((b[mp["shin.L"]].head_local - b[mp["thigh.L"]].head_local).length
            + (b[mp["foot.L"]].head_local - b[mp["shin.L"]].head_local).length) * s


def load_clip(src, target_arm):
    """src: {"bvh": path} | {"file": fbx/glb path, "action": name?} | {"action": name on target}
    -> {"fps", "frames": [{canon: quat tuple}], "hips": [(left, fwd, up)]}"""
    sc = bpy.context.scene
    before = set(bpy.data.objects)
    if "bvh" in src:
        bpy.ops.import_anim.bvh(filepath=src["bvh"], update_scene_fps=False, update_scene_duration=False, rotate_mode="NATIVE")
    elif "file" in src:
        U.import_asset(src["file"])
    new = [o for o in bpy.data.objects if o not in before]
    srcarm = next((o for o in new if o.type == "ARMATURE"), None) if new else None
    if srcarm is None:
        if "action" not in src:
            raise RuntimeError(f"no armature/animation in {src}")
        srcarm = target_arm  # play the asset's own action
    act = bpy.data.actions.get(src["action"]) if src.get("action") else (srcarm.animation_data.action if srcarm.animation_data else None)
    if act is None:
        raise RuntimeError(f"clip {src}: no action found")
    ad = srcarm.animation_data or srcarm.animation_data_create()
    ad.action = act
    if ad.action_slot is None and act.slots:
        ad.action_slot = act.slots[0]
    f0, f1 = (int(x) for x in act.frame_range)
    fps_src = src.get("fps", 120 if "bvh" in src and f1 - f0 > 600 else sc.render.fps)
    sm, _ = U.map_humanoid(srcarm)
    tm, _ = U.map_humanoid(target_arm)
    have = [c for c in U.CANON if c in sm and c in tm]
    Fs, Rs, Us = U.rig_axes(srcarm, sm)
    Ft, Rt, Ut = U.rig_axes(target_arm, tm)
    A = _frame(Fs, Us, Ft, Ut)
    sb, tb = srcarm.data.bones, target_arm.data.bones
    C = {}
    for c in have:
        sd = (sb[sm[c]].tail_local - sb[sm[c]].head_local).normalized()
        td = (tb[tm[c]].tail_local - tb[tm[c]].head_local).normalized()
        C[c] = td.rotation_difference(A @ sd).to_matrix()
    scale = leg_len(target_arm, tm) / max(1e-6, leg_len(srcarm, sm))
    rest_h = sb[sm["hips"]].head_local.copy()
    frames, hips = [], []
    step = max(1, int(round(fps_src / sc.render.fps)))
    keep_frame = sc.frame_current
    for f in range(f0, f1 + 1, step):
        sc.frame_set(f)
        D = {}
        for c in have:
            pb = srcarm.pose.bones[sm[c]]
            Ds = pb.matrix.to_3x3() @ sb[sm[c]].matrix_local.to_3x3().inverted()
            D[c] = A @ Ds @ A.inverted() @ C[c]
        fr = {}
        for c in have:
            p = canon_parent(c, have)
            L = D[c] if p is None else D[p].inverted() @ D[c]
            fr[c] = tuple(L.to_quaternion())
        frames.append(fr)
        hp = srcarm.pose.bones[sm["hips"]].matrix.translation - rest_h
        d = (A @ hp) * scale * srcarm.matrix_world.to_scale().z
        hips.append((d.dot(-Rt), d.dot(Ft), d.dot(Ut)))
    sc.frame_set(keep_frame)
    if srcarm is not target_arm:
        for o in new:
            bpy.data.objects.remove(o)
    return {"fps": sc.render.fps, "frames": frames, "hips": hips, "source_bones": len(sm), "mapped": len(have)}


def _frame(u_from, n_from, u_to, n_to):
    def basis(u, n):
        u = u.normalized()
        n = (n - u * n.dot(u)).normalized()
        return Matrix((u, n, u.cross(n))).transposed()
    return basis(u_to, n_to) @ basis(u_from, n_from).inverted()


# ---------------------------------------------------------------- auto-rig
def autorig(j):
    """job: {"asset", "out", "forward": "-Y", "result"} — proportional humanoid armature + heat (or distance) weights."""
    U.reset_scene()
    objs = U.import_asset(j["asset"])
    meshes = [o for o in objs if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("no mesh to rig")
    for o in objs:
        if o.type == "ARMATURE":
            raise RuntimeError("asset already has an armature; use it directly or retarget")
    bpy.context.view_layer.update()
    lo, hi = U.world_bbox(meshes)
    H = hi.z - lo.z
    cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    verts = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
    def band(z0, z1):
        return [v for v in verts if lo.z + z0 * H <= v.z <= lo.z + z1 * H]
    sh = band(0.74, 0.84)
    span = max((abs(v.x - cx) for v in sh), default=0.45 * H)
    wide = max((abs(v.x - cx) for v in verts), default=span)
    tpose = span > 0.75 * wide
    hand = max(verts, key=lambda v: abs(v.x - cx))
    legs = band(0.25, 0.45)
    hipw = (sum(abs(v.x - cx) for v in legs) / max(1, len(legs))) if legs else 0.1 * H / 1.8
    import test_character as TC
    T = TC.bone_table(H)
    ad = bpy.data.armatures.new("AutoRig")
    arm = U.link(bpy.data.objects.new("AutoRig", ad))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    off = Vector((cx, cy, lo.z))
    for n, a, b, p, r in T:
        a, b = a.copy(), b.copy()
        side = 1 if n.endswith(".L") else -1 if n.endswith(".R") else 0
        if n.startswith(("thigh", "shin", "foot", "toe")):
            a.x = b.x = side * hipw
        if n.startswith(("upperarm", "forearm", "hand")) and not tpose:
            sh_pt = Vector((side * 0.18 * H / 1.8, 0, 0.817 * H))
            hv = Vector((hand.x - cx, 0, hand.z - lo.z))
            hv.x = abs(hv.x) * side
            dirv = (hv - sh_pt).normalized()
            seg = {"upperarm": (0.0, 0.43), "forearm": (0.43, 0.84), "hand": (0.84, 1.0)}[n.split(".")[0]]
            L = (hv - sh_pt).length
            a, b = sh_pt + dirv * L * seg[0], sh_pt + dirv * L * seg[1]
        elif n.startswith(("upperarm", "forearm", "hand")):
            k = (span / (0.81 * H / 1.8))
            a.x *= k
            b.x *= k
        e = ad.edit_bones.new(n)
        e.head, e.tail = a + off, b + off
        if p:
            e.parent = eb[p]
            e.use_connect = (eb[p].tail - e.head).length < 1e-4
        eb[n] = e
    bpy.ops.object.mode_set(mode="OBJECT")
    method = "heat"
    for m in meshes:
        m.select_set(True)
    arm.select_set(True)
    try:
        with bpy.context.temp_override(active_object=arm, object=arm, selected_objects=meshes + [arm], selected_editable_objects=meshes + [arm]):
            bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        empty = sum(1 for m in meshes for v in m.data.vertices if not v.groups)
        if empty > 0.02 * sum(len(m.data.vertices) for m in meshes):
            raise RuntimeError(f"heat weighting left {empty} vertices unweighted")
    except Exception as ex:
        method = f"distance (heat failed: {str(ex)[:80]})"
        for m in meshes:
            m.vertex_groups.clear()
            m.parent = arm
            mod = m.modifiers.new("Armature", "ARMATURE")
            mod.object = arm
            vg = {n: m.vertex_groups.new(name=n) for n, *_ in T}
            segs = [(n, ad.bones[n].head_local, ad.bones[n].tail_local, r) for n, a, b, p, r in T]
            for v in m.data.vertices:
                w = m.matrix_world @ v.co
                ds = sorted(((TC.seg_dist(w, a, b)[0] / max(r, 1e-3), n) for n, a, b, r in segs))[:3]
                ws = [(math.exp(-(d * d) / 1.2), n) for d, n in ds]
                tot = sum(x for x, _ in ws)
                for x, n in ws:
                    if x / tot > 0.04:
                        vg[n].add([v.index], x / tot, "REPLACE")
    out = j["out"]
    if out.endswith((".glb", ".gltf")):
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_animations=False)
    elif out.endswith(".fbx"):
        bpy.ops.export_scene.fbx(filepath=out, add_leaf_bones=False)
    else:
        bpy.ops.wm.save_as_mainfile(filepath=out)
    return {"out": out, "height": round(H, 3), "pose": "T" if tpose else "A", "weights": method, "meshes": len(meshes)}


if __name__ == "__main__":
    U.main(autorig)
