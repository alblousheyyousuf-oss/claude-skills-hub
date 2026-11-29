"""Generate a rigged test mannequin (smooth-skinned, T-pose, cape bone chain, face shape keys).

job: {"out": "hero.glb"|".fbx"|".blend", "naming": "blender"|"mixamo", "height": 1.8, "cape": true,
      "color": [r,g,b], "result": "..."}
Facing -Y, left side +X (Blender convention).
"""
import math

import bpy
import bl_util as U
from mathutils import Vector

MIXAMO = {"hips": "Hips", "spine": "Spine", "chest": "Spine2", "neck": "Neck", "head": "Head",
          "clavicle": "Shoulder", "upperarm": "Arm", "forearm": "ForeArm", "hand": "Hand",
          "thigh": "UpLeg", "shin": "Leg", "foot": "Foot", "toe": "ToeBase"}


def bone_table(h):
    s = h / 1.8
    T = [  # name, head, tail, parent, radius
        ("hips", (0, 0, 1.00), (0, 0, 1.10), None, 0.15),
        ("spine", (0, 0, 1.10), (0, 0, 1.30), "hips", 0.14),
        ("chest", (0, 0, 1.30), (0, 0, 1.50), "spine", 0.16),
        ("neck", (0, 0, 1.50), (0, 0, 1.60), "chest", 0.06),
        ("head", (0, 0, 1.60), (0, 0, 1.84), "neck", 0.11),
    ]
    for side, x in (("L", 1), ("R", -1)):
        T += [
            (f"clavicle.{side}", (0.03 * x, 0, 1.47), (0.17 * x, 0, 1.47), "chest", 0.055),
            (f"upperarm.{side}", (0.18 * x, 0, 1.47), (0.46 * x, 0, 1.47), f"clavicle.{side}", 0.05),
            (f"forearm.{side}", (0.46 * x, 0, 1.47), (0.71 * x, 0, 1.47), f"upperarm.{side}", 0.042),
            (f"hand.{side}", (0.71 * x, 0, 1.47), (0.81 * x, 0, 1.47), f"forearm.{side}", 0.04),
            (f"thigh.{side}", (0.10 * x, 0, 1.00), (0.10 * x, -0.015, 0.54), "hips", 0.08),
            (f"shin.{side}", (0.10 * x, -0.015, 0.54), (0.10 * x, 0.0, 0.09), f"thigh.{side}", 0.06),
            (f"foot.{side}", (0.10 * x, 0.0, 0.09), (0.10 * x, -0.14, 0.03), f"shin.{side}", 0.045),
            (f"toe.{side}", (0.10 * x, -0.14, 0.03), (0.10 * x, -0.21, 0.03), f"foot.{side}", 0.035),
        ]
    return [(n, Vector(a) * s, Vector(b) * s, p, r * s) for n, a, b, p, r in T]


def rename(n, naming):
    if naming != "mixamo":
        return n
    base, _, side = n.partition(".")
    pre = {"L": "Left", "R": "Right"}.get(side, "")
    return "mixamorig:" + pre + MIXAMO.get(base, base)


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length, t


