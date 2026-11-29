"""Procedural sets (ground, ruins kit, rocks), atmosphere (fog volume), water, and set dressing that avoids
the action paths so characters never walk through props."""
import math
import random

import bpy
import bmesh
import bl_util as U
from mathutils import Vector, noise


def ground(size=60, terrain=0.0, mat="ground", seed=1):
    me = bpy.data.meshes.new("Ground")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=120 if terrain else 2, y_segments=120 if terrain else 2, size=size / 2)
    if terrain:
        for v in bm.verts:
            r = (v.co.xy.length / (size / 2))
            v.co.z = terrain * noise.noise(Vector((v.co.x * 0.08 + seed, v.co.y * 0.08, 0))) * min(1, r * 3)
    bm.to_mesh(me)
    bm.free()
    o = U.link(bpy.data.objects.new("Ground", me), U.collection("Ground"))
    for p in me.polygons:
        p.use_smooth = True
    m = U.mat_noise_stone("GroundMat", (0.26, 0.24, 0.21), (0.12, 0.11, 0.10), scale=1.5, bump=0.25, rough=0.95)
    me.materials.append(m)
    return o


def _rock(name, size, seed, mat):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in bm.verts:
        n = noise.noise(v.co * 1.7 + Vector((seed, seed * 0.3, 0)))
        v.co *= 1 + 0.35 * n
        v.co.z *= 0.65
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.scale = (size, size * random.uniform(0.7, 1.2), size)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = False
    return o


def _column(name, h, r, broken, seed, mat):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=r, radius2=r * 0.92, depth=h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, h / 2))
    # fluting / weathering
    for v in bm.verts:
        a = math.atan2(v.co.y, v.co.x)
        k = 1 + 0.04 * math.cos(a * 14) + 0.05 * noise.noise(v.co * 3 + Vector((seed, 0, 0)))
        v.co.x *= k
        v.co.y *= k
    if broken:  # slanted break at the top
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        cut_h = h * random.uniform(0.45, 0.85)
        nrm = Vector((random.uniform(-0.6, 0.6), random.uniform(-0.6, 0.6), 1)).normalized()
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, cut_h), plane_no=nrm, clear_outer=True)
        edges = [e for e in bm.edges if e.is_boundary]
        if edges:
            bmesh.ops.holes_fill(bm, edges=edges)
    # base plinth
    base = bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, verts=base["verts"], vec=(r * 2.6, r * 2.6, 0.25))
    bmesh.ops.translate(bm, verts=base["verts"], vec=(0, 0, 0.12))
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    me.materials.append(mat)
    return o


def _wall(name, length, h, seed, mat):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rnd = random.Random(seed)
    nx = max(2, int(length / 0.6))
    for i in range(nx):  # stacked blocks with a ruined, uneven top
        col_h = h * (0.35 + 0.65 * abs(noise.noise(Vector((i * 0.4 + seed, 0, 0)))) * 1.6)
        ny = max(1, int(col_h / 0.45))
        for j in range(ny):
            c = bmesh.ops.create_cube(bm, size=1)
            sx, sz = 0.58, 0.43
            bmesh.ops.scale(bm, verts=c["verts"], vec=(sx * rnd.uniform(0.92, 1.0), 0.5, sz * rnd.uniform(0.9, 1.0)))
            bmesh.ops.translate(bm, verts=c["verts"], vec=(i * 0.6 - length / 2 + (0.3 if j % 2 else 0), rnd.uniform(-0.03, 0.03), 0.22 + j * 0.45))
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    me.materials.append(mat)
    return o


def _arch(name, w, h, mat):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    for x in (-w / 2, w / 2):
        c = bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, verts=c["verts"], vec=(0.6, 0.7, h))
        bmesh.ops.translate(bm, verts=c["verts"], vec=(x, 0, h / 2))
    segs = 9
    for k in range(segs):
        a0, a1 = math.pi * k / segs, math.pi * (k + 1) / segs
        am = (a0 + a1) / 2
        c = bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, verts=c["verts"], vec=(0.55, 0.7, 0.42))
        bmesh.ops.rotate(bm, verts=c["verts"], cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(-am + math.pi / 2, 3, "Y"))
        bmesh.ops.translate(bm, verts=c["verts"], vec=(math.cos(am) * w / 2, 0, h + math.sin(am) * w / 2))
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    me.materials.append(mat)
    return o


def keepout_ok(p, paths, margin):
    for (a, b) in paths:
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
        if (p - (a + ab * t)).length < margin:
            return False
    return True


