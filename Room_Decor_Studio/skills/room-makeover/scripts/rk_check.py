"""Layout audit: measures geometry instead of trusting the picture.

Method (raster at 5 cm, clearance field, widest-bottleneck routes from the main door, door-swing discs) adapted
from gitkvash/home-design-toolkit tools/clash-audit (MIT). Numeric rules: see references/layout-rules.md
(sources cited there; several taken from pepuscz/planhaus scripts/rules/clearances.yaml, MIT).
Severity: ERROR = must fix, WARN = judge it, INFO = note.
"""
import heapq
import math

from rk_scene import FACING_VEC, SEATS, SOFT, normalize_item, normalize_scene

CELL = 0.05
BODY_LOW, BODY_HIGH = 0.05, 1.2   # an item is a walking obstacle if it occupies this height band
SURFACE = {"wall-panel"}          # finishes, never overlap faults

LUX_TARGET = {"majlis": (150, 300), "living": (100, 200), "bedroom": (50, 150), "dining": (150, 300),
              "office": (300, 500), "kids": (150, 300), "hall": (100, 150), "other": (100, 200)}
SEAT_PER_M = {"sofa": 0.6, "majlis-seat": 0.65, "floor-cushion": 0.7, "bench": 0.5}


def _f(sev, rule, msg, **kw):
    d = {"severity": sev, "rule": rule, "msg": msg}
    d.update(kw)
    return d


def free_distance(n, item, side, exclude=(), max_d=5.0):
    """Free distance from one side of `item` (a facing letter: which edge) to the nearest wall/obstacle box."""
    W, D = n["room"]["size"]["w"], n["room"]["size"]["d"]
    x0, z0, x1, z1 = item["x0"], item["z0"], item["x1"], item["z1"]
    if side == "N":
        best, lat, edge = D - z1, (x0, x1), z1
    elif side == "S":
        best, lat, edge = z0, (x0, x1), z0
    elif side == "E":
        best, lat, edge = W - x1, (z0, z1), x1
    else:
        best, lat, edge = x0, (z0, z1), x0
    for o in n["items"]:
        if o is item or o["id"] in exclude or o["type"] in SOFT or o["type"] in SURFACE:
            continue
        if not (o["y0"] < BODY_HIGH and o["y1"] > BODY_LOW):
            continue
        if side in ("N", "S"):
            ov = min(lat[1], o["x1"]) - max(lat[0], o["x0"])
            g = o["z0"] - edge if side == "N" else edge - o["z1"]
        else:
            ov = min(lat[1], o["z1"]) - max(lat[0], o["z0"])
            g = o["x0"] - edge if side == "E" else edge - o["x1"]
        if ov > 0.02 and g > -0.02:
            best = min(best, max(0.0, g))
    return min(best, max_d)


def _left_right(facing):
    return {"N": ("W", "E"), "S": ("E", "W"), "E": ("N", "S"), "W": ("S", "N")}[facing]


OPP = {"N": "S", "S": "N", "E": "W", "W": "E"}


