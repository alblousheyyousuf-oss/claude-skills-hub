"""Convert a built cinematic scene into a real-time/VR-ready GLB + xr_manifest.json.

job: {"blend", "spec", "events", "out_glb", "manifest", "result"}
Film-only elements are removed (per-shot cheat lights, cameras, volumes, GN particles) and re-described in the
manifest so the WebXR runtime recreates them cheaply (fog, particles, positional audio, interactions).
Static set dressing is merged per material to cut draw calls. Procedural materials export as flat PBR colours
(bake textures for photoreal VR: see skills/3d-scene-optimization).
"""
import json
import math

import bpy
import bl_util as U
from mathutils import Vector


def avg_color(mat):
    if not mat or not mat.node_tree:
        return (0.6, 0.6, 0.6)
    b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        return (0.6, 0.6, 0.6)
    inp = b.inputs["Base Color"]
    if inp.is_linked:
        n = inp.links[0].from_node
        if n.type == "VALTORGB":
            e = n.color_ramp.elements
            return tuple((e[0].color[i] + e[-1].color[i]) / 2 for i in range(3))
        return (0.35, 0.33, 0.3)
    return tuple(inp.default_value[:3])


def flatten_material(mat):
    """Make a node material glTF-friendly: unlink procedural inputs, keep colour/roughness/metal/emission."""
    if not mat or not mat.node_tree or mat.get("xr_flat"):
        return
    b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        return
    col = avg_color(mat)
    for name in ("Base Color", "Normal"):
        for l in list(b.inputs[name].links):
            mat.node_tree.links.remove(l)
    b.inputs["Base Color"].default_value = (*col, 1)
    mat["xr_flat"] = True


def join(objs, name):
    objs = [o for o in objs if o.type == "MESH"]
    if len(objs) < 2:
        return objs[0] if objs else None
    with bpy.context.temp_override(active_object=objs[0], selected_editable_objects=objs, selected_objects=objs, object=objs[0]):
        bpy.ops.object.join()
    objs[0].name = name
    return objs[0]


