"""Inspect a 3D asset and judge animation readiness. Writes a full JSON report; the CLI prints a summary.

job: {"asset": path, "result": out.json}
"""
import math
import os

import bpy
import bmesh  # must follow bpy when running as the bpy module
import bl_util as U
from mathutils import Vector


def mesh_stats(o, deep=True):
    me = o.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    d = {"name": o.name, "verts": len(me.vertices), "tris": tris, "materials": len(me.materials),
         "uv_layers": len(me.uv_layers), "shape_keys": [k.name for k in me.shape_keys.key_blocks][1:] if me.shape_keys else [],
         "vertex_groups": len(o.vertex_groups), "modifiers": [m.type for m in o.modifiers],
         "armature": next((m.object.name for m in o.modifiers if m.type == "ARMATURE" and m.object), None)}
    if deep and len(me.vertices) < 400000:
        bm = bmesh.new()
        bm.from_mesh(me)
        d["non_manifold_edges"] = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary)
        d["boundary_edges"] = sum(1 for e in bm.edges if e.is_boundary)
        d["zero_area_faces"] = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
        d["loose_verts"] = sum(1 for v in bm.verts if not v.link_edges)
        bm.free()
    return d


def rest_pose_kind(arm, mp):
    for s in ("L", "R"):
        n = mp.get(f"upperarm.{s}")
        if n:
            b = arm.data.bones[n]
            v = (b.tail_local - b.head_local).normalized()
            ang = math.degrees(math.asin(max(-1, min(1, -v.z))))  # degrees below horizontal
            return ("T-pose" if ang < 20 else "A-pose" if ang < 60 else "arms-down"), round(ang, 1)
    return "unknown", None


def inspect(j):
    path = j["asset"]
    U.reset_scene()
    objs = U.import_asset(path)
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    rep = {"asset": os.path.abspath(path), "format": path.rsplit(".", 1)[-1].lower(),
           "size_mb": round(os.path.getsize(path) / 1e6, 2), "objects": {}, "issues": [], "actions": []}
    for o in objs:
        rep["objects"][o.type] = rep["objects"].get(o.type, 0) + 1
    arms = [o for o in objs if o.type == "ARMATURE"]
    shapes = {pb.custom_shape for a in arms for pb in a.pose.bones if pb.custom_shape}
    meshes = [o for o in objs if o.type == "MESH" and o not in shapes]
    rep["meshes"] = [mesh_stats(o, len(meshes) < 200) for o in meshes]
    rep["tris_total"] = sum(m["tris"] for m in rep["meshes"])
    lo, hi = U.world_bbox(meshes or objs)
    dims = hi - lo
    rep["bbox"] = {"min": [round(x, 3) for x in lo], "max": [round(x, 3) for x in hi], "dims": [round(x, 3) for x in dims]}
    # unapplied transforms / odd scale
    for o in objs:
        if o.parent is None and any(abs(s - 1) > 1e-3 for s in o.scale):
            rep["issues"].append(f"unapplied scale on {o.name} {tuple(round(s, 3) for s in o.scale)}")
    hmax = dims.z
    if hmax > 50:
        rep["issues"].append(f"height {hmax:.1f} m: probably centimetre units, scale 0.01")
    elif 0 < hmax < 0.05:
        rep["issues"].append(f"height {hmax:.3f} m: tiny, check units")
    # materials / textures
    mats = {s.material for o in meshes for s in o.material_slots if s.material}
    imgs = {}
    for m in mats:
        if m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    im = n.image
                    ok = bool(im.packed_file) or (im.filepath and os.path.exists(bpy.path.abspath(im.filepath))) or im.source == "GENERATED" or im.has_data
                    imgs[im.name] = {"size": list(im.size), "ok": bool(ok)}
    rep["materials"] = len(mats)
    rep["textures"] = imgs
    miss = [k for k, v in imgs.items() if not v["ok"]]
    if miss:
        rep["issues"].append(f"missing textures: {miss[:5]}")
    big = [k for k, v in imgs.items() if max(v["size"] or [0]) > 4096]
    if big:
        rep["issues"].append(f"textures > 4K (heavy for VR/realtime): {big[:5]}")
    if meshes and not any(m["uv_layers"] for m in rep["meshes"]):
        rep["issues"].append("no UV maps (procedural/triplanar materials only)")
    # rigs
    rep["armatures"] = []
    for a in arms:
        mp, missing = U.map_humanoid(a)
        fwd, right = U.rig_frame(a, mp)
        kind, ang = rest_pose_kind(a, mp)
        cons = sum(len(pb.constraints) for pb in a.pose.bones)
        info = {"name": a.name, "bones": len(a.data.bones), "deform_bones": sum(b.use_deform for b in a.data.bones),
                "humanoid_mapped": len(mp), "missing": missing, "forward": [round(x) for x in fwd], "rest": kind,
                "arm_angle_deg": ang, "constraints": cons,
                "rigify": any(b.name.startswith(("ORG-", "DEF-", "MCH-")) for b in a.data.bones),
                "skinned_meshes": [m["name"] for m in rep["meshes"] if m["armature"] == a.name],
                "extra_chains": [b.name for b in a.data.bones if b.name not in mp.values() and b.parent and not b.children and b.parent.name not in mp.values()][:12],
                "mapping": mp}
        if cons > 20:
            info["note"] = "control rig with constraints: studio animates mapped FK bones; check result"
        rep["armatures"].append(info)
        if missing:
            rep["issues"].append(f"{a.name}: humanoid bones not found {missing} (use rig.map override)")
        if not info["skinned_meshes"]:
            rep["issues"].append(f"{a.name}: no mesh bound with an Armature modifier")
    # actions
    for act in bpy.data.actions:
        fr = act.frame_range
        rep["actions"].append({"name": act.name, "frames": [int(fr[0]), int(fr[1])]})
    # verdict
    if arms and rep["armatures"][0]["humanoid_mapped"] >= 14 and rep["armatures"][0]["skinned_meshes"]:
        v = "animation_ready_humanoid"
    elif arms:
        v = "rigged_non_humanoid_or_partial"
    elif meshes and 0.3 < dims.z < 5 and len(meshes) <= 20 and (1.2 < dims.z / max(dims.x, dims.y, 1e-6) < 6 or
                                                                 (0.7 < max(dims.x, dims.y) / dims.z < 1.15 and min(dims.x, dims.y) < 0.35 * dims.z)):  # upright or T-posed figure
        v = "unrigged_character_candidate"
    elif len(meshes) > 20 or max(dims) > 15:
        v = "environment_or_set"
    else:
        v = "prop"
    rep["verdict"] = v
    rec = {"animation_ready_humanoid": "use directly: actors[].asset; procedural locomotion + mocap retarget supported",
           "rigged_non_humanoid_or_partial": "procedural/keyframe animation on named bones; spring chains; or supply rig.map",
           "unrigged_character_candidate": "auto-rig: `studio rig <asset>` (proportional armature + distance weights), or Mixamo/AccuRig for production",
           "environment_or_set": "use as environment.asset; check tris for VR budget",
           "prop": "use as props[].asset; can be animated/simulated (rigid body, fracture)"}
    rep["recommendation"] = rec[v]
    return rep


if __name__ == "__main__":
    U.main(inspect)
