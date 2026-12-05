"""Detailed forms for the 3D builder (rk_glb): product-type furniture and soft furnishings.

The base library draws each piece from a few boxes and cylinders. The forms here follow real product types
closely enough to recognise the piece that will be bought. Every overall size comes from the item box in
scene.json (for a bought product: the maker's published measurements). The few proportions a product page
does not list (post section, board spacing, drawer height...) were read from product photos; they are
parameters with defaults, documented in references/scene-schema.md ("style" per item type).

Local frame (rk_glb.Place): x across the piece; -x is the right-hand side of the person using it (seated at
the desk, sitting up in bed); y up from the floor; z front-to-back with the front (the side you use) at +z;
origin at the centre of the footprint. A bed's head is at -z, its foot at +z. Every surface goes through
ItemMesh.emit, which maps it to glTF space and sets each triangle's winding from its normals.
"""
import math
import random


# ---------------------------------------------------------------- vectors
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b, k=1.0):
    return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else (0.0, 0.0, 0.0)


def _dist(a, b):
    d = _sub(a, b)
    return math.sqrt(_dot(d, d))


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _lin(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


def _steps(a, b, step):
    return _lin(a, b, max(1, int(math.ceil(abs(b - a) / step))))


def _merge(*lists):
    out = []
    for v in sorted(x for l in lists for x in l):
        if not out or v - out[-1] > 1e-6:
            out.append(v)
    return out


# ---------------------------------------------------------------- surfaces
def grid(m, mk, fn, us, vs, inside=None, wrap_u=False):
    """Parametric surface fn(u, v) -> local (x, y, z), sampled on us x vs.
    Normals come from the tangents; `inside` (a local point, or fn(u, v) -> point) says which side is in.
    UVs are arc lengths in metres, so a photo-scanned set keeps its real size on a curved surface."""
    nu, nv = len(us), len(vs)
    P = [[fn(u, v) for u in us] for v in vs]
    N = []
    for j in range(nv):
        j0, j1 = max(0, j - 1), min(nv - 1, j + 1)
        row = []
        for i in range(nu):
            if wrap_u:
                i0, i1 = (i - 1 if i > 0 else nu - 2), (i + 1 if i < nu - 1 else 1)
            else:
                i0, i1 = max(0, i - 1), min(nu - 1, i + 1)
            row.append(_cross(_sub(P[j][i1], P[j][i0]), _sub(P[j1][i], P[j0][i])))
        N.append(row)
    if inside is not None:
        vote = 0
        for j in range(nv):
            for i in range(nu):
                c = inside(us[i], vs[j]) if callable(inside) else inside
                vote += 1 if _dot(N[j][i], _sub(P[j][i], c)) >= 0 else -1
        if vote < 0:
            N = [[(-n[0], -n[1], -n[2]) for n in row] for row in N]
    verts, norms = [], []
    for j in range(nv):
        for i in range(nu):
            n = _unit(N[j][i])
            k = 1
            while n == (0.0, 0.0, 0.0) and k < nv:  # a pole: borrow the nearest row's normal
                n = _unit(N[min(nv - 1, j + k)][i] if j + k < nv else N[max(0, j - k)][i])
                k += 1
            verts.append(P[j][i])
            norms.append(n)
    U = []
    for j in range(nv):
        acc, row = 0.0, [0.0]
        for i in range(1, nu):
            acc += _dist(P[j][i], P[j][i - 1])
            row.append(acc)
        U.append(row)
    V = [[0.0] * nu for _ in range(nv)]
    for i in range(nu):
        acc = 0.0
        for j in range(1, nv):
            acc += _dist(P[j][i], P[j - 1][i])
            V[j][i] = acc
    uvs = [(U[j][i], V[j][i]) for j in range(nv) for i in range(nu)]
    tris = []
    for j in range(nv - 1):
        for i in range(nu - 1):
            a = j * nu + i
            tris += [(a, a + 1, a + nu + 1), (a, a + nu + 1, a + nu)]
    m.emit(mk, verts, norms, uvs, tris)


def rbox(m, mk, x0, x1, y0, y1, z0, z1, r, band=3, inner=0.0, skip=(), deform=None):
    """Box with its edges rounded to radius r. Each face is a grid whose lines crowd into the rounded band;
    every vertex is pushed onto the rounding (nearest point of the box shrunk by r, plus r towards the vertex),
    which gives exact normals. inner: spacing of extra lines across the flat part, for a deform that bends it.
    deform(p, n) -> p moves vertices (a mattress crown, a seat dish). skip: faces to leave out, e.g. ("-y",)."""
    r = max(1e-4, min(r, (x1 - x0) / 2 - 1e-5, (y1 - y0) / 2 - 1e-5, (z1 - z0) / 2 - 1e-5))
    lo, hi = (x0 + r, y0 + r, z0 + r), (x1 - r, y1 - r, z1 - r)
    lims = ((x0, x1), (y0, y1), (z0, z1))

    def axis(a, b):
        ds = [r * (1 - math.tan(math.pi / 4 * (1 - k / band))) for k in range(band + 1)]
        mid = []
        span = b - a - 2 * r
        if inner > 0 and span > inner:
            n = int(span / inner)
            mid = [a + r + span * t / (n + 1) for t in range(1, n + 1)]
        return _merge([a + d for d in ds], mid, [b - d for d in ds])

    G = (axis(x0, x1), axis(y0, y1), axis(z0, z1))
    verts, norms, uvs, tris = [], [], [], []
    for k in range(3):
        a_, b_ = [q for q in range(3) if q != k]
        for side in (0, 1):
            if ("+" if side else "-") + "xyz"[k] in skip:
                continue
            ga, gb = G[a_], G[b_]
            o = len(verts)
            for vb in gb:
                for va in ga:
                    v = [0.0, 0.0, 0.0]
                    v[k], v[a_], v[b_] = lims[k][side], va, vb
                    q = [min(max(v[c], lo[c]), hi[c]) for c in range(3)]
                    d = _unit(_sub(v, q))
                    p = (q[0] + r * d[0], q[1] + r * d[1], q[2] + r * d[2])
                    if deform:
                        p = deform(p, d)
                    verts.append(p)
                    norms.append(d)
                    uvs.append((va, vb) if k == 1 else ((vb, -va) if k == 0 else (va, -vb)))
            na = len(ga)
            for j in range(len(gb) - 1):
                for i in range(na - 1):
                    a = o + j * na + i
                    tris += [(a, a + 1, a + na + 1), (a, a + na + 1, a + na)]
    m.emit(mk, verts, norms, uvs, tris)


def tube(m, mk, pts, r, seg=10, caps=False):
    """Round tube along a polyline, with a parallel-transported frame so it does not twist."""
    n = len(pts)
    T = [_unit(_sub(pts[min(n - 1, i + 1)], pts[max(0, i - 1)])) for i in range(n)]
    ref = (0.0, 1.0, 0.0) if abs(T[0][1]) < 0.9 else (1.0, 0.0, 0.0)
    Nv = _unit(_cross(T[0], ref))
    frames = []
    for i in range(n):
        Nv = _unit(_sub(Nv, (T[i][0] * _dot(Nv, T[i]), T[i][1] * _dot(Nv, T[i]), T[i][2] * _dot(Nv, T[i]))))
        frames.append((Nv, _cross(T[i], Nv)))
    verts, norms, uvs, tris = [], [], [], []
    s = 0.0
    for i in range(n):
        if i:
            s += _dist(pts[i], pts[i - 1])
        Nv, Bv = frames[i]
        for k in range(seg + 1):
            a = 2 * math.pi * k / seg
            d = _add((Nv[0] * math.cos(a), Nv[1] * math.cos(a), Nv[2] * math.cos(a)), Bv, math.sin(a))
            verts.append(_add(pts[i], d, r))
            norms.append(d)
            uvs.append((a * r, s))
    for i in range(n - 1):
        for k in range(seg):
            a = i * (seg + 1) + k
            tris += [(a, a + 1, a + seg + 2), (a, a + seg + 2, a + seg + 1)]
    if caps:
        for i, sgn in ((0, -1), (n - 1, 1)):
            c = len(verts)
            verts.append(pts[i])
            norms.append(tuple(sgn * x for x in T[i]))
            uvs.append((0, 0))
            for k in range(seg + 1):
                verts.append(verts[i * (seg + 1) + k])
                norms.append(tuple(sgn * x for x in T[i]))
                uvs.append((0, 0))
            tris += [(c, c + 1 + k, c + 2 + k) for k in range(seg)]
    m.emit(mk, verts, norms, uvs, tris)


def lathe(m, mk, prof, o, ax, seg=20, inward=False):
    """Surface of revolution of prof = [(radius, along), ...] about the axis through o along ax.
    Repeat a profile point to keep a crisp edge there. inward: normals face the axis (inside of a shade)."""
    ax = _unit(ax)
    e1 = _unit(_cross(ax, (0.0, 0.0, 1.0) if abs(ax[2]) < 0.9 else (1.0, 0.0, 0.0)))
    e2 = _cross(ax, e1)
    us = _lin(0, 2 * math.pi, seg)

    def at(u, j, extra=0.0):
        r, a = prof[j]
        r += extra
        return (o[0] + ax[0] * a + (e1[0] * math.cos(u) + e2[0] * math.sin(u)) * r,
                o[1] + ax[1] * a + (e1[1] * math.cos(u) + e2[1] * math.sin(u)) * r,
                o[2] + ax[2] * a + (e1[2] * math.cos(u) + e2[2] * math.sin(u)) * r)
    vs = list(range(len(prof)))
    inside = (lambda u, v: at(u, int(v), 1.0)) if inward else (lambda u, v: _add(o, ax, prof[int(v)][1]))
    grid(m, mk, lambda u, v: at(u, int(v)), us, vs, inside=inside, wrap_u=True)


def pillow(m, mk, cx, cy, cz, w, d, t, tilt=0.0, pinch=0.09, seg=16):
    """Filled pillow, w across (x) by d deep (z), t thick: two puffed halves sewn at the edge, the edges drawn
    in and the corners left as 'ears'. cy = height of the seam. tilt (rad) raises the back edge, as when it
    leans on a headboard."""
    ca, sa = math.cos(tilt), math.sin(tilt)

    def place(x, y, z):
        return (cx + x, cy + y * ca - z * sa, cz + y * sa + z * ca)

    def half(h):
        def fn(u, v):
            x = w / 2 * u * (1 - pinch * (1 - v * v))
            z = d / 2 * v * (1 - pinch * (1 - u * u))
            f = max(0.0, (1 - u * u) * (1 - v * v)) ** 0.5
            return place(x, h * f, z)
        return fn
    us = _lin(-1, 1, seg)
    c = place(0, 0, 0)
    grid(m, mk, half(0.62 * t), us, us, inside=c)
    grid(m, mk, half(-0.38 * t), us, us, inside=c)


def fold_fn(seed, l1=(0.2, 0.28), l2=(0.12, 0.16)):
    """Loose cloth folds along an edge: two sines with random wavelengths and phases, in [-1, 1]."""
    r = random.Random(seed)
    a1, a2 = r.uniform(*l1), r.uniform(*l2)
    p1, p2 = r.uniform(0, 6.28), r.uniform(0, 6.28)
    return lambda s: 0.65 * math.sin(2 * math.pi * s / a1 + p1) + 0.35 * math.sin(2 * math.pi * s / a2 + p2)


def drape(m, mk, xh, zh, zf, ytop, drop, R=0.05, th=(0.012, 0.03), under=None, folds=None, famp=0.012,
          clear=None, foot=True, curl_head=0.0, curl_tail=0.0, res=0.035, flare=0.05, seed=1):
    """A soft cover lying on a flat support and falling over its long sides (and its foot end if `foot`).

    Support: |x| <= xh, zh <= z <= zf, top at ytop (+ under(x, z), the thickness of a layer below, if any).
    The cloth bends over the edge on radius R and hangs `drop` below the top, in loose folds that grow
    towards the hem. th = (at the edge, in the middle) is the thickness of the filling: the top is crowned.
    clear = (x_out, z_out, y_rail): keep the hanging cloth outside a frame rail whose outer faces are at
    |x| = x_out and z = z_out and whose top is at y_rail: the cloth bellies out over it, as on a real bed.
    curl_head / curl_tail: radius of a free end rolled down onto what is below (a folded-back edge).
    Returns the layer's top-surface height function (x, z) -> height above ytop, to stack another layer."""
    F = folds or fold_fn(seed)
    a = xh - R
    zi = zf - R if foot else zf
    arc = math.pi * R / 2
    hang = arc + max(0.0, drop - R)
    under = under or (lambda x, z: 0.0)

    def own(x, z):
        dx = xh - abs(x)
        dz = min(z - zh, zf - z)
        return th[0] + (th[1] - th[0]) * _smooth(min(dx, dz) / 0.14) + 0.003 * math.sin(7.1 * x + 1.3) * math.sin(4.3 * z + 0.4)

    def surf(x, z):
        return under(x, z) + own(x, z)

    def P(s, t):
        tt, curl = t, None
        if t < zh:
            tt, curl = zh, ("h", zh - t)
        elif not foot and t > zf:
            tt, curl = zf, ("t", t - zf)
        ex = max(0.0, abs(s) - a)
        ez = max(0.0, tt - zi) if foot else 0.0
        cx = max(-a, min(a, s))
        cz = min(tt, zi) if foot else tt
        e = math.hypot(ex, ez)
        y0 = ytop + surf(cx, cz)
        if e < 1e-9:
            x, y, z = s, y0, tt
        else:
            dx, dz = math.copysign(ex / e, s), ez / e
            tang = tt if ex >= ez else s
            if e <= arc:
                ph = e / R
                o, yd = R * math.sin(ph), R * (1 - math.cos(ph))
            else:
                rest = (e - arc) * (1 + 0.035 * math.sin(tang * 9.0 + 1.0))  # hem not quite level
                o, yd = R + flare * rest, R + rest
            o += _smooth((e - arc * 0.5) / max(0.05, drop * 0.6)) * famp * F(tang)
            x, y, z = cx + dx * o, y0 - yd, cz + dz * o
            if clear:
                xo, zo, yr = clear
                wgt = _smooth((yr + 0.05 - y) / 0.05)
                if wgt > 0 and ex > 0 and abs(x) < xo + 0.008:
                    x = math.copysign(abs(x) + (xo + 0.008 - abs(x)) * wgt, x)
                if wgt > 0 and ez > 0 and zo is not None and z < zo + 0.008:
                    z += (zo + 0.008 - z) * wgt
        if curl:
            kind, L = curl
            rc = curl_head if kind == "h" else curl_tail
            ph = min(math.pi / 2, L / max(rc, 1e-4))
            z += (-1 if kind == "h" else 1) * rc * math.sin(ph)
            y -= rc * (1 - math.cos(ph))
        return (x, max(y, 0.004), z)

    sl = _merge(_steps(-a - hang, -a, res / 1.6), _steps(-a, a, res), _steps(a, a + hang, res / 1.6))
    tl = _steps(zh, zi, res)
    if curl_head > 0:
        tl = _merge(_steps(zh - math.pi * curl_head / 2, zh, curl_head / 2.5), tl)
    if foot:
        tl = _merge(tl, _steps(zi, zi + hang, res / 1.6))
    elif curl_tail > 0:
        tl = _merge(tl, _steps(zf, zf + math.pi * curl_tail / 2, curl_tail / 2.5))
    grid(m, mk, P, sl, tl,
         inside=lambda s, t: (max(-a, min(a, s)), ytop - 0.4, max(zh, min(zi, t))))
    return surf


# ---------------------------------------------------------------- beds
def bedding(m, b, it, mx, mz0, mz1, yb, mt, clear, lift=0.0):
    """Mattress in a fitted sheet, a duvet with its top turned back, a throw at the foot, pillows.
    mx: half width of the mattress; mz0 (head) .. mz1 (foot): its length; yb: its underside; mt: thickness.
    clear: the frame rail the hanging cloth must pass outside of (see drape)."""
    duvet_c = it.get("color") or "#f1ede6"
    sheet_c = it.get("sheet_color") or "#%02x%02x%02x" % tuple(
        int(a + (b_ - a) * 0.6) for a, b_ in zip(_rgb(duvet_c), (250, 249, 246)))
    sheet = b.mat(sheet_c, "fabric", surface="cotton")
    duvet = b.mat(duvet_c, "fabric", surface="cotton")
    throw = b.mat(it.get("color3") or "#b9a48a", "fabric", surface="linen")
    top = yb + mt
    L = mz1 - mz0
    zc = (mz0 + mz1) / 2

    def crown(p, n):
        if p[1] < top - 0.025:
            return p
        k = max(0.0, 1 - (p[0] / mx) ** 4) * max(0.0, 1 - ((p[2] - zc) / (L / 2)) ** 4)
        return (p[0], p[1] + 0.007 * k, p[2])
    rbox(m, sheet, -mx, mx, yb, top, mz0, mz1, 0.035, inner=0.22, skip=("-y",), deform=crown)
    seed = sum(map(ord, it.get("id", "bed")))
    F = fold_fn(seed)
    zh = mz0 + 0.56 + lift
    gap = 0.022
    xo, zo, yr = clear
    s1 = drape(m, duvet, mx + gap, zh, mz1 + gap, top, drop=0.27, R=0.05, th=(0.014, 0.034), folds=F,
               clear=clear, foot=True, curl_head=0.028, res=0.04, seed=seed)
    # the top of the duvet turned back over itself
    drape(m, duvet, mx + gap + 0.016, zh - 0.012, zh + 0.25, top, drop=0.22, R=0.066, th=(0.007, 0.012), under=s1,
          folds=F, clear=(xo + 0.016, None, yr), foot=False, curl_head=0.024, curl_tail=0.01, res=0.05, seed=seed)
    # a throw folded across the foot
    drape(m, throw, mx + gap + 0.014, mz1 - 0.48, mz1 + gap + 0.014, top, drop=0.2, R=0.064, th=(0.005, 0.008),
          under=s1, folds=F, clear=(xo + 0.014, zo + 0.014 if zo is not None else None, yr), foot=True,
          curl_head=0.012, res=0.05, seed=seed)
    n = 1 if mx * 2 < 1.25 else 2
    pw = min(0.7, (2 * mx - 0.1) / n - 0.04)
    for k in range(n):
        x = -mx + 0.05 + (k + 0.5) * (2 * mx - 0.1) / n
        # tilted about its centre: lift it so the front edge still rests on the mattress
        pillow(m, sheet, x, top + 0.012 + 0.38 * 0.15 + 0.225 * math.sin(0.2), mz0 + 0.05 + 0.225, pw, 0.45, 0.15, tilt=0.2)


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def bed_post_slat(m, b, it):
    """Solid-wood bed on four square posts: slatted headboard, low footboard, side rails, slatted base.
    Sizes (IKEA TARVA 90x200 page): length ld 2.09, width lw 0.98, headboard h 0.92, footboard 0.32,
    20 cm free under the rails. From the photos: 5.5 cm posts, three 6 cm slats under an 8 cm top board."""
    lw, ld, h = it["lw"], it["ld"], it["h"]
    wood = b.mat(it.get("color2") or "#e9e4da", it.get("material", "wood"), surface=it.get("surface", "pine_pale"))
    base = b.mat("#e3d2b4", "wood", surface=None)
    p = it.get("post", 0.055)
    fh = it.get("foot_h", 0.32)
    ry0 = it.get("under", 0.20)
    rt = 0.022
    zH, zF = -ld / 2, ld / 2
    for sx in (-1, 1):
        x0, x1 = (sx * lw / 2, sx * (lw / 2 - p))
        m.box(wood, min(x0, x1), max(x0, x1), 0, h, zH, zH + p, rot=True)
        m.box(wood, min(x0, x1), max(x0, x1), 0, fh, zF - p, zF, rot=True)
        xr0, xr1 = sx * lw / 2, sx * (lw / 2 - rt)
        m.box(wood, min(xr0, xr1), max(xr0, xr1), ry0, fh, zH + p, zF - p)
        # ledge inside the rail carrying the slatted base
        xl0, xl1 = sx * (lw / 2 - rt), sx * (lw / 2 - rt - 0.02)
        m.box(base, min(xl0, xl1), max(xl0, xl1), ry0 + 0.02, ry0 + 0.045, zH + p, zF - p)
    xi = lw / 2 - p
    m.box(wood, -xi, xi, ry0, fh, zF - rt, zF)
    zc0, zc1 = zH + (p - rt) / 2, zH + (p + rt) / 2
    m.box(wood, -xi, xi, ry0, fh, zc0, zc1)
    tb = it.get("top_board", 0.08)
    m.box(wood, -xi, xi, h - tb - 0.005, h - 0.005, zc0, zc1)
    mt = it.get("mattress_h", 0.18)
    yb = ry0 + 0.05
    sw, n = it.get("slat_h", 0.06), it.get("slats", 3)
    lo, hi = yb + mt + 0.05, h - tb - 0.005
    g = (hi - lo - n * sw) / n
    for k in range(n):
        y = lo + k * (sw + g)
        m.box(wood, -xi, xi, y, y + sw, zc0, zc1)
    # slatted base (sold separately, e.g. LURÖY): 17 slats across, seen from low viewpoints
    inner = lw / 2 - rt - 0.02
    L = (zF - p) - (zH + p)
    for k in range(17):
        z = zH + p + (k + 0.5) * L / 17
        m.box(base, -inner, inner, yb - 0.008, yb, z - 0.03, z + 0.03)
    mx = it.get("mattress_w", lw - 2 * (rt + 0.018)) / 2
    ml = it.get("mattress_l", ld - 2 * p + 0.02)
    bedding(m, b, it, mx, -ml / 2, ml / 2, yb, mt, (lw / 2, zF, fh))


def bed_box(m, b, it):
    """Upholstered bed (the default): base on short legs, panel headboard, mattress on top."""
    lw, ld, h = it["lw"], it["ld"], it["h"]
    frame = b.mat(it.get("color2") or "#8a7560", it.get("material", "fabric"))
    base_h = 0.3
    m.box(frame, -lw / 2, lw / 2, 0.06, base_h, -ld / 2 + 0.08, ld / 2)
    m.box(frame, -lw / 2, lw / 2, 0, max(h, 0.9), -ld / 2, -ld / 2 + 0.08)
    bedding(m, b, it, lw / 2 - 0.03, -ld / 2 + 0.09, ld / 2 - 0.02, base_h, it.get("mattress_h", 0.22),
            (lw / 2, ld / 2, base_h))


# ---------------------------------------------------------------- desks, storage
def desk_panel_loop(m, b, it):
    """Compact desk on one full-depth panel leg and one loop leg of steel, drawer under the top, cable outlet
    (IKEA MICKE 73x50: w 0.73, d 0.50, h 0.75, 63 cm free under the drawer; 3 cm top, 2.5 cm panel from photos).
    loop: "right" (default, as photographed) or "left", seen by the person seated at it."""
    lw, ld, h = it["lw"], it["ld"], it["h"]
    white = b.mat(it["color"], it.get("material", "plastic"), surface=None)
    steel = b.mat(it.get("color2") or it["color"], "plastic", surface=None)
    dark = b.mat("#3a3835", "plastic", surface=None)
    sg = -1 if it.get("loop", "right") == "right" else 1  # loop leg on this side of x
    tt, ap, pt = 0.03, h - it.get("free_under", 0.63), 0.025
    rbox(m, white, -lw / 2, lw / 2, h - tt, h, -ld / 2, ld / 2, 0.003, band=1)
    px0, px1 = (-sg * lw / 2, -sg * (lw / 2 - pt))
    m.box(white, min(px0, px1), max(px0, px1), 0, h - tt, -ld / 2, ld / 2)
    ax0, ax1 = (sg * lw / 2, -sg * (lw / 2 - pt))
    xa0, xa1 = min(ax0, ax1), max(ax0, ax1)
    m.box(white, xa0, xa1, h - ap, h - tt, -ld / 2 + 0.02, ld / 2)
    # drawer front, framed by a 2 mm shadow gap; a fixed strip at the loop end (from the photos)
    fx0, fx1 = (xa0 + 0.06, xa1 - 0.004) if sg < 0 else (xa0 + 0.004, xa1 - 0.06)
    m.box(dark, fx0 - 0.002, fx1 + 0.002, h - ap + 0.004, h - tt - 0.002, ld / 2 - 0.001, ld / 2 + 0.001)
    m.box(white, fx0, fx1, h - ap + 0.006, h - tt - 0.004, ld / 2 - 0.0005, ld / 2 + 0.003)
    # loop leg: a rounded rectangle of tube under the drawer housing
    x = sg * (lw / 2 - 0.016)
    zf, zb, rc, yt = ld / 2 - 0.02, -ld / 2 + 0.02, 0.05, h - ap
    path = [(x, yt, zf), (x, rc + 0.012, zf)]
    path += [(x, rc + 0.012 - rc * math.sin(a), zf - rc + rc * math.cos(a)) for a in _lin(0, math.pi / 2, 5)[1:]]
    path += [(x, 0.012, zb + rc)]
    path += [(x, rc + 0.012 - rc * math.cos(a), zb + rc - rc * math.sin(a)) for a in _lin(0, math.pi / 2, 5)[1:]]
    path += [(x, yt, zb)]
    tube(m, steel, path, 0.012, seg=10)
    # cable outlet at the back corner above the loop
    cx, cz = sg * (lw / 2 - 0.075), -ld / 2 + 0.075
    m.cyl(b.mat("#e4e2dd", "plastic", surface=None), cx, cz, h, h + 0.0015, 0.03, None, 20)
    m.cyl(dark, cx, cz, h + 0.0015, h + 0.0017, 0.021, None, 20)


def wardrobe_sliding(m, b, it):
    """Wardrobe with two sliding doors over two drawers (IKEA ANKARUDDEN 98x60x190: w, d, h from the page;
    drawer zone 36 cm, plinth 4 cm, bar handles at 1.0-1.15 m near the outer edges, from the photos)."""
    lw, ld, h = it["lw"], it["ld"], it["h"]
    body = b.mat(it["color"], it.get("material", "wood"))
    grip = b.mat(it.get("color2") or it["color"], it.get("material", "wood"))
    dark = b.mat("#2a241f", "wood", surface=None)
    t, pl, dz = 0.018, 0.04, it.get("drawers_h", 0.36)
    zF = ld / 2
    m.box(body, -lw / 2, -lw / 2 + t, 0, h, -ld / 2, zF, rot=True)
    m.box(body, lw / 2 - t, lw / 2, 0, h, -ld / 2, zF, rot=True)
    m.box(body, -lw / 2 + t, lw / 2 - t, h - t, h, -ld / 2, zF)
    m.box(body, -lw / 2 + t, lw / 2 - t, 0, h - t, -ld / 2, -ld / 2 + 0.008)  # back panel
    m.box(body, -lw / 2 + t, lw / 2 - t, 0, pl, zF - 0.046, zF - 0.03)
    m.box(dark, -lw / 2 + t, lw / 2 - t, pl, h - t, zF - 0.075, zF - 0.07)
    m.box(body, -lw / 2 + t, lw / 2 - t, dz, dz + t, -ld / 2 + 0.02, zF)
    g = 0.003
    for x0, x1 in ((-lw / 2 + t + g, -g / 2), (g / 2, lw / 2 - t - g)):
        m.box(body, x0, x1, pl + g, dz - g, zF - 0.018, zF)
        c = (x0 + x1) / 2
        m.box(dark, c - 0.06, c + 0.06, dz - g - 0.024, dz - g + 0.0005, zF - 0.012, zF + 0.0006)
    ov = 0.03
    dw = (lw - 2 * t + ov) / 2
    y0, y1 = dz + t + 0.004, h - t - 0.004
    xl0, xr1 = -lw / 2 + t, lw / 2 - t
    m.box(body, xl0, xl0 + dw, y0, y1, zF - 0.04, zF - 0.022, rot=True)   # front door
    m.box(body, xr1 - dw, xr1, y0, y1, zF - 0.062, zF - 0.044, rot=True)  # back door
    hy0, hy1 = it.get("handle_y", (1.0, 1.15))
    m.box(grip, xl0 + 0.03, xl0 + 0.042, hy0, hy1, zF - 0.022, zF - 0.008, rot=True)
    m.box(grip, xr1 - 0.042, xr1 - 0.03, hy0, hy1, zF - 0.044, zF - 0.03, rot=True)


# ---------------------------------------------------------------- seating, lamps
def chair_office(m, b, it):
    """Swivel work chair: mesh back in a frame, padded seat, gas column, five-star base on castors
    (IKEA FLINTAN: 71 cm across the base, seat 46 wide, seat height 45-58, top of back 56 cm above the seat)."""
    seat = b.mat(it["color"], it.get("material", "fabric"))
    frame = b.mat(it.get("color2") or "#1c1c1c", "plastic", surface=None)
    mesh = b.mat(it.get("color3") or "#151515", "fabric", alpha=0.72, double=True, surface=None)
    wheel = b.mat("#3b3b3b", "plastic", surface=None)
    gas = b.mat("#2c2c2c", "metal")
    sh = it.get("seat_h", 0.48)
    R = it.get("base_r", 0.305)
    sw, sd = it.get("seat_w", 0.46), it.get("seat_d", 0.46)
    m.cyl(frame, 0, 0, 0.075, 0.115, 0.042, 0.038, 16)
    for k in range(5):
        a = math.pi / 2 + 2 * math.pi * k / 5
        ca, sa = math.cos(a), math.sin(a)
        tube(m, frame, [(0.03 * ca, 0.1, 0.03 * sa), (0.55 * R * ca, 0.098, 0.55 * R * sa), (R * ca, 0.078, R * sa)], 0.016, 8, caps=True)
        m.cyl(frame, R * ca, R * sa, 0.05, 0.078, 0.009, None, 8)
        c = (R * ca + 0.012 * ca, 0.027, R * sa + 0.012 * sa)
        axd = (-sa * 0.014, 0.0, ca * 0.014)
        tube(m, wheel, [_sub(c, axd), c, _add(c, axd)], 0.026, 12, caps=True)
    m.cyl(gas, 0, 0, 0.11, sh - 0.08, 0.023, None, 14)
    m.cyl(frame, 0, 0, 0.11, 0.25, 0.03, 0.027, 14)
    rbox(m, frame, -0.09, 0.09, sh - 0.095, sh - 0.06, -0.1, 0.1, 0.01, band=2)
    rbox(m, frame, -sw / 2 + 0.01, sw / 2 - 0.01, sh - 0.075, sh - 0.055, -sd / 2 + 0.01, sd / 2 - 0.01, 0.008, band=2)

    def dish(p, n):
        y = p[1]
        if n[1] > 0.3:
            y -= 0.008 * max(0.0, 1 - (2 * p[0] / sw) ** 2) * max(0.0, 1 - (2 * p[2] / sd) ** 2)
        if p[2] > sd / 2 - 0.08:  # waterfall front edge
            y -= 0.012 * ((p[2] - (sd / 2 - 0.08)) / 0.08) ** 2
        return (p[0], y, p[2])
    rbox(m, seat, -sw / 2, sw / 2, sh - 0.06, sh, -sd / 2, sd / 2, 0.028, inner=0.08, deform=dish)
    # back: superellipse outline, wider at the top, curved round the sitter, leaning back
    yb0, yb1 = sh + 0.13, sh + it.get("back_h", 0.56)
    zb0 = -sd / 2 - 0.035
    hh = (yb1 - yb0) / 2
    ycen = (yb0 + yb1) / 2

    def bz(x, y):
        return zb0 - (y - yb0) * 0.13 + 0.035 * (x / 0.22) ** 2

    def outline(th, shrink=0.0):
        c, s = math.cos(th), math.sin(th)
        y = ycen + (hh - shrink) * math.copysign(abs(s) ** 0.4, s)
        hw = 0.2 + 0.025 * (y - yb0) / (yb1 - yb0) - shrink
        x = hw * math.copysign(abs(c) ** 0.4, c)
        return (x, y, bz(x, y))
    ths = _lin(0, 2 * math.pi, 48)
    tube(m, frame, [outline(th) for th in ths], 0.011, 8)

    def panel(th, rho):
        x, y, _ = outline(th, 0.004)
        x, y = x * rho, ycen + (y - ycen) * rho
        return (x, y, bz(x, y))
    grid(m, mesh, panel, ths, _lin(0, 1, 5), inside=(0, ycen, zb0 + 0.3), wrap_u=True)
    tube(m, frame, [(0, sh - 0.07, -0.08), (0, sh - 0.07, -sd / 2 - 0.02), (0, sh - 0.02, zb0 - 0.012),
                    (0, yb0 + 0.03, bz(0, yb0 + 0.03) - 0.012)], 0.016, 8)


def lamp_task(m, b, it):
    """Work lamp: weighted round base, tube stem bending forward, dome shade (IKEA SKURUP: height 0.40,
    base 17 cm, shade 16 cm, from the page; stem and shade angle from the photos)."""
    blk = b.mat(it.get("color") or "#222222", "plastic", surface=None)
    inner = b.mat(it.get("color3") or "#f4efe4", "plastic", surface=None)
    bulb = b.mat("#fff4e0", "glass", emissive="#ffcf8a", strength=2.5)
    H = it["h"]
    rb = min(0.085, min(it["lw"], it["ld"]) / 2)
    lathe(m, blk, [(0.0, 0.0), (rb, 0.0), (rb, 0.0), (rb, 0.013), (rb - 0.004, 0.02), (0.035, 0.026), (0.0, 0.027)],
          (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), seg=24)
    zs = -0.035
    ra = 0.07
    ya = H - 0.035 - ra
    cz = zs + ra
    path = [(0.0, 0.02, zs), (0.0, ya, zs)]
    path += [(0.0, ya + ra * math.sin(p), cz - ra * math.cos(p)) for p in _lin(0, math.pi * 0.72, 10)[1:]]
    tube(m, blk, path, 0.0075, 10)
    E = path[-1]
    m.sphere(blk, E[0], E[1], E[2], 0.012, seg=10, rings=6)
    ax = _unit((0.0, -0.78, 0.62))
    o = _add(E, ax, 0.005)
    rs = 0.08
    prof = [(0.016, 0.0)] + [(rs * math.sin(th) ** 0.9, 0.095 * (1 - math.cos(th))) for th in _lin(0.25, math.pi / 2, 8)]
    lathe(m, blk, prof + [(rs, 0.1), (rs + 0.003, 0.101)], o, ax, seg=24)
    lathe(m, inner, [(r - 0.002, a + 0.001) for r, a in prof] + [(rs - 0.002, 0.1)], o, ax, seg=24, inward=True)
    c = _add(o, ax, 0.05)
    m.sphere(bulb, c[0], c[1], c[2], 0.024, seg=12, rings=8)


# ---------------------------------------------------------------- textiles, shelves
def curtain_pleats(m, mk, spans, y_top, y_bot, z_mid, depth=0.05, wave=0.11, seed=3):
    """Curtain panels as continuous pleats: deep folds in a stacked (open) panel, softer when drawn."""
    r = random.Random(seed)
    for a, c in spans:
        n = max(2, int(round((c - a) / wave)))
        ph = r.uniform(0, 6.28)
        w1 = r.uniform(0, 6.28)

        def fn(u, v, a=a, c=c, n=n, ph=ph, w1=w1):
            x = a + (c - a) * u
            amp = depth / 2 * (0.85 + 0.3 * v)
            z = z_mid + amp * math.sin(2 * math.pi * n * u + ph)
            y = y_top - (y_top - y_bot) * v - 0.006 * (v ** 6) * (1 + math.sin(13 * u + w1))
            return (x, y, z)
        grid(m, mk, fn, _lin(0, 1, n * 8), _lin(0, 1, 12), inside=lambda u, v: ((a + c) / 2, (y_top + y_bot) / 2, z_mid - 1.0))


def shelf_decor(m, b, it, top):
    """A styled wall shelf: a run of books, a small plant, a vase (seeded by the item id, so it is stable)."""
    lw, ld = it["lw"], it["ld"]
    r = random.Random(it["id"])
    cols = it.get("decor_colors") or ("#8c3b2e", "#d9c8a9", "#2f4a5a", "#6b7a4f", "#c9a46a", "#efe6d8", "#5a4a42")
    x = -lw / 2 + 0.05
    zb = -ld / 2 + 0.02
    for _ in range(r.randint(6, 8)):
        bw, bh, bd = r.uniform(0.018, 0.034), r.uniform(0.17, 0.235), r.uniform(0.13, 0.17)
        m.box(b.mat(r.choice(cols), "fabric", surface=None), x, x + bw, top, top + bh, zb, zb + bd)
        x += bw + 0.002
    hx = x + 0.1
    for k, hb in enumerate((0.03, 0.025)):  # two books lying flat
        y = top + sum((0.03, 0.025)[:k])
        m.box(b.mat(r.choice(cols), "fabric", surface=None), hx - 0.1 + 0.01 * k, hx + 0.1 - 0.01 * k, y, y + hb,
              zb + 0.01, zb + 0.16)
    pot = b.mat(it.get("color3") or "#c9b8a2", "ceramic")
    leaf = b.mat("#5d7448", "fabric", surface=None)
    px = min(lw / 2 - 0.12, hx + 0.22)
    lathe(m, pot, [(0.0, 0.0), (0.04, 0.0), (0.04, 0.0), (0.05, 0.09), (0.05, 0.09), (0.0, 0.09)],
          (px, top, 0.0), (0.0, 1.0, 0.0), seg=16)
    for k in range(6):
        a = 2 * math.pi * k / 6 + r.uniform(-0.3, 0.3)
        rr = r.uniform(0.035, 0.05)
        m.sphere(leaf, px + 0.035 * math.cos(a), top + 0.12 + r.uniform(0, 0.05), 0.035 * math.sin(a), rr, sy=1.3, seg=8, rings=6)
    vx = lw / 2 - 0.05
    vase = [(0.0, 0.0), (0.03, 0.0), (0.03, 0.0), (0.045, 0.05), (0.04, 0.11), (0.018, 0.16), (0.022, 0.19), (0.0, 0.19)]
    lathe(m, b.mat(it.get("color2") or "#efe6d8", "ceramic"), vase, (vx, top, 0.0), (0.0, 1.0, 0.0), seg=16)


# ---------------------------------------------------------------- fixtures
def split_ac(m, b, it):
    """Indoor head of a wall split air-conditioner: rounded body, front-panel seam, air outlet under the
    front edge, small display. Drawn inside the item's box (y0 .. y0 + h, depth ld from the wall)."""
    lw, ld, h, y0 = it["lw"], it["ld"], it["h"], it["y0"]
    body = b.mat(it["color"], "plastic", surface=None)
    dark = b.mat("#2e2e2e", "plastic", surface=None)
    rbox(m, body, -lw / 2, lw / 2, y0, y0 + h, -ld / 2, ld / 2, min(0.04, h / 3), band=3)
    m.box(dark, -lw / 2 + 0.05, lw / 2 - 0.05, y0 - 0.0015, y0 + 0.002, -ld / 2 + 0.07, ld / 2 - 0.03)
    m.box(dark, -lw / 2 + 0.045, lw / 2 - 0.045, y0 + 0.075, y0 + 0.077, ld / 2 - 0.001, ld / 2 + 0.0008)
    m.box(dark, lw / 2 - 0.17, lw / 2 - 0.11, y0 + 0.1, y0 + 0.118, ld / 2 - 0.001, ld / 2 + 0.0009)
