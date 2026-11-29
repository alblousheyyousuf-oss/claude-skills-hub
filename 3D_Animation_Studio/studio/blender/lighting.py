"""World, mood presets, lights (incl. per-shot cheats and event-driven flashes), color management."""
import math
import random

import bpy
import bl_util as U
from mathutils import Vector

# mood presets: world color/strength, sun (elevation, azimuth deg, color, strength), rim/fill tint, fog
MOODS = {
    "night_storm": dict(world=(0.012, 0.016, 0.03), wstr=1.0, sun=(35, 210, (0.55, 0.65, 1.0), 0.6), fog=(0.45, 0.5, 0.6), fog_d=0.012, rim=(0.6, 0.7, 1.0), exposure=0.6),
    "moonlight": dict(world=(0.01, 0.015, 0.035), wstr=1.0, sun=(40, 200, (0.6, 0.7, 1.0), 0.9), fog=(0.4, 0.45, 0.6), fog_d=0.006, rim=(0.7, 0.8, 1.0), exposure=0.8),
    "golden_hour": dict(sky=True, sun=(7, 250, (1.0, 0.72, 0.45), 4.0), fog=(1.0, 0.8, 0.6), fog_d=0.004, rim=(1.0, 0.75, 0.5), exposure=0.0),
    "overcast": dict(world=(0.5, 0.55, 0.6), wstr=1.2, sun=None, fog=(0.7, 0.72, 0.75), fog_d=0.006, rim=(0.9, 0.9, 1.0), exposure=0.3),
    "noon": dict(sky=True, sun=(65, 160, (1.0, 0.97, 0.92), 5.0), fog=(0.8, 0.85, 0.95), fog_d=0.002, rim=(1, 1, 1), exposure=-0.5),
    "interior_dark": dict(world=(0.004, 0.004, 0.005), wstr=1.0, sun=None, fog=(0.4, 0.35, 0.3), fog_d=0.02, rim=(1.0, 0.6, 0.3), exposure=1.0),
    "dusk_fantasy": dict(world=(0.05, 0.03, 0.08), wstr=1.0, sun=(12, 240, (1.0, 0.45, 0.3), 1.5), fog=(0.6, 0.45, 0.7), fog_d=0.008, rim=(0.6, 0.5, 1.0), exposure=0.4),
    "studio": dict(world=(0.05, 0.05, 0.05), wstr=1.0, sun=None, fog=None, fog_d=0.0, rim=(1, 1, 1), exposure=0.0),
}


def world(mood_name, strength_scale=1.0):
    m = MOODS.get(mood_name, MOODS["overcast"])
    sc = bpy.context.scene
    w = bpy.data.worlds.new("World")
    sc.world = w
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    if m.get("sky"):
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "MULTIPLE_SCATTERING"
        el, az = m["sun"][0], m["sun"][1]
        sky.sun_elevation = math.radians(el)
        sky.sun_rotation = math.radians(az)
        try:
            sky.sun_disc = False  # the sun lamp provides the direct light
        except Exception:
            pass
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.35 * strength_scale
    else:
        bg.inputs["Color"].default_value = (*m["world"], 1)
        bg.inputs["Strength"].default_value = m.get("wstr", 1.0) * strength_scale
    sun = None
    if m.get("sun"):
        el, az, col, st = m["sun"]
        ld = bpy.data.lights.new("Sun", "SUN")
        ld.energy = st
        ld.color = col
        ld.angle = math.radians(1.5 if el > 20 else 3)
        sun = U.link(bpy.data.objects.new("Sun", ld))
        sun.rotation_euler = (math.radians(90 - el), 0, math.radians(az + 90))
    return m, bg, sun


def color_management(look):
    sc = bpy.context.scene
    vs = sc.view_settings
    vs.view_transform = look.get("view_transform", "AgX")
    try:
        vs.look = look.get("look", "AgX - Punchy")
    except TypeError:
        vs.look = "None"
    vs.exposure = look.get("exposure", 0.0)
    sc.render.use_motion_blur = look.get("motion_blur", 0.5) > 0
    sc.render.motion_blur_shutter = look.get("motion_blur", 0.5)


