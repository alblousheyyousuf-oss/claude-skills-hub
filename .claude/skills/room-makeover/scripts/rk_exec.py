"""Bill of quantities (BOQ) and the execution pack (drawings + schedules + contractor notes) from scene.json.

Reserve percentages and the wallpaper roll method follow gitkvash/home-design-toolkit tools/quantities/calc.mjs (MIT).
Quantities are planning estimates: the contractor re-measures on site before ordering.
"""
import csv
import html
import io
import math
import os

import rk_draw
from rk_scene import normalize_scene

RESERVE = {"straight": 0.07, "diagonal": 0.12, "herringbone": 0.15, "tile": 0.10, "tile_large": 0.12, "tile_diagonal": 0.15,
           "paint": 0.10, "panel": 0.10, "stone": 0.10}


def wallpaper_rolls(width_m, height_m, roll_w=0.53, roll_l=10.05, repeat_cm=0, match="free"):
    drop = height_m + 0.10
    if match != "free" and repeat_cm > 0:
        r = repeat_cm / 100
        drop = math.ceil(drop / r - 1e-9) * r + (r / 2 if match == "half" else 0)
    strips = math.ceil(width_m / roll_w - 1e-9)
    per_roll = max(1, int(roll_l / drop + 1e-9))
    rolls = math.ceil(strips / per_roll - 1e-9)
    pct = 0 if match == "free" else (0.10 if match == "straight" else 0.15)
    return {"strips": strips, "strips_per_roll": per_roll, "rolls": rolls, "buy": math.ceil(rolls * (1 + pct) - 1e-9) + (1 if match == "free" else 0)}