def build(j):
    U.reset_scene()
    h = j.get("height", 1.8)
    naming = j.get("naming", "blender")
    T = bone_table(h)
    # --- armature
    ad = bpy.data.armatures.new("HeroRig")
    arm = U.link(bpy.data.objects.new("Hero", ad))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for n, a, b, p, r in T:
        e = ad.edit_bones.new(rename(n, naming))
        e.head, e.tail = a, b
        if p:
            e.parent = eb[p]
            e.use_connect = (e.parent.tail - e.head).length < 1e-4
        eb[n] = e
    cape = j.get("cape", True)
    cape_bones = []
    if cape:
        prev = eb["chest"]
        for i in range(4):
            z0, z1 = 1.46 - i * 0.22, 1.46 - (i + 1) * 0.22
            e = ad.edit_bones.new(f"cape_{i + 1:02d}")
            e.head, e.tail = Vector((0, 0.17 + i * 0.01, z0)) * (h / 1.8), Vector((0, 0.18 + i * 0.01, z1)) * (h / 1.8)
            e.parent = prev
            e.use_connect = i > 0
            prev = e
            cape_bones.append(e.name)
    bpy.ops.object.mode_set(mode="OBJECT")

    # --- body: metaball capsules -> mesh
    mb = bpy.data.metaballs.new("BodyMB")
    mb.resolution = 0.025 * h / 1.8
    mb.threshold = 0.6
    for n, a, b, p, r in T:
        steps = max(2, int((b - a).length / (r * 0.9)) + 1)
        for k in range(steps):
            el = mb.elements.new(type="BALL")
            el.co = a.lerp(b, k / (steps - 1))
            el.radius = r * 1.55 * (1.08 if n == "head" else 1.0)
    mbo = U.link(bpy.data.objects.new("BodyMB", mb))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mbo.evaluated_get(dg))
    bpy.data.objects.remove(mbo)
    body = U.link(bpy.data.objects.new("HeroBody", me))
    for poly in me.polygons:
        poly.use_smooth = True
    body.data.materials.append(U.mat_principled("HeroSkin", j.get("color", (0.55, 0.42, 0.33)), 0.55))
    # smooth distance weights (top-2 bones, gaussian falloff) -> natural blending at joints
    vg = {n: body.vertex_groups.new(name=rename(n, naming)) for n, *_ in T}
    for v in me.vertices:
        ds = sorted(((seg_dist(v.co, a, b)[0] / max(r, 1e-3), n) for n, a, b, p, r in T))[:3]
        ws = [(math.exp(-(d * d) / 1.2), n) for d, n in ds]
        tot = sum(w for w, _ in ws)
        for w, n in ws:
            if w / tot > 0.04:
                vg[n].add([v.index], w / tot, "REPLACE")
    # --- face shape keys (jaw / blink / brow) on head region
    sk = body.shape_key_add(name="Basis")
    hz = T[4][1].z
    for name in ("jawOpen", "eyeBlinkLeft", "eyeBlinkRight", "browDownLeft", "browDownRight", "mouthSmileLeft", "mouthSmileRight"):
        k = body.shape_key_add(name=name, from_mix=False)
        for i, v in enumerate(me.vertices):
            c = v.co
            if c.z < hz or c.y > 0:  # front of head only
                continue
            rel = (c.z - hz) / (0.24 * h / 1.8)
            if name == "jawOpen" and rel < 0.35:
                k.data[i].co = c + Vector((0, 0.01, -0.035 * (1 - rel / 0.35))) * (h / 1.8)
            elif name.startswith("eyeBlink") and 0.5 < rel < 0.7 and (c.x > 0) == name.endswith("Left"):
                k.data[i].co = c + Vector((0, 0, -0.008))
            elif name.startswith("browDown") and 0.68 < rel < 0.82 and (c.x > 0) == name.endswith("Left"):
                k.data[i].co = c + Vector((0, -0.004, -0.01))
            elif name.startswith("mouthSmile") and 0.22 < rel < 0.4 and (c.x > 0) == name.endswith("Left"):
                k.data[i].co = c + Vector((0.006 if c.x > 0 else -0.006, 0, 0.008))
    body.parent = arm
    mod = body.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    # --- cape mesh weighted to cape bones
    if cape:
        cm = bpy.data.meshes.new("CapeMesh")
        verts, faces = [], []
        rows, cols = 9, 7
        for r in range(rows):
            z = (1.47 - r * 0.88 / (rows - 1)) * h / 1.8
            for c in range(cols):
                u = c / (cols - 1) - 0.5
                w = 0.36 + 0.12 * r / (rows - 1)
                verts.append((u * w * h / 1.8, (0.19 + 0.02 * r / rows + 0.04 * abs(u)) * h / 1.8, z))
        for r in range(rows - 1):
            for c in range(cols - 1):
                faces.append((r * cols + c, r * cols + c + 1, (r + 1) * cols + c + 1, (r + 1) * cols + c))
        cm.from_pydata(verts, [], faces)
        capeo = U.link(bpy.data.objects.new("HeroCape", cm))
        capeo.data.materials.append(U.mat_principled("CapeCloth", (0.35, 0.05, 0.05), 0.8))
        sol = capeo.modifiers.new("Thick", "SOLIDIFY")
        sol.thickness = 0.01
        cvg = {b: capeo.vertex_groups.new(name=b) for b in cape_bones}
        cvg["chest"] = capeo.vertex_groups.new(name=rename("chest", naming))
        for i, v in enumerate(cm.vertices):
            r = i // cols
            seg = r / (rows - 1) * 4
            k = min(3, int(seg))
            f = seg - k
            if r == 0:
                cvg["chest"].add([i], 1.0, "REPLACE")
                continue
            cvg[cape_bones[k]].add([i], 1 - f, "REPLACE")
            if k + 1 < 4 and f > 0:
                cvg[cape_bones[k + 1]].add([i], f, "REPLACE")
        capeo.parent = arm
        m2 = capeo.modifiers.new("Armature", "ARMATURE")
        m2.object = arm
    out = j["out"]
    if out.endswith((".glb", ".gltf")):
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB" if out.endswith(".glb") else "GLTF_SEPARATE", export_animations=False)
    elif out.endswith(".fbx"):
        bpy.ops.export_scene.fbx(filepath=out, add_leaf_bones=False)
    else:
        bpy.ops.wm.save_as_mainfile(filepath=out)
    return {"out": out, "verts": len(me.vertices), "bones": len(ad.bones)}


if __name__ == "__main__":
    U.main(build)