def add_light(spec, name=None):
    typ = spec.get("light", spec.get("kind", "AREA")).upper()
    typ = {"KEY": "AREA", "FILL": "AREA", "RIM": "SPOT", "PRACTICAL": "POINT"}.get(typ, typ)
    ld = bpy.data.lights.new(name or spec.get("id", "Light"), typ)
    ld.energy = spec.get("energy", 300)
    ld.color = spec.get("color", (1, 1, 1))
    if typ == "AREA":
        ld.size = spec.get("size", 2.0)
    if typ == "SPOT":
        ld.spot_size = math.radians(spec.get("cone", 45))
        ld.spot_blend = 0.4
    if typ in ("POINT", "SPOT"):
        ld.shadow_soft_size = spec.get("radius", 0.15)
    o = U.link(bpy.data.objects.new(name or spec.get("id", "Light"), ld))
    o.location = spec.get("pos", (0, 0, 3))
    if "aim" in spec:
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = U.look_rotation(o.location, spec["aim"])
    return o


def shot_rig(shot, cam_pos, subj, frames, mood, key_side=1.0):
    """Classic cinematography cheat: per-shot key + rim positioned from the camera/subject axis.
    Lights are keyed visible only during their shot (energy 0 outside)."""
    m = MOODS.get(mood, MOODS["overcast"])
    f0, f1 = frames
    axis = (Vector(subj) - Vector(cam_pos))
    axis.z = 0
    if axis.length < 1e-3:
        axis = Vector((0, 1, 0))
    axis.normalize()
    side = Vector((-axis.y, axis.x, 0)) * key_side
    out = []
    rig = shot.get("lighting", {})
    key_e = rig.get("key", 220.0)
    rim_e = rig.get("rim", 450.0)
    fill_e = rig.get("fill", 40.0)
    specs = []
    if key_e > 0:
        specs.append(("key", Vector(subj) - axis * 2.6 + side * 2.4 + Vector((0, 0, 1.6)), key_e, rig.get("key_color", (1.0, 0.92, 0.82)), 2.0, "AREA"))
    if rim_e > 0:
        specs.append(("rim", Vector(subj) + axis * 3.2 - side * 1.6 + Vector((0, 0, 2.2)), rim_e, m["rim"], 0.0, "SPOT"))
    if fill_e > 0:
        specs.append(("fill", Vector(subj) - axis * 3.0 - side * 2.5 + Vector((0, 0, 0.8)), fill_e, (0.75, 0.82, 1.0), 4.0, "AREA"))
    for kind, pos, e, col, size, typ in specs:
        o = add_light({"light": typ, "energy": e, "color": col, "size": size, "pos": tuple(pos), "aim": tuple(Vector(subj) + Vector((0, 0, 0.2))), "cone": 40}, f"{shot['id']}_{kind}")
        U.set_keys(o.data, "energy", 0, [f0 - 1, f0, f1, f1 + 1], [0, e, e, 0], "CONSTANT")
        out.append(o.name)
    return out


def flicker(light_obj, frames, base, amount=0.35, speed=9.0, seed=0):
    f0, f1 = frames
    fs = list(range(f0, f1 + 1))
    fps = bpy.context.scene.render.fps
    vals = [base * (1 + amount * U.value_noise(f / fps * speed, seed)) for f in fs]
    U.set_keys(light_obj.data, "energy", 0, fs, vals)


def lightning_flash(t, sun, world_bg, fps, strength=1.0, seed=0):
    """Sun + sky spike pattern of a lightning strike: 2-3 stutters over ~0.4 s. Returns flash frames."""
    rnd = random.Random(seed)
    f = int(t * fps)
    pattern = [(0, 1.0), (2, 0.25), (3, 0.9), (5, 0.15), (7, 0.55), (10, 0.0)]
    frames = []
    for df, k in pattern:
        frames.append((f + df, k * strength * rnd.uniform(0.8, 1.2)))
    return frames


def apply_flashes(flashes, sun, world_bg, base_sun, base_world, sun_peak=25.0, world_peak=1.2):
    if not flashes:
        return
    flashes.sort()
    fs, sv, wv = [], [], []
    last = -10
    for f, k in flashes:
        if f - last > 1:
            fs.append(f - 1); sv.append(base_sun); wv.append(base_world)
        fs.append(f); sv.append(base_sun + sun_peak * k); wv.append(base_world + world_peak * k)
        last = f
    if sun is not None:
        U.set_keys(sun.data, "energy", 0, fs, sv, "LINEAR")
    U.set_keys(bpy.context.scene.world.node_tree, f'nodes["{world_bg.name}"].inputs[1].default_value', 0, fs, wv, "LINEAR")