def ruins(paths, area, seed=3, density=1.0):
    """Ancient ruins around the action. paths: list of (Vector a, Vector b) 2D segments to keep clear."""
    rnd = random.Random(seed)
    random.seed(seed)
    coll = U.collection("Set")
    stone = U.mat_noise_stone("RuinStone", (0.42, 0.39, 0.34), (0.2, 0.19, 0.17), scale=3.0, bump=0.5)
    moss = U.mat_noise_stone("MossStone", (0.2, 0.26, 0.15), (0.12, 0.14, 0.1), scale=5.0, bump=0.4)
    (x0, y0), (x1, y1) = area
    placed = []
    def spot(margin):
        for _ in range(60):
            p = Vector((rnd.uniform(x0, x1), rnd.uniform(y0, y1), 0))
            if keepout_ok(p, paths, margin) and all((p - q).length > 1.2 for q in placed):
                placed.append(p)
                return p
        return None
    n_cols = int(12 * density)
    # colonnades flanking the main path
    for (a, b) in paths[:1]:
        d = (b - a)
        L = d.length
        if L < 1:
            continue
        dn = d.normalized()
        side = Vector((-dn.y, dn.x, 0))
        k = 0
        s = 1.0
        while s < L - 0.5:
            for sgn in (1, -1):
                p = a + dn * s + side * sgn * rnd.uniform(2.3, 2.8)
                o = _column(f"Column_{k}", rnd.uniform(3.2, 4.6), 0.28, rnd.random() < 0.55, k, stone if rnd.random() < 0.7 else moss)
                o.location = p
                o.rotation_euler.z = rnd.uniform(0, 6.28)
                coll.objects.link(o)
                placed.append(p)
                k += 1
            s += rnd.uniform(2.6, 3.4)
    for i in range(n_cols // 2):
        p = spot(2.0)
        if p is None:
            continue
        o = _column(f"ColumnB_{i}", rnd.uniform(1.0, 4.0), 0.3, True, 100 + i, stone)
        o.location = p
        if rnd.random() < 0.3:  # fallen column
            o.rotation_euler = (math.radians(88), 0, rnd.uniform(0, 6.28))
            o.location.z = 0.3
        coll.objects.link(o)
    for i in range(int(5 * density)):
        p = spot(2.5)
        if p is None:
            continue
        o = _wall(f"Wall_{i}", rnd.uniform(2.5, 6), rnd.uniform(1.2, 3.0), i, stone if i % 2 else moss)
        o.location = p
        o.rotation_euler.z = rnd.uniform(0, 3.14)
        coll.objects.link(o)
    p = spot(2.2)
    if p is not None:
        o = _arch("Arch", 3.0, 3.2, stone)
        o.location = p
        o.rotation_euler.z = rnd.uniform(0, 3.14)
        coll.objects.link(o)
    for i in range(int(40 * density)):
        p = spot(1.1)
        if p is None:
            continue
        o = _rock(f"Rubble_{i}", rnd.uniform(0.12, 0.45), i, stone)
        o.location = p
        o.rotation_euler = (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6))
        coll.objects.link(o)
    return coll


def fog_volume(center, size, density, color, noise_amt=0.6, height=6.0):
    me = bpy.data.meshes.new("FogBox")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bm.to_mesh(me)
    bm.free()
    o = U.link(bpy.data.objects.new("Atmosphere", me), U.collection("FX"))
    o.scale = (size, size, height)
    o.location = (center[0], center[1], height / 2 - 0.2)
    me.materials.append(U.mat_volume("FogMat", color, density, 0.45, noise=noise_amt, noise_scale=0.6))
    o.visible_shadow = False
    return o


def ocean(size=40, z=0.0, wave=1.0, frames=(1, 250), fps=24):
    me = bpy.data.meshes.new("OceanBase")
    o = U.link(bpy.data.objects.new("Ocean", me))
    o.location.z = z
    m = o.modifiers.new("Ocean", "OCEAN")
    m.geometry_mode = "GENERATE"
    m.size = size / 10
    m.spatial_size = int(size)
    m.wave_scale = wave
    m.resolution = 12
    m.use_foam = False
    U.set_keys(o, 'modifiers["Ocean"].time', 0, [frames[0], frames[1]], [0, (frames[1] - frames[0]) / fps], "LINEAR")
    mat = U.mat_principled("Water", (0.02, 0.06, 0.08), 0.05)
    b = U._bsdf(mat)
    b.inputs["Transmission Weight"].default_value = 0.6
    b.inputs["IOR"].default_value = 1.33
    me.materials.append(mat)
    return o
