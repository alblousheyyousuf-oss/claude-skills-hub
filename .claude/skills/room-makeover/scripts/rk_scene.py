"""Scene and design files: load, normalize, validate. Pure stdlib.

scene.json is the single source of truth for one room (see references/scene-schema.md).
Coordinates: metres; x runs west->east, z runs south->north, y up; origin at the room's
south-west inner corner. Walls: S (z=0), N (z=d), W (x=0), E (x=w). An opening's `pos` is
its centre measured along the wall from the wall's west (S/N) or south (W/E) end.
"""
import json
import math
import os

WALLS = ("S", "N", "W", "E")
FACING_VEC = {"N": (0.0, 1.0), "S": (0.0, -1.0), "E": (1.0, 0.0), "W": (-1.0, 0.0)}
AWAY_FROM_WALL = {"S": "N", "N": "S", "W": "E", "E": "W"}

# type -> (category, default w, d, h, default colour). Sizes are typical, in metres, front edge = w.
TYPES = {
    "sofa": ("seat", 2.2, 0.9, 0.85, "#b9ad9b"),
    "armchair": ("seat", 0.85, 0.85, 0.85, "#a89276"),
    "majlis-seat": ("seat", 3.0, 0.8, 0.75, "#c8b89a"),
    "floor-cushion": ("seat", 1.8, 0.7, 0.45, "#b08d6a"),
    "chair": ("seat", 0.5, 0.55, 0.9, "#8b6b4a"),
    "bench": ("seat", 1.4, 0.4, 0.45, "#8b6b4a"),
    "ottoman": ("seat", 0.6, 0.6, 0.42, "#9c8a73"),
    "pouf": ("seat", 0.5, 0.5, 0.4, "#c4a484"),
    "coffee-table": ("table", 1.2, 0.6, 0.4, "#6e5440"),
    "side-table": ("table", 0.5, 0.5, 0.55, "#6e5440"),
    "dining-table": ("table", 1.8, 0.9, 0.75, "#6e5440"),
    "console": ("table", 1.2, 0.35, 0.8, "#6e5440"),
    "desk": ("table", 1.2, 0.6, 0.75, "#6e5440"),
    "nightstand": ("table", 0.5, 0.4, 0.55, "#6e5440"),
    "tv-unit": ("storage", 1.8, 0.45, 0.5, "#5b4636"),
    "sideboard": ("storage", 1.8, 0.45, 0.8, "#5b4636"),
    "bookshelf": ("storage", 1.0, 0.35, 2.0, "#5b4636"),
    "cabinet": ("storage", 1.0, 0.5, 1.2, "#5b4636"),
    "wardrobe": ("storage", 2.0, 0.6, 2.2, "#d8d2c8"),
    "bed": ("bed", 1.8, 2.1, 1.0, "#e9e4da"),
    "rug": ("floor", 2.4, 1.7, 0.015, "#b48a64"),
    "plant": ("decor", 0.5, 0.5, 1.4, "#5f7f4f"),
    "decor-object": ("decor", 0.25, 0.25, 0.35, "#c9a46a"),
    "lantern": ("decor", 0.35, 0.35, 0.6, "#b08d57"),
    "screen": ("decor", 1.6, 0.05, 1.9, "#7a5c40"),
    "floor-lamp": ("lamp", 0.4, 0.4, 1.6, "#2f2a26"),
    "table-lamp": ("lamp", 0.3, 0.3, 0.55, "#d9c7a8"),
    "tv": ("electronics", 1.45, 0.06, 0.84, "#111111"),
    "speaker": ("electronics", 0.25, 0.25, 1.0, "#222222"),
    "wall-art": ("wall", 1.0, 0.04, 0.7, "#c27c4e"),
    "mirror": ("wall", 0.8, 0.03, 1.2, "#cfd8dc"),
    "wall-shelf": ("wall", 1.2, 0.25, 0.04, "#6e5440"),
    "wall-panel": ("wall", 2.0, 0.03, 2.4, "#8a6a4d"),
    "curtain": ("textile", 2.0, 0.12, 2.6, "#e8e0d2"),
    "box": ("generic", 0.5, 0.5, 0.5, "#999999"),
}
SEATS = {t for t, v in TYPES.items() if v[0] == "seat"}
TABLES = {t for t, v in TYPES.items() if v[0] == "table"}
SOFT = {"rug", "curtain"}  # never obstacles, never overlap faults
WALL_DEFAULT_Y0 = {"wall-art": 1.2, "mirror": 0.9, "wall-shelf": 1.5, "wall-panel": 0.0, "tv": 1.0, "curtain": 0.0}