def boq(scene):
    n = normalize_scene(scene)
    room = n["room"]
    W, D, C = room["size"]["w"], room["size"]["d"], n["ceiling"]
    fin = n["finishes"]
    rows = []  # section, item, spec, qty, unit, note

    def add(section, item, spec, qty, unit, note="", price=None, currency="", url="", ref=""):
        rows.append({"section": section, "item": item, "spec": spec, "qty": qty, "unit": unit, "note": note,
                     "unit_price": price, "currency": currency, "url": url, "ref": ref})

    # floor
    f = fin.get("floor", {}) or {}
    area = W * D
    kind = f.get("finish", "porcelain")
    pattern = f.get("pattern", "straight")
    if f.get("existing"):
        # the floor stays: nothing to buy, but the contractor must protect it
        add("floor", f.get("name", kind), f"existing {kind}", round(area, 2), "m2", "existing - keep and protect during the works; nothing to buy")
    elif kind in ("porcelain", "ceramic", "tile", "marble", "stone"):
        tw, th = (f.get("tile") or [0.6, 0.6])[:2]
        res = RESERVE["tile_diagonal"] if pattern == "diagonal" else (RESERVE["tile_large"] if max(tw, th) >= 1.2 else RESERVE["tile"])
        pcs = math.ceil(area * (1 + res) / ((tw + 0.002) * (th + 0.002)) - 1e-9)
        add("floor", f.get("name", kind), f"{tw * 100:.0f}x{th * 100:.0f} cm, {pattern}", pcs, "pcs",
            f"{area:.2f} m2 + {res:.0%} reserve" + (f", {math.ceil(pcs / f['box_pcs'])} boxes" if f.get("box_pcs") else ""),
            f.get("price"), f.get("currency", ""), f.get("url", ""), f.get("ref", ""))
    else:
        res = RESERVE.get(pattern, RESERVE["straight"])
        buy = area * (1 + res)
        note = f"{area:.2f} m2 + {res:.0%} reserve"
        if f.get("pack_m2"):
            packs = math.ceil(buy / f["pack_m2"] - 1e-9)
            note += f", {packs} packs of {f['pack_m2']} m2"
            buy = packs * f["pack_m2"]
        add("floor", f.get("name", kind), f"{kind}, {pattern}", round(buy, 2), "m2", note, f.get("price"), f.get("currency", ""), f.get("url", ""), f.get("ref", ""))

    # walls
    walls = fin.get("walls", {}) or {}
    paint_total = 0.0
    for wall in ("N", "E", "S", "W"):
        spec = dict(walls.get("default", {}) or {}); spec.update(walls.get(wall, {}) or {})
        L = W if wall in ("S", "N") else D
        holes = 0.0
        for d in room.get("doors", []) or []:
            if d["wall"] == wall:
                holes += d["width"] * d.get("height", 2.1)
        for w in room.get("windows", []) or []:
            if w["wall"] == wall:
                holes += w["width"] * (w.get("head", 2.2) - w.get("sill", 0.9))
        panels = sum(it["lw"] * it["h"] for it in n["items"] if it["type"] == "wall-panel" and it.get("wall") == wall)
        net = max(0.0, L * C - holes - panels)
        finish = spec.get("finish", "paint")
        name = spec.get("name") or spec.get("color", "")
        if finish == "paint":
            paint_total += net
            add("walls", f"wall {wall} paint", f"{name} {spec.get('code', '')}".strip(), round(net, 2), "m2", "net of openings and panels",
                spec.get("price"), spec.get("currency", ""), spec.get("url", ""), spec.get("ref", ""))
        elif finish == "wallpaper":
            wp = wallpaper_rolls(L, C, spec.get("roll_w", 0.53), spec.get("roll_l", 10.05), spec.get("repeat_cm", 0), spec.get("match", "free"))
            add("walls", f"wall {wall} wallpaper", name, wp["buy"], "rolls",
                f"{wp['strips']} strips, {wp['strips_per_roll']}/roll, match {spec.get('match', 'free')}; + glue ~{math.ceil(net / 25)} packs",
                spec.get("price"), spec.get("currency", ""), spec.get("url", ""), spec.get("ref", ""))
        else:
            res = RESERVE.get(finish, 0.10)
            add("walls", f"wall {wall} {finish}", name, round(net * (1 + res), 2), "m2", f"{net:.2f} m2 + {res:.0%} reserve",
                spec.get("price"), spec.get("currency", ""), spec.get("url", ""), spec.get("ref", ""))
    if paint_total:
        coats, cov = 2, 10.0
        litres = paint_total * coats / cov * (1 + RESERVE["paint"])
        add("walls", "paint total (walls)", f"{coats} coats, {cov:g} m2/L", round(litres, 1), "L", f"{paint_total:.1f} m2 net; + primer ~{math.ceil(paint_total / 8.3)} L")
    ce = fin.get("ceiling", {}) or {}
    add("ceiling", "ceiling paint", ce.get("name", ce.get("color", "white")), round(area * 2 / 10 * 1.1, 1), "L", f"{area:.2f} m2, 2 coats")
    if ce.get("cove"):
        cw, drop = ce.get("cove_width", 0.45), ce.get("cove_drop", 0.28)
        inner = 2 * ((W - 2 * cw) + (D - 2 * cw))
        add("ceiling", "gypsum cove (perimeter drop)", f"{cw * 100:.0f} cm wide, {drop * 100:.0f} cm drop",
            round(2 * (W + D) * cw, 2), "m2", f"LED strip {inner:.1f} m + drivers; perimeter {2 * (W + D):.1f} m")
    sk = fin.get("skirting", {}) or {}
    perim = 2 * (W + D) - sum(d["width"] for d in room.get("doors", []) or [])
    pl = sk.get("length", 2.4)
    add("floor", "skirting", f"{sk.get('h', 0.1) * 100:.0f} cm {sk.get('name', '')}".strip(), math.ceil(perim * 1.05 / pl), "lengths",
        f"{perim:.1f} m + 5%, {pl} m lengths; corners/end caps separate")

    # textiles
    for it in n["items"]:
        if it["type"] == "curtain":
            fullness = it.get("fullness", 2.5 if it.get("sheer") else 2.0)
            bolt = it.get("bolt_w", 2.8 if it.get("sheer") else 1.4)
            fab_w = it["lw"] * fullness
            if bolt >= 2.5:  # railroaded wide fabric: buy width
                metres = fab_w + 0.3
                note = f"wide {bolt} m fabric used sideways, drop {it['h']:.2f} m"
            else:
                widths = math.ceil(fab_w / bolt - 1e-9)
                metres = widths * (it["h"] + 0.3)
                note = f"{widths} widths x {(it['h'] + 0.3):.2f} m"
            p = it.get("product") or {}
            if p:
                # a ready-made product is sold per pack (a pair, a panel): price per pack, never per metre of fabric
                add("textiles", it.get("label", it["id"]), p.get("name", ""), it.get("qty", 1), p.get("unit", "pcs"),
                    f"ready-made; hem to a {it['h']:.2f} m drop; needs ~{fab_w:.2f} m of fabric width for fullness x{fullness}",
                    p.get("price"), p.get("currency", ""), p.get("url", ""), it.get("ref", ""))
            else:
                add("textiles", f"{it.get('label', it['id'])} fabric", f"fullness x{fullness}", round(metres, 2), "m", note,
                    None, "", "", it.get("ref", ""))
            add("textiles", f"{it.get('label', it['id'])} track/rod", "", round(it["lw"] + 0.2, 2), "m", "+10 cm each side")

    # furniture, decor, lighting
    same, panels_same, kept = {}, {}, []
    for it in n["items"]:
        if it.get("existing"):
            kept.append(it)
            continue
        if it["type"] in ("curtain", "wall-panel"):
            if it["type"] == "wall-panel":
                pp = it.get("product") or {}
                key = (it.get("label", it["id"]), f"{it.get('style', 'slats')} {it['lw']:.2f} x {it['h']:.2f} m",
                       pp.get("price"), pp.get("currency", ""), pp.get("url", ""), it.get("ref", ""))
                panels_same.setdefault(key, [0.0, []])
                panels_same[key][0] += it["lw"] * it["h"]
                panels_same[key][1].append(it["id"])
            continue
        p = it.get("product") or {}
        size = f"{it['lw'] * 100:.0f}x{it['ld'] * 100:.0f}x{it['h'] * 100:.0f} cm"
        sec = "decor" if it["category"] in ("decor", "wall", "floor", "lamp") else "furniture"
        key = (sec, it.get("label", it["id"]), (p.get("name", "") + " " + size).strip(), p.get("note", ""), p.get("price"),
               p.get("currency", ""), p.get("url", ""), it.get("ref", ""))
        same.setdefault(key, [0, []])
        same[key][0] += it.get("qty", 1)
        same[key][1].append(it["id"])
    for (label, spec, price, currency, url, ref), (m2, ids) in panels_same.items():
        add("walls", label, spec + (f" x {len(ids)}" if len(ids) > 1 else ""), round(m2 * 1.1, 2), "m2",
            "+10% reserve" + (f"; {', '.join(ids)}" if len(ids) > 1 else ""), price, currency, url, ref)
    for (sec, label, spec, note, price, currency, url, ref), (qty, ids) in same.items():
        # identical pieces on one line; the ids say where each one goes on the setting-out plan
        add(sec, label, spec, qty, "pcs", "; ".join(x for x in (note, ", ".join(ids) if len(ids) > 1 else "") if x),
            price, currency, url, ref)
    for it in kept:
        # already in the room: listed so the contractor protects it, never bought
        add("existing", it.get("label", it["id"]), f"{it['lw'] * 100:.0f}x{it['ld'] * 100:.0f}x{it['h'] * 100:.0f} cm",
            it.get("qty", 1), "pcs", "existing - keep in place and protect; not to buy")
    # identical fittings on one line (the supplier quotes per fitting type), ids kept so the plan can be read
    groups = {}
    for l in n["lights"]:
        spec = f"{l.get('type')} {l.get('lumens', '')} lm {l.get('kelvin', '')} K".strip()
        key = (spec, l.get("note", ""), l.get("price"), l.get("currency", ""), l.get("url", ""), l.get("ref", ""))
        groups.setdefault(key, []).append(l["id"])
    for (spec, note, price, currency, url, ref), ids in groups.items():
        add("lighting", ", ".join(ids), spec, len(ids), "pcs", note, price, currency, url, ref)

    total, cur = 0.0, set()
    for r in rows:
        if r["unit_price"] is not None:
            q = r["qty"] if r["unit"] in ("pcs", "rolls", "lengths") else r["qty"]
            r["line_total"] = round(q * r["unit_price"], 2)
            total += r["line_total"]
            cur.add(r["currency"])
    priced = sum(1 for r in rows if r["unit_price"] is not None)
    return {"rows": rows, "total": round(total, 2), "currencies": sorted(c for c in cur if c),
            "priced": priced, "unpriced": len(rows) - priced}