def audit(scene):
    n = normalize_scene(scene)
    room = n["room"]
    W, D, C = room["size"]["w"], room["size"]["d"], n["ceiling"]
    items = n["items"]
    fixtures = [normalize_item(room, dict(fx, type=fx.get("type", "box"))) for fx in room.get("fixtures", []) or []]
    F = []
    nx, nz = int(math.ceil(W / CELL)), int(math.ceil(D / CELL))
    idx = lambda i, j: j * nx + i

    # ---- out of room
    for it in items:
        over = max(-it["x0"], -it["z0"], it["x1"] - W, it["z1"] - D)
        if over > 0.02:
            F.append(_f("ERROR", "OUT-01", f"{it['id']} pokes {over * 100:.0f} cm through a wall", item=it["id"]))

    # ---- overlaps (3D)
    solid = [i for i in items if i["type"] not in SOFT and i["type"] not in SURFACE] + fixtures
    for a in range(len(solid)):
        for b in range(a + 1, len(solid)):
            A, B = solid[a], solid[b]
            if A.get("nestIn") == B["id"] or B.get("nestIn") == A["id"]:
                continue
            ox = min(A["x1"], B["x1"]) - max(A["x0"], B["x0"])
            oz = min(A["z1"], B["z1"]) - max(A["z0"], B["z0"])
            oy = min(A["y1"], B["y1"]) - max(A["y0"], B["y0"])
            if ox > 0.02 and oz > 0.02 and oy > 0.02:
                F.append(_f("ERROR", "OVL-01", f"{A['id']} and {B['id']} interpenetrate ({ox * 100:.0f}x{oz * 100:.0f}x{oy * 100:.0f} cm)",
                            items=[A["id"], B["id"]]))

    # ---- obstacle raster
    blocked = bytearray(nx * nz)
    owner = [None] * (nx * nz)
    for it in solid:
        if it["type"] in SOFT or not (it["y0"] < BODY_HIGH and it["y1"] > BODY_LOW):
            continue
        for j in range(max(0, int(it["z0"] / CELL)), min(nz, int(math.ceil(it["z1"] / CELL - 1e-9)))):
            for i in range(max(0, int(it["x0"] / CELL)), min(nx, int(math.ceil(it["x1"] / CELL - 1e-9)))):
                blocked[idx(i, j)] = 1
                owner[idx(i, j)] = it["id"]

    # ---- doors: doorway blocked, swing discs
    doors = room.get("doors", []) or []
    for d in doors:
        L = d["width"]
        a = d["pos"] - L / 2
        probe = {"x0": 0, "z0": 0, "x1": 0, "z1": 0}
        if d["wall"] in ("S", "N"):
            probe.update(x0=a, x1=a + L, z0=0 if d["wall"] == "S" else D - 0.1, z1=0.1 if d["wall"] == "S" else D)
        else:
            probe.update(z0=a, z1=a + L, x0=0 if d["wall"] == "W" else W - 0.1, x1=0.1 if d["wall"] == "W" else W)
        for it in solid:
            if it["y0"] < d.get("height", 2.1) and min(probe["x1"], it["x1"]) - max(probe["x0"], it["x0"]) > 0.02 \
                    and min(probe["z1"], it["z1"]) - max(probe["z0"], it["z0"]) > 0.02:
                F.append(_f("ERROR", "DOOR-02", f"{it['id']} stands in doorway {d['id']}", item=it["id"]))
        if d.get("kind", "swing") != "swing" or d.get("opens", "in") == "out":
            continue
        along = a + (L if d.get("hinge", "start") == "end" else 0)
        sgn = -1 if d.get("hinge", "start") == "end" else 1
        if d["wall"] == "S":
            hx, hz, ux, uz, vx, vz = along, 0, sgn, 0, 0, 1
        elif d["wall"] == "N":
            hx, hz, ux, uz, vx, vz = along, D, sgn, 0, 0, -1
        elif d["wall"] == "W":
            hx, hz, ux, uz, vx, vz = 0, along, 0, sgn, 1, 0
        else:
            hx, hz, ux, uz, vx, vz = W, along, 0, sgn, -1, 0
        hit, rugs = [], []
        for it in items + fixtures:
            if it["y0"] >= d.get("height", 2.1) or it["type"] in SURFACE or it["type"] == "curtain":
                continue
            inside = False
            step = 0.025
            xs = int(max(1, (it["x1"] - it["x0"]) / step)) + 1
            zs = int(max(1, (it["z1"] - it["z0"]) / step)) + 1
            for p in range(xs):
                for q in range(zs):
                    px = it["x0"] + (it["x1"] - it["x0"]) * p / max(1, xs - 1) - hx
                    pz = it["z0"] + (it["z1"] - it["z0"]) * q / max(1, zs - 1) - hz
                    u, v = px * ux + pz * uz, px * vx + pz * vz
                    if u >= -0.01 and v >= 0.005 and math.hypot(u, v) <= L - 0.01:
                        inside = True
                        break
                if inside:
                    break
            if inside:
                (rugs if it["type"] == "rug" else hit).append(it["id"])
        if hit:
            F.append(_f("ERROR", "DOOR-01", f"door {d['id']} swing hits: {', '.join(hit)}", items=hit))
        for r in rugs:
            it = next(i for i in items if i["id"] == r)
            if it["h"] >= 0.012:
                F.append(_f("WARN", "RUG-02", f"rug {r} lies in the swing of {d['id']}: check the door clears a {it['h'] * 100:.1f} cm pile", item=r))

    # ---- clearance field (two-pass chamfer distance, cells)
    INF = 1e9
    dist = [0.0 if blocked[k] else INF for k in range(nx * nz)]
    for j in range(nz):  # wall distance seeds
        for i in range(nx):
            k = idx(i, j)
            if not blocked[k]:
                dist[k] = min(dist[k], i + 0.5, j + 0.5, nx - i - 0.5, nz - j - 0.5)
    r2 = math.sqrt(2)
    for j in range(nz):
        for i in range(nx):
            k = idx(i, j)
            if dist[k] == 0:
                continue
            best = dist[k]
            if i > 0: best = min(best, dist[k - 1] + 1)
            if j > 0:
                best = min(best, dist[k - nx] + 1)
                if i > 0: best = min(best, dist[k - nx - 1] + r2)
                if i < nx - 1: best = min(best, dist[k - nx + 1] + r2)
            dist[k] = best
    for j in range(nz - 1, -1, -1):
        for i in range(nx - 1, -1, -1):
            k = idx(i, j)
            if dist[k] == 0:
                continue
            best = dist[k]
            if i < nx - 1: best = min(best, dist[k + 1] + 1)
            if j < nz - 1:
                best = min(best, dist[k + nx] + 1)
                if i < nx - 1: best = min(best, dist[k + nx + 1] + r2)
                if i > 0: best = min(best, dist[k + nx - 1] + r2)
            dist[k] = best
    width_at = [max(0.0, (dist[k] - 0.5)) * CELL * 2 if not blocked[k] else 0.0 for k in range(nx * nz)]

    def cell(x, z):
        return min(nx - 1, max(0, int(x / CELL))), min(nz - 1, max(0, int(z / CELL)))

    # ---- routes from the main door
    routes = []
    main = next((d for d in doors if d.get("main")), doors[0] if doors else None)
    if main:
        mid = main["pos"]
        inset = 0.4
        sx = mid if main["wall"] in ("S", "N") else (inset if main["wall"] == "W" else W - inset)
        sz = mid if main["wall"] in ("W", "E") else (inset if main["wall"] == "S" else D - inset)
        si, sj = cell(sx, sz)
        src = idx(si, sj)
        if blocked[src]:
            F.append(_f("ERROR", "CIRC-00", f"the floor just inside main door {main['id']} is occupied by {owner[src]}"))
        else:
            best = [-1.0] * (nx * nz)
            cap = main["width"]
            best[src] = cap
            heap = [(-cap, src)]
            while heap:
                w, k = heapq.heappop(heap)
                w = -w
                if w < best[k]:
                    continue
                i, j = k % nx, k // nx
                for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    a, b = i + di, j + dj
                    if 0 <= a < nx and 0 <= b < nz:
                        m = idx(a, b)
                        if blocked[m]:
                            continue
                        nw = min(w, width_at[m])
                        if nw > best[m]:
                            best[m] = nw
                            heapq.heappush(heap, (-nw, m))

            def reach(name, x, z, kind, strip=None):
                """Width of the best route to a point - or, with `strip` (a list of points), to the best point of a
                strip you can approach anywhere along (the front of a seat, the side of a bed). Measuring at one
                point next to the furniture would cap the width at twice that gap, whatever the room is like."""
                pts = strip or [(x, z)]
                cells = [idx(*cell(px, pz)) for px, pz in pts if 0 < px < W and 0 < pz < D]
                free = [k for k in cells if not blocked[k]]
                if not free:
                    k = cells[0] if cells else idx(*cell(x, z))
                    F.append(_f("WARN", "CIRC-03", f"target '{name}' point is occupied by {owner[k]}"))
                    return
                k = max(free, key=lambda c: best[c])
                wcm = round(best[k] * 100) if best[k] >= 0 else -1
                routes.append({"target": name, "kind": kind, "cm": wcm})
                if wcm < 0:
                    F.append(_f("ERROR", "CIRC-01", f"'{name}' cannot be reached from {main['id']}"))
                elif wcm < 50:
                    F.append(_f("ERROR", "CIRC-01", f"route to '{name}' is {wcm} cm (< 50: you squeeze sideways)"))
                elif wcm < 75:
                    F.append(_f("WARN", "CIRC-02", f"route to '{name}' is {wcm} cm (75-90 recommended)"))

            for t in room.get("targets", []) or []:
                reach(t["name"], t["x"], t["z"], "target")
            for w in room.get("windows", []) or []:
                if w.get("operable", True):
                    # the window is reached anywhere along its width, 45 cm out from the wall
                    o, hw = 0.45, w.get("width", 1.0) / 2
                    n_pts = max(1, int(round(hw * 2 / 0.1)))
                    along = [w["pos"] - hw + 0.05 + a * (2 * hw - 0.1) / max(1, n_pts - 1) for a in range(n_pts)]
                    if w["wall"] in ("S", "N"):
                        pts = [(t, o if w["wall"] == "S" else D - o) for t in along]
                    else:
                        pts = [(o if w["wall"] == "W" else W - o, t) for t in along]
                    keys = [idx(*cell(px, pz)) for px, pz in pts if 0 < px < W and 0 < pz < D]
                    if keys and all(blocked[k] for k in keys):
                        under = [it for it in items if it["id"] in {owner[k] for k in keys}]
                        low = min(under, key=lambda it: it.get("h", 1.0)) if under else None
                        if low is not None and low.get("h", 1.0) + 0.05 <= w.get("sill", 0.9):
                            # a desk, low seat or bench under the window (majlis seating, window seat): you reach across it
                            F.append(_f("INFO", "CIRC-03", f"window {w['id']} is reached across {low['id']} ({low.get('h')} m high, "
                                                           f"under the {w.get('sill', 0.9)} m sill) - keep handles and curtain cords within reach"))
                            continue
                    reach(f"window {w['id']}", 0, 0, "window", strip=pts)
            def front_strip(it, dirx, dirz, half_len, depth_max):
                """Points in a strip beside one face of `it`: up to depth_max out, along its whole length."""
                lx, lz = -dirz, dirx
                out = []
                n_len = max(1, int(half_len * 2 / 0.1))
                for a in range(n_len + 1):
                    t = -half_len + 0.05 + a * (2 * half_len - 0.1) / max(1, n_len)
                    for dd in (0.1, 0.2, 0.3, 0.45):
                        if dd > depth_max:
                            break
                        out.append((it["cx"] + dirx * dd + lx * t, it["cz"] + dirz * dd + lz * t))
                return out

            for it in items:
                if it["type"] in SEATS and it["mount"] == "floor":
                    fx, fz = FACING_VEC[it["facing"]]
                    half_d = it["ld"] / 2
                    strip = [(px + fx * half_d, pz + fz * half_d) for px, pz in front_strip(it, fx, fz, it["lw"] / 2, 0.45)]
                    if any(0 < px < W and 0 < pz < D and not blocked[idx(*cell(px, pz))] for px, pz in strip):
                        reach(f"front of {it['id']}", 0, 0, "seat", strip=strip)
                    elif it["type"] != "chair":
                        F.append(_f("WARN", "CIRC-03", f"no free floor in front of {it['id']}"))
                if it["type"] == "bed":
                    # a nightstand at the head does not close the side of the bed: you get in further down
                    stands = tuple(o["id"] for o in items if o["type"] in ("nightstand", "side-table"))
                    for side in _left_right(it["facing"]):
                        g = free_distance(n, it, side, exclude=stands)
                        if g > 0.15:
                            sx2, sz2 = FACING_VEC[side]
                            half_w = it["lw"] / 2
                            strip = [(px + sx2 * half_w, pz + sz2 * half_w)
                                     for px, pz in front_strip(it, sx2, sz2, it["ld"] / 2, min(g - 0.05, 0.45))]
                            reach(f"{side} side of {it['id']}", 0, 0, "bed", strip=strip)
            if not routes:
                reach("far corner", W - 0.4 if main["wall"] != "E" else 0.4, D - 0.4 if main["wall"] != "N" else 0.4, "corner")

    # ---- pair and item rules
    for it in items:
        t = it["type"]
        if t in ("sofa", "armchair", "majlis-seat", "floor-cushion") and it["mount"] == "floor":
            f = it["facing"]
            best_t, best_g = None, 9
            for o in items:
                if o["type"] not in ("coffee-table", "side-table") or o is it:
                    continue
                if f in ("N", "S"):
                    ov = min(it["x1"], o["x1"]) - max(it["x0"], o["x0"]); lw = o["x1"] - o["x0"]
                    g = o["z0"] - it["z1"] if f == "N" else it["z0"] - o["z1"]
                else:
                    ov = min(it["z1"], o["z1"]) - max(it["z0"], o["z0"]); lw = o["z1"] - o["z0"]
                    g = o["x0"] - it["x1"] if f == "E" else it["x0"] - o["x1"]
                if ov >= min(0.3, 0.5 * lw) and -0.02 <= g < best_g:
                    best_t, best_g = o, g
            if best_t is not None and best_g < 1.2:
                gc = round(best_g * 100)
                if gc < 25:
                    F.append(_f("ERROR", "SEAT-01", f"{it['id']} to {best_t['id']}: {gc} cm (no knee room; 35-46 ideal)"))
                elif gc < 30:
                    F.append(_f("WARN", "SEAT-01", f"{it['id']} to {best_t['id']}: {gc} cm (35-46 ideal)"))
                elif gc > 50 and t in ("sofa", "armchair") and best_t["type"] == "coffee-table":
                    F.append(_f("WARN", "SEAT-01", f"{it['id']} to {best_t['id']}: {gc} cm (out of reach above 50)"))
        if t == "bed":
            for side in _left_right(it["facing"]):
                g = free_distance(n, it, side)
                if 0.15 < g < 0.45:
                    F.append(_f("ERROR", "BED-01", f"{it['id']} {side} side strip {g * 100:.0f} cm (min 60)"))
                elif 0.15 < g < 0.6:
                    F.append(_f("WARN", "BED-01", f"{it['id']} {side} side strip {g * 100:.0f} cm (60-75 recommended)"))
            g = free_distance(n, it, it["facing"])
            if 0.15 < g < 0.6:
                F.append(_f("WARN", "BED-02", f"{it['id']} foot strip {g * 100:.0f} cm (60-90 if it is a passage)"))
        if t == "dining-table":
            chairs = [o["id"] for o in items if o["type"] in ("chair", "bench")]
            for side in ("N", "S", "E", "W"):
                g = free_distance(n, it, side, exclude=chairs)
                if g < 0.75:
                    F.append(_f("WARN" if g >= 0.6 else "ERROR", "DIN-01",
                                f"{it['id']} {side} edge has {g * 100:.0f} cm to the next obstacle (75 min, 90 to walk behind a chair)"))
        if t == "tv":
            diag = it.get("diagonal_in") or math.hypot(it["lw"], it["h"]) / 0.0254 * 0.96
            tf = FACING_VEC[it["facing"]]
            for s in items:
                if s["type"] not in ("sofa", "armchair", "majlis-seat", "floor-cushion"):
                    continue
                vx, vz = s["cx"] - it["cx"], s["cz"] - it["cz"]
                dd = math.hypot(vx, vz)
                if dd < 0.1:
                    continue
                sf = FACING_VEC[s["facing"]]
                if (vx * tf[0] + vz * tf[1]) / dd > 0.7 and -(vx * sf[0] + vz * sf[1]) / dd > 0.7:
                    ratio = dd / (diag * 0.0254)
                    sev = "ERROR" if ratio < 1.0 else ("WARN" if ratio < 1.2 or ratio > 2.5 else None)
                    if sev:
                        F.append(_f(sev, "TV-01", f"{s['id']} sits {dd:.2f} m from {it['id']} (~{diag:.0f}\"): ratio {ratio:.1f}, 1.2-2.5 ideal"))
                    eye = 0.75 if s["type"] in ("majlis-seat", "floor-cushion") else 1.05
                    centre = it["y0"] + it["h"] / 2
                    if centre - eye > 0.35:
                        F.append(_f("WARN", "TV-02", f"{it['id']} centre {centre:.2f} m is {centre - eye:.2f} m above seated eyes on {s['id']} (neck strain)"))
        if t == "wall-art":
            below = None
            for o in items:
                if o["mount"] != "floor" or o is it or o["type"] in SOFT or o["y1"] > it["y0"] + 0.01:
                    continue
                if it["facing"] in ("N", "S"):
                    ov = min(it["x1"], o["x1"]) - max(it["x0"], o["x0"])
                    near = (o["z0"] < 0.35) if it["facing"] == "N" else (o["z1"] > D - 0.35)
                else:
                    ov = min(it["z1"], o["z1"]) - max(it["z0"], o["z0"])
                    near = (o["x0"] < 0.35) if it["facing"] == "E" else (o["x1"] > W - 0.35)
                if near and ov > 0.3 * it["lw"] and (below is None or o["lw"] > below["lw"]):
                    below = o
            if below is not None:
                gap = it["y0"] - below["y1"]
                ratio = it["lw"] / max(0.01, below["lw"])
                if gap < 0.1 or gap > 0.45:
                    F.append(_f("WARN", "ART-01", f"{it['id']} bottom is {gap * 100:.0f} cm above {below['id']} (15-30 cm reads as one group)"))
                if ratio < 0.4 or ratio > 0.9:
                    F.append(_f("WARN", "ART-02", f"{it['id']} is {ratio:.0%} of {below['id']}'s width (50-75% balances)"))
            else:
                c = it["y0"] + it["h"] / 2
                if not 1.35 <= c <= 1.7:
                    F.append(_f("WARN", "ART-03", f"{it['id']} centre {c:.2f} m (1.45-1.60 m standing eye level)"))
        if t == "rug":
            gaps = [it["x0"], it["z0"], W - it["x1"], D - it["z1"]]
            if min(gaps) < 0.12 and not it.get("wall_to_wall"):
                F.append(_f("WARN", "RUG-01", f"{it['id']} is {min(gaps) * 100:.0f} cm from a wall (leave 20-45 cm of floor)"))

    # ---- windows blocked by tall items
    for w in room.get("windows", []) or []:
        a, b = w["pos"] - w["width"] / 2, w["pos"] + w["width"] / 2
        sill = w.get("sill", 0.9)
        for it in items:
            if it["type"] in SOFT or it["type"] in SURFACE or it["y1"] <= sill + 0.05 or it["y0"] >= w.get("head", 2.2):
                continue
            if w["wall"] in ("S", "N"):
                ov = min(b, it["x1"]) - max(a, it["x0"])
                near = it["z0"] < 0.35 if w["wall"] == "S" else it["z1"] > D - 0.35
            else:
                ov = min(b, it["z1"]) - max(a, it["z0"])
                near = it["x0"] < 0.35 if w["wall"] == "W" else it["x1"] > W - 0.35
            if near and ov > 0.3 * w["width"]:
                F.append(_f("WARN", "WIN-01", f"{it['id']} stands in front of window {w['id']} above the sill (blocks light/opening)"))

    # ---- wall-mounted items over openings (cladding over glass, art across a door ...)
    ops = [(o, 0.0, o.get("height", 2.1)) for o in room.get("doors", []) or []] + \
          [(o, o.get("sill", 0.9), o.get("head", 2.2)) for o in room.get("windows", []) or []]
    for it in items:
        if it["mount"] != "wall" or it["type"] == "curtain":
            continue
        for o, y0, y1 in ops:
            if o["wall"] != it.get("wall"):
                continue
            a, b = o["pos"] - o["width"] / 2, o["pos"] + o["width"] / 2
            ia, ib = (it["x0"], it["x1"]) if o["wall"] in ("S", "N") else (it["z0"], it["z1"])
            ov = min(b, ib) - max(a, ia)
            vy = min(y1, it["y1"]) - max(y0, it["y0"])
            if ov > 0.02 and vy > 0.02:
                F.append(_f("ERROR", "WALL-01", f"{it['id']} covers {o['id']} by {ov * 100:.0f} x {vy * 100:.0f} cm on wall {o['wall']} (move it along the wall or resize)"))

    # ---- lighting
    area = W * D
    lights = n["lights"]
    use = room.get("use", "other")
    if not lights:
        F.append(_f("WARN", "LUX-01", "no lights in the scene: add ambient, task and accent layers"))
    else:
        lm = sum(l.get("lumens", 0) for l in lights)
        lux = lm * 0.45 * 0.8 / area if area else 0
        lo, hi = LUX_TARGET.get(use, LUX_TARGET["other"])
        if lm and not lo * 0.8 <= lux <= hi * 1.3:
            F.append(_f("WARN", "LUX-01", f"~{lux:.0f} lux average from {lm} lm ({use}: {lo}-{hi} lux)"))
        ks = [l["kelvin"] for l in lights if l.get("kelvin")]
        if ks and max(ks) - min(ks) > 500:
            F.append(_f("WARN", "LUX-02", f"mixed colour temperatures {min(ks)}-{max(ks)} K in one room"))
        for l in lights:
            if l.get("type") not in ("pendant", "chandelier"):
                continue
            y = l.get("y", C)
            over = next((o for o in items if o["type"] in ("dining-table", "coffee-table", "desk", "side-table")
                         and o["x0"] <= l["x"] <= o["x1"] and o["z0"] <= l["z"] <= o["z1"]), None)
            if over is not None and over["type"] in ("dining-table", "desk"):
                g = y - over["y1"]
                if not 0.6 <= g <= 0.9:
                    F.append(_f("WARN", "LUX-03", f"{l['id']} hangs {g * 100:.0f} cm above {over['id']} (65-85 cm)"))
            elif y < 2.0:
                F.append(_f("ERROR" if y < 1.9 else "WARN", "LUX-04", f"{l['id']} bottom at {y:.2f} m over walking floor (keep >= 2.0-2.1 m)"))

    # ---- capacity
    cap = 0
    for it in items:
        if it["type"] in SEATS:
            cap += it.get("seats") or (max(1, int(it["lw"] / SEAT_PER_M[it["type"]])) if it["type"] in SEAT_PER_M else 1)
    want = room.get("capacity")
    if want and cap < want:
        F.append(_f("WARN", "CAP-01", f"seats for {cap}, brief asks for {want}"))

    free = sum(1 for k in range(nx * nz) if not blocked[k])
    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    F.sort(key=lambda x: order[x["severity"]])
    return {"room": room["id"], "size": [W, D, C], "clear_floor_m2": round(free * CELL * CELL, 2),
            "seats": cap, "routes": routes, "findings": F,
            "errors": sum(1 for x in F if x["severity"] == "ERROR"),
            "warnings": sum(1 for x in F if x["severity"] == "WARN")}


def format_audit(r):
    W, D, C = r["size"]
    lines = [f"# {r['room']}  {W} x {D} m, ceiling {C} m | clear floor {r['clear_floor_m2']} m2 | seats {r['seats']}"
             f" | {r['errors']} errors, {r['warnings']} warnings"]
    for t in r["routes"]:
        mark = "ok " if t["cm"] >= 75 else ("NARROW" if t["cm"] >= 50 else "BLOCKED")
        lines.append(f"route {mark:<7} {t['target']}: {t['cm']} cm")
    for f in r["findings"]:
        lines.append(f"{f['severity']:<5} {f['rule']:<8} {f['msg']}")
    if not r["findings"]:
        lines.append("no findings")
    return "\n".join(lines)