LIGHT_TYPES = ("pendant", "chandelier", "downlight", "spot", "cove", "wall", "floor-lamp", "table-lamp", "lantern")

FINISHES = ("paint", "wallpaper", "panel", "stone", "tile", "plaster", "fabric", "mirror")

# Selection rubric (decor-research). Weights sum to 100; each score is 1-5.
RUBRIC = {
    "fit": 25,          # room size, proportions, ceiling, light, openings
    "function": 20,     # how the room is used, capacity, storage, maintenance of use
    "culture": 15,      # region, climate, customs (e.g. majlis norms), local materials
    "taste": 15,        # owner's likes / avoid list
    "budget": 15,       # cost and local availability of products
    "feasibility": 10,  # buildable by local trades, durability, cleaning, dust/heat
}


class SceneError(Exception):
    pass


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise SceneError(f"{path}: file not found")
    except json.JSONDecodeError as e:
        raise SceneError(f"{path}: invalid JSON at line {e.lineno} col {e.colno}: {e.msg}")


def save_json(path, data):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def wall_length(room, wall):
    return room["size"]["w"] if wall in ("S", "N") else room["size"]["d"]


def wall_box(room, wall, pos, width, depth):
    """Footprint (x0, z0, x1, z1) of something mounted on `wall`, centred at `pos`, projecting `depth`."""
    W, D = room["size"]["w"], room["size"]["d"]
    a, b = pos - width / 2.0, pos + width / 2.0
    if wall == "S":
        return (a, 0.0, b, depth)
    if wall == "N":
        return (a, D - depth, b, D)
    if wall == "W":
        return (0.0, a, depth, b)
    return (W - depth, a, W, b)


def normalize_item(room, it):
    """Return a dict with the item's resolved box and orientation. Does not modify `it`."""
    t = it.get("type", "box")
    cat, dw, dd, dh, dcol = TYPES.get(t, TYPES["box"])
    n = dict(it)
    n["type"] = t
    n["category"] = cat
    n.setdefault("color", dcol)
    if "wall" in it and "x" not in it:
        # wall-mounted: w = width along the wall, d = projection from wall, h = height
        w = it.get("w", dw)
        d = it.get("d", dd)
        h = it.get("h", dh)
        y0 = it.get("y0", WALL_DEFAULT_Y0.get(t, 0.0))
        x0, z0, x1, z1 = wall_box(room, it["wall"], it.get("pos", wall_length(room, it["wall"]) / 2), w, d)
        n.update(mount="wall", facing=AWAY_FROM_WALL[it["wall"]], lw=w, ld=d)
    else:
        w = it.get("w", dw)
        d = it.get("d", dd)
        h = it.get("h", dh)
        y0 = it.get("y0", 0.0)
        x0, z0 = it.get("x", 0.0), it.get("z", 0.0)
        x1, z1 = x0 + w, z0 + d
        n["mount"] = "floor"
        n["facing"] = it.get("facing") or _auto_facing(room, (x0, z0, x1, z1), t)
        if n["facing"] in ("N", "S"):
            n["lw"], n["ld"] = w, d
        else:
            n["lw"], n["ld"] = d, w
    n.update(x0=x0, z0=z0, x1=x1, z1=z1, y0=y0, y1=y0 + h, w=x1 - x0, d=z1 - z0, h=h)
    n["cx"], n["cz"] = (x0 + x1) / 2.0, (z0 + z1) / 2.0
    return n


def _auto_facing(room, box, t):
    W, D = room["size"]["w"], room["size"]["d"]
    x0, z0, x1, z1 = box
    gaps = {"W": x0, "E": W - x1, "S": z0, "N": D - z1}
    wall = min(gaps, key=gaps.get)
    if gaps[wall] <= 0.25:
        return AWAY_FROM_WALL[wall]
    return "N"