def write_boq(b, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    keys = ["section", "item", "spec", "qty", "unit", "unit_price", "currency", "line_total", "note", "url", "ref"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=keys, extrasaction="ignore")
    w.writeheader()
    for r in b["rows"]:
        w.writerow(r)
    with open(os.path.join(out_dir, "boq.csv"), "w", encoding="utf-8-sig", newline="") as f:
        f.write(buf.getvalue())
    md = ["| section | item | spec | qty | unit | price | note |", "|---|---|---|---|---|---|---|"]
    for r in b["rows"]:
        pr = f"{r['line_total']} {r['currency']}" if r.get("line_total") is not None else "-"
        md.append(f"| {r['section']} | {r['item']} | {r['spec']} | {r['qty']} | {r['unit']} | {pr} | {r['note']} |")
    md.append(f"\npriced total: {b['total']} {' '.join(b['currencies'])} ({b['priced']} priced lines, {b['unpriced']} without price)")
    with open(os.path.join(out_dir, "boq.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    return [os.path.join(out_dir, "boq.csv"), os.path.join(out_dir, "boq.md")]


def standard_notes(scene):
    """Notes every pack carries: how the numbers were obtained and what must be checked before work starts."""
    room = scene.get("room", {})
    tol = room.get("tolerance_cm")
    yield ("All dimensions in cm from the finished wall faces; origin = south-west inner corner. "
           + (f"Survey tolerance +/-{tol} cm. " if tol else "Survey tolerance not stated. ")
           + "Check every dimension on site before cutting, ordering made-to-measure items or fixing to walls.")
    src = room.get("sources") or {}
    for k, v in src.items():
        yield f"Source of {k}: {v}"
    weak = [k for k, v in src.items() if any(w in str(v).lower() for w in ("assumed", "estimate", "photo", "تقدير", "مفترض"))]
    if weak:
        yield "MEASURE ON SITE FIRST: " + ", ".join(weak) + " - these values come from photos or assumptions, not a tape."
    elif not src:
        yield "MEASURE ON SITE FIRST: no measurement sources recorded, so treat every dimension as unverified."
    yield ("Electrical, plumbing, AC, structural and fire-safety work is outside this pack: "
           "licensed trades, local regulations and the building's own drawings govern them.")


def pack(scene, out_dir, design=None, audit=None, png=True):
    """Drawings + schedules + BOQ + notes in one printable index.html (A3 landscape)."""
    os.makedirs(out_dir, exist_ok=True)
    n = normalize_scene(scene)
    room = n["room"]
    files = {}
    files["plan"] = rk_draw.plan(scene, os.path.join(out_dir, "01-furniture-plan"), png, audit, "furniture")
    so = rk_draw.plan(scene, os.path.join(out_dir, "02-setting-out"), png, None, "setting-out")
    files["setting"] = so
    files["light"] = rk_draw.plan(scene, os.path.join(out_dir, "03-lighting-plan"), png, None, "lighting")
    for i, wall in enumerate(("N", "E", "S", "W")):
        files[f"el-{wall}"] = rk_draw.elevation(scene, wall, os.path.join(out_dir, f"0{4 + i}-elevation-{wall}"), png)
    b = boq(scene)
    write_boq(b, out_dir)
    sheet = None
    if png:
        try:
            sheet = rk_draw.contact_sheet([files[k]["png"] for k in ("plan", "light", "el-N", "el-E", "el-S", "el-W")],
                                          os.path.join(out_dir, "contact-sheet.jpg"))
        except ImportError:
            sheet = None

    e = html.escape
    tag = so["tags"]
    rows_so = []
    for it in n["items"]:
        if it["id"] not in tag:
            continue
        pos = f"wall {it['wall']}, centre {it.get('pos', 0) * 100:.0f} cm, bottom {it['y0'] * 100:.0f} cm" if it["mount"] == "wall" else \
            f"x {it['x0'] * 100:.0f} / z {it['z0'] * 100:.0f} cm (from W and S walls)" + (f", raised {it['y0'] * 100:.0f} cm" if it["y0"] > 0.01 else "")
        rows_so.append(f"<tr><td>{tag[it['id']]}</td><td>{e(it.get('label', it['id']))}</td><td>{e(it['type'])}</td>"
                       f"<td>{it['lw'] * 100:.0f} x {it['ld'] * 100:.0f} x {it['h'] * 100:.0f}</td><td>{e(pos)}</td><td>{it['facing']}</td>"
                       f"<td>{e(str(it.get('ref', '')))}</td></tr>")
    fin = n["finishes"]
    fin_rows = []
    for k, v in (("floor", fin.get("floor")), ("ceiling", fin.get("ceiling")), ("skirting", fin.get("skirting"))):
        if v:
            fin_rows.append(f"<tr><td>{k}</td><td>{e(', '.join(f'{a}: {b}' for a, b in v.items() if not isinstance(b, (dict, list))))}</td></tr>")
    for k, v in (fin.get("walls") or {}).items():
        fin_rows.append(f"<tr><td>wall {k}</td><td>{e(', '.join(f'{a}: {b}' for a, b in v.items() if not isinstance(b, (dict, list))))}</td></tr>")
    boq_rows = "".join(
        f"<tr><td>{e(r['section'])}</td><td>{e(str(r['item']))}</td><td>{e(str(r['spec']))}</td><td>{r['qty']}</td><td>{r['unit']}</td>"
        f"<td>{'' if r.get('line_total') is None else str(r['line_total']) + ' ' + e(r['currency'])}</td>"
        f"<td>{e(r['note'])}</td><td>{('<a href=' + chr(34) + e(r['url']) + chr(34) + '>link</a>') if r.get('url') else ''}</td></tr>"
        for r in b["rows"])
    refs = ""
    if design:
        refs = "".join(f"<li><b>{e(r.get('id', ''))}</b> {e(r.get('title', ''))} - <a href=\"{e(r.get('url', ''))}\">{e(r.get('source', r.get('url', '')))}</a></li>"
                       for r in design.get("references", []) or [])
        ad = design.get("adaptation", {}) or {}
        refs += f"<li>adaptation: <b>{e(str(ad.get('level', '')))}</b></li>" + "".join(
            f"<li>{e(c.get('what', ''))} ({e(str(c.get('from_ref', '')))}): {e(c.get('why', ''))}</li>" for c in ad.get("changes", []) or [])
    notes = list(standard_notes(scene)) + list(scene.get("contractor_notes") or [])
    audit_txt = ""
    if audit:
        audit_txt = "".join(f"<li>{e(f['severity'])} {e(f['rule'])}: {e(f['msg'])}</li>" for f in audit.get("findings", []))
    svgs = "".join(f'<section class="sheet"><img src="{os.path.basename(files[k]["svg"])}" alt="{k}"></section>'
                   for k in ("plan", "setting", "light", "el-N", "el-E", "el-S", "el-W"))
    doc = f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>{e(scene.get('project', ''))} - execution pack</title>
<style>
body{{font-family:Tahoma,Arial,sans-serif;margin:24px;color:#222}} h1{{margin:0 0 4px}} .muted{{color:#777}}
table{{border-collapse:collapse;width:100%;margin:10px 0 24px;font-size:13px}} td,th{{border:1px solid #ccc;padding:4px 6px;text-align:start}}
th{{background:#f3efe8}} .sheet{{page-break-before:always;text-align:center}} .sheet img{{max-width:100%;max-height:95vh}}
td:nth-child(n+4){{direction:ltr}} @page{{size:A3 landscape;margin:12mm}}
</style></head><body>
<h1>حزمة التنفيذ - {e(room.get('label', room['id']))}</h1>
<p class="muted">{e(scene.get('project', ''))} | {room['size']['w']} x {room['size']['d']} m, ceiling {n['ceiling']} m |
tolerance ±{room.get('tolerance_cm', '?')} cm | re-measure on site before cutting or ordering.</p>
<h2>1. جدول المواقع (Setting-out schedule)</h2>
<table><tr><th>#</th><th>item</th><th>type</th><th>size cm (W x D x H)</th><th>position</th><th>faces</th><th>ref</th></tr>{''.join(rows_so)}</table>
<h2>2. التشطيبات (Finishes)</h2><table>{''.join(fin_rows)}</table>
<h2>3. الكميات والمشتريات (BOQ)</h2>
<table><tr><th>section</th><th>item</th><th>spec</th><th>qty</th><th>unit</th><th>price</th><th>note</th><th>link</th></tr>{boq_rows}</table>
<p>priced total: <b>{b['total']} {' '.join(b['currencies'])}</b> ({b['unpriced']} lines without price)</p>
<h2>4. ملاحظات للمنفذ (Contractor notes)</h2><ul>{''.join('<li>' + e(x) + '</li>' for x in notes)}
<li>All dimensions in cm from the inner wall faces; x from the west wall, z from the south wall.</li>
<li>Electrical work (new points, cove LED drivers, dimmers) by a licensed electrician; confirm ceiling void before recessed lights.</li></ul>
<h2>5. المراجع والتحوير (References)</h2><ul>{refs}</ul>
<h2>6. نتيجة الفحص (Layout audit)</h2><ul>{audit_txt or '<li>not run</li>'}</ul>
{svgs}
</body></html>"""
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(doc)
    return {"index": os.path.join(out_dir, "index.html"), "contact_sheet": sheet, "boq_total": b["total"],
            "files": sorted(os.listdir(out_dir))}
