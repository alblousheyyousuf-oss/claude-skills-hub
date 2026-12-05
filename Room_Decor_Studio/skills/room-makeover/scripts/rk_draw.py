"""2D drawings from scene.json: plan, wall elevations, lighting plan. One drawing code path, two back ends:
SVG (always; Arabic labels render in any browser) and PNG via Pillow (ids only; for quick visual checks).
"""
import html
import math
import os

from rk_scene import FACING_VEC, SOFT, normalize_scene

PX = 100  # pixels per metre (1 px = 1 cm)
INK = "#222222"
MUTED = "#8a8a8a"
TYPE_FILL = {"seat": "#d8c3a5", "table": "#b89b7a", "storage": "#a99a8a", "bed": "#e6ddd0", "floor": "#e9d6bd",
             "decor": "#a9c2a0", "lamp": "#f2d98d", "electronics": "#555555", "wall": "#c9a46a", "textile": "#dcd3c6",
             "generic": "#cccccc"}


class SVG:
    def __init__(self, w, h, title=""):
        self.w, self.h, self.out = w, h, []
        self.title = title

    def rect(self, x, y, w, h, fill="none", stroke=INK, sw=1, dash=None, op=1.0):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def line(self, x1, y1, x2, y2, stroke=INK, sw=1, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def poly(self, pts, fill="none", stroke=INK, sw=1):
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.out.append(f'<polygon points="{p}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def circle(self, cx, cy, r, fill="none", stroke=INK, sw=1):
        self.out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def arc(self, cx, cy, r, a0, a1, stroke=INK, sw=1, dash="4 3"):
        x0, y0 = cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0))
        x1, y1 = cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1))
        sweep = 1 if (a1 - a0) % 360 < 180 else 0
        self.out.append(f'<path d="M {x0:.1f} {y0:.1f} A {r:.1f} {r:.1f} 0 0 {sweep} {x1:.1f} {y1:.1f}" fill="none" stroke="{stroke}" stroke-width="{sw}" stroke-dasharray="{dash}"/>')

    def text(self, x, y, s, size=12, fill=INK, anchor="middle", bold=False, alt=None, rotate=0):
        w = ' font-weight="bold"' if bold else ""
        r = f' transform="rotate({rotate} {x:.1f} {y:.1f})"' if rotate else ""
        self.out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"'
                        f' dominant-baseline="middle" font-family="Tahoma, Arial, sans-serif"{w}{r}>{html.escape(str(s))}</text>')

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.render())

    def render(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">'
                f'<title>{html.escape(self.title)}</title><rect width="100%" height="100%" fill="white"/>' + "".join(self.out) + "</svg>")


