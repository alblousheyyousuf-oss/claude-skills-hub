#!/usr/bin/env python3
"""roomkit - tools for turning an empty room into a decorated, measured 3D/VR room with execution drawings.

  new       <dir> [--id ID] [--label L] [--use majlis|living|bedroom|dining|office|kids]   scaffold a project
  grid      <photo> [--out F] [--step PX]                labelled pixel grid over a photo (read corner pixels)
  zoom      <photo> --at x,y [--at name:x,y ...] [--r 60] [--out F]   enlarged crops to refine corners
  measure   <spec.json> [--json]                          distances on a plane from a known reference (+/- cm)
  validate  <scene.json|design.json> [--design D]         schema + traceability checks
  score     <design.json>                                 weighted ranking of the design options
  check     <scene.json> [--json] [--out F]               layout audit (walls, overlaps, doors, routes, rules)
  plan      <scene.json> [--out BASE] [--mode furniture|setting-out|lighting] [--no-png]
  elevation <scene.json> --wall N|E|S|W [--out BASE]
  build     <scene.json> [--out out/room.glb] [--plain]   3D model (glTF binary), realistic textures by default
  viewer    <scene.json> [--glb F] [--design D] [--out out/viewer]   web/VR viewer folder (open, host, or Quest)
  refsheet  <url> [--out research/refs/R1.jpg] [--max 12]   photos of a reference page on one numbered sheet - needs node + playwright
  preview   <viewerDir> [--out DIR] [--views a,b] [--xr]  headless screenshots (+ WebXR test) - needs node + playwright
  boq       <scene.json> [--out DIR]                      quantities and shopping list (csv + md)
  pack      <scene.json> [--design D] [--out DIR]         execution pack: drawings + schedules + BOQ (index.html)
  all       <scene.json> [--design D] [--out DIR] [--plain]  check + build + viewer + pack in one go

Exit codes: 0 ok, 2 findings/errors, 3 invalid input. Pure Python 3.8+; Pillow only for PNGs (grid, zoom, plan PNG).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SKILL = os.path.dirname(HERE)

import rk_scene as S  # noqa: E402


def _load_scene(path):
    sc = S.load_json(path)
    errs, warns = S.validate_scene(sc)
    if errs:
        print(f"{path}: invalid scene ({len(errs)} problems)", file=sys.stderr)
        for e in errs:
            print(f"  {e}", file=sys.stderr)
        sys.exit(3)
    base = os.path.dirname(os.path.abspath(path))
    for it in sc.get("items", []):  # resolve relative asset/image paths against the scene file
        for k in ("image", "asset"):
            if isinstance(it.get(k), str) and not os.path.isabs(it[k]):
                it[k] = os.path.join(base, it[k])
    return sc, warns


def _out(path, default):
    return path or default


def cmd_new(a):
    os.makedirs(a.dir, exist_ok=True)
    for sub in ("input", "research", "out"):
        os.makedirs(os.path.join(a.dir, sub), exist_ok=True)
    scene_p = os.path.join(a.dir, "scene.json")
    if os.path.exists(scene_p):
        print(f"exists, not overwritten: {scene_p}")
    else:
        tpl = S.load_json(os.path.join(SKILL, "assets", "templates", "scene.template.json"))
        tpl["project"] = os.path.basename(os.path.abspath(a.dir))
        tpl["room"]["id"] = a.id
        tpl["room"]["label"] = a.label or a.id
        tpl["room"]["use"] = a.use
        S.save_json(scene_p, tpl)
    for name in ("design.template.json", "PROGRESS.template.md"):
        dst = os.path.join(a.dir, name.replace(".template", ""))
        if not os.path.exists(dst):
            shutil.copy(os.path.join(SKILL, "assets", "templates", name), dst)
    print(f"project ready: {a.dir}\n  put photos/plans in input/, then fill scene.json (room-capture) and design.json (decor-research)")


def cmd_grid(a):
    import rk_measure as M
    out = _out(a.out, os.path.splitext(a.photo)[0] + ".grid.jpg")
    print(json.dumps(M.grid(a.photo, out, a.step)))


def cmd_zoom(a):
    import rk_measure as M
    pts = []
    for s in a.at:
        if ":" in s:
            name, xy = s.split(":", 1)
        else:
            name, xy = None, s
        x, y = map(float, xy.split(","))
        pts.append((name, x, y) if name else (x, y))
    out = _out(a.out, os.path.splitext(a.photo)[0] + ".zoom.jpg")
    print(json.dumps(M.zoom(a.photo, out, pts, a.r)))


def cmd_measure(a):
    import rk_measure as M
    try:
        r = M.measure(M.load_spec(a.spec))
    except (ValueError, KeyError) as e:
        print(f"measure: {e}", file=sys.stderr)
        sys.exit(3)
    print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else M.format_measure(r))


def cmd_validate(a):
    data = S.load_json(a.file)
    if "room" in data:
        errs, warns = S.validate_scene(data)
        if a.design and not errs:
            errs += S.cross_check(data, S.load_json(a.design))
    else:
        errs, warns = S.validate_design(data)
        if not errs:
            for total, oid, name in S.score_options(data):
                print(f"option {oid}: {total}/100  {name}")
    for e in errs:
        print(f"ERROR {e}")
    for w in warns:
        print(f"WARN  {w}")
    print("valid" if not errs else f"{len(errs)} errors")
    sys.exit(3 if errs else 0)


def cmd_score(a):
    d = S.load_json(a.design)
    for total, oid, name in S.score_options(d):
        print(f"{oid}\t{total}/100\t{name}")


def cmd_check(a):
    import rk_check as K
    sc, warns = _load_scene(a.scene)
    r = K.audit(sc)
    txt = json.dumps(r, ensure_ascii=False, indent=1) if a.json else K.format_audit(r)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False, indent=1))
    print(txt)
    for w in warns:
        print(f"note  {w}")
    sys.exit(2 if r["errors"] else 0)


def cmd_plan(a):
    import rk_check as K
    import rk_draw
    sc, _ = _load_scene(a.scene)
    base = _out(a.out, os.path.join(os.path.dirname(os.path.abspath(a.scene)), "out", f"plan-{a.mode}"))
    os.makedirs(os.path.dirname(base), exist_ok=True)
    audit = K.audit(sc) if a.mode == "furniture" else None
    print(json.dumps(rk_draw.plan(sc, base, not a.no_png, audit, a.mode), ensure_ascii=False))


def cmd_elevation(a):
    import rk_draw
    sc, _ = _load_scene(a.scene)
    base = _out(a.out, os.path.join(os.path.dirname(os.path.abspath(a.scene)), "out", f"elevation-{a.wall}"))
    os.makedirs(os.path.dirname(base), exist_ok=True)
    print(json.dumps(rk_draw.elevation(sc, a.wall, base, not a.no_png)))


def cmd_build(a):
    import rk_glb
    sc, _ = _load_scene(a.scene)
    out = _out(a.out, os.path.join(os.path.dirname(os.path.abspath(a.scene)), "out", "room.glb"))
    r = rk_glb.build(sc, out, realistic=not a.plain)
    print(json.dumps(r, ensure_ascii=False))
    return r


def make_viewer(sc, glb, out, design=None):
    src = os.path.join(SKILL, "assets", "viewer")
    if os.path.exists(os.path.join(out, "vendor")):
        shutil.rmtree(os.path.join(out, "vendor"))
    shutil.copytree(src, out, dirs_exist_ok=True)
    shutil.copy(glb, os.path.join(out, "room.glb"))
    room = sc["room"]
    refs = {}
    if design:
        refs = {r["id"]: {"title": r.get("title", r["id"]), "url": r.get("url", "")} for r in design.get("references", []) if isinstance(r, dict) and "id" in r}
    meta = {"title": f"{room.get('label', room['id'])} - {sc.get('project', '')}".strip(" -"),
            "size": [room["size"]["w"], room["size"]["d"], room.get("ceiling", 2.8)],
            "doors": room.get("doors", []), "windows": room.get("windows", []), "refs": refs}
    S.save_json(os.path.join(out, "meta.json"), meta)
    return {"viewer": out, "open": os.path.join(out, "index.html"),
            "note": "serve over http (python3 -m http.server) - file:// cannot load the model; WebXR needs https on the headset"}


def cmd_viewer(a):
    import rk_glb
    sc, _ = _load_scene(a.scene)
    base = os.path.dirname(os.path.abspath(a.scene))
    glb = a.glb or os.path.join(base, "out", "room.glb")
    if not os.path.exists(glb):
        rk_glb.build(sc, glb)
    design = S.load_json(a.design) if a.design else (S.load_json(os.path.join(base, "design.json")) if os.path.exists(os.path.join(base, "design.json")) else None)
    print(json.dumps(make_viewer(sc, glb, _out(a.out, os.path.join(base, "out", "viewer")), design)))


def cmd_refsheet(a):
    """Photos of a reference page -> one numbered contact sheet to look at (private working copy)."""
    node = shutil.which("node")
    if not node:
        print("refsheet needs Node.js 18+ and playwright", file=sys.stderr)
        sys.exit(4)
    sheet = _out(a.out, os.path.join("research", "refs", "ref.jpg"))
    folder = os.path.splitext(sheet)[0]
    p = subprocess.run([node, os.path.join(HERE, "refsheet.mjs"), a.url, folder, "--max", str(a.max)],
                       capture_output=True, text=True, timeout=300)
    line = (p.stdout.strip().splitlines() or ["{}"])[-1]
    try:
        r = json.loads(line)
    except json.JSONDecodeError:
        print(p.stdout[-1500:], p.stderr[-1500:], file=sys.stderr)
        sys.exit(2)
    if r.get("images"):
        from PIL import Image, ImageDraw
        cols, tw, th = 4, 480, 320
        ims = []
        for im in r["images"]:
            try:
                x = Image.open(im["file"]).convert("RGB")
                x.thumbnail((tw, th))
                ims.append((im["n"], x))
            except Exception:  # noqa: BLE001 - a broken image is skipped, not fatal
                continue
        rows = (len(ims) + cols - 1) // cols
        canvas = Image.new("RGB", (cols * tw, rows * th), "white")
        d = ImageDraw.Draw(canvas)
        for k, (n, x) in enumerate(ims):
            X, Y = (k % cols) * tw, (k // cols) * th
            canvas.paste(x, (X, Y))
            d.rectangle([X, Y, X + 34, Y + 22], fill="black")
            d.text((X + 6, Y + 5), f"{n:02d}", fill="white")
        os.makedirs(os.path.dirname(os.path.abspath(sheet)), exist_ok=True)
        canvas.save(sheet, quality=85)
        r["sheet"] = sheet
    r["note"] = "private working copy for viewing: cite the page URL and photo number; never put these photos in deliverables"
    for im in r.get("images", []):
        im.pop("file", None)
    print(json.dumps(r, ensure_ascii=False))
    sys.exit(0 if r.get("ok") and r.get("images") else 2)


def cmd_preview(a):
    out = _out(a.out, os.path.join(os.path.dirname(os.path.abspath(a.viewer)), "previews"))
    node = shutil.which("node")
    if not node:
        print("preview needs Node.js 18+ and playwright (npm i -g playwright; npx playwright install chromium)", file=sys.stderr)
        sys.exit(4)
    cmd = [node, os.path.join(HERE, "preview.mjs"), a.viewer, out, "--views", a.views,
           "--iwer", os.path.join(SKILL, "assets", "viewer-test", "iwer.module.js")]
    if a.xr:
        cmd.append("--xr")
    env = dict(os.environ)
    p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=900)
    line = (p.stdout.strip().splitlines() or ["{}"])[-1]
    try:
        r = json.loads(line)
    except json.JSONDecodeError:
        print(p.stdout[-2000:], p.stderr[-2000:], file=sys.stderr)
        sys.exit(2)
    if r.get("shots"):
        try:
            import rk_draw
            r["contact_sheet"] = rk_draw.contact_sheet(r["shots"], os.path.join(out, "contact-sheet.jpg"), cols=2, width=640)
        except ImportError:
            pass
    print(json.dumps(r, ensure_ascii=False))
    sys.exit(p.returncode)


def cmd_boq(a):
    import rk_exec
    sc, _ = _load_scene(a.scene)
    out = _out(a.out, os.path.join(os.path.dirname(os.path.abspath(a.scene)), "out", "exec"))
    b = rk_exec.boq(sc)
    files = rk_exec.write_boq(b, out)
    print(open(files[1], encoding="utf-8").read())


def cmd_pack(a):
    import rk_check as K
    import rk_exec
    sc, _ = _load_scene(a.scene)
    base = os.path.dirname(os.path.abspath(a.scene))
    design = S.load_json(a.design) if a.design else (S.load_json(os.path.join(base, "design.json")) if os.path.exists(os.path.join(base, "design.json")) else None)
    out = _out(a.out, os.path.join(base, "out", "exec"))
    r = rk_exec.pack(sc, out, design, K.audit(sc), png=not a.no_png)
    print(json.dumps(r, ensure_ascii=False))


def cmd_all(a):
    import rk_check as K
    import rk_exec
    import rk_glb
    sc, warns = _load_scene(a.scene)
    base = os.path.dirname(os.path.abspath(a.scene))
    out = _out(a.out, os.path.join(base, "out"))
    design = S.load_json(a.design) if a.design else (S.load_json(os.path.join(base, "design.json")) if os.path.exists(os.path.join(base, "design.json")) else None)
    audit = K.audit(sc)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "check.json"), "w", encoding="utf-8") as f:
        json.dump(audit, f, ensure_ascii=False, indent=1)
    print(K.format_audit(audit))
    g = rk_glb.build(sc, os.path.join(out, "room.glb"), realistic=not getattr(a, "plain", False))
    v = make_viewer(sc, g["out"], os.path.join(out, "viewer"), design)
    p = rk_exec.pack(sc, os.path.join(out, "exec"), design, audit)
    print(json.dumps({"glb": g, "viewer": v["open"], "pack": p["index"], "contact_sheet": p["contact_sheet"]}, ensure_ascii=False))
    sys.exit(2 if audit["errors"] else 0)


def main():
    ap = argparse.ArgumentParser(prog="roomkit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("new"); p.add_argument("dir"); p.add_argument("--id", default="room"); p.add_argument("--label"); p.add_argument("--use", default="living"); p.set_defaults(fn=cmd_new)
    p = sp.add_parser("grid"); p.add_argument("photo"); p.add_argument("--out"); p.add_argument("--step", type=int); p.set_defaults(fn=cmd_grid)
    p = sp.add_parser("zoom"); p.add_argument("photo"); p.add_argument("--at", action="append", required=True); p.add_argument("--r", type=int, default=60); p.add_argument("--out"); p.set_defaults(fn=cmd_zoom)
    p = sp.add_parser("measure"); p.add_argument("spec"); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_measure)
    p = sp.add_parser("validate"); p.add_argument("file"); p.add_argument("--design"); p.set_defaults(fn=cmd_validate)
    p = sp.add_parser("score"); p.add_argument("design"); p.set_defaults(fn=cmd_score)
    p = sp.add_parser("check"); p.add_argument("scene"); p.add_argument("--json", action="store_true"); p.add_argument("--out"); p.set_defaults(fn=cmd_check)
    p = sp.add_parser("plan"); p.add_argument("scene"); p.add_argument("--out"); p.add_argument("--mode", default="furniture", choices=["furniture", "setting-out", "lighting"]); p.add_argument("--no-png", action="store_true"); p.set_defaults(fn=cmd_plan)
    p = sp.add_parser("elevation"); p.add_argument("scene"); p.add_argument("--wall", required=True, choices=list("NESW")); p.add_argument("--out"); p.add_argument("--no-png", action="store_true"); p.set_defaults(fn=cmd_elevation)
    p = sp.add_parser("build"); p.add_argument("scene"); p.add_argument("--out")
    p.add_argument("--plain", action="store_true", help="flat colours only (no photo-scanned textures, no contact shadows)")
    p.set_defaults(fn=cmd_build)
    p = sp.add_parser("viewer"); p.add_argument("scene"); p.add_argument("--glb"); p.add_argument("--design"); p.add_argument("--out"); p.set_defaults(fn=cmd_viewer)
    p = sp.add_parser("refsheet"); p.add_argument("url"); p.add_argument("--out"); p.add_argument("--max", type=int, default=12); p.set_defaults(fn=cmd_refsheet)
    p = sp.add_parser("preview"); p.add_argument("viewer"); p.add_argument("--out"); p.add_argument("--views", default="persp-sw,persp-ne,top,walk-door,walk-far"); p.add_argument("--xr", action="store_true"); p.set_defaults(fn=cmd_preview)
    p = sp.add_parser("boq"); p.add_argument("scene"); p.add_argument("--out"); p.set_defaults(fn=cmd_boq)
    p = sp.add_parser("pack"); p.add_argument("scene"); p.add_argument("--design"); p.add_argument("--out"); p.add_argument("--no-png", action="store_true"); p.set_defaults(fn=cmd_pack)
    p = sp.add_parser("all"); p.add_argument("scene"); p.add_argument("--design"); p.add_argument("--out")
    p.add_argument("--plain", action="store_true", help="flat colours in the 3D model"); p.set_defaults(fn=cmd_all)
    a = ap.parse_args()
    try:
        a.fn(a)
    except S.SceneError as e:
        print(str(e), file=sys.stderr)
        sys.exit(3)


if __name__ == "__main__":
    main()