def normalize_scene(scene):
    room = scene["room"]
    items = [normalize_item(room, it) for it in scene.get("items", [])]
    # chairs (and free-standing seats) without facing, far from walls: face the nearest table
    raw = {it["id"]: it for it in scene.get("items", []) if isinstance(it, dict) and "id" in it}
    tables = [i for i in items if i["type"] in ("dining-table", "desk", "coffee-table")]
    for i in items:
        if i["mount"] == "floor" and i["type"] in ("chair", "armchair", "pouf", "ottoman") and not raw.get(i["id"], {}).get("facing") and tables:
            tb = min(tables, key=lambda t: math.hypot(t["cx"] - i["cx"], t["cz"] - i["cz"]))
            if math.hypot(tb["cx"] - i["cx"], tb["cz"] - i["cz"]) < 1.6:
                dx, dz = tb["cx"] - i["cx"], tb["cz"] - i["cz"]
                i["facing"] = ("E" if dx > 0 else "W") if abs(dx) > abs(dz) else ("N" if dz > 0 else "S")
                if i["facing"] in ("N", "S"):
                    i["lw"], i["ld"] = i["w"], i["d"]
                else:
                    i["lw"], i["ld"] = i["d"], i["w"]
    return {"room": room, "items": items, "lights": scene.get("lights", []), "finishes": scene.get("finishes", {}),
            "ceiling": room.get("ceiling", 2.8), "scene": scene}