class PNG:
    def __init__(self, w, h, title=""):
        from PIL import Image, ImageDraw, ImageFont
        self.k = 2
        self.im = Image.new("RGB", (int(w * self.k), int(h * self.k)), "white")
        self.d = ImageDraw.Draw(self.im, "RGBA")
        self.F = ImageFont
        self._fonts = {}

    def _c(self, c, op=1.0):
        if c in (None, "none"):
            return None
        c = c.lstrip("#")
        if len(c) == 3:
            c = "".join(ch * 2 for ch in c)
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (int(255 * op),)

    def _font(self, size, bold):
        key = (size, bold)
        if key not in self._fonts:
            f = None
            for n in (("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), "Arial.ttf", "arial.ttf"):
                try:
                    f = self.F.truetype(n, int(size * self.k)); break
                except OSError:
                    pass
            self._fonts[key] = f or self.F.load_default()
        return self._fonts[key]

    def rect(self, x, y, w, h, fill="none", stroke=INK, sw=1, dash=None, op=1.0):
        k = self.k
        self.d.rectangle([x * k, y * k, (x + w) * k, (y + h) * k], fill=self._c(fill, op), outline=self._c(stroke), width=max(1, int(sw * k)))

    def line(self, x1, y1, x2, y2, stroke=INK, sw=1, dash=None):
        k = self.k
        if dash:
            L = math.hypot(x2 - x1, y2 - y1)
            n = max(1, int(L / 6))
            for i in range(0, n, 2):
                a, b = i / n, min(1, (i + 1) / n)
                self.d.line([(x1 + (x2 - x1) * a) * k, (y1 + (y2 - y1) * a) * k, (x1 + (x2 - x1) * b) * k, (y1 + (y2 - y1) * b) * k],
                            fill=self._c(stroke), width=max(1, int(sw * k)))
        else:
            self.d.line([x1 * k, y1 * k, x2 * k, y2 * k], fill=self._c(stroke), width=max(1, int(sw * k)))

    def poly(self, pts, fill="none", stroke=INK, sw=1):
        self.d.polygon([(x * self.k, y * self.k) for x, y in pts], fill=self._c(fill), outline=self._c(stroke))

    def circle(self, cx, cy, r, fill="none", stroke=INK, sw=1):
        k = self.k
        self.d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=self._c(fill), outline=self._c(stroke), width=max(1, int(sw * k)))

    def arc(self, cx, cy, r, a0, a1, stroke=INK, sw=1, dash="4 3"):
        k = self.k
        s, e = (a0, a1) if (a1 - a0) % 360 < 180 else (a1, a0)
        self.d.arc([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], s, e if e > s else e + 360, fill=self._c(stroke), width=max(1, int(sw * k)))

    def text(self, x, y, s, size=12, fill=INK, anchor="middle", bold=False, alt=None, rotate=0):
        s = str(s)
        if any(ord(ch) > 0x2FF for ch in s):
            s = alt or ""
        if not s:
            return
        f = self._font(size, bold)
        a = {"middle": "mm", "start": "lm", "end": "rm"}[anchor]
        if rotate:
            from PIL import Image, ImageDraw
            bb = self.d.textbbox((0, 0), s, font=f)
            tw, th = bb[2] - bb[0] + 4, bb[3] - bb[1] + 4
            tmp = Image.new("RGBA", (tw, th), (255, 255, 255, 0))
            ImageDraw.Draw(tmp).text((2, 2 - bb[1]), s, font=f, fill=self._c(fill))
            tmp = tmp.rotate(-rotate, expand=True)
            self.im.paste(tmp, (int(x * self.k - tmp.width / 2), int(y * self.k - tmp.height / 2)), tmp)
            return
        self.d.text((x * self.k, y * self.k), s, font=f, fill=self._c(fill), anchor=a)

    def save(self, path):
        self.im.save(path)


def _canvases(w, h, title, png):
    cs = [SVG(w, h, title)]
    if png:
        try:
            cs.append(PNG(w, h, title))
        except ImportError:
            pass
    return cs


def _dim(c, x1, y1, x2, y2, label, off=0, size=11):
    """Dimension line with ticks; offset perpendicular by `off` px."""
    L = math.hypot(x2 - x1, y2 - y1) or 1
    nx, ny = -(y2 - y1) / L, (x2 - x1) / L
    a, b = (x1 + nx * off, y1 + ny * off), (x2 + nx * off, y2 + ny * off)
    if off:
        c.line(x1, y1, a[0], a[1], MUTED, 0.6)
        c.line(x2, y2, b[0], b[1], MUTED, 0.6)
    c.line(a[0], a[1], b[0], b[1], INK, 0.8)
    for p in (a, b):
        c.line(p[0] - 4, p[1] + 4, p[0] + 4, p[1] - 4, INK, 1.2)
    vert = abs(x2 - x1) < abs(y2 - y1)
    side = 9 if off >= 0 else -9   # figure on the far side of the line, away from what it measures
    mx, my = (a[0] + b[0]) / 2 + nx * side, (a[1] + b[1]) / 2 + ny * side
    c.text(mx, my, label, size, INK, rotate=-90 if vert else 0)


def cm(v):
    return f"{v * 100:.0f}"


# ---------------------------------------------------------------- plan
def plan(scene, out_base, png=True, audit=None, mode="furniture", title=None):
    """mode: furniture | setting-out (numbered tags + offsets) | lighting."""
    n = normalize_scene(scene)
    room = n["room"]
    W, D = room["size"]["w"], room["size"]["d"]
    t = room.get("wall_thickness", 0.15)
    M = 110
    w, h = int(W * PX + 2 * M), int(D * PX + 2 * M + 40)
    X = lambda x: M + x * PX
    Y = lambda z: M + (D - z) * PX
    title = title or f"{scene.get('project', '')} - {room.get('label', room['id'])} ({mode})"
    tags = {}
    for c in _canvases(w, h, title, png):
        # walls
        c.rect(X(-t), Y(D + t), (W + 2 * t) * PX, t * PX, "#555555", INK, 0.5)
        c.rect(X(-t), Y(0), (W + 2 * t) * PX, t * PX, "#555555", INK, 0.5)
        c.rect(X(-t), Y(D), t * PX, D * PX, "#555555", INK, 0.5)
        c.rect(X(W), Y(D), t * PX, D * PX, "#555555", INK, 0.5)
        c.rect(X(0), Y(D), W * PX, D * PX, "#fbfaf7", INK, 1)
        # openings
        for o in (room.get("windows", []) or []):
            a, b = o["pos"] - o["width"] / 2, o["pos"] + o["width"] / 2
            if o["wall"] in ("S", "N"):
                z0 = 0 if o["wall"] == "S" else D + t
                c.rect(X(a), Y(z0), (b - a) * PX, t * PX, "#ffffff", INK, 0.6)
                c.line(X(a), Y(z0) + t * PX / 2, X(b), Y(z0) + t * PX / 2, "#4a90c2", 1.5)
            else:
                x0 = -t if o["wall"] == "W" else W
                c.rect(X(x0), Y(b), t * PX, (b - a) * PX, "#ffffff", INK, 0.6)
                c.line(X(x0) + t * PX / 2, Y(a), X(x0) + t * PX / 2, Y(b), "#4a90c2", 1.5)
            mx, my = (X(o["pos"]), Y(-t - 0.12) if o["wall"] == "S" else Y(D + t + 0.12)) if o["wall"] in ("S", "N") else \
                (X(-t - 0.25) if o["wall"] == "W" else X(W + t + 0.25), Y(o["pos"]))
            c.text(mx, my, f"{o['id']} {cm(o['width'])}/{cm(o.get('sill', 0.9))}", 10, "#2f6f9f")
        for d in (room.get("doors", []) or []):
            a, b = d["pos"] - d["width"] / 2, d["pos"] + d["width"] / 2
            if d["wall"] in ("S", "N"):
                z0 = 0 if d["wall"] == "S" else D + t
                c.rect(X(a), Y(z0), (b - a) * PX, t * PX, "#ffffff", "#ffffff", 0.1)
            else:
                x0 = -t if d["wall"] == "W" else W
                c.rect(X(x0), Y(b), t * PX, (b - a) * PX, "#ffffff", "#ffffff", 0.1)
            if d.get("kind", "swing") == "swing":
                L = d["width"]
                hinge = a if d.get("hinge", "start") == "start" else b
                free = b if hinge == a else a
                into = 1 if d.get("opens", "in") == "in" else -1
                if d["wall"] in ("S", "N"):
                    zw = 0 if d["wall"] == "S" else D
                    dz = (1 if d["wall"] == "S" else -1) * into
                    hx, hy = X(hinge), Y(zw)
                    ex, ey = X(hinge), Y(zw + dz * L)
                    fx, fy = X(free), Y(zw)
                else:
                    xw = 0 if d["wall"] == "W" else W
                    dx = (1 if d["wall"] == "W" else -1) * into
                    hx, hy = X(xw), Y(hinge)
                    ex, ey = X(xw + dx * L), Y(hinge)
                    fx, fy = X(xw), Y(free)
                c.line(hx, hy, ex, ey, INK, 2)
                a0 = math.degrees(math.atan2(ey - hy, ex - hx))
                a1 = math.degrees(math.atan2(fy - hy, fx - hx))
                if (a1 - a0) % 360 > 180:
                    a0, a1 = a1, a0
                c.arc(hx, hy, L * PX, a0, a1, MUTED, 0.8)
            elif d.get("kind") == "slide":
                if d["wall"] in ("S", "N"):
                    zz = 0.04 if d["wall"] == "S" else D - 0.04
                    c.line(X(a), Y(zz), X(b), Y(zz), INK, 2)
                else:
                    xx = 0.04 if d["wall"] == "W" else W - 0.04
                    c.line(X(xx), Y(a), X(xx), Y(b), INK, 2)
        # items
        order = sorted(n["items"], key=lambda i: (0 if i["type"] == "rug" else (2 if i["mount"] == "wall" else 1), i["y0"]))
        k = 0
        placed = []
        hosts = {i.get("nestIn") for i in n["items"] if i.get("nestIn")}
        for it in order:
            fill = it.get("color") if it["type"] in ("rug",) else TYPE_FILL.get(it["category"], "#cccccc")
            dash = "5 3" if it["mount"] == "wall" or it["y0"] > 1.0 else None
            op = 0.45 if it["type"] == "rug" else (0.85 if mode == "furniture" else 0.5)
            if dash:
                # above the floor furniture (shelves, AC, beams): see-through, so what stands below stays readable;
                # overhead (>= 2 m) is outline only, as drawing convention for things above the cut plane
                op = 0.0 if it["y0"] >= 2.0 else min(op, 0.35)
            c.rect(X(it["x0"]), Y(it["z1"]), it["w"] * PX, it["d"] * PX, fill, INK if mode != "lighting" else MUTED, 1, dash, op)
            if it["mount"] == "floor" and it["type"] not in SOFT and it["category"] in ("seat", "bed", "storage", "table") and it["type"] not in ("side-table", "coffee-table", "dining-table"):
                fx, fz = FACING_VEC[it["facing"]]
                ex, ez = it["cx"] + fx * it["ld"] / 2, it["cz"] + fz * it["ld"] / 2
                c.circle(X(ex), Y(ez), 2.5, INK, INK, 0.5)
            if mode == "setting-out" and it["type"] not in ("curtain",):
                k += 1
                tags[it["id"]] = k
                px, py = X(it["cx"]), Y(it["cz"])
                tx, ty = px, py
                for dx, dy in [(0, 0), (0, 26), (0, -26), (-26, 0), (26, 0), (-22, 22), (22, 22), (-22, -22), (22, -22), (0, 48), (0, -48)]:
                    if all(math.hypot(px + dx - qx, py + dy - qy) > 21 for qx, qy in placed):
                        tx, ty = px + dx, py + dy
                        break
                placed.append((tx, ty))
                if (tx, ty) != (px, py):
                    c.line(px, py, tx, ty, INK, 0.7)
                    c.circle(px, py, 2, INK, INK, 0.5)
                c.circle(tx, ty, 9, "#ffffff", INK, 1)
                c.text(tx, ty, str(k), 9, INK, bold=True)
            elif mode == "furniture":
                size = max(8, min(12, it["w"] * PX / 8, it["d"] * PX / 2.2))
                lab = it.get("label") or it["id"]
                if it["w"] * PX > 34 and it["d"] * PX > 14:
                    # something stands on it (nestIn): put its name near the front edge, clear of the child
                    # (a rug always has furniture on it)
                    covered = it["id"] in hosts or it["type"] == "rug"
                    ly = Y(it["z0"]) - size if covered and it["d"] * PX > 3 * size else Y(it["cz"])
                    c.text(X(it["cx"]), ly, lab, size, INK, alt=it["id"])
        if mode == "lighting":
            for l in n["lights"]:
                if l.get("type") == "cove":
                    cw = (n["finishes"].get("ceiling") or {}).get("cove_width", 0.45)
                    c.rect(X(cw), Y(D - cw), (W - 2 * cw) * PX, (D - 2 * cw) * PX, "none", "#e0a020", 2, "8 4")
                    c.text(X(W / 2), Y(D - cw) + 12, f"cove LED {l.get('kelvin', 3000)}K", 10, "#a06a00")
                    continue
                x, z = l["x"], l["z"]
                r = 14 if l["type"] in ("pendant", "chandelier") else 8
                c.circle(X(x), Y(z), r, "#fff3c4", "#a06a00", 1.5)
                c.line(X(x) - r, Y(z), X(x) + r, Y(z), "#a06a00", 1)
                c.line(X(x), Y(z) - r, X(x), Y(z) + r, "#a06a00", 1)
                c.text(X(x), Y(z) + r + 9, f"{l['id']} {l.get('lumens', '')}lm", 9, "#7a5200")
                c.line(X(0), Y(z), X(x) - r, Y(z), MUTED, 0.5, "2 3")
                c.line(X(x), Y(0), X(x), Y(z) - r, MUTED, 0.5, "2 3")
                c.text(X(x / 2), Y(z) - 7, cm(x), 9, MUTED)
                c.text(X(x) + 14, Y(z / 2), cm(z), 9, MUTED)
        # overall dimensions
        _dim(c, X(0), Y(-t), X(W), Y(-t), f"{cm(W)} cm", off=28)
        _dim(c, X(-t), Y(0), X(-t), Y(D), f"{cm(D)} cm", off=-28)   # negative: outside the west wall
        # audit marks
        if audit:
            bad = {x for f in audit.get("findings", []) if f["severity"] == "ERROR" for x in (f.get("items") or [f.get("item")]) if x}
            for it in n["items"]:
                if it["id"] in bad:
                    c.rect(X(it["x0"]) - 3, Y(it["z1"]) - 3, it["w"] * PX + 6, it["d"] * PX + 6, "none", "#d0021b", 2.5, "6 3")
        # north arrow, scale bar, title
        c.poly([(w - 40, 30), (w - 48, 52), (w - 32, 52)], INK, INK)
        c.text(w - 40, 64, "N", 12, INK, bold=True)
        c.rect(M, h - 42, PX, 6, INK, INK, 0.5)
        c.text(M + PX / 2, h - 26, "1 m", 10)
        c.text(w / 2, 22, title, 14, INK, bold=True, alt=f"{room['id']} ({mode})")
        ext = ".svg" if isinstance(c, SVG) else ".png"
        c.save(out_base + ext)
    return {"svg": out_base + ".svg", "png": out_base + ".png" if png else None, "tags": tags}


# ---------------------------------------------------------------- elevations
def _along(wall, W, D):
    """Map a plan point to (u along the wall as seen from inside, depth from the wall)."""
    if wall == "N":
        return lambda x, z: (x, D - z), W
    if wall == "S":
        return lambda x, z: (W - x, z), W
    if wall == "E":
        return lambda x, z: (D - z, W - x), D
    return lambda x, z: (z, x), D


def elevation(scene, wall, out_base, png=True):
    n = normalize_scene(scene)
    room = n["room"]
    W, D, C = room["size"]["w"], room["size"]["d"], n["ceiling"]
    f, L = _along(wall, W, D)
    M = 90
    w, h = int(L * PX + 2 * M), int(C * PX + 2 * M + 50)
    X = lambda u: M + u * PX
    Y = lambda y: M + (C - y) * PX
    fin = (n["finishes"].get("walls") or {})
    spec = dict(fin.get("default", {}) or {}); spec.update(fin.get(wall, {}) or {})
    wall_col = spec.get("color", "#efe9df")
    note = " / ".join(str(v) for v in (spec.get("finish", "paint"), spec.get("name"), spec.get("code"), spec.get("color")) if v)
    title = f"{room.get('label', room['id'])} - wall {wall} elevation"
    for c in _canvases(w, h, title, png):
        c.rect(X(0), Y(C), L * PX, C * PX, wall_col, INK, 1.5, op=0.6)
        skh = (n["finishes"].get("skirting") or {}).get("h", 0.1)
        c.rect(X(0), Y(skh), L * PX, skh * PX, "#d9d2c6", MUTED, 0.5)
        marks = []
        ops = [("door", o) for o in room.get("doors", []) or [] if o["wall"] == wall] + \
              [("window", o) for o in room.get("windows", []) or [] if o["wall"] == wall]
        for kind, o in ops:
            p = o["pos"] if wall in ("N", "W") else L - o["pos"]
            a, b = p - o["width"] / 2, p + o["width"] / 2
            y0 = 0 if kind == "door" else o.get("sill", 0.9)
            y1 = o.get("height", 2.1) if kind == "door" else o.get("head", 2.2)
            c.rect(X(a), Y(y1), (b - a) * PX, (y1 - y0) * PX, "#ffffff" if kind == "door" else "#dcebf5", INK, 1.2)
            c.text(X((a + b) / 2), Y((y0 + y1) / 2), f"{o['id']}", 11, "#2f6f9f")
            _dim(c, X(b), Y(y0), X(b), Y(y1), cm(y1 - y0), off=-14, size=9)
            if kind == "window":
                _dim(c, X(a), Y(0), X(a), Y(y0), cm(y0), off=14, size=9)
            marks += [a, b]
        # painter's order: things at the wall first (they are furthest from the viewer), then forward;
        # on the wall itself, cladding (wall-panel) before what hangs on it
        for it in sorted(n["items"], key=lambda i: (f(i["cx"], i["cz"])[1], i["type"] != "wall-panel")):
            u0, d0 = f(it["x0"], it["z0"])
            u1, d1 = f(it["x1"], it["z1"])
            ua, ub = min(u0, u1), max(u0, u1)
            depth = min(d0, d1)
            if depth > 0.9 or it["type"] == "rug":
                continue
            on_wall = it["mount"] == "wall" and it.get("wall") == wall
            fill = TYPE_FILL.get(it["category"], "#cccccc")
            panel = it["type"] in ("wall-panel", "curtain")   # see-through, so the opening and its sizes stay readable
            c.rect(X(ua), Y(it["y1"]), (ub - ua) * PX, it["h"] * PX, it.get("color", fill) if on_wall else fill, INK, 1 if on_wall else 0.6,
                   None if on_wall or depth < 0.05 else "4 3", (0.35 if panel else 0.9) if on_wall else 0.55)
            lab = it.get("label") or it["id"]
            if (ub - ua) * PX > 30:
                ty = Y(it["y1"]) - 8 if not on_wall else (Y(it["y1"]) + 14 if panel else Y((it["y0"] + it["y1"]) / 2))
                c.text(X((ua + ub) / 2), ty, lab, 10, INK, alt=it["id"])
            if on_wall:
                _dim(c, X(ub), Y(0), X(ub), Y(it["y0"]), cm(it["y0"]), off=-12, size=9) if it["y0"] > 0.05 else None
                _dim(c, X(ua), Y(it["y1"]), X(ub), Y(it["y1"]), cm(ub - ua), off=-12, size=9)
                marks += [ua, ub]
        # chain of marks along the floor from the left corner
        pts = sorted({0.0, L} | {round(m, 3) for m in marks if 0 <= m <= L})
        for i in range(len(pts) - 1 if len(pts) > 2 else 0):   # one segment would repeat the overall length
            if pts[i + 1] - pts[i] > 0.04:
                _dim(c, X(pts[i]), Y(0), X(pts[i + 1]), Y(0), cm(pts[i + 1] - pts[i]), off=24, size=9)
        _dim(c, X(0), Y(0), X(L), Y(0), f"{cm(L)}", off=56, size=11)
        _dim(c, X(0), Y(0), X(0), Y(C), f"{cm(C)}", off=-40, size=11)
        c.text(w / 2, 22, title, 14, INK, bold=True, alt=f"wall {wall}")
        c.text(w / 2, h - 12, note, 11, MUTED, alt=spec.get("finish", "paint"))
        c.save(out_base + (".svg" if isinstance(c, SVG) else ".png"))
    return {"svg": out_base + ".svg", "png": out_base + ".png" if png else None}


def contact_sheet(pngs, out, cols=2, width=900):
    from PIL import Image
    ims = [Image.open(p).convert("RGB") for p in pngs if p and os.path.exists(p)]
    if not ims:
        return None
    th = [int(im.height * width / im.width) for im in ims]
    rows = (len(ims) + cols - 1) // cols
    row_h = [max(th[r * cols:(r + 1) * cols]) for r in range(rows)]
    sheet = Image.new("RGB", (cols * width + (cols + 1) * 10, sum(row_h) + (rows + 1) * 10), "white")
    y = 10
    for r in range(rows):
        for c in range(cols):
            i = r * cols + c
            if i < len(ims):
                sheet.paste(ims[i].resize((width, th[i])), (10 + c * (width + 10), y))
        y += row_h[r] + 10
    sheet.save(out, quality=88)
    return out
