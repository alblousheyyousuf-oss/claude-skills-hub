"""scene.json -> room.glb (glTF 2.0 binary), pure stdlib.

Output space is glTF's (right-handed, +Y up). The plan's north (+z) maps to -Z, so X = x, Z = -z.
Only axis-aligned boxes, vertical cylinders/cones, spheres and quads are generated: with 90-degree facings
everything stays axis-aligned, which keeps the code small and the meshes clean.
Each item is one node named by its id, with extras {type, label, ref, size_m, product} for the viewer.
"""
import json
import math
import os
import random
import struct

import rk_models as M
import rk_tex as T
from rk_scene import FACING_VEC, normalize_scene

PRESETS = {  # metallic, roughness
    "fabric": (0.0, 0.92), "wood": (0.0, 0.62), "lacquer": (0.0, 0.3), "metal": (0.85, 0.35), "brass": (0.9, 0.32),
    "glass": (0.0, 0.05), "stone": (0.0, 0.45), "marble": (0.0, 0.22), "leather": (0.0, 0.55), "rattan": (0.0, 0.85),
    "plastic": (0.0, 0.45), "paint": (0.0, 0.9), "plaster": (0.0, 0.95), "ceramic": (0.0, 0.25), "mirror": (0.7, 0.06),
}
WOOD = "#6b4f3a"
BRASS = "#b08d57"
TEX_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "textures")
# which photo-scanned set (assets/textures/library.json) a preset gets by default; None = smooth
SURFACE_OF = {"wood": "wood", "fabric": "linen", "leather": "leather", "paint": "paint", "plaster": "plaster",
              "marble": "marble", "rattan": "linen"}
# a set tints the item's colour by colour / set mean; above this ratio the colour is too light to carry
# grain or weave (white laminate, white lacquer, white sheets): the surface stays smooth instead
TINT_MAX = 1.12


def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def kelvin_rgb(k):
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    return tuple(min(1.0, max(0.0, v / 255.0)) for v in (r, g, b))


# ---------------------------------------------------------------- primitives (output space)
class Prim:
    def __init__(self):
        self.pos, self.nrm, self.uv, self.idx = [], [], [], []

    def quad(self, a, b, c, d, n, uvs):
        ab = [b[i] - a[i] for i in range(3)]
        ac = [c[i] - a[i] for i in range(3)]
        cr = (ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2], ab[0] * ac[1] - ab[1] * ac[0])
        if cr[0] * n[0] + cr[1] * n[1] + cr[2] * n[2] < 0:
            a, b, c, d = a, d, c, b
            uvs = (uvs[0], uvs[3], uvs[2], uvs[1])
        o = len(self.pos)
        self.pos += [a, b, c, d]
        self.nrm += [n] * 4
        self.uv += list(uvs)
        self.idx += [o, o + 1, o + 2, o, o + 2, o + 3]

    def box(self, X0, X1, Y0, Y1, Z0, Z1, tex_m=1.0, fit_top=False, faces="all", rot=False):
        """rot: turn the texture a quarter on the side faces (grain running up a post instead of across it)."""
        X0, X1 = min(X0, X1), max(X0, X1)
        Z0, Z1 = min(Z0, Z1), max(Z0, Z1)
        s = 1.0 / tex_m
        F = {
            "+y": ((X0, Y1, Z0), (X1, Y1, Z0), (X1, Y1, Z1), (X0, Y1, Z1), (0, 1, 0)),
            "-y": ((X0, Y0, Z0), (X1, Y0, Z0), (X1, Y0, Z1), (X0, Y0, Z1), (0, -1, 0)),
            "+x": ((X1, Y0, Z0), (X1, Y1, Z0), (X1, Y1, Z1), (X1, Y0, Z1), (1, 0, 0)),
            "-x": ((X0, Y0, Z0), (X0, Y1, Z0), (X0, Y1, Z1), (X0, Y0, Z1), (-1, 0, 0)),
            "+z": ((X0, Y0, Z1), (X1, Y0, Z1), (X1, Y1, Z1), (X0, Y1, Z1), (0, 0, 1)),
            "-z": ((X0, Y0, Z0), (X1, Y0, Z0), (X1, Y1, Z0), (X0, Y1, Z0), (0, 0, -1)),
        }
        for k, (a, b, c, d, n) in F.items():
            if faces != "all" and k not in faces:
                continue
            if k in ("+y", "-y"):
                if fit_top:
                    uvs = ((0, 0), (1, 0), (1, 1), (0, 1))
                else:
                    uvs = tuple((p[0] * s, p[2] * s) for p in (a, b, c, d))
            elif k in ("+x", "-x"):
                uvs = tuple((p[2] * s, -p[1] * s) for p in (a, b, c, d))
            else:
                uvs = tuple((p[0] * s, -p[1] * s) for p in (a, b, c, d))
            if rot and k not in ("+y", "-y"):
                uvs = tuple((v, u) for u, v in uvs)
            self.quad(a, b, c, d, n, uvs)

    def cyl(self, cx, cz, y0, y1, r0, r1=None, seg=16, caps=True):
        r1 = r0 if r1 is None else r1
        slope = (r0 - r1) / max(1e-6, (y1 - y0))
        for i in range(seg):
            a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
            p = [(cx + r0 * c0, y0, cz + r0 * s0), (cx + r0 * c1, y0, cz + r0 * s1),
                 (cx + r1 * c1, y1, cz + r1 * s1), (cx + r1 * c0, y1, cz + r1 * s0)]
            am = (a0 + a1) / 2
            nl = math.sqrt(1 + slope * slope)
            n = (math.cos(am) / nl, slope / nl, math.sin(am) / nl)
            self.quad(p[0], p[1], p[2], p[3], n, ((i / seg, 1), ((i + 1) / seg, 1), ((i + 1) / seg, 0), (i / seg, 0)))
            if caps:
                for (yy, rr, ny) in ((y1, r1, 1), (y0, r0, -1)):
                    if rr <= 0:
                        continue
                    o = len(self.pos)
                    self.pos += [(cx, yy, cz), (cx + rr * c0, yy, cz + rr * s0), (cx + rr * c1, yy, cz + rr * s1)]
                    self.nrm += [(0, ny, 0)] * 3
                    self.uv += [(0.5, 0.5), (0.5 + c0 / 2, 0.5 + s0 / 2), (0.5 + c1 / 2, 0.5 + s1 / 2)]
                    # CCW seen from +y for top: centre, a0, a1 goes clockwise when viewed from above (x right, z down)
                    self.idx += [o, o + 2, o + 1] if ny > 0 else [o, o + 1, o + 2]

    def sphere(self, cx, cy, cz, r, seg=12, rings=8, sy=1.0, sx=1.0, sz=1.0):
        o = len(self.pos)
        for j in range(rings + 1):
            th = math.pi * j / rings
            for i in range(seg + 1):
                ph = 2 * math.pi * i / seg
                n = (math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph))
                self.pos.append((cx + r * sx * n[0], cy + r * sy * n[1], cz + r * sz * n[2]))
                e = (n[0] / sx, n[1] / sy, n[2] / sz)  # ellipsoid normal
                el = math.sqrt(e[0] ** 2 + e[1] ** 2 + e[2] ** 2) or 1.0
                self.nrm.append((e[0] / el, e[1] / el, e[2] / el))
                self.uv.append((i / seg, j / rings))
        for j in range(rings):
            for i in range(seg):
                a = o + j * (seg + 1) + i
                b = a + seg + 1
                self.idx += [a, a + 1, b, a + 1, b + 1, b]


class Place:
    """Local item frame: x = width (right side positive), z = depth (front positive), origin at footprint centre."""
    def __init__(self, cx, cz, facing):
        self.cx, self.cz, self.f = cx, cz, facing

    def pt(self, lx, lz):
        f = self.f
        if f == "N":
            mx, mz = lx, lz
        elif f == "S":
            mx, mz = -lx, -lz
        elif f == "E":
            mx, mz = lz, -lx
        else:
            mx, mz = -lz, lx
        return self.cx + mx, -(self.cz + mz)

    def box(self, lx0, lx1, lz0, lz1):
        a = self.pt(lx0, lz0)
        b = self.pt(lx1, lz1)
        return min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])

    def normal(self):
        fx, fz = FACING_VEC[self.f]
        return (fx, 0, -fz)

    def vec(self, lx, lz):
        """A local direction (x, z) in output space."""
        a, b = self.pt(lx, lz), self.pt(0, 0)
        return a[0] - b[0], a[1] - b[1]


