"""Measure a room from photos or a floor-plan image.

grid  : copy of the photo with a labelled pixel grid (to read coordinates of corners).
zoom  : enlarged crops around given pixels with a 10-px grid (to refine a corner to ~2 px).
measure: plane homography (or plain scale) from a known reference -> real distances with an uncertainty
         estimated by jittering every clicked pixel (Monte Carlo).

grid/zoom need Pillow (pip install pillow). measure is pure stdlib.
All pixel coordinates refer to the photo AFTER its EXIF rotation (what grid/zoom show).
"""
import json
import math
import random


# ---------------------------------------------------------------- images (Pillow)
def _pil():
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageOps  # noqa: F401
        return Image, ImageDraw, ImageFont, ImageOps
    except ImportError:
        raise SystemExit("grid/zoom need Pillow: python3 -m pip install pillow")


def _font(size):
    _, _, ImageFont, _ = _pil()
    for name in ("DejaVuSans.ttf", "Arial.ttf", "arial.ttf", "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def open_upright(path):
    Image, _, _, ImageOps = _pil()
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    return im.convert("RGB")


def grid(path, out, step=None, max_side=1600):
    Image, ImageDraw, _, _ = _pil()
    im = open_upright(path)
    W, H = im.size
    if step is None:
        raw = max(W, H) / 12.0
        step = min((s for s in (10, 20, 25, 50, 100, 200, 250, 500) if s >= raw), default=500)
    k = min(1.0, max_side / float(max(W, H)))
    sw, sh = int(W * k), int(H * k)
    m = 46
    canvas = Image.new("RGB", (sw + 2 * m, sh + 2 * m), (255, 255, 255))
    canvas.paste(im.resize((sw, sh), Image.LANCZOS), (m, m))
    d = ImageDraw.Draw(canvas, "RGBA")
    f = _font(13)
    for x in range(0, W + 1, step):
        X = m + x * k
        major = (x // step) % 2 == 0
        d.line([(X, m), (X, m + sh)], fill=(255, 0, 80, 150 if major else 80), width=1)
        if major:
            d.text((X - 12, 4), str(x), fill=(200, 0, 60), font=f)
            d.text((X - 12, m + sh + 26), str(x), fill=(200, 0, 60), font=f)
    for y in range(0, H + 1, step):
        Y = m + y * k
        major = (y // step) % 2 == 0
        d.line([(m, Y), (m + sw, Y)], fill=(0, 120, 255, 150 if major else 80), width=1)
        if major:
            d.text((2, Y - 7), str(y), fill=(0, 90, 200), font=f)
            d.text((m + sw + 3, Y - 7), str(y), fill=(0, 90, 200), font=f)
    canvas.save(out, quality=90)
    return {"out": out, "image_size": [W, H], "step_px": step, "display_scale": round(k, 4), "margin_px": m,
            "read": "take coordinates from the grid labels, never from where a point sits in this picture "
                    "(white margin and possible downscale); then confirm every point with `zoom`"}


def zoom(path, out, points, r=60, panel=420):
    """points: list of (x, y) or (name, x, y). One contact sheet, up to 3 panels per row."""
    Image, ImageDraw, _, _ = _pil()
    im = open_upright(path)
    W, H = im.size
    f = _font(12)
    pts = [(p if len(p) == 3 else (f"p{i + 1}", p[0], p[1])) for i, p in enumerate(points)]
    cols = min(3, len(pts))
    rows = (len(pts) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (panel + 10) + 10, rows * (panel + 34) + 10), (255, 255, 255))
    for n, (name, cx, cy) in enumerate(pts):
        x0, y0 = int(round(cx - r)), int(round(cy - r))
        crop = Image.new("RGB", (2 * r, 2 * r), (40, 40, 40))
        src = im.crop((max(0, x0), max(0, y0), min(W, x0 + 2 * r), min(H, y0 + 2 * r)))
        crop.paste(src, (max(0, -x0), max(0, -y0)))
        k = panel / (2.0 * r)
        big = crop.resize((panel, panel), Image.NEAREST)
        d = ImageDraw.Draw(big, "RGBA")
        g0x = (x0 // 10 + 1) * 10
        for gx in range(g0x, x0 + 2 * r, 10):
            X = (gx - x0) * k
            d.line([(X, 0), (X, panel)], fill=(255, 0, 80, 140 if gx % 50 == 0 else 60))
            if gx % 20 == 0:
                d.text((X + 2, 2), str(gx), fill=(255, 255, 0), font=f)
        g0y = (y0 // 10 + 1) * 10
        for gy in range(g0y, y0 + 2 * r, 10):
            Y = (gy - y0) * k
            d.line([(0, Y), (panel, Y)], fill=(0, 140, 255, 140 if gy % 50 == 0 else 60))
            if gy % 20 == 0:
                d.text((2, Y + 1), str(gy), fill=(0, 255, 255), font=f)
        C = (cx - x0) * k
        d.line([(C - 12, (cy - y0) * k), (C + 12, (cy - y0) * k)], fill=(0, 255, 0, 255), width=2)
        d.line([(C, (cy - y0) * k - 12), (C, (cy - y0) * k + 12)], fill=(0, 255, 0, 255), width=2)
        ox = 10 + (n % cols) * (panel + 10)
        oy = 10 + (n // cols) * (panel + 34)
        sheet.paste(big, (ox, oy + 22))
        ImageDraw.Draw(sheet).text((ox, oy + 4), f"{name}  centre=({cx:.0f},{cy:.0f})  window={2 * r}px", fill=(0, 0, 0), font=f)
    sheet.save(out, quality=92)
    return {"out": out, "panels": len(pts), "radius_px": r}


# ---------------------------------------------------------------- linear algebra
def _solve(A, b):
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            raise ValueError("degenerate reference: points are collinear or repeated")
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            if f:
                for k in range(c, n + 1):
                    M[r][k] -= f * M[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (M[r][n] - sum(M[r][k] * x[k] for k in range(r + 1, n))) / M[r][r]
    return x


def _normaliser(pts):
    mx = sum(p[0] for p in pts) / len(pts)
    my = sum(p[1] for p in pts) / len(pts)
    md = sum(math.hypot(p[0] - mx, p[1] - my) for p in pts) / len(pts) or 1.0
    s = math.sqrt(2) / md
    return mx, my, s


def homography(src, dst):
    """3x3 H mapping src (image px) -> dst (plane metres). >= 4 non-collinear pairs, least squares."""
    if len(src) < 4 or len(src) != len(dst):
        raise ValueError("homography needs >= 4 point pairs")
    ax, ay, as_ = _normaliser(src)
    bx, by, bs = _normaliser(dst)
    S = [((x - ax) * as_, (y - ay) * as_) for x, y in src]
    T = [((u - bx) * bs, (v - by) * bs) for u, v in dst]
    rows, rhs = [], []
    for (x, y), (u, v) in zip(S, T):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); rhs.append(u)
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y]); rhs.append(v)
    AtA = [[sum(r[i] * r[j] for r in rows) for j in range(8)] for i in range(8)]
    Atb = [sum(r[i] * rhs[k] for k, r in enumerate(rows)) for i in range(8)]
    h = _solve(AtA, Atb) + [1.0]
    Hn = [h[0:3], h[3:6], h[6:9]]
    # undo normalisation: H = Tb^-1 * Hn * Ta
    Ta = [[as_, 0, -as_ * ax], [0, as_, -as_ * ay], [0, 0, 1]]
    Tbi = [[1 / bs, 0, bx], [0, 1 / bs, by], [0, 0, 1]]
    return _mm(Tbi, _mm(Hn, Ta))


def _mm(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def apply_h(H, p):
    x, y = p
    w = H[2][0] * x + H[2][1] * y + H[2][2]
    if abs(w) < 1e-12:
        raise ValueError("point maps to infinity (on the horizon line of this plane)")
    return ((H[0][0] * x + H[0][1] * y + H[0][2]) / w, (H[1][0] * x + H[1][1] * y + H[1][2]) / w)


# ---------------------------------------------------------------- measure
def _reference_pairs(ref):
    t = ref.get("type")
    px = [tuple(map(float, p)) for p in ref.get("px", [])]
    if t == "rect":
        if len(px) != 4 or len(ref.get("size", [])) != 2:
            raise ValueError("reference rect needs px [BL, BR, TR, TL] and size [width, height]")
        w, h = map(float, ref["size"])
        return px, [(0, 0), (w, 0), (w, h), (0, h)]
    if t == "points":
        m = [tuple(map(float, p)) for p in ref.get("m", [])]
        if len(px) < 4 or len(px) != len(m):
            raise ValueError("reference points needs >= 4 px with matching m (plane metres)")
        return px, m
    if t == "segment":
        if len(px) != 2 or not ref.get("length"):
            raise ValueError("reference segment needs 2 px and length")
        return px, None
    raise ValueError("reference.type must be rect | points | segment")


def _mapper(ref, ref_px):
    src, dst = _reference_pairs(dict(ref, px=ref_px))
    if dst is None:  # uniform scale (frontal photo or floor plan)
        (x0, y0), (x1, y1) = src
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1:
            raise ValueError("segment reference has zero length")
        k = float(ref["length"]) / L
        return lambda p: (p[0] * k, -p[1] * k)
    H = homography(src, dst)
    return lambda p: apply_h(H, p)


def measure(spec, samples=400, seed=7):
    ref = spec["reference"]
    pts = {k: tuple(map(float, v)) for k, v in (spec.get("points") or {}).items()}
    pairs = spec.get("distances") or []
    err = float(spec.get("pixel_error", 3))
    sigma = err / 2.0
    ref_px = [tuple(map(float, p)) for p in ref["px"]]
    f0 = _mapper(ref, ref_px)
    plane = {k: f0(p) for k, p in pts.items()}

    def dists(f):
        out = []
        for pr in pairs:
            a, b = pr[0], pr[1]
            if a not in pts or b not in pts:
                raise ValueError(f"distance {a}-{b}: unknown point name")
            ua, va = f(pts[a]); ub, vb = f(pts[b])
            out.append(math.hypot(ua - ub, va - vb))
        return out

    base = dists(f0)
    rnd = random.Random(seed)
    acc = [[] for _ in pairs]
    fails = 0
    for _ in range(samples):
        rp = [(x + rnd.gauss(0, sigma), y + rnd.gauss(0, sigma)) for x, y in ref_px]
        jp = {k: (x + rnd.gauss(0, sigma), y + rnd.gauss(0, sigma)) for k, (x, y) in pts.items()}
        try:
            f = _mapper(ref, rp)
            for i, pr in enumerate(pairs):
                ua, va = f(jp[pr[0]]); ub, vb = f(jp[pr[1]])
                acc[i].append(math.hypot(ua - ub, va - vb))
        except ValueError:
            fails += 1
    res = []
    for i, pr in enumerate(pairs):
        vals = sorted(acc[i])
        lo = vals[int(0.025 * len(vals))] if vals else float("nan")
        hi = vals[int(0.975 * len(vals)) - 1] if vals else float("nan")
        pm = max(base[i] - lo, hi - base[i])
        res.append({"from": pr[0], "to": pr[1], "label": pr[2] if len(pr) > 2 else f"{pr[0]}-{pr[1]}",
                    "m": round(base[i], 3), "plus_minus_m": round(pm, 3), "range95_m": [round(lo, 3), round(hi, 3)]})
    warnings = []
    if ref.get("type") == "segment":
        warnings.append("segment reference = uniform scale: valid only for a floor plan or a photo taken square to the wall")
    # extrapolation: points far outside the reference
    rx = [p[0] for p in ref_px]; ry = [p[1] for p in ref_px]
    span = max(max(rx) - min(rx), max(ry) - min(ry), 1.0)
    cx, cy = sum(rx) / len(rx), sum(ry) / len(ry)
    far = [k for k, (x, y) in pts.items() if math.hypot(x - cx, y - cy) > 2.5 * span]
    if far:
        warnings.append(f"points far outside the reference ({', '.join(far)}): error grows with distance - use a bigger reference or a tape measure")
    for r in res:
        if r["m"] > 0 and r["plus_minus_m"] / r["m"] > 0.05:
            warnings.append(f"{r['label']}: uncertainty {r['plus_minus_m'] * 100:.0f} cm (> 5%) - confirm with a tape")
    return {
        "plane": spec.get("plane", ""),
        "reference": {"type": ref.get("type"), "note": ref.get("note", "")},
        "pixel_error": err,
        "points_m": {k: [round(u, 3), round(v, 3)] for k, (u, v) in plane.items()},
        "distances": res,
        "warnings": warnings,
        "failed_samples": fails,
    }


def format_measure(r):
    lines = [f"# plane: {r['plane']}  reference: {r['reference']['type']} {r['reference']['note']}  (pixel error {r['pixel_error']} px)"]
    for d in r["distances"]:
        lines.append(f"{d['label']:<28} {d['m']:.3f} m  +/- {d['plus_minus_m'] * 100:.1f} cm  (95%: {d['range95_m'][0]:.3f}..{d['range95_m'][1]:.3f})")
    for w in r["warnings"]:
        lines.append(f"WARN {w}")
    return "\n".join(lines)


def load_spec(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