# ---------------------------------------------------------------- validation
def validate_scene(scene):
    """Return (errors, warnings). Errors make every other command refuse to run."""
    E, Wn = [], []
    if not isinstance(scene, dict):
        return ["scene: must be a JSON object"], []
    room = scene.get("room")
    if not isinstance(room, dict):
        return ["room: missing (object with id, size {w,d}, ceiling)"], []

    def num(path, v, lo=None, hi=None, need=True, gt=False):
        if v is None:
            if need:
                E.append(f"{path}: missing (number, metres)")
            return False
        if not _num(v):
            E.append(f"{path}: {v!r} is not a number")
            return False
        if lo is not None and (v <= lo if gt else v < lo):
            E.append(f"{path}: {v} must be {'>' if gt else '>='} {lo}")
            return False
        if hi is not None and v > hi:
            hint = " (looks like centimetres: lengths are metres)" if v / 100 <= hi else ""
            E.append(f"{path}: {v} is above {hi}{hint}")
            return False
        return True

    size = room.get("size")
    W = D = None
    if not isinstance(size, dict):
        E.append("room.size: missing ({w, d} interior metres)")
    else:
        if num("room.size.w", size.get("w"), 0, 40, gt=True):
            W = size["w"]
        if num("room.size.d", size.get("d"), 0, 40, gt=True):
            D = size["d"]
    ceiling = room.get("ceiling")
    num("room.ceiling", ceiling, 1.8, 12)
    if not isinstance(room.get("id"), str) or not room.get("id"):
        E.append("room.id: missing (short slug, e.g. 'majlis')")
    if E:
        return E, Wn
    C = ceiling

    seen = set()

    def uid(kind, o, i):
        oid = o.get("id") if isinstance(o, dict) else None
        if not isinstance(oid, str) or not oid:
            E.append(f"{kind}[{i}].id: missing")
            return f"{kind}[{i}]"
        if oid in seen:
            E.append(f"{kind}[{oid}]: id used twice")
        seen.add(oid)
        return f"{kind}[{oid}]"

    for kind in ("doors", "windows"):
        for i, o in enumerate(room.get(kind, []) or []):
            p = uid("room." + kind, o, i)
            if not isinstance(o, dict):
                E.append(f"{p}: must be an object")
                continue
            if o.get("wall") not in WALLS:
                E.append(f"{p}.wall: {o.get('wall')!r} must be one of S N W E")
                continue
            L = wall_length(room, o["wall"])
            ok = num(f"{p}.pos", o.get("pos"), -0.01, 40) & num(f"{p}.width", o.get("width"), 0, 10, gt=True)
            if ok and (o["pos"] - o["width"] / 2 < -0.02 or o["pos"] + o["width"] / 2 > L + 0.02):
                E.append(f"{p}: opening {o['pos']} +/- {o['width'] / 2:.2f} runs past the {o['wall']} wall (0..{L})")
            if kind == "doors":
                num(f"{p}.height", o.get("height", 2.1), 1.5, C)
                if o.get("hinge", "start") not in ("start", "end"):
                    E.append(f"{p}.hinge: must be start|end")
                if o.get("opens", "in") not in ("in", "out"):
                    E.append(f"{p}.opens: must be in|out")
                if o.get("kind", "swing") not in ("swing", "slide", "arch"):
                    E.append(f"{p}.kind: must be swing|slide|arch")
            else:
                s, h = o.get("sill", 0.9), o.get("head", min(2.2, C - 0.1))
                if num(f"{p}.sill", s, 0, C) and num(f"{p}.head", h, 0, C, gt=True) and h <= s:
                    E.append(f"{p}: head {h} must be above sill {s}")

    for i, it in enumerate(scene.get("items", []) or []):
        p = uid("items", it, i)
        if not isinstance(it, dict):
            E.append(f"{p}: must be an object")
            continue
        t = it.get("type")
        if t not in TYPES:
            E.append(f"{p}.type: {t!r} unknown; use one of: {', '.join(sorted(TYPES))}")
            continue
        if "wall" in it and "x" not in it:
            if it["wall"] not in WALLS:
                E.append(f"{p}.wall: must be one of S N W E")
                continue
            num(f"{p}.pos", it.get("pos"), -0.01, 40, need=False)
        else:
            num(f"{p}.x", it.get("x"), -0.5, 40)
            num(f"{p}.z", it.get("z"), -0.5, 40)
            if it.get("facing") is not None and it.get("facing") not in WALLS:
                E.append(f"{p}.facing: must be one of N S E W (the direction the front faces)")
        for k in ("w", "d", "h"):
            num(f"{p}.{k}", it.get(k), 0, 40, need=False, gt=True)
        num(f"{p}.y0", it.get("y0"), 0, C, need=False)
        col = it.get("color")
        if col is not None and not (isinstance(col, str) and col.startswith("#") and len(col) in (4, 7)):
            E.append(f"{p}.color: use a hex colour like #c8b89a")
        for f in ("image", "asset"):
            if f in it and not isinstance(it[f], str):
                E.append(f"{p}.{f}: must be a file path")
    ids = {it.get("id") for it in scene.get("items", []) or [] if isinstance(it, dict)}
    for it in scene.get("items", []) or []:
        if isinstance(it, dict) and it.get("nestIn") and (it["nestIn"] not in ids or it["nestIn"] == it.get("id")):
            E.append(f"items[{it.get('id')}].nestIn: {it['nestIn']!r} is not another item")

    for i, lt in enumerate(scene.get("lights", []) or []):
        p = uid("lights", lt, i)
        if not isinstance(lt, dict):
            E.append(f"{p}: must be an object")
            continue
        if lt.get("type") not in LIGHT_TYPES:
            E.append(f"{p}.type: {lt.get('type')!r} must be one of {', '.join(LIGHT_TYPES)}")
        if lt.get("type") == "cove":
            continue
        num(f"{p}.x", lt.get("x"), -0.01, W + 0.01)
        num(f"{p}.z", lt.get("z"), -0.01, D + 0.01)
        num(f"{p}.y", lt.get("y", C), 0, C)
        num(f"{p}.lumens", lt.get("lumens"), 0, 50000, need=False)
        num(f"{p}.kelvin", lt.get("kelvin"), 1500, 7000, need=False)

    fin = scene.get("finishes", {}) or {}
    walls = fin.get("walls", {}) or {}
    for k, v in walls.items():
        if k not in WALLS + ("default",):
            E.append(f"finishes.walls.{k}: key must be S N W E or default")
        elif isinstance(v, dict) and v.get("finish") and v["finish"] not in FINISHES:
            E.append(f"finishes.walls.{k}.finish: {v['finish']!r} must be one of {', '.join(FINISHES)}")
    if E:
        return E, Wn

    # soft checks
    n = normalize_scene(scene)
    for it in n["items"]:
        if it["y1"] > C + 0.01:
            E.append(f"items[{it['id']}]: top {it['y1']:.2f} m is above the ceiling {C} m")
        if not it.get("ref") and not it.get("basis"):
            Wn.append(f"items[{it['id']}]: no `ref` (reference id) or `basis` - traceability to a real example is missing")
    if not room.get("tolerance_cm"):
        Wn.append("room.tolerance_cm: not set - say how sure the dimensions are (tape ~1, photo ~5-10)")
    if not room.get("doors"):
        Wn.append("room.doors: none - route and swing checks need the main door")
    return E, Wn


