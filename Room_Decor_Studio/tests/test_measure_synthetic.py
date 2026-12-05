#!/usr/bin/env python3
"""Accuracy test for measuring a room from photos (room-capture / roomkit measure).

Builds an empty 4.60 x 3.80 x 2.80 m room (60 cm floor tiles, a 2.00 x 1.40 m rug, an A4 sheet), renders two
"phone photos" (1600x1200, 65 deg vertical FOV, eye 1.5 m) with the viewer, gets the true pixel position of
known points from the renderer, and measures:
  photo A (from the south-west, looking north-east) -> room width  = NW-NE floor line (truth 4.576 m)
  photo B (from the north-west, looking south-east) -> room depth  = NE-SE floor line (truth 3.776 m)
(the visible floor line is the skirting face, 12 mm proud of each wall).

Each photo is measured with three references:
  a4    - rect 0.297 x 0.210 (small object)          -> expected to be unusable at room scale; the tool must SAY so
  rug   - rect 2.00 x 1.40 (large known object)      -> 95th percentile error < 10 cm with +/-2 px clicks
  tiles - 10 grout crossings, least squares          -> 95th percentile error < 5 cm with +/-2 px clicks
at three levels: exact pixels (the maths), 200 trials with +/-2 px (95%) click noise (sensitivity, and whether
the tool's own +/- is honest), and the photos are
kept so the reading can be repeated by eye with `roomkit grid/zoom`.

Needs node + playwright (Chromium). Usage: python3 test_measure_synthetic.py [workdir]
"""
import json
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "skills", "room-makeover", "scripts")
sys.path.insert(0, SCRIPTS)
from rk_measure import measure  # noqa: E402

W, D, C = 4.60, 3.80, 2.80
TILE = 0.6
SKIRT = 0.012
A4 = (2.0, 3.1, 0.297, 0.210)   # centre x, z, size along x, size along z
RUG = (1.5, 1.3, 2.0, 1.4)      # x0, z0, size along x, size along z
CAM = {"w": 1600, "h": 1200}

SCENE = {
    "project": "measure-test",
    "room": {"id": "empty", "label": "empty", "use": "living", "size": {"w": W, "d": D}, "ceiling": C,
             "doors": [{"id": "d1", "wall": "S", "pos": 3.6, "width": 0.9, "height": 2.1, "main": True}],
             "windows": [{"id": "w1", "wall": "N", "pos": 2.3, "width": 1.4, "sill": 0.9, "head": 2.2}]},
    "finishes": {"floor": {"finish": "tiles", "color": "#e4ddd2", "tile": [TILE, TILE]},
                 "walls": {"default": {"finish": "paint", "color": "#eeeae3"}}},
    "items": [
        {"id": "rug", "type": "rug", "x": RUG[0], "z": RUG[1], "w": RUG[2], "d": RUG[3], "pattern": "plain", "color": "#3d5a80"},
        {"id": "a4", "type": "box", "label": "A4", "x": A4[0] - A4[2] / 2, "z": A4[1] - A4[3] / 2,
         "w": A4[2], "d": A4[3], "h": 0.002, "color": "#ffffff"}],
    "lights": [],
}

PHOTOS = {
    "A": {"q": "view=walk&pos=0.3,0.3&yaw=33&pitch=-17&eye=1.5&fov=65",
          "pts": {"NW": (SKIRT, D - SKIRT), "NE": (W - SKIRT, D - SKIRT)}, "truth": W - 2 * SKIRT},
    "B": {"q": "view=walk&pos=0.3,3.5&yaw=115&pitch=-17&eye=1.5&fov=65",
          "pts": {"NE": (W - SKIRT, D - SKIRT), "SE": (W - SKIRT, SKIRT)}, "truth": D - 2 * SKIRT},
}


def rect(x0, z0, w, d):
    return [(x0, z0), (x0 + w, z0), (x0 + w, z0 + d), (x0, z0 + d)]  # BL BR TR TL


A4_RECT = rect(A4[0] - A4[2] / 2, A4[1] - A4[3] / 2, A4[2], A4[3])
RUG_RECT = rect(*RUG)


def grid_points():
    out = []
    for i in range(1, int(W / TILE) + 1):
        for j in range(1, int(D / TILE) + 1):
            x, z = round(i * TILE, 3), round(j * TILE, 3)
            if x >= W - 0.05 or z >= D - 0.05:
                continue
            if RUG[0] - 0.05 <= x <= RUG[0] + RUG[2] + 0.05 and RUG[1] - 0.05 <= z <= RUG[1] + RUG[3] + 0.05:
                continue
            out.append((x, z))
    return out


