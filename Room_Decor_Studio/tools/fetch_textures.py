#!/usr/bin/env python3
"""Rebuild the PBR texture library of room-makeover (assets/textures/) from CC0 sources.

Maintainer tool, not used at run time: `roomkit build` only reads the prepared files. Needs network access,
Pillow and numpy. Every source is CC0 (public domain): Poly Haven (polyhaven.com) and ambientCG
(ambientcg.com). The prepared files are written with a library.json that records, per set, the source,
page, authors, real-world size, and the numbers the builder needs.

What "prepared" means, and why:
- colour: turned into a detail map whose average is a neutral grey of known linear value `mean`. The
  builder multiplies it by the item's own colour / mean, so a wardrobe keeps the colour the design chose
  (scene.json) while showing real oak grain; the same oak set serves light oak and dark walnut tints.
  Contrast is reduced as much as needed to keep most pixels below white, or to the set's `contrast`.
- normal: OpenGL convention (+Y up, as glTF expects), copied as JPG.
- orm: glTF layout R = occlusion, G = roughness, B = metalness (0). G is rescaled to an average of 0.9 so the
  builder can set a material's own roughness with roughnessFactor = preset / 0.9 (factor must stay <= 1).

    python3 fetch_textures.py [--out ../skills/room-makeover/assets/textures] [--only wood,linen]
"""
import argparse
import datetime
import io
import json
import os
import sys
import urllib.request
import zipfile

try:
    import numpy as np
    from PIL import Image
except ImportError:
    sys.exit("needs Pillow and numpy: pip install pillow numpy")

UA = {"User-Agent": "roomkit-texture-fetch/1.0"}  # Poly Haven refuses Python's default agent
HERE = os.path.dirname(os.path.abspath(__file__))

# key: role in the builder; size = colour/normal px; mean = target linear average of the colour map
SETS = {
    "wood":     {"src": "polyhaven", "id": "oak_veneer_01",     "size": 1024, "mean": 0.55, "normal_scale": 0.6, "contrast": 0.8,
                 "use": "furniture wood (preset wood): wardrobes, tables, frames, slats; tinted per item"},
    "linen":    {"src": "polyhaven", "id": "rough_linen",       "size": 512,  "mean": 0.80, "normal_scale": 1.0,
                 "use": "upholstery, curtains, cushions (preset fabric)"},
    "cotton":   {"src": "polyhaven", "id": "cotton_jersey",     "size": 512,  "mean": 0.85, "normal_scale": 0.8,
                 "use": "bed linen and pillows"},
    "leather":  {"src": "polyhaven", "id": "leather_white",     "size": 512,  "mean": 0.80, "normal_scale": 0.8,
                 "use": "leather upholstery (preset leather)"},
    "plaster":  {"src": "polyhaven", "id": "plastered_wall_04", "size": 512,  "mean": 0.88, "normal_scale": 0.35, "contrast": 0.3,
                 "use": "painted walls and ceilings (presets paint, plaster)"},
    "laminate": {"src": "polyhaven", "id": "laminate_floor_02", "size": 1024, "mean": 0.55, "normal_scale": 0.5,
                 "use": "wood, parquet, laminate and vinyl floors"},
    "marble":   {"src": "ambientcg", "id": "Marble021",         "size": 1024, "mean": 0.85, "normal_scale": 0.25,
                 "size_m": [1.0, 1.0],
                 "use": "porcelain, ceramic, marble and stone floors; marble surfaces"},
}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def srgb_to_lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)


def fetch_polyhaven(asset_id):
    info = json.loads(get(f"https://api.polyhaven.com/info/{asset_id}"))
    files = json.loads(get(f"https://api.polyhaven.com/files/{asset_id}"))
    pick = lambda k: get(files[k]["1k"]["jpg"]["url"])
    maps = {"color": pick("Diffuse"), "normal": pick("nor_gl"), "arm": pick("arm")}
    dims = info.get("dimensions") or [1000, 1000]
    return maps, {"page": f"https://polyhaven.com/a/{asset_id}", "authors": sorted((info.get("authors") or {}).keys()),
                  "size_m": [round(dims[0] / 1000, 3), round(dims[1] / 1000, 3)]}