# ---------------------------------------------------------------- builder
class Builder:
    def __init__(self, realistic=True):
        self.materials, self._mat_keys = [], {}
        self.images, self.textures, self._tex_keys = [], [], {}
        self.meshes, self.nodes = [], []
        self.lights = []
        self.bin = bytearray()
        self.views, self.accessors = [], []
        self.uses_strength = False
        self.realistic = realistic
        self.uses_transform = False
        self.uv_m = {}       # material index -> metres covered by one texture repeat (scales box UVs, which are in m)
        self._lib = None
        self._surf = {}

    def tex(self, key, data, mime="image/png"):
        if key in self._tex_keys:
            return self._tex_keys[key]
        self.images.append((data, mime))
        self.textures.append({"source": len(self.images) - 1, "sampler": 0})
        self._tex_keys[key] = len(self.textures) - 1
        return self._tex_keys[key]

    def surface(self, key):
        """Texture indices + metadata of one photo-scanned set, or None (library missing, or plain build)."""
        if not self.realistic or not key:
            return None
        if self._lib is None:
            try:
                with open(os.path.join(TEX_DIR, "library.json"), encoding="utf-8") as f:
                    self._lib = json.load(f)
            except (OSError, ValueError):
                self._lib = {}
        meta = self._lib.get(key)
        if not meta:
            return None
        if key not in self._surf:
            idx = {}
            for role, fn in meta["files"].items():
                try:
                    with open(os.path.join(TEX_DIR, fn), "rb") as f:
                        idx[role] = self.tex("lib:" + fn, f.read(), "image/jpeg")
                except OSError:
                    self._surf[key] = None
                    return None
            self._surf[key] = dict(meta, **idx)
        return self._surf[key]

    def mat(self, color="#cccccc", preset="paint", tex=None, alpha=None, emissive=None, strength=1.0, double=False, mask=False,
            name=None, surface="auto", uv_m=None, fit=None):
        key = (color, preset, tex, alpha, emissive, strength, double, mask, surface, uv_m, fit)
        if key in self._mat_keys:
            return self._mat_keys[key]
        r, g, b = T.hex_rgb(color)
        m, ro = PRESETS.get(preset, PRESETS["paint"])
        pbr = {"baseColorFactor": [lin(r), lin(g), lin(b), 1.0 if alpha is None else alpha],
               "metallicFactor": m, "roughnessFactor": ro}
        md = {"name": name or f"{preset}-{color}", "pbrMetallicRoughness": pbr}
        if tex is not None:
            pbr["baseColorTexture"] = {"index": tex}
            pbr["baseColorFactor"][:3] = [1.0, 1.0, 1.0]
            S = self.surface(surface) if fit and surface not in ("auto", None) else None
            if S:
                # a pattern stretched over the piece (rug) + the set's relief at its real size on top
                tt = {"KHR_texture_transform": {"scale": [round(fit[0] / S["size_m"][0], 3), round(fit[1] / S["size_m"][1], 3)]}}
                md["normalTexture"] = {"index": S["normal"], "scale": S.get("normal_scale", 1.0), "extensions": tt}
                pbr["metallicRoughnessTexture"] = {"index": S["orm"], "extensions": tt}
                pbr["roughnessFactor"] = round(min(1.0, ro / S.get("rough_mean", 0.9)), 3)
                self.uses_transform = True
        elif not emissive and (alpha is None or alpha >= 1):
            S = self.surface(SURFACE_OF.get(preset) if surface == "auto" else surface)
            if S:
                f = [lin(c) / S["mean"] for c in (r, g, b)]
                if max(f) <= TINT_MAX:
                    # real grain / weave / veining under the design's own colour
                    pbr["baseColorFactor"][:3] = [min(1.0, x) for x in f]
                    pbr["baseColorTexture"] = {"index": S["color"]}
                    pbr["metallicRoughnessTexture"] = {"index": S["orm"]}
                    pbr["roughnessFactor"] = round(min(1.0, ro / S.get("rough_mean", 0.9)), 3)
                    md["normalTexture"] = {"index": S["normal"], "scale": S.get("normal_scale", 1.0)}
                    md["occlusionTexture"] = {"index": S["orm"], "strength": 0.8}
                    md["name"] = name or f"{preset}-{color}-{S['id']}"
                    self.uv_m[len(self.materials)] = uv_m or S["size_m"][0]
                elif preset == "wood":
                    pbr["roughnessFactor"] = 0.42  # too light for grain: read as laminate / lacquer
        if emissive:
            er, eg, eb = T.hex_rgb(emissive)
            md["emissiveFactor"] = [lin(er), lin(eg), lin(eb)]
            if strength != 1.0:
                md["extensions"] = {"KHR_materials_emissive_strength": {"emissiveStrength": strength}}
                self.uses_strength = True
        if alpha is not None and alpha < 1:
            md["alphaMode"] = "BLEND"
        if mask:
            md["alphaMode"] = "MASK"
            md["alphaCutoff"] = 0.5
        if double or mask or (alpha is not None and alpha < 1):
            md["doubleSided"] = True
        self.materials.append(md)
        self._mat_keys[key] = len(self.materials) - 1
        return self._mat_keys[key]

    def _view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        v = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        if target:
            v["target"] = target
        self.bin += data
        self.views.append(v)
        return len(self.views) - 1

    def _acc(self, data, ctype, count, typ, mn=None, mx=None, target=None):
        a = {"bufferView": self._view(data, target), "componentType": ctype, "count": count, "type": typ}
        if mn is not None:
            a["min"], a["max"] = mn, mx
        self.accessors.append(a)
        return len(self.accessors) - 1

    def mesh(self, name, prims):
        out = []
        for mk, p in prims.items():
            if not p.idx:
                continue
            n = len(p.pos)
            pos = struct.pack(f"<{n * 3}f", *[c for v in p.pos for c in v])
            nrm = struct.pack(f"<{n * 3}f", *[c for v in p.nrm for c in v])
            k = 1.0 / self.uv_m.get(mk, 1.0)  # box UVs are metres: one repeat = the set's real size
            uv = struct.pack(f"<{n * 2}f", *[c * k for v in p.uv for c in v])
            mn = [min(v[i] for v in p.pos) for i in range(3)]
            mx = [max(v[i] for v in p.pos) for i in range(3)]
            if n < 65536:
                ib, ct = struct.pack(f"<{len(p.idx)}H", *p.idx), 5123
            else:
                ib, ct = struct.pack(f"<{len(p.idx)}I", *p.idx), 5125
            out.append({"attributes": {"POSITION": self._acc(pos, 5126, n, "VEC3", mn, mx, 34962),
                                       "NORMAL": self._acc(nrm, 5126, n, "VEC3", target=34962),
                                       "TEXCOORD_0": self._acc(uv, 5126, n, "VEC2", target=34962)},
                        "indices": self._acc(ib, ct, len(p.idx), "SCALAR", target=34963), "material": mk})
        if not out:
            return None
        self.meshes.append({"name": name, "primitives": out})
        return len(self.meshes) - 1

    def node(self, name, mesh=None, extras=None, children=None, translation=None, rotation=None, scale=None, light=None):
        nd = {"name": name}
        if mesh is not None:
            nd["mesh"] = mesh
        if extras:
            nd["extras"] = extras
        if children:
            nd["children"] = children
        if translation:
            nd["translation"] = translation
        if rotation:
            nd["rotation"] = rotation
        if scale:
            nd["scale"] = scale
        if light is not None:
            nd["extensions"] = {"KHR_lights_punctual": {"light": light}}
        self.nodes.append(nd)
        return len(self.nodes) - 1

    def glb(self, root_children):
        img_refs = []
        for data, mime in self.images:
            img_refs.append({"bufferView": self._view(data), "mimeType": mime})
        while len(self.bin) % 4:
            self.bin.append(0)
        root = self.node("room", children=root_children)
        g = {"asset": {"version": "2.0", "generator": "roomkit (Room Decor Studio)"},
             "scene": 0, "scenes": [{"name": "room", "nodes": [root]}], "nodes": self.nodes, "meshes": self.meshes,
             "materials": self.materials, "accessors": self.accessors, "bufferViews": self.views,
             "buffers": [{"byteLength": len(self.bin)}]}
        if self.images:
            g["images"] = img_refs
            g["textures"] = self.textures
            g["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]
        ext = []
        if self.lights:
            g["extensions"] = {"KHR_lights_punctual": {"lights": self.lights}}
            ext.append("KHR_lights_punctual")
        if self.uses_strength:
            ext.append("KHR_materials_emissive_strength")
        if self.uses_transform:
            ext.append("KHR_texture_transform")
        if ext:
            g["extensionsUsed"] = ext
        js = json.dumps(g, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        while len(js) % 4:
            js += b" "
        total = 12 + 8 + len(js) + 8 + len(self.bin)
        return (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js
                + struct.pack("<II", len(self.bin), 0x004E4942) + bytes(self.bin))


class ItemMesh:
    def __init__(self, b, place):
        self.b, self.p, self.prims = b, place, {}

    def P(self, mk):
        return self.prims.setdefault(mk, Prim())

    def box(self, mk, lx0, lx1, y0, y1, lz0, lz1, tex_m=1.0, fit_top=False, rot=False):
        X0, X1, Z0, Z1 = self.p.box(lx0, lx1, lz0, lz1)
        self.P(mk).box(X0, X1, y0, y1, Z0, Z1, tex_m, fit_top, rot=rot)

    def emit(self, mk, verts, norms, uvs, tris):
        """Local triangles -> output space. The local->glTF map is a mirror (Z = -z), so each triangle's winding
        is set from its normals rather than trusted: front faces always face the way the normals point."""
        P = self.P(mk)
        o = len(P.pos)
        for (x, y, z), (nx, ny, nz) in zip(verts, norms):
            X, Z = self.p.pt(x, z)
            P.pos.append((X, y, Z))
            a, c = self.p.vec(nx, nz)
            ln = math.sqrt(a * a + ny * ny + c * c) or 1.0
            P.nrm.append((a / ln, ny / ln, c / ln))
        P.uv += list(uvs)
        pos, nrm = P.pos, P.nrm
        for i, j, k in tris:
            A, B, C = pos[o + i], pos[o + j], pos[o + k]
            ab = (B[0] - A[0], B[1] - A[1], B[2] - A[2])
            ac = (C[0] - A[0], C[1] - A[1], C[2] - A[2])
            cr = (ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2], ab[0] * ac[1] - ab[1] * ac[0])
            ns = [nrm[o + i][q] + nrm[o + j][q] + nrm[o + k][q] for q in range(3)]
            if cr[0] * ns[0] + cr[1] * ns[1] + cr[2] * ns[2] < 0:
                j, k = k, j
            P.idx += [o + i, o + j, o + k]

    def cyl(self, mk, lx, lz, y0, y1, r0, r1=None, seg=16, caps=True):
        X, Z = self.p.pt(lx, lz)
        self.P(mk).cyl(X, Z, y0, y1, r0, r1, seg, caps)

    def sphere(self, mk, lx, y, lz, r, sy=1.0, sx=1.0, sz=1.0, seg=12, rings=8):
        X, Z = self.p.pt(lx, lz)
        if self.p.f in ("E", "W"):  # local x runs along world z
            sx, sz = sz, sx
        self.P(mk).sphere(X, y, Z, r, seg, rings, sy=sy, sx=sx, sz=sz)

    def front_quad(self, mk, lx0, lx1, y0, y1, lz):
        """Vertical quad facing the item's front; uv (0,0) = top-left as seen by someone facing it."""
        a = self.p.pt(lx1, lz)  # viewer's left = item's right
        b = self.p.pt(lx0, lz)
        n = self.p.normal()
        self.P(mk).quad((a[0], y1, a[1]), (b[0], y1, b[1]), (b[0], y0, b[1]), (a[0], y0, a[1]), n,
                        ((0, 0), (1, 0), (1, 1), (0, 1)))


# ---------------------------------------------------------------- furniture library
def _c(it, k, default):
    return it.get(k) or default


def _darker(color, k):
    return "#%02x%02x%02x" % tuple(int(v * k) for v in T.hex_rgb(color))


def _legs(m, mk, lw, ld, h, inset=0.05, r=0.02):
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.cyl(mk, sx * (lw / 2 - inset), sz * (ld / 2 - inset), 0, h, r, r, 8)


def f_sofa(m, it, b, seats=None):
    lw, ld, h = it["lw"], it["ld"], it["h"]
    main = b.mat(it["color"], it.get("material", "fabric"))
    leg = b.mat(_c(it, "color2", WOOD), "wood")
    acc = b.mat(_c(it, "color3", "#d8c9b0"), "fabric")
    leg_h, base_h = 0.08, 0.3
    arm = 0.0 if it.get("arms") is False else min(0.2, lw * 0.1)
    back = min(0.22, ld * 0.25)
    _legs(m, leg, lw, ld, leg_h, 0.06, 0.018)
    m.box(main, -lw / 2, lw / 2, leg_h, base_h, -ld / 2, ld / 2)
    n = seats or max(1, int(round((lw - 2 * arm) / 0.72)))
    cw = (lw - 2 * arm) / n
    for i in range(n):
        x0 = -lw / 2 + arm + i * cw
        m.box(main, x0 + 0.005, x0 + cw - 0.005, base_h, base_h + 0.13, -ld / 2 + back, ld / 2 - 0.02)
        m.box(main, x0 + 0.01, x0 + cw - 0.01, base_h + 0.13, h - 0.03, -ld / 2 + back - 0.02, -ld / 2 + back + 0.14)
    m.box(main, -lw / 2, lw / 2, base_h, h, -ld / 2, -ld / 2 + back)
    if arm:
        for s in (-1, 1):
            m.box(main, s * lw / 2 - (arm if s > 0 else 0), s * lw / 2 + (arm if s < 0 else 0), base_h, min(h, 0.62), -ld / 2, ld / 2)
    if it.get("cushions", True) and lw > 1.0:
        for i, x in enumerate((-lw / 2 + arm + 0.3, lw / 2 - arm - 0.3)):
            m.box(acc, x - 0.22, x + 0.22, base_h + 0.13, base_h + 0.55, -ld / 2 + back + 0.14, -ld / 2 + back + 0.26)


def f_majlis(m, it, b):
    """Low Gulf majlis seating: base + seat cushion + back cushions along the wall + end bolsters."""
    lw, ld, h = it["lw"], it["ld"], it["h"]
    seat_h = it.get("seat_h", 0.38 if h > 0.55 else 0.2)
    main = b.mat(it["color"], it.get("material", "fabric"))
    base_c = it.get("color2") or it["color"]
    pat = it.get("pattern")
    if pat == "sadu":
        tx = b.tex("sadu", T.sadu(it.get("pattern_colors") or T.SADU))
        trim = b.mat("#ffffff", "fabric", tex=tx)
    else:
        trim = b.mat(base_c, "fabric")
    accent = b.mat(_c(it, "color3", "#9b2d20"), "fabric")
    m.box(trim, -lw / 2, lw / 2, 0, seat_h - 0.1, -ld / 2, ld / 2, tex_m=0.6)
    m.box(main, -lw / 2 + 0.01, lw / 2 - 0.01, seat_h - 0.1, seat_h, -ld / 2 + 0.01, ld / 2 - 0.01)
    n = max(1, int(round(lw / 0.6)))
    cw = lw / n
    for i in range(n):
        x0 = -lw / 2 + i * cw
        m.box(main, x0 + 0.01, x0 + cw - 0.01, seat_h, h, -ld / 2, -ld / 2 + 0.18)
    if it.get("arms", True):
        for s in (-1, 1):
            x = s * (lw / 2 - 0.13)
            m.box(accent, x - 0.12, x + 0.12, seat_h, seat_h + 0.24, -ld / 2 + 0.2, ld / 2 - 0.05)
    if it.get("cushions", True):
        for k in range(max(1, n // 2)):
            x = -lw / 2 + (2 * k + 1) * (lw / max(1, n // 2)) / 2
            m.box(accent, x - 0.2, x + 0.2, seat_h, seat_h + 0.38, -ld / 2 + 0.18, -ld / 2 + 0.3)


def f_chair(m, it, b):
    if it.get("style") == "office":
        return M.chair_office(m, b, it)
    lw, ld, h = it["lw"], it["ld"], it["h"]
    w = b.mat(_c(it, "color2", it["color"]), it.get("material2", "wood"))
    s = b.mat(it["color"], it.get("material", "fabric"))
    sh = it.get("seat_h", 0.46)
    _legs(m, w, lw, ld, sh - 0.05, 0.04, 0.017)
    m.box(s, -lw / 2, lw / 2, sh - 0.05, sh, -ld / 2, ld / 2)
    if it["type"] != "bench":
        m.box(s, -lw / 2 + 0.02, lw / 2 - 0.02, sh, h, -ld / 2, -ld / 2 + 0.04)


def f_pouf(m, it, b):
    mk = b.mat(it["color"], it.get("material", "fabric"))
    if it["type"] == "pouf":
        m.cyl(mk, 0, 0, 0, it["h"], min(it["lw"], it["ld"]) / 2, None, 20)
    else:
        leg = b.mat(_c(it, "color2", WOOD), "wood")
        _legs(m, leg, it["lw"], it["ld"], 0.08, 0.05, 0.015)
        m.box(mk, -it["lw"] / 2, it["lw"] / 2, 0.08, it["h"], -it["ld"] / 2, it["ld"] / 2)


def f_table(m, it, b):
    if it.get("style") == "panel-loop":
        return M.desk_panel_loop(m, b, it)
    lw, ld, h, t = it["lw"], it["ld"], it["h"], it["type"]
    top = b.mat(it["color"], it.get("material", "wood"))
    leg = b.mat(_c(it, "color2", it["color"]), it.get("material2", "wood"))
    style = it.get("style") or ("round" if t == "side-table" else "legs")
    th = 0.035 if t != "coffee-table" else 0.04
    if style == "round":
        r = min(lw, ld) / 2
        m.cyl(top, 0, 0, h - th, h, r, None, 24)
        m.cyl(leg, 0, 0, 0, h - th, r * 0.15 + 0.02, None, 12)
        m.cyl(leg, 0, 0, 0, 0.02, r * 0.6, None, 16)
        return
    m.box(top, -lw / 2, lw / 2, h - th, h, -ld / 2, ld / 2)
    if style == "plinth":
        m.box(leg, -lw / 2 + 0.08, lw / 2 - 0.08, 0, h - th, -ld / 2 + 0.08, ld / 2 - 0.08)
    else:
        _legs(m, leg, lw, ld, h - th, 0.06, 0.022)
    if t in ("coffee-table", "console") and style != "plinth":
        m.box(top, -lw / 2 + 0.06, lw / 2 - 0.06, 0.1, 0.13, -ld / 2 + 0.06, ld / 2 - 0.06)
    if t in ("desk", "nightstand"):
        m.box(top, -lw / 2 + 0.02, lw / 2 - 0.02, h - 0.2, h - th, -ld / 2 + 0.02, ld / 2 - 0.01)


def f_storage(m, it, b):
    if it.get("style") == "sliding":
        return M.wardrobe_sliding(m, b, it)
    lw, ld, h, t = it["lw"], it["ld"], it["h"], it["type"]
    body = b.mat(it["color"], it.get("material", "wood"))
    dark = b.mat(_c(it, "color2", "#2e2620"), "wood")
    knob = b.mat(BRASS, "brass")
    if t == "bookshelf":
        sh = 0.02
        m.box(body, -lw / 2, -lw / 2 + sh, 0, h, -ld / 2, ld / 2)
        m.box(body, lw / 2 - sh, lw / 2, 0, h, -ld / 2, ld / 2)
        m.box(body, -lw / 2, lw / 2, 0, 0.06, -ld / 2, ld / 2)
        m.box(body, -lw / 2, lw / 2, h - sh, h, -ld / 2, ld / 2)
        m.box(dark, -lw / 2, lw / 2, 0, h, -ld / 2, -ld / 2 + 0.01)
        r = random.Random(it["id"])
        y = 0.06
        while y + 0.34 < h:
            m.box(body, -lw / 2, lw / 2, y + 0.32, y + 0.34, -ld / 2, ld / 2)
            x = -lw / 2 + sh + 0.02
            while x < lw / 2 - 0.15 and r.random() < 0.93:
                bw, bh = r.uniform(0.025, 0.05), r.uniform(0.18, 0.28)
                col = r.choice(("#8c3b2e", "#d9c8a9", "#2f4a5a", "#6b7a4f", "#c9a46a", "#efe6d8"))
                m.box(b.mat(col, "fabric"), x, x + bw, y, y + bh, -ld / 2 + 0.04, ld / 2 - 0.04)
                x += bw + (0.25 if r.random() < 0.12 else 0.003)
            y += 0.34
        return
    plinth = 0.08 if t != "wardrobe" else 0.05
    m.box(dark, -lw / 2 + 0.03, lw / 2 - 0.03, 0, plinth, -ld / 2, ld / 2 - 0.04)
    m.box(body, -lw / 2, lw / 2, plinth, h, -ld / 2, ld / 2)
    n = max(1, int(round(lw / (0.5 if t == "wardrobe" else 0.6))))
    dw = lw / n
    for i in range(n):
        x0 = -lw / 2 + i * dw
        m.box(dark, x0 + dw - 0.003, x0 + dw + 0.003 if i < n - 1 else x0 + dw - 0.002, plinth + 0.01, h - 0.01, ld / 2, ld / 2 + 0.003)
        hx = x0 + (dw - 0.06 if i % 2 == 0 else 0.06)
        hy = min(h - 0.1, 1.05) if t == "wardrobe" else h - 0.08
        m.box(knob, hx - 0.008, hx + 0.008, hy - 0.06, hy + 0.06, ld / 2, ld / 2 + 0.025)


def f_bed(m, it, b):
    """Frame by style ("box": upholstered, the default; "post-slat": solid-wood posts and slatted headboard),
    then the same soft bedding on both: fitted sheet, turned-back duvet, throw, pillows (rk_models)."""
    if it.get("style") == "post-slat":
        M.bed_post_slat(m, b, it)
    else:
        M.bed_box(m, b, it)


def f_rug(m, it, b):
    style = it.get("pattern", "plain")
    cols = it.get("pattern_colors") or [it["color"], _c(it, "color2", "#6b3e2e"), _c(it, "color3", "#d9c3a0"), "#3b3230"]
    tx = b.tex(f"rug-{style}-{'-'.join(cols)}", T.rug(style, cols))
    mk = b.mat("#ffffff", "fabric", tex=tx, surface="linen", fit=(round(it["lw"], 2), round(it["ld"], 2)))
    m.box(mk, -it["lw"] / 2, it["lw"] / 2, 0.002, it["h"], -it["ld"] / 2, it["ld"] / 2, fit_top=True)


def f_curtain(m, it, b):
    """Pleated panels hung from a rod (default) or, with heading "tape", from a slim ceiling-style track."""
    lw, h = it["lw"], it["h"]
    sheer = it.get("sheer", False)
    mk = b.mat(it["color"], "fabric", alpha=0.55 if sheer else None, double=True)
    y0, y1 = it["y0"], it["y0"] + h
    if it.get("heading") == "tape":
        track = b.mat(_c(it, "color2", "#f2f1ee"), "plastic", surface=None)
        m.box(track, -lw / 2 - 0.04, lw / 2 + 0.04, y1 - 0.022, y1, -0.03, 0.0)
        top, zc = y1 - 0.024, -0.015
    else:
        rod = b.mat(_c(it, "color2", BRASS), "brass")
        m.box(rod, -lw / 2 - 0.05, lw / 2 + 0.05, y1 - 0.03, y1, 0.02, 0.05)
        top, zc = y1 - 0.035, 0.0
    if it.get("closed"):
        spans, depth = [(-lw / 2, lw / 2)], 0.035
    else:
        st = max(0.3, lw * 0.22)
        spans, depth = [(-lw / 2, -lw / 2 + st), (lw / 2 - st, lw / 2)], 0.06
    M.curtain_pleats(m, mk, spans, top, y0 + 0.01, zc, depth=depth, seed=sum(map(ord, it["id"])))


def f_plant(m, it, b):
    pot = b.mat(_c(it, "color2", "#c9b8a2"), "ceramic")
    leaf = b.mat(it["color"], "fabric", surface=None)
    trunk = b.mat("#5b4636", "wood")
    r = min(it["lw"], it["ld"]) / 2
    ph = min(0.4, it["h"] * 0.3)
    m.cyl(pot, 0, 0, 0, ph, r * 0.7, r * 0.85, 16)
    if it["h"] > 0.9:
        m.cyl(trunk, 0, 0, ph, it["h"] * 0.6, 0.02, 0.015, 6)
    rr = random.Random(it["id"])
    for k in range(4):
        s = r * rr.uniform(0.55, 0.85)
        y = ph + (it["h"] - ph) * rr.uniform(0.45, 0.85)
        m.sphere(leaf, rr.uniform(-r, r) * 0.4, y, rr.uniform(-r, r) * 0.4, s, sy=1.2)


def f_decor(m, it, b):
    mk = b.mat(it["color"], it.get("material", "ceramic"))
    if it["type"] == "lantern":
        frame = b.mat(_c(it, "color2", BRASS), "brass")
        glow = b.mat("#ffd9a0", "glass", emissive="#ffb766", strength=2.0)
        lw, h = it["lw"], it["h"]
        m.box(frame, -lw / 2, lw / 2, 0, 0.04, -lw / 2, lw / 2)
        m.box(frame, -lw / 2, lw / 2, h - 0.08, h - 0.04, -lw / 2, lw / 2)
        for sx in (-1, 1):
            for sz in (-1, 1):
                m.box(frame, sx * lw / 2 - 0.012, sx * lw / 2 + 0.012, 0, h - 0.04, sz * lw / 2 - 0.012, sz * lw / 2 + 0.012)
        m.cyl(frame, 0, 0, h - 0.04, h, lw * 0.3, 0.02, 8)
        m.cyl(glow, 0, 0, 0.05, h * 0.55, lw * 0.18, None, 10)
        return
    r = min(it["lw"], it["ld"]) / 2
    m.cyl(mk, 0, 0, 0, it["h"] * 0.6, r * 0.6, r, 14, caps=True)
    m.cyl(mk, 0, 0, it["h"] * 0.6, it["h"], r, r * 0.35, 14)


def f_screen(m, it, b):
    lw, h = it["lw"], it["h"]
    frame = b.mat(it["color"], "wood")
    tx = b.tex(f"mash-{it['color']}", T.mashrabiya(it["color"]))
    lat = b.mat("#ffffff", "wood", tex=tx, mask=True)
    m.box(frame, -lw / 2, lw / 2, 0, 0.06, -0.025, 0.025)
    m.box(frame, -lw / 2, lw / 2, h - 0.05, h, -0.025, 0.025)
    for s in (-1, 1):
        m.box(frame, s * lw / 2 - 0.03, s * lw / 2 + 0.03, 0, h, -0.025, 0.025)
    m.box(lat, -lw / 2 + 0.03, lw / 2 - 0.03, 0.06, h - 0.05, -0.008, 0.008, tex_m=0.5)


def f_lamp(m, it, b):
    if it.get("style") == "task":
        return M.lamp_task(m, b, it)
    metal = b.mat(_c(it, "color2", "#2f2a26"), "metal")
    shade = b.mat(_c(it, "color3", "#efe3cf"), "fabric", emissive="#ffcf8a", strength=1.5)
    h = it["h"]
    if it["type"] == "floor-lamp":
        m.cyl(metal, 0, 0, 0, 0.03, 0.15, None, 16)
        m.cyl(metal, 0, 0, 0.03, h - 0.3, 0.012, None, 8)
        m.cyl(shade, 0, 0, h - 0.35, h, 0.22, 0.15, 18, caps=False)
    else:
        base = b.mat(it["color"], "ceramic")
        m.cyl(base, 0, 0, 0, h * 0.5, 0.06, 0.09, 14)
        m.cyl(shade, 0, 0, h * 0.5, h, 0.16, 0.11, 18, caps=False)


def f_tv(m, it, b):
    body = b.mat("#151515", "plastic")
    screen = b.mat("#0b0d12", "glass")
    lw, h = it["lw"], it["h"]
    m.box(body, -lw / 2, lw / 2, it["y0"], it["y0"] + h, -it["ld"] / 2, it["ld"] / 2)
    m.front_quad(screen, -lw / 2 + 0.01, lw / 2 - 0.01, it["y0"] + 0.01, it["y0"] + h - 0.01, it["ld"] / 2 + 0.001)


def f_wall(m, it, b, palette):
    lw, ld, h, y0, t = it["lw"], it["ld"], it["h"], it["y0"], it["type"]
    if t == "wall-art":
        frame = b.mat(_c(it, "color2", "#2b2420"), "wood")
        fw = it.get("frame", 0.03)
        m.box(frame, -lw / 2, lw / 2, y0, y0 + h, -ld / 2, ld / 2)
        if it.get("image") and os.path.exists(it["image"]):
            data = open(it["image"], "rb").read()
            mime = "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"
            tx = b.tex("img:" + it["image"], data, mime)
        else:
            cols = it.get("pattern_colors") or [it["color"]] + palette
            tx = b.tex(f"art-{it['id']}", T.abstract_art(cols, seed=sum(map(ord, it["id"]))))
        canvas = b.mat("#ffffff", "paint", tex=tx)
        m.front_quad(canvas, -lw / 2 + fw, lw / 2 - fw, y0 + fw, y0 + h - fw, ld / 2 + 0.001)
    elif t == "mirror":
        frame = b.mat(_c(it, "color2", BRASS), "brass")
        glass = b.mat("#dfe6ea", "mirror")
        m.box(frame, -lw / 2, lw / 2, y0, y0 + h, -ld / 2, ld / 2)
        m.front_quad(glass, -lw / 2 + 0.04, lw / 2 - 0.04, y0 + 0.04, y0 + h - 0.04, ld / 2 + 0.001)
    elif t == "wall-shelf":
        mk = b.mat(it["color"], it.get("material", "wood"))
        th = max(0.03, h)
        m.box(mk, -lw / 2, lw / 2, y0, y0 + th, -ld / 2, ld / 2)
        if it.get("decor", True):  # books, a plant, a vase; "decor": false for a bare shelf
            M.shelf_decor(m, b, it, y0 + th)
    elif t == "wall-panel":
        style = it.get("style", "slats")
        if style == "slats" and b.surface("wood"):
            # real slats: 4 cm battens, 1.5 cm shadow gaps, on a dark backing board
            back = b.mat(_c(it, "color2", _darker(it["color"], 0.45)), "wood")
            slat = b.mat(it["color"], "wood")
            bd = min(0.009, ld / 3)
            m.box(back, -lw / 2, lw / 2, y0, y0 + h, -ld / 2, -ld / 2 + bd)
            sw, gap = it.get("slat_w", 0.04), it.get("slat_gap", 0.015)
            n = max(1, int((lw + gap) / (sw + gap)))
            x = -(n * sw + (n - 1) * gap) / 2
            for _ in range(n):
                m.box(slat, x, x + sw, y0, y0 + h, -ld / 2 + bd, ld / 2)
                x += sw + gap
        elif style == "slats":
            tx = b.tex(f"slats-{it['color']}", T.slats(it["color"]))
            mk = b.mat("#ffffff", "wood", tex=tx)
            m.box(mk, -lw / 2, lw / 2, y0, y0 + h, -ld / 2, ld / 2, tex_m=0.5)
        elif style == "mashrabiya":
            back = b.mat(_c(it, "color2", "#2b2420"), "wood")
            tx = b.tex(f"mash-{it['color']}", T.mashrabiya(it["color"]))
            lat = b.mat("#ffffff", "wood", tex=tx, mask=True)
            m.box(back, -lw / 2, lw / 2, y0, y0 + h, -ld / 2, -ld / 2 + 0.01)
            m.box(lat, -lw / 2, lw / 2, y0, y0 + h, ld / 2 - 0.01, ld / 2, tex_m=0.5)
        elif style == "stone":
            tx = b.tex(f"stone-{it['color']}", T.stone(it["color"]))
            m.box(b.mat("#ffffff", "stone", tex=tx), -lw / 2, lw / 2, y0, y0 + h, -ld / 2, ld / 2, tex_m=1.2)
        else:  # plain / gypsum frames
            mk = b.mat(it["color"], "plaster")
            m.box(mk, -lw / 2, lw / 2, y0, y0 + h, -ld / 2, ld / 2)
            if style == "frames":
                tr = b.mat(_c(it, "color2", it["color"]), "plaster")
                n = max(1, int(round(lw / 0.9)))
                pw = lw / n
                for i in range(n):
                    x0 = -lw / 2 + i * pw + 0.08
                    for (a, c, yy0, yy1) in ((x0, x0 + pw - 0.16, y0 + 0.15, y0 + 0.18), (x0, x0 + pw - 0.16, y0 + h - 0.18, y0 + h - 0.15),
                                             (x0, x0 + 0.03, y0 + 0.15, y0 + h - 0.15), (x0 + pw - 0.19, x0 + pw - 0.16, y0 + 0.15, y0 + h - 0.15)):
                        m.box(tr, a, c, yy0, yy1, ld / 2, ld / 2 + 0.015)


LIB = {"sofa": f_sofa, "armchair": lambda m, i, b: f_sofa(m, i, b, seats=1), "majlis-seat": f_majlis,
       "floor-cushion": f_majlis, "chair": f_chair, "bench": f_chair, "ottoman": f_pouf, "pouf": f_pouf,
       "coffee-table": f_table, "side-table": f_table, "dining-table": f_table, "console": f_table, "desk": f_table,
       "nightstand": f_table, "tv-unit": f_storage, "sideboard": f_storage, "bookshelf": f_storage, "cabinet": f_storage,
       "wardrobe": f_storage, "bed": f_bed, "rug": f_rug, "curtain": f_curtain, "plant": f_plant,
       "decor-object": f_decor, "lantern": f_decor, "screen": f_screen, "floor-lamp": f_lamp, "table-lamp": f_lamp,
       "tv": f_tv}


def build_item(b, it, palette):
    m = ItemMesh(b, Place(it["cx"], it["cz"], it["facing"]))
    t = it["type"]
    if t in ("wall-art", "mirror", "wall-shelf", "wall-panel"):
        f_wall(m, it, b, palette)
    elif t in LIB:
        if it["mount"] == "wall" and t not in ("curtain", "tv"):
            # wall-mounted generic piece: draw at its height
            mk = b.mat(it["color"], it.get("material", "wood"))
            m.box(mk, -it["lw"] / 2, it["lw"] / 2, it["y0"], it["y1"], -it["ld"] / 2, it["ld"] / 2)
        elif it["mount"] == "floor" and it["y0"] > 0.001 and t not in ("tv",):
            LIB[t](m, dict(it, h=it["h"]), b)
            for p in m.prims.values():  # lift onto its support
                p.pos = [(x, y + it["y0"], z) for x, y, z in p.pos]
        else:
            LIB[t](m, it, b)
    elif it.get("style") == "split-ac":
        M.split_ac(m, b, it)
    else:
        mk = b.mat(it["color"], it.get("material", "wood"))
        m.box(mk, -it["lw"] / 2, it["lw"] / 2, it["y0"], it["y1"], -it["ld"] / 2, it["ld"] / 2)
    return m.prims


# ---------------------------------------------------------------- room shell
def _wall_strips(a0, a1, openings, C):
    """Rectangles (a_lo, a_hi, y_lo, y_hi) covering [a0,a1]x[0,C] minus openings."""
    bps = sorted({a0, a1} | {min(max(v, a0), a1) for o in openings for v in (o[0], o[1])})
    out = []
    for i in range(len(bps) - 1):
        s0, s1 = bps[i], bps[i + 1]
        if s1 - s0 < 1e-6:
            continue
        mid = (s0 + s1) / 2
        holes = sorted((o[2], o[3]) for o in openings if o[0] <= mid <= o[1])
        y = 0.0
        for h0, h1 in holes:
            if h0 > y + 1e-6:
                out.append((s0, s1, y, h0))
            y = max(y, h1)
        if y < C - 1e-6:
            out.append((s0, s1, y, C))
    return out


def wall_material(b, fin, wall):
    walls = fin.get("walls", {}) or {}
    spec = dict(walls.get("default", {}) or {})
    spec.update(walls.get(wall, {}) or {})
    color = spec.get("color", "#efe9df")
    finish = spec.get("finish", "paint")
    if finish == "wallpaper":
        tx = b.tex(f"wp-{spec.get('pattern', 'stripes')}-{color}-{spec.get('color2')}",
                   T.wallpaper(spec.get("pattern", "stripes"), color, spec.get("color2")))
        return b.mat("#ffffff", "paint", tex=tx), spec.get("repeat_m", 0.53)
    if finish == "stone":
        tx = b.tex(f"stone-{color}", T.stone(color))
        return b.mat("#ffffff", "stone", tex=tx), 1.2
    if finish == "panel":
        tx = b.tex(f"slats-{color}", T.slats(color))
        return b.mat("#ffffff", "wood", tex=tx), 0.5
    if finish == "tile":
        tx = b.tex(f"wt-{color}", T.tiles(color, marble=spec.get("marble", False)))
        return b.mat("#ffffff", "ceramic", tex=tx), spec.get("tile", 0.6)
    mk = b.mat(color, "plaster" if finish == "plaster" else "paint")
    return mk, 1.0  # UVs in metres; a photo-scanned set scales itself (Builder.uv_m)


def floor_material(b, fin):
    f = fin.get("floor", {}) or {}
    color = f.get("color", "#d8cbb6")
    kind = f.get("finish", "porcelain")
    if kind in ("wood", "parquet", "laminate", "vinyl") and b.surface("laminate"):
        return b.mat(color, "wood", surface="laminate", name=f"floor-{kind}"), 1.0
    if kind in ("marble", "porcelain", "ceramic", "tile", "stone") and b.surface("marble"):
        tile = f.get("tile", [0.6, 0.6])
        # one texture repeat over 2 x 2 tiles, so neighbouring tiles differ; joints are drawn as geometry
        return b.mat(color, "marble" if kind == "marble" else "ceramic", surface="marble",
                     uv_m=round(2 * float(tile[0]), 3), name=f"floor-{kind}"), 1.0
    if kind in ("wood", "parquet", "laminate", "vinyl"):
        tx = b.tex(f"planks-{color}", T.planks(color))
        return b.mat("#ffffff", "wood", tex=tx), 1.2
    if kind == "carpet":
        tx = b.tex(f"carpet-{color}", T.carpet(color))
        return b.mat("#ffffff", "fabric", tex=tx), 0.5
    if kind in ("marble", "porcelain", "ceramic", "tile", "stone"):
        tile = f.get("tile", [0.6, 0.6])
        tx = b.tex(f"tiles-{color}-{kind}", T.tiles(color, grout=f.get("grout", "#cfc8bd"), marble=kind == "marble"))
        return b.mat("#ffffff", "marble" if kind == "marble" else "ceramic", tex=tx), float(tile[0])
    return b.mat(color, "stone"), 1.0


def build_shell(b, n):
    room = n["room"]
    W, D, C = room["size"]["w"], room["size"]["d"], n["ceiling"]
    t = room.get("wall_thickness", 0.15)
    fin = n["finishes"]
    nodes = []

    def mbox(p, x0, x1, y0, y1, z0, z1, tex_m=1.0):
        p.box(x0, x1, y0, y1, -z1, -z0, tex_m)

    fm, ftm = floor_material(b, fin)
    p = Prim(); mbox(p, 0, W, -0.03, 0, 0, D, ftm)
    fprims = {fm: p}
    f = fin.get("floor", {}) or {}
    if fm in b.uv_m and f.get("finish", "porcelain") in ("marble", "porcelain", "ceramic", "tile", "stone"):
        # tile joints, 3 mm, laid from the south-west corner (setting-out not known: see the pack)
        tw, td = (f.get("tile") or [0.6, 0.6])[:2]
        g = b.mat(f.get("grout", _darker(f.get("color", "#d8cbb6"), 0.86)), "stone", surface=None, name="grout")
        gp = fprims.setdefault(g, Prim())
        x = tw
        while x < W - 0.01:
            mbox(gp, x - 0.0015, x + 0.0015, 0, 0.0004, 0, D)
            x += tw
        z = td
        while z < D - 0.01:
            mbox(gp, 0, W, 0, 0.0004, z - 0.0015, z + 0.0015)
            z += td
    nodes.append(b.node("floor", b.mesh("floor", fprims), extras={"type": "floor", "finish": fin.get("floor", {})}))
    slab = b.mat("#8c8780", "stone")
    p = Prim(); mbox(p, -t, W + t, -0.15, -0.03, -t, D + t)
    nodes.append(b.node("slab", b.mesh("slab", {slab: p})))
    cfin = fin.get("ceiling", {}) or {}
    cm = b.mat(cfin.get("color", "#f6f3ee"), "plaster" if cfin.get("finish") == "plaster" else "paint")
    p = Prim(); mbox(p, -t, W + t, C, C + 0.05, -t, D + t)
    cprims = {cm: p}
    if cfin.get("cove"):
        cw, drop = cfin.get("cove_width", 0.45), cfin.get("cove_drop", 0.28)
        led_k = cfin.get("cove_kelvin", 3000)
        led = b.mat("#ffffff", "plaster", emissive="#%02x%02x%02x" % tuple(int(v * 255) for v in kelvin_rgb(led_k)), strength=3.0)
        cl = Prim()
        for (x0, x1, z0, z1) in ((0, W, 0, cw), (0, W, D - cw, D), (0, cw, cw, D - cw), (W - cw, W, cw, D - cw)):
            mbox(p, x0, x1, C - drop, C, z0, z1)
        for (x0, x1, z0, z1) in ((cw, W - cw, cw, cw + 0.06), (cw, W - cw, D - cw - 0.06, D - cw),
                                 (cw, cw + 0.06, cw, D - cw), (W - cw - 0.06, W - cw, cw, D - cw)):
            mbox(p, x0, x1, C - drop, C - drop + 0.07, z0, z1)
            mbox(cl, x0, x1, C - drop + 0.07, C - drop + 0.085, z0, z1)
        cprims[led] = cl
    nodes.append(b.node("ceiling", b.mesh("ceiling", cprims), extras={"type": "ceiling"}))

    frame_m = b.mat(fin.get("frames", {}).get("color", "#efe9df") if isinstance(fin.get("frames"), dict) else "#efe9df", "paint")
    door_m = b.mat((fin.get("doors") or {}).get("color", "#8a6a4d"), "wood")
    glass_m = b.mat("#bcd6e6", "glass", alpha=0.22)
    wframe_m = b.mat((fin.get("windows") or {}).get("color", "#3a3733"), "metal")
    sky_m = b.mat("#dfeaf3", "paint", emissive="#e8f1f8", strength=1.4)
    corridor_m = b.mat("#bdb6aa", "paint")
    sk = fin.get("skirting", {}) or {}
    skirt_m = b.mat(sk.get("color", "#e9e2d6"), "paint")
    skh = sk.get("h", 0.1)
    handle_m = b.mat(BRASS, "brass")

    for wall in ("S", "N", "W", "E"):
        L = W if wall in ("S", "N") else D
        sky = {}
        ops = []
        for d in room.get("doors", []) or []:
            if d["wall"] == wall:
                ops.append((d["pos"] - d["width"] / 2, d["pos"] + d["width"] / 2, 0.0, d.get("height", 2.1), "door", d))
        for w in room.get("windows", []) or []:
            if w["wall"] == wall:
                ops.append((w["pos"] - w["width"] / 2, w["pos"] + w["width"] / 2, w.get("sill", 0.9), w.get("head", 2.2), "window", w))
        ext = t if wall in ("S", "N") else 0.0
        wm, wtm = wall_material(b, fin, wall)
        prims = {wm: Prim()}

        def at(a0, a1, y0, y1, d0, d1, pr, tm=1.0):
            """a along the wall, d = depth measured into the room from the inner face (negative = into the wall)."""
            if wall == "S":
                mbox(pr, a0, a1, y0, y1, d0, d1, tm)
            elif wall == "N":
                mbox(pr, a0, a1, y0, y1, D - d1, D - d0, tm)
            elif wall == "W":
                mbox(pr, d0, d1, y0, y1, a0, a1, tm)
            else:
                mbox(pr, W - d1, W - d0, y0, y1, a0, a1, tm)

        for (a0, a1, y0, y1) in _wall_strips(-ext, L + ext, [(o[0], o[1], o[2], o[3]) for o in ops], C):
            at(a0, a1, y0, y1, -t, 0, prims[wm], wtm)
        sp = prims.setdefault(skirt_m, Prim())
        for (a0, a1, _, _) in _wall_strips(0, L, [(o[0], o[1], 0, C) for o in ops if o[4] == "door"], skh):
            at(a0, a1, 0, skh, 0, 0.012, sp)
        for a0, a1, y0, y1, kind, o in ops:
            if kind == "door":
                fp = prims.setdefault(frame_m, Prim())
                # threshold across the wall thickness + a strip of corridor floor, so the doorway is not a void
                at(a0, a1, 0.0, 0.006, -t, 0.0, fp)
                cp = sky.setdefault(corridor_m, Prim())
                at(a0 - 0.3, a1 + 0.3, -0.004, 0.0, -t - 1.0, -t, cp)
                at(a0, a0 + 0.004, 0.0, y1, -t - 1.0, -t, cp)
                at(a1 - 0.004, a1, 0.0, y1, -t - 1.0, -t, cp)
                at(a0 - 0.06, a0, 0, y1 + 0.06, 0, 0.02, fp)
                at(a1, a1 + 0.06, 0, y1 + 0.06, 0, 0.02, fp)
                at(a0 - 0.06, a1 + 0.06, y1, y1 + 0.06, 0, 0.02, fp)
                if o.get("kind", "swing") == "arch":
                    continue
                dp = prims.setdefault(door_m, Prim())
                hp = prims.setdefault(handle_m, Prim())
                Lf = o["width"]
                if o.get("kind") == "slide":
                    s0 = a0 - Lf if o.get("hinge", "start") == "start" else a1
                    at(s0, s0 + Lf, 0.0, y1, 0.03, 0.07, dp)
                    continue
                hinge = a0 if o.get("hinge", "start") == "start" else a1
                inward = o.get("opens", "in") == "in"
                if o.get("leaf", "open") == "closed":
                    at(a0, a1, 0.005, y1 - 0.005, -t / 2 - 0.02, -t / 2 + 0.02, dp)
                    hx = a1 - 0.08 if hinge == a0 else a0 + 0.08
                    at(hx - 0.01, hx + 0.01, 1.0, 1.06, -t / 2 + 0.02, -t / 2 + 0.07, hp)
                else:
                    da, db = (0.0, Lf) if inward else (-t - Lf, -t)
                    side = (hinge, hinge + 0.04) if hinge == a0 else (hinge - 0.04, hinge)
                    at(side[0], side[1], 0.005, y1 - 0.005, da, db, dp)
                    hz = db - 0.08 if inward else da + 0.08
                    at(side[0] - 0.06, side[1] + 0.06, 1.0, 1.02, hz - 0.01, hz + 0.01, hp)
            else:
                wp = prims.setdefault(wframe_m, Prim())
                gp = prims.setdefault(glass_m, Prim())
                mid = -t / 2
                at(a0, a1, y0, y0 + 0.05, mid - 0.03, mid + 0.03, wp)
                at(a0, a1, y1 - 0.05, y1, mid - 0.03, mid + 0.03, wp)
                at(a0, a0 + 0.05, y0, y1, mid - 0.03, mid + 0.03, wp)
                at(a1 - 0.05, a1, y0, y1, mid - 0.03, mid + 0.03, wp)
                if a1 - a0 > 1.2:
                    c = (a0 + a1) / 2
                    at(c - 0.025, c + 0.025, y0, y1, mid - 0.03, mid + 0.03, wp)
                at(a0 + 0.05, a1 - 0.05, y0 + 0.05, y1 - 0.05, mid - 0.004, mid + 0.004, gp)
                sp2 = prims.setdefault(frame_m, Prim())
                at(a0 - 0.05, a1 + 0.05, y0 - 0.03, y0, -t / 2, 0.05, sp2)
                kp = sky.setdefault(sky_m, Prim())
                at(a0 - 0.6, a1 + 0.6, max(0.0, y0 - 0.6), y1 + 0.6, -t - 1.2, -t - 1.19, kp)
        nodes.append(b.node(f"wall-{wall}", b.mesh(f"wall-{wall}", prims), extras={"type": "wall", "wall": wall}))
        if sky:  # separate node: the viewer shows the daylight backdrop only from inside the room
            nodes.append(b.node(f"sky-{wall}", b.mesh(f"sky-{wall}", sky), extras={"type": "sky", "wall": wall}))
    return nodes


def corner_shading(b, n):
    """Soft darkening where the walls meet the floor, the ceiling and each other: the ambient occlusion a
    real room shows in its corners, which real-time lights do not compute. Gaps are left at doors and
    windows. Transparent strips 1-2 mm off the surfaces, one node of type "shadow" (not pickable)."""
    room = n["room"]
    W, D, C = room["size"]["w"], room["size"]["d"], n["ceiling"]
    skh = (n["finishes"].get("skirting") or {}).get("h", 0.1)
    tx = b.tex("ao-ramp", T.ramp())
    mats = {k: b.mat("#16120e", "plaster", tex=tx, alpha=a, surface=None, name=f"corner-shade-{k}")
            for k, a in (("floor", 0.34), ("ceil", 0.2), ("vert", 0.2))}
    prims = {mk: Prim() for mk in mats.values()}
    inward = {"S": (0, 0, -1), "N": (0, 0, 1), "W": (1, 0, 0), "E": (-1, 0, 0)}

    def wp(wall, a, y, d):
        return {"S": (a, y, -d), "N": (a, y, -(D - d)), "W": (d, y, -a), "E": (W - d, y, -a)}[wall]

    def strip(mk, p0, p1, p2, p3, nrm):  # p0-p1 along the junction (u = 0), p3-p2 the faded edge (u = 1)
        # u stops short of 1: the ramp wraps, and the last texel must not blend with the dark first one
        prims[mats[mk]].quad(p0, p1, p2, p3, nrm, ((0.01, 0), (0.01, 1), (0.98, 1), (0.98, 0)))

    for wall in ("S", "N", "W", "E"):
        L = W if wall in ("S", "N") else D
        ops = [(o["pos"] - o["width"] / 2 - 0.07, o["pos"] + o["width"] / 2 + 0.07, o)
               for o in (room.get("doors") or []) + (room.get("windows") or []) if o["wall"] == wall]
        doors = [(a0, a1) for a0, a1, o in ops if o in (room.get("doors") or [])]
        nv = inward[wall]
        # floor along the wall, broken at doors
        cuts = sorted(doors)
        a = 0.0
        for a0, a1 in cuts + [(L, L)]:
            if a0 - a > 0.05:
                y = 0.0012
                strip("floor", wp(wall, a, y, 0), wp(wall, a0, y, 0), wp(wall, a0, y, 0.16), wp(wall, a, y, 0.16), (0, 1, 0))
            a = max(a, a1)
        # wall and ceiling along the top
        strip("ceil", wp(wall, 0, C, 0.0015), wp(wall, L, C, 0.0015), wp(wall, L, C - 0.2, 0.0015), wp(wall, 0, C - 0.2, 0.0015), nv)
        strip("ceil", wp(wall, 0, C - 0.0012, 0), wp(wall, L, C - 0.0012, 0), wp(wall, L, C - 0.0012, 0.2), wp(wall, 0, C - 0.0012, 0.2), (0, -1, 0))
        # both vertical corners, stopped short of an opening
        for end in (0.0, L):
            w = 0.16
            for a0, a1, o in ops:
                if end == 0.0 and a0 < w:
                    w = a0
                if end == L and a1 > L - w:
                    w = L - a1
            if w < 0.05:
                continue
            e1 = w if end == 0.0 else L - w
            strip("vert", wp(wall, end, skh, 0.0015), wp(wall, end, C, 0.0015), wp(wall, e1, C, 0.0015), wp(wall, e1, skh, 0.0015), nv)
    return b.node("corner-shading", b.mesh("corner-shading", prims), extras={"type": "shadow"})


def build_lights(b, n):
    C = n["ceiling"]
    out = []
    for l in n["lights"]:
        t = l.get("type")
        if t == "cove":
            continue
        k = l.get("kelvin", 3000)
        rgb = kelvin_rgb(k)
        hexc = "#%02x%02x%02x" % tuple(int(v * 255) for v in rgb)
        x, z, y = l.get("x", 0), l.get("z", 0), l.get("y", C)
        prims = {}
        shell = b.mat(l.get("color", BRASS), "brass")
        glow = b.mat("#fff4e0", "glass", emissive=hexc, strength=4.0)
        p = Prim()
        g = Prim()
        if t == "pendant":
            p.cyl(x, -z, y + 0.24, C, 0.005, None, 6, caps=False)
            p.cyl(x, -z, y, y + 0.24, l.get("r", 0.2), 0.06, 20, caps=False)
            g.sphere(x, y + 0.05, -z, 0.045)
        elif t == "chandelier":
            p.cyl(x, -z, y + 0.3, C, 0.008, None, 6, caps=False)
            p.cyl(x, -z, y + 0.08, y + 0.32, 0.03, None, 10)
            R = l.get("r", 0.38)
            for i in range(8):
                a = 2 * math.pi * i / 8
                cx, cz = x + R * math.cos(a), -z + R * math.sin(a)
                p.box(min(x, cx) - 0.008, max(x, cx) + 0.008, y + 0.09, y + 0.11, min(-z, cz) - 0.008, max(-z, cz) + 0.008)
                p.cyl(cx, cz, y + 0.1, y + 0.14, 0.03, None, 10)
                g.cyl(cx, cz, y + 0.14, y + 0.24, 0.012, None, 8)
        elif t in ("downlight", "spot"):
            g.cyl(x, -z, C - 0.004, C - 0.001, 0.045 if t == "downlight" else 0.035, None, 16)
            y = C - 0.01
        elif t == "wall":
            p.box(x - 0.08, x + 0.08, y - 0.12, y + 0.12, -z - 0.06, -z + 0.06)
            g.box(x - 0.05, x + 0.05, y - 0.09, y + 0.09, -z - 0.07, -z + 0.07)
        if p.idx:
            prims[shell] = p
        if g.idx:
            prims[glow] = g
        mesh = b.mesh(l["id"], prims) if prims else None
        lm = l.get("lumens", 0)
        li = None
        if lm:
            if t in ("downlight", "spot"):
                cone = 0.6
                cd = lm / (2 * math.pi * (1 - math.cos(cone)))
                b.lights.append({"name": l["id"], "type": "spot", "color": list(rgb), "intensity": round(cd, 2),
                                 "range": 8.0, "spot": {"innerConeAngle": 0.25, "outerConeAngle": cone}})
            else:
                b.lights.append({"name": l["id"], "type": "point", "color": list(rgb), "intensity": round(lm / (4 * math.pi), 2), "range": 10.0})
            li = len(b.lights) - 1
        ly = y - 0.06
        ch = []
        if li is not None:
            rot = [-0.7071068, 0, 0, 0.7071068] if t in ("downlight", "spot") else None
            ch.append(b.node(l["id"] + "-light", light=li, translation=[x, ly, -z], rotation=rot))
        out.append(b.node(l["id"], mesh, extras={"type": "light", "light_type": t, "lumens": lm, "kelvin": k, "ref": l.get("ref")},
                          children=ch or None))
    return out


# ---------------------------------------------------------------- external GLB assets
def _read_glb(path):
    data = open(path, "rb").read()
    if data[:4] != b"glTF":
        raise ValueError(f"{path}: not a .glb file")
    jl = struct.unpack("<I", data[12:16])[0]
    js = json.loads(data[20:20 + jl])
    binc = b""
    if len(data) > 20 + jl:
        bl = struct.unpack("<I", data[20 + jl:24 + jl])[0]
        binc = data[28 + jl:28 + jl + bl]
    used = set(js.get("extensionsRequired", []) or [])
    bad = used & {"KHR_draco_mesh_compression", "EXT_meshopt_compression", "KHR_texture_basisu"}
    if bad:
        raise ValueError(f"{path}: compressed asset ({', '.join(sorted(bad))}) - export it uncompressed")
    if len(js.get("buffers", [])) > 1 or any("uri" in bf for bf in js.get("buffers", [])):
        raise ValueError(f"{path}: external buffers are not supported - use a self-contained .glb")
    return js, binc


def _mat4(nd):
    if "matrix" in nd:
        m = nd["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    tx, ty, tz = nd.get("translation", [0, 0, 0])
    qx, qy, qz, qw = nd.get("rotation", [0, 0, 0, 1])
    sx, sy, sz = nd.get("scale", [1, 1, 1])
    R = [[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
         [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
         [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]]
    return [[R[0][0] * sx, R[0][1] * sy, R[0][2] * sz, tx], [R[1][0] * sx, R[1][1] * sy, R[1][2] * sz, ty],
            [R[2][0] * sx, R[2][1] * sy, R[2][2] * sz, tz], [0, 0, 0, 1]]


def _mul4(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def asset_bounds(js):
    mn, mx = [1e9] * 3, [-1e9] * 3

    def walk(ni, M):
        nd = js["nodes"][ni]
        M2 = _mul4(M, _mat4(nd))
        if "mesh" in nd:
            for pr in js["meshes"][nd["mesh"]]["primitives"]:
                a = js["accessors"][pr["attributes"]["POSITION"]]
                lo, hi = a.get("min"), a.get("max")
                if not lo:
                    continue
                for cx in (lo[0], hi[0]):
                    for cy in (lo[1], hi[1]):
                        for cz in (lo[2], hi[2]):
                            p = [sum(M2[r][c] * v for c, v in enumerate((cx, cy, cz, 1))) for r in range(3)]
                            for i in range(3):
                                mn[i], mx[i] = min(mn[i], p[i]), max(mx[i], p[i])
        for c in nd.get("children", []) or []:
            walk(c, M2)

    I = [[1 if i == j else 0 for j in range(4)] for i in range(4)]
    for r in js["scenes"][js.get("scene", 0)]["nodes"]:
        walk(r, I)
    return mn, mx


def merge_asset(b, it, path):
    """Append an external GLB (uncompressed) scaled to fit the item's box; glTF assets face +Z."""
    js, binc = _read_glb(path)
    mn, mx = asset_bounds(js)
    bw, bh, bd = mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]
    if min(bw, bh, bd) <= 0:
        raise ValueError(f"{path}: empty bounds")
    s = min(it["lw"] / bw, it["h"] / bh, it["ld"] / bd) if it.get("fit", "contain") == "contain" else it["h"] / bh
    yaw = {"S": 0.0, "N": math.pi, "E": math.pi / 2, "W": -math.pi / 2}[it["facing"]]
    while len(b.bin) % 4:
        b.bin.append(0)
    base = len(b.bin)
    b.bin += binc
    vo, ao, mo, meo, no, io, to = len(b.views), len(b.accessors), len(b.materials), len(b.meshes), len(b.nodes), len(b.images), len(b.textures)
    for v in js.get("bufferViews", []):
        v = dict(v); v["buffer"] = 0; v["byteOffset"] = v.get("byteOffset", 0) + base
        b.views.append(v)
    for a in js.get("accessors", []):
        a = dict(a)
        if "bufferView" in a:
            a["bufferView"] += vo
        b.accessors.append(a)
    for img in js.get("images", []):
        if "bufferView" not in img:
            raise ValueError(f"{path}: external image files are not supported")
        data = bytes(b.bin[b.views[img["bufferView"] + vo]["byteOffset"]: b.views[img["bufferView"] + vo]["byteOffset"] + b.views[img["bufferView"] + vo]["byteLength"]])
        b.images.append((data, img.get("mimeType", "image/png")))
    for tx in js.get("textures", []):
        b.textures.append({"source": tx.get("source", 0) + io, "sampler": 0})

    def fix_tex(d):
        if isinstance(d, dict):
            for k, v in d.items():
                if k == "index" and isinstance(v, int):
                    d[k] = v + to
                else:
                    fix_tex(v)
        elif isinstance(d, list):
            for v in d:
                fix_tex(v)
    for m in js.get("materials", []):
        m = json.loads(json.dumps(m)); fix_tex(m)
        if "extensions" in m:
            m["extensions"] = {k: v for k, v in m["extensions"].items() if k in ("KHR_materials_emissive_strength",)}
            if "KHR_materials_emissive_strength" in m["extensions"]:
                b.uses_strength = True
        b.materials.append(m)
    for me in js.get("meshes", []):
        me = json.loads(json.dumps(me))
        for pr in me["primitives"]:
            pr["attributes"] = {k: v + ao for k, v in pr["attributes"].items()}
            if "indices" in pr:
                pr["indices"] += ao
            if "material" in pr:
                pr["material"] += mo
            pr.pop("targets", None)
        b.meshes.append(me)
    for nd in js.get("nodes", []):
        nd = {k: v for k, v in nd.items() if k in ("name", "mesh", "children", "matrix", "translation", "rotation", "scale")}
        if "mesh" in nd:
            nd["mesh"] += meo
        if "children" in nd:
            nd["children"] = [c + no for c in nd["children"]]
        b.nodes.append(nd)
    roots = [r + no for r in js["scenes"][js.get("scene", 0)]["nodes"]]
    cx, cz = (mn[0] + mx[0]) / 2, (mn[2] + mx[2]) / 2
    inner = b.node(it["id"] + "-asset", children=roots, translation=[-cx * s, -mn[1] * s + it["y0"], -cz * s], scale=[s, s, s])
    holder = b.node(it["id"] + "-yaw", children=[inner], rotation=[0, math.sin(yaw / 2), 0, math.cos(yaw / 2)])
    return holder


def contact_shadow(b, it, rugs):
    """Soft dark patch under a floor piece: grounds it in VR too, where real-time shadows are switched off."""
    mg = 0.08
    W2, D2 = it["x1"] - it["x0"] + 2 * mg, it["z1"] - it["z0"] + 2 * mg
    key = (round(W2, 2), round(D2, 2))
    size = 48
    pix = bytearray(size * size * 4)
    fu, fv = min(0.45, 2.2 * mg / W2), min(0.45, 2.2 * mg / D2)

    def ss(t, w):
        t = max(0.0, min(1.0, t / w))
        return t * t * (3 - 2 * t)
    for yv in range(size):
        v = (yv + 0.5) / size
        for xu in range(size):
            u = (xu + 0.5) / size
            a = 0.42 * ss(min(u, 1 - u), fu) * ss(min(v, 1 - v), fv)
            pix[(yv * size + xu) * 4 + 3] = int(a * 255)
    tx = b.tex(f"shadow-{key}", T.png(size, size, pix, 4))
    mk = b.mat("#000000", "plaster", tex=tx, alpha=0.999, surface=None, name="contact-shadow")
    y = 0.0015
    for r in rugs:
        if r["x0"] < it["x1"] and it["x0"] < r["x1"] and r["z0"] < it["z1"] and it["z0"] < r["z1"]:
            y = max(y, r["y1"] + 0.0015)
    p = Prim()
    p.box(it["x0"] - mg, it["x1"] + mg, y, y, -(it["z1"] + mg), -(it["z0"] - mg), fit_top=True, faces=("+y",))
    return {mk: p}


def build(scene, out_path, realistic=True):
    n = normalize_scene(scene)
    b = Builder(realistic)
    root = build_shell(b, n)
    if realistic:
        root.append(corner_shading(b, n))
    palette = [x for x in ((scene.get("palette") or {}).get(k) for k in ("dominant", "secondary", "accent")) if isinstance(x, str)]
    warnings = []
    rugs = [i for i in n["items"] if i["type"] == "rug"]
    for it in n["items"]:
        extras = {"type": it["type"], "label": it.get("label", it["id"]), "ref": it.get("ref"),
                  "wall": it.get("wall") if it["mount"] == "wall" else None,
                  "size_m": [round(it["lw"], 3), round(it["ld"], 3), round(it["h"], 3)], "product": it.get("product")}
        extras = {k: v for k, v in extras.items() if v is not None}
        if it.get("asset"):
            try:
                holder = merge_asset(b, it, it["asset"])
                X, Z = it["cx"], -it["cz"]
                root.append(b.node(it["id"], children=[holder], translation=[X, 0, Z], extras=extras))
                continue
            except (ValueError, OSError, KeyError) as e:
                warnings.append(f"{it['id']}: asset not used ({e}); procedural model instead")
        mesh = b.mesh(it["id"], build_item(b, it, palette))
        root.append(b.node(it["id"], mesh, extras=extras))
        if realistic and it["mount"] == "floor" and it["y0"] < 0.05 and it["h"] > 0.05 and it["type"] not in ("rug", "curtain"):
            root.append(b.node(it["id"] + "-shadow", b.mesh(it["id"] + "-shadow", contact_shadow(b, it, rugs)),
                               extras={"type": "shadow"}))
    root += build_lights(b, n)
    data = b.glb(root)
    d = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(d, exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(data)
    tris = sum(b.accessors[p["indices"]]["count"] // 3 for m in b.meshes for p in m["primitives"] if "indices" in p)
    return {"out": out_path, "bytes": len(data), "triangles": tris, "materials": len(b.materials),
            "textures": len(b.textures), "lights": len(b.lights), "nodes": len(b.nodes),
            "surfaces": sorted(k for k, v in b._surf.items() if v), "warnings": warnings}