def run(j):
    bpy.ops.wm.open_mainfile(filepath=j["blend"])
    spec = json.load(open(j["spec"]))
    ev = json.load(open(j["events"]))
    sc = bpy.context.scene
    fps = sc.render.fps
    xr = spec.get("xr", {})
    man = {"title": spec["meta"].get("title"), "fps": fps, "duration": ev["duration"], "lights": [], "particles": [], "audio": [],
           "interactions": [], "actors": [], "fog": None, "spawn": None}
    # spawn: explicit, else first shot camera position projected to the floor, facing the first subject
    if xr.get("spawn"):
        man["spawn"] = xr["spawn"]
    elif ev["camera_track"]:
        r = ev["camera_track"][0]
        sub = spec["actors"][0]["start"] if spec.get("actors") else [0, 0, 0]
        man["spawn"] = {"pos": [r[1], r[2], 0.0], "look_at": [sub[0], sub[1], 1.5]}
    look = spec.get("look", {})
    import lighting as LIT
    mood = LIT.MOODS.get(look.get("mood", "overcast"), LIT.MOODS["overcast"])
    if mood.get("fog"):
        man["fog"] = {"color": mood["fog"], "density": min(0.06, look.get("fog_density", mood["fog_d"]) * 3)}
    man["background"] = mood.get("world", (0.4, 0.5, 0.6))
    removed = {"cameras": 0, "shot_lights": 0, "volumes": 0, "particles": 0}
    for o in list(bpy.data.objects):
        if o.type == "CAMERA":
            bpy.data.objects.remove(o); removed["cameras"] += 1
        elif o.type == "LIGHT":
            if o.name.startswith("S") and "_" in o.name and o.name.split("_")[-1] in ("key", "rim", "fill"):
                bpy.data.objects.remove(o); removed["shot_lights"] += 1
            else:
                L = o.data
                p = o.matrix_world.translation
                d = o.matrix_world.to_3x3() @ Vector((0, 0, -1))
                man["lights"].append({"name": o.name, "type": L.type, "color": list(L.color), "energy": L.energy,
                                      "pos": list(p), "dir": list(d), "parent": o.parent.name if o.parent else None})
                bpy.data.objects.remove(o)
        elif o.type == "MESH" and (U.is_volume_only(o) or o.name == "Atmosphere"):
            bpy.data.objects.remove(o); removed["volumes"] += 1
        elif o.type == "MESH" and any(m.type == "NODES" for m in o.modifiers):
            removed["particles"] += 1
            bpy.data.objects.remove(o)
        elif o.type == "CURVE" and o.name.startswith("Lightning"):
            bpy.data.objects.remove(o)
    for e in spec.get("vfx", []):
        if e["type"] in ("rain", "dust_motes", "embers"):
            man["particles"].append({"type": e["type"], "center": e.get("at", [0, 0, 0]), "radius": e.get("radius", 8),
                                     "count": min(int(e.get("count", 400)), 1500 if e["type"] == "rain" else 400), "color": e.get("color")})
    for e in ev["events"]:
        if e["type"] == "lightning":
            man.setdefault("lightning", []).append({"t": e["t"], "pos": e["pos"], "intensity": e.get("intensity", 1)})
    # merge static set dressing per material (draw calls)
    setc = bpy.data.collections.get("Set")
    merged = 0
    if setc and xr.get("merge_static", True):
        groups = {}
        for o in list(setc.all_objects):
            if o.type == "MESH" and not (o.animation_data and o.animation_data.action):
                for m in o.modifiers:
                    pass
                mat = o.data.materials[0].name if o.data.materials else "_none"
                groups.setdefault(mat, []).append(o)
        for mat, objs in groups.items():
            if len(objs) > 1:
                join(objs, f"Set_{mat}")
                merged += len(objs) - 1
    for m in bpy.data.materials:
        flatten_material(m)
    # interactions: explicit or automatic (props grabbable, magic orbs trigger a surge, actors play on approach)
    inter = list(xr.get("interactions", []))
    if not xr.get("interactions"):
        for p in spec.get("props", []):
            if p.get("type") == "magic_orb":
                inter.append({"object": p["id"], "on": "select", "do": "surge", "sound": "energy_burst", "color": p.get("color", [0.4, 0.8, 1])})
            else:
                inter.append({"object": p["id"], "on": "select", "do": "grab"})
        for a in spec.get("actors", []):
            inter.append({"object": a["id"], "on": "proximity", "radius": 6.0, "do": "play_timeline"})
    man["interactions"] = inter
    for a in spec.get("actors", []):
        man["actors"].append({"id": a["id"], "clip": f"{a['id']}_act"})
    # positional audio sources from loops
    for e in ev["events"]:
        if e["type"] in ("magic_hum", "fire_loop"):
            man["audio"].append({"sound": e["type"], "pos": e.get("pos"), "follow": e.get("follow"), "loop": True, "ref_distance": 1.5})
    for name in spec.get("audio", {}).get("ambience", []):
        man["audio"].append({"sound": name, "loop": True, "ambient": True})
    # export
    for o in bpy.data.objects:
        o.select_set(o.type in ("MESH", "ARMATURE", "EMPTY", "CURVE"))
    bpy.context.view_layer.update()
    tris = 0
    dg = bpy.context.evaluated_depsgraph_get()
    mats = set()
    for o in bpy.data.objects:
        if o.type == "MESH":
            me = o.evaluated_get(dg).to_mesh()
            tris += sum(len(p.vertices) - 2 for p in me.polygons)
            o.evaluated_get(dg).to_mesh_clear()
            mats |= {s.material.name for s in o.material_slots if s.material}
    draw_calls = sum(max(1, len([s for s in o.material_slots if s.material])) for o in bpy.data.objects if o.type == "MESH")
    bpy.ops.export_scene.gltf(filepath=j["out_glb"], export_format="GLB", use_selection=True, export_apply=True,
                              export_animations=True, export_skins=True, export_morph=True, export_lights=False,
                              export_cameras=False, export_yup=True, export_force_sampling=True, export_frame_range=False)
    json.dump(man, open(j["manifest"], "w"), indent=1)
    return {"tris": tris, "draw_calls": draw_calls, "materials": len(mats), "merged": merged, "removed": removed,
            "interactions": len(inter), "particles": len(man["particles"]), "lights": len(man["lights"])}


if __name__ == "__main__":
    U.main(run)