def fetch_ambientcg(asset_id):
    z = zipfile.ZipFile(io.BytesIO(get(f"https://ambientcg.com/get?file={asset_id}_1K-JPG.zip")))
    name = lambda suffix: next(n for n in z.namelist() if n.endswith(suffix))
    maps = {"color": z.read(name("_Color.jpg")), "normal": z.read(name("_NormalGL.jpg")),
            "rough": z.read(name("_Roughness.jpg"))}
    return maps, {"page": f"https://ambientcg.com/view?id={asset_id}", "authors": ["ambientCG (Lennart Demes)"]}


def prepare(key, spec, out):
    maps, meta = (fetch_polyhaven if spec["src"] == "polyhaven" else fetch_ambientcg)(spec["id"])
    size = spec["size"]
    col = np.asarray(Image.open(io.BytesIO(maps["color"])).convert("RGB").resize((size, size), Image.LANCZOS),
                     dtype=np.float64) / 255.0
    lin = srgb_to_lin(col)
    avg = lin.reshape(-1, 3).mean(axis=0)
    rel = lin / avg                                       # 1.0 = average, per channel: hue goes to the tint
    dev = rel - 1.0
    p99 = float(np.percentile(dev.max(axis=2), 99))
    k = min(spec.get("contrast", 1.0), (1.0 / spec["mean"] - 1.0) / max(p99, 1e-6))  # keep 99% of pixels below white
    # "contrast" < 1 calms a set on purpose: a painted wall is smoother than the plaster it was scanned from
    detail = spec["mean"] * (1.0 + k * dev)
    Image.fromarray((lin_to_srgb(detail) * 255 + 0.5).astype(np.uint8)).save(
        os.path.join(out, f"{key}_color.jpg"), quality=85, optimize=True)
    nrm = Image.open(io.BytesIO(maps["normal"])).convert("RGB").resize((min(size, 512), min(size, 512)), Image.LANCZOS)
    nrm.save(os.path.join(out, f"{key}_normal.jpg"), quality=88, optimize=True)
    if "arm" in maps:
        arm = np.asarray(Image.open(io.BytesIO(maps["arm"])).convert("RGB").resize((512, 512), Image.LANCZOS), dtype=np.float64) / 255
        occ, rough = arm[..., 0], arm[..., 1]
    else:
        rough = np.asarray(Image.open(io.BytesIO(maps["rough"])).convert("L").resize((512, 512), Image.LANCZOS), dtype=np.float64) / 255
        occ = np.ones_like(rough)
    rough_mean_src = float(rough.mean())
    rough = np.clip(0.9 + (rough - rough_mean_src) * min(1.0, 0.1 / max(1e-6, float(np.percentile(np.abs(rough - rough_mean_src), 99)))), 0, 1)
    orm = np.stack([occ, rough, np.zeros_like(rough)], axis=2)
    Image.fromarray((orm * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, f"{key}_orm.jpg"), quality=88, optimize=True)
    return {
        "source": spec["src"], "id": spec["id"], "page": meta["page"], "license": "CC0 1.0 (public domain)",
        "authors": meta["authors"], "size_m": spec.get("size_m") or meta.get("size_m") or [1.0, 1.0],
        "mean": spec["mean"], "contrast_kept": round(k, 3), "rough_mean": 0.9, "rough_source_mean": round(rough_mean_src, 3),
        "normal_scale": spec["normal_scale"], "use": spec["use"],
        "files": {"color": f"{key}_color.jpg", "normal": f"{key}_normal.jpg", "orm": f"{key}_orm.jpg"},
        "fetched": datetime.date.today().isoformat(),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(HERE, "..", "skills", "room-makeover", "assets", "textures"))
    ap.add_argument("--only", default="", help="comma-separated keys to refresh")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    lib_path = os.path.join(a.out, "library.json")
    lib = json.load(open(lib_path)) if os.path.exists(lib_path) else {}
    keys = [k for k in SETS if not a.only or k in a.only.split(",")]
    for k in keys:
        lib[k] = prepare(k, SETS[k], a.out)
        sizes = sum(os.path.getsize(os.path.join(a.out, f)) for f in lib[k]["files"].values())
        print(f"{k:9s} {SETS[k]['id']:20s} {lib[k]['size_m']} m  contrast {lib[k]['contrast_kept']}  {sizes // 1024} KB")
    json.dump(lib, open(lib_path, "w"), indent=1)
    print("wrote", lib_path)


if __name__ == "__main__":
    main()