# ---------------------------------------------------------------- design.json
def score_options(design):
    out = []
    for o in design.get("options", []) or []:
        s = o.get("scores", {}) or {}
        total = sum(RUBRIC[k] * (s.get(k, 0) / 5.0) for k in RUBRIC)
        out.append((round(total, 1), o.get("id"), o.get("name", "")))
    return sorted(out, reverse=True)


def validate_design(design):
    """Traceability rules: every design element points to a real, opened reference (or states a rule/user basis)."""
    E, Wn = [], []
    if not isinstance(design, dict):
        return ["design: must be a JSON object"], []
    refs = design.get("references", []) or []
    rid = {}
    if len(refs) < 3:
        E.append(f"references: {len(refs)} found - research needs at least 3 real examples")
    for i, r in enumerate(refs):
        p = f"references[{r.get('id', i) if isinstance(r, dict) else i}]"
        if not isinstance(r, dict) or not r.get("id"):
            E.append(f"{p}: needs id")
            continue
        if r["id"] in rid:
            E.append(f"{p}: id used twice")
        rid[r["id"]] = r
        kind = r.get("kind", "")
        url = r.get("url", "")
        if kind == "user-photo":
            if not r.get("path"):
                E.append(f"{p}: user-photo needs `path`")
        elif not (isinstance(url, str) and url.startswith(("http://", "https://"))):
            E.append(f"{p}.url: missing - a reference is real only with its source link")
        if not r.get("observed"):
            E.append(f"{p}.observed: list what is actually visible/stated in the source (signals you will reuse)")
        if not r.get("accessed"):
            Wn.append(f"{p}.accessed: add the date the page was opened (proves it was checked, not remembered)")
        if r.get("kind") == "discovery":
            Wn.append(f"{p}: discovery-only source (e.g. Pinterest); trace it to the original project page")
    opts = design.get("options", []) or []
    if len(opts) < 2:
        Wn.append("options: fewer than 2 - selection needs alternatives (include one plain option)")
    oid = set()
    for o in opts:
        p = f"options[{o.get('id')}]"
        oid.add(o.get("id"))
        for r in o.get("refs", []) or []:
            if r not in rid:
                E.append(f"{p}.refs: {r!r} is not a reference id")
        if not o.get("refs"):
            E.append(f"{p}.refs: an option must be built from references")
        s = o.get("scores", {}) or {}
        for k in RUBRIC:
            v = s.get(k)
            if not (_num(v) and 1 <= v <= 5):
                E.append(f"{p}.scores.{k}: needs a 1-5 score")
        ev = o.get("evidence", {}) or {}
        missing = [k for k in RUBRIC if not ev.get(k)]
        if missing:
            Wn.append(f"{p}.evidence: no reason given for {', '.join(missing)}")
    sel = design.get("selected")
    if opts and sel not in oid:
        E.append(f"selected: {sel!r} is not an option id")
    ad = design.get("adaptation", {}) or {}
    if sel:
        if ad.get("level") not in ("minor", "moderate", "major"):
            E.append("adaptation.level: must be minor | moderate | major")
        if not ad.get("changes"):
            Wn.append("adaptation.changes: list what was changed from the references and why")
    els = design.get("elements", []) or []
    traced = 0
    for i, el in enumerate(els):
        p = f"elements[{el.get('key', i)}]"
        rs = el.get("refs") or ([el["ref"]] if el.get("ref") else [])
        basis = el.get("basis", "")
        bad = [r for r in rs if r not in rid]
        if bad:
            E.append(f"{p}: unknown refs {bad}")
        if rs and not bad:
            traced += 1
        elif not (isinstance(basis, str) and basis.startswith(("rule:", "user:", "room:"))):
            E.append(f"{p}: needs refs (real examples) or basis 'rule:...'/'user:...'/'room:...'")
    if els:
        share = traced / len(els)
        if share < 0.7:
            Wn.append(f"elements: only {share:.0%} traced to real references (target >= 70%)")
    else:
        Wn.append("elements: empty - list the design elements (seating, walls, lighting, textiles, decor)")
    return E, Wn


def cross_check(scene, design):
    E = []
    rid = {r.get("id") for r in design.get("references", []) or [] if isinstance(r, dict)}
    for it in scene.get("items", []) or []:
        for r in ([it["ref"]] if isinstance(it.get("ref"), str) else it.get("ref", []) or []):
            if r not in rid:
                E.append(f"items[{it.get('id')}].ref: {r!r} is not in design.json references")
    return E
