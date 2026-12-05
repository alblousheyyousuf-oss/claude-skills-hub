"""Procedural textures as PNG bytes, pure stdlib (zlib). Small (256 px) so a room GLB stays light for VR.

Patterns are evocative placeholders, not reproductions: a chosen real product or a photo of the real
material (item `image`) always replaces them in the final model.
"""
import math
import random
import struct
import zlib


def hex_rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def png(w, h, pix, channels=3):
    stride = w * channels
    raw = b"".join(b"\x00" + bytes(pix[y * stride:(y + 1) * stride]) for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6 if channels == 4 else 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def _clamp(v):
    return 0 if v < 0 else (255 if v > 255 else int(v))


def _shade(c, k):
    return tuple(_clamp(x * k) for x in c)


def _mix(a, b, t):
    return tuple(_clamp(a[i] * (1 - t) + b[i] * t) for i in range(3))


def _canvas(w, h, fn, channels=3):
    pix = bytearray(w * h * channels)
    o = 0
    for y in range(h):
        for x in range(w):
            c = fn(x, y)
            pix[o:o + channels] = bytes(c[:channels]) if len(c) >= channels else bytes(c) + b"\xff"
            o += channels
    return png(w, h, pix, channels)


def _noise_table(seed, n=64):
    r = random.Random(seed)
    return [[r.random() for _ in range(n)] for _ in range(n)]


def _vnoise(t, x, y, n=64):
    xi, yi = int(x) % n, int(y) % n
    fx, fy = x - int(x), y - int(y)
    a, b = t[yi][xi], t[yi][(xi + 1) % n]
    c, d = t[(yi + 1) % n][xi], t[(yi + 1) % n][(xi + 1) % n]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


# ---------------------------------------------------------------- floors
def planks(color, size=256, rows=6, seed=1):
    """Covers tex_m metres; planks run along u."""
    base = hex_rgb(color)
    r = random.Random(seed)
    tones = [0.88 + 0.24 * r.random() for _ in range(rows * 3)]
    joints = [r.random() for _ in range(rows)]
    nt = _noise_table(seed)
    ph = size / rows

    def fn(x, y):
        row = int(y / ph)
        u = x / size
        seg = 0 if u < joints[row] else 1
        k = tones[row * 2 + seg]
        grain = 0.06 * math.sin(y * 0.9 + 6 * _vnoise(nt, x / 18.0, y / 3.0)) + 0.05 * _vnoise(nt, x / 4.0, y / 1.5)
        edge = (y % ph) < 1.2 or abs(u - joints[row]) * size < 1.0
        c = _shade(base, k + grain)
        return _shade(c, 0.72) if edge else c
    return _canvas(size, size, fn)


def tiles(color, size=256, grout="#cfc8bd", marble=False, seed=2):
    """Covers exactly one tile; grout drawn on the border."""
    base = hex_rgb(color)
    g = hex_rgb(grout)
    nt = _noise_table(seed)
    gw = max(1.0, size * 0.006)

    def fn(x, y):
        if x < gw or y < gw:
            return g
        n = _vnoise(nt, x / 24.0, y / 24.0)
        c = _shade(base, 0.97 + 0.06 * n)
        if marble:
            v = math.sin((x * 0.6 + y * 0.35) / 9.0 + 7 * _vnoise(nt, x / 40.0, y / 40.0))
            if abs(v) < 0.06:
                c = _shade(c, 0.86)
        return c
    return _canvas(size, size, fn)


def carpet(color, size=128, seed=3):
    base = hex_rgb(color)
    r = random.Random(seed)
    return _canvas(size, size, lambda x, y: _shade(base, 0.92 + 0.16 * r.random()))


# ---------------------------------------------------------------- textiles
SADU = ("#9b2d20", "#1f1a17", "#efe6d8", "#c98a2b")


def _sawtooth(x, y, period, height):
    return (y % height) < height * (1 - abs(((x % period) / period) * 2 - 1))


def sadu(colors=SADU, w=256, h=256):
    """Bands of triangles and diamonds in the spirit of Bedouin Sadu weaving (red / black / white / ochre)."""
    c = [hex_rgb(k) for k in (list(colors) + list(SADU))[:4]]
    bands = [(0, 18, "solid", 1), (18, 40, "tri", 0), (40, 48, "solid", 2), (48, 96, "dia", 1), (96, 104, "solid", 2),
             (104, 126, "tri", 3), (126, 132, "solid", 1)]

    def fn(x, y):
        yy = y % 132
        for a, b, kind, ci in bands:
            if a <= yy < b:
                fg, bg = c[ci], c[(ci + 2) % 4]
                if kind == "solid":
                    return fg
                if kind == "tri":
                    return fg if _sawtooth(x, yy - a, 22, b - a) else bg
                cx = (x % 32) - 16
                cy = (yy - a) - (b - a) / 2
                d = abs(cx) / 16 + abs(cy) / ((b - a) / 2)
                return fg if d < 0.75 else (c[3] if d < 0.95 else bg)
        return c[2]
    return _canvas(w, h, fn)


def rug(style, colors, size=256, seed=4):
    c = [hex_rgb(k) for k in colors]
    while len(c) < 4:
        c.append(_shade(c[-1], 0.7))
    r = random.Random(seed)
    if style == "sadu":
        return sadu(colors)
    if style == "stripes":
        return _canvas(size, size, lambda x, y: c[(y // 32) % len(c)])
    if style == "moroccan":  # cream field, dark diamond lattice lines
        def fn(x, y):
            u, v = (x % 64) - 32, (y % 64) - 32
            return c[1] if abs(abs(u) + abs(v) - 28) < 2.2 else _shade(c[0], 0.96 + 0.06 * r.random())
        return _canvas(size, size, fn)
    if style == "kilim":
        def fn(x, y):
            u, v = (x % 48) - 24, (y % 48) - 24
            d = abs(u) + abs(v)
            return c[1] if d < 10 else (c[2] if d < 16 else (c[3] if d < 19 else c[0]))
        return _canvas(size, size, fn)
    if style == "blocks":  # colour-block patchwork, low pile: a plain field, a fringed block, a striped panel
        base, c1, c2, c3 = c[0], c[1], c[2], c[3]

        def fn(x, y):
            u, v = x / (size - 1), y / (size - 1)
            g = 0.965 + 0.05 * r.random()
            if 0.6 <= u <= 0.94 and 0.04 <= v <= 0.5:
                return _shade(c2 if int((v - 0.04) / 0.0418) % 2 == 0 else c3, g)
            if 0.34 <= u <= 0.96 and 0.62 <= v <= 0.97:
                return _shade(c3, g)
            if 0.06 <= u <= 0.66 and 0.17 <= v <= 0.75:
                if (v < 0.2 or v > 0.72) and int(u * 230) % 3 == 0:  # comb-like woven ends
                    return _shade(base, g)
                return _shade(c1, g * (0.93 if int(u * 190) % 4 == 0 else 1.0))
            return _shade(base, g)
        return _canvas(size, size, fn)
    if style == "persian":
        def fn(x, y):
            e = min(x, y, size - 1 - x, size - 1 - y)
            if e < 10:
                return c[1]
            if e < 26:
                return c[2] if (x + y) % 16 < 8 else c[3]
            if e < 30:
                return c[1]
            u, v = abs(x - size / 2), abs(y - size / 2)
            if u / 70 + v / 100 < 1:
                return c[2] if u / 70 + v / 100 > 0.82 else (c[3] if u / 40 + v / 60 < 1 else c[1])
            return c[0] if (x // 12 + y // 12) % 5 else _shade(c[0], 0.82)
        return _canvas(size, size, fn)
    # plain with a border
    def fn(x, y):
        e = min(x, y, size - 1 - x, size - 1 - y)
        return c[1] if 8 < e < 16 else _shade(c[0], 0.95 + 0.08 * r.random())
    return _canvas(size, size, fn)


def ramp(n=64, power=2.0):
    """Black with alpha falling from 1 at u=0 to 0 at u=1: soft shading where two surfaces meet."""
    pix = bytearray(n * 2 * 4)
    for y in range(2):
        for x in range(n):
            pix[(y * n + x) * 4 + 3] = int(255 * (1 - x / (n - 1)) ** power)
    return png(n, 2, pix, 4)


# ---------------------------------------------------------------- walls
def wallpaper(style, color, color2=None, size=256):
    a = hex_rgb(color)
    b = hex_rgb(color2) if color2 else _shade(a, 0.86)
    if style == "stripes":
        return _canvas(size, size, lambda x, y: b if (x % 64) < 22 else a)
    if style == "grasscloth":
        r = random.Random(5)
        rows = [0.9 + 0.2 * r.random() for _ in range(size)]
        return _canvas(size, size, lambda x, y: _shade(a, rows[y] + 0.04 * math.sin(x * 0.7 + y)))
    if style == "geometric":  # 8-point star lattice (square + square rotated 45 degrees)
        def fn(x, y):
            u, v = (x % 64) - 32, (y % 64) - 32
            sq = max(abs(u), abs(v)) < 13
            dm = abs(u) + abs(v) < 18
            edge = (max(abs(u), abs(v)) < 14.5 and not max(abs(u), abs(v)) < 12) or (16 < abs(u) + abs(v) < 19.5 and not sq)
            return b if edge else (_mix(a, b, 0.25) if (sq or dm) else a)
        return _canvas(size, size, fn)
    if style == "damask":
        def fn(x, y):
            u, v = (x % 64) - 32, (y % 96) - 48
            d = (u / 20.0) ** 2 + (v / 34.0) ** 2
            leaf = abs(math.sin(math.atan2(v, u + 1e-6) * 4)) * 0.35 + 0.65
            return b if 0.55 < d < leaf else a
        return _canvas(size, size, fn)
    return _canvas(8, 8, lambda x, y: a)


def slats(color, gap_color=None, size=256, slat_px=26, gap_px=8):
    a = hex_rgb(color)
    g = hex_rgb(gap_color) if gap_color else _shade(a, 0.35)
    nt = _noise_table(6)
    return _canvas(size, size, lambda x, y: g if (x % (slat_px + gap_px)) >= slat_px
                   else _shade(a, 0.92 + 0.12 * _vnoise(nt, x / 6.0, y / 30.0)))


def stone(color, size=256, seed=7):
    a = hex_rgb(color)
    r = random.Random(seed)
    rows = 6
    tones = [[0.85 + 0.3 * r.random() for _ in range(8)] for _ in range(rows)]
    offs = [r.random() for _ in range(rows)]
    def fn(x, y):
        row = int(y / (size / rows))
        u = x / size * 3 + offs[row]
        if (y % (size / rows)) < 2.5 or (u % 1) * (size / 3) < 2.5:
            return _shade(a, 0.62)
        return _shade(a, tones[row][int(u) % 8])
    return _canvas(size, size, fn)


def mashrabiya(color, size=256):
    """RGBA lattice: wood bars opaque, holes transparent (use alphaMode MASK)."""
    a = hex_rgb(color)
    def fn(x, y):
        u, v = (x % 64) - 32, (y % 64) - 32
        bar = abs(u) < 3 or abs(v) < 3 or abs(abs(u) + abs(v) - 22) < 3 or abs(max(abs(u), abs(v)) - 28) < 2.5
        return (a[0], a[1], a[2], 255) if bar else (0, 0, 0, 0)
    return _canvas(size, size, fn, channels=4)


def abstract_art(colors, seed=8, w=256, h=192):
    """Placeholder canvas: a few large calm shapes from the palette on an off-white ground."""
    r = random.Random(seed)
    cs = [hex_rgb(k) for k in colors] or [(190, 120, 80)]
    ground = (238, 232, 222)
    shapes = []
    for i in range(4):
        kind = r.choice(("circle", "arch", "rect"))
        shapes.append((kind, r.uniform(0.15, 0.85) * w, r.uniform(0.2, 0.8) * h, r.uniform(0.12, 0.3) * w, cs[i % len(cs)]))
    def fn(x, y):
        col = ground
        for kind, cx, cy, s, c in shapes:
            if kind == "circle" and (x - cx) ** 2 + (y - cy) ** 2 < s * s:
                col = c
            elif kind == "rect" and abs(x - cx) < s * 0.7 and abs(y - cy) < s * 1.1:
                col = c
            elif kind == "arch" and abs(x - cx) < s * 0.6 and cy - s * 0.4 < y < cy + s and (y > cy or (x - cx) ** 2 + (y - cy) ** 2 < (s * 0.6) ** 2):
                col = c
        return col
    return _canvas(w, h, fn)