def spread(cands, k):
    """Farthest-point sampling: the k most spread-out points (what a careful person would click)."""
    if len(cands) <= k:
        return cands
    pick = [max(cands, key=lambda p: p[1])]
    while len(pick) < k:
        pick.append(max((c for c in cands if c not in pick), key=lambda c: min((c[1][0] - q[1][0]) ** 2 + (c[1][1] - q[1][1]) ** 2 for q in pick)))
    return pick


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"failed: {' '.join(cmd)}\n{r.stdout}\n{r.stderr}")
    return r.stdout


def inside(p, margin=25):
    return p[2] < 1 and margin <= p[0] <= CAM["w"] - margin and margin <= p[1] <= CAM["h"] - margin


def main():
    work = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="rk-measure-")
    os.makedirs(work, exist_ok=True)
    scene_p = os.path.join(work, "scene.json")
    with open(scene_p, "w") as f:
        json.dump(SCENE, f)
    rk = os.path.join(SCRIPTS, "roomkit.py")
    run([sys.executable, rk, "build", scene_p])
    run([sys.executable, rk, "viewer", scene_p])
    viewer = os.path.join(work, "out", "viewer")
    grid = grid_points()
    report, ok = {}, True
    rnd = random.Random(7)
    for name, ph in PHOTOS.items():
        names = list(ph["pts"])
        pts3 = [[x, 0.002, z] for x, z in A4_RECT] + [[x, 0.004, z] for x, z in RUG_RECT] + \
               [[x, 0.0, z] for x, z in ph["pts"].values()] + [[x, 0.0, z] for x, z in grid]
        out_png = os.path.join(work, f"photo-{name}.png")
        px = json.loads(run(["node", os.path.join(HERE, "synth_photo.mjs"), viewer, ph["q"], out_png,
                             json.dumps(pts3), f"{CAM['w']}x{CAM['h']}"]))["px"]
        a4_px, rug_px, pt_px, grid_px = px[:4], px[4:8], dict(zip(names, px[8:10])), px[10:]
        missing = [k for k, p in pt_px.items() if not inside(p)] + (["a4"] if not all(inside(p) for p in a4_px) else []) + \
                  (["rug"] if not all(inside(p) for p in rug_px) else [])
        tiles = spread([(g, p) for g, p in zip(grid, grid_px) if inside(p)], 10)
        refs = {
            "a4": {"type": "rect", "px": a4_px, "size": [A4[2], A4[3]]},
            "rug": {"type": "rect", "px": rug_px, "size": [RUG[2], RUG[3]]},
            "tiles": {"type": "points", "px": [p for _, p in tiles], "m": [list(g) for g, _ in tiles]},
        }
        res = {"photo": out_png, "truth_m": round(ph["truth"], 3), "not_in_frame": missing, "tile_points": len(tiles)}
        for rname, ref in refs.items():
            def one(rpx, ppx, samples=400):
                r = dict(ref, px=[p[:2] for p in rpx])
                spec = {"plane": "floor", "reference": r, "points": {k: v[:2] for k, v in ppx.items()},
                        "distances": [[names[0], names[1], "span"]], "pixel_error": 2}
                return measure(spec, samples=samples)["distances"][0]
            exact = one(ref["px"], pt_px)
            errs = []
            for _ in range(200):   # clicks within +/-2 px 95% of the time (sigma 1 px), as `pixel_error: 2` assumes
                j = lambda p: [p[0] + rnd.gauss(0, 1), p[1] + rnd.gauss(0, 1)]
                errs.append(abs(one([j(p) for p in ref["px"]], {k: j(v) for k, v in pt_px.items()}, samples=4)["m"] - ph["truth"]))
            errs.sort()
            e0, p95 = abs(exact["m"] - ph["truth"]), errs[int(0.95 * len(errs))]
            row = {"exact_m": exact["m"], "exact_err_cm": round(e0 * 100, 2), "tool_plus_minus_cm": round(exact["plus_minus_m"] * 100, 1),
                   "noise_median_cm": round(errs[len(errs) // 2] * 100, 1), "noise_p95_cm": round(p95 * 100, 1)}
            if rname == "a4":   # must not pass silently: the tool's own +/- has to expose it
                row["pass"] = exact["plus_minus_m"] > 0.10
            else:               # accurate, and the tool's +/- must be honest (not 2x optimistic)
                row["pass"] = e0 < 0.015 and p95 < (0.05 if rname == "tiles" else 0.10) and exact["plus_minus_m"] * 2 > p95
            ok &= row["pass"] and not missing
            res[rname] = row
        report[name] = res
    print(json.dumps({"ok": bool(ok), "work": work, "photos": report}, indent=1, ensure_ascii=False))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
