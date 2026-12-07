"""Procedural 3D model of the master bedroom (5.20 x 4.60 x 2.80 m) -> bedroom.glb
Stack: numpy + trimesh + PIL (skill: procedural-3d-glb). Units: metres, Y up.
Room frame before centring: x 0..5.2 (west->east), z 0..4.6 (north window wall -> south door wall).
Run: python3 build_bedroom.py [out.glb]
"""
import sys, json, struct, math
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFilter

RNG = np.random.default_rng(7)
L, W, H = 5.20, 4.60, 2.80          # room length (x), width (z), height (y)
TEX = 1024

# ---------------------------------------------------------------- textures
def fbm(h, w, octaves=6, base=4, seed=0, stretch=(1, 1)):
    r = np.random.default_rng(seed); out = np.zeros((h, w), np.float32); amp, tot = 1.0, 0.0
    for o in range(octaves):
        sh = max(2, int(base * 2 ** o / stretch[0])); sw = max(2, int(base * 2 ** o / stretch[1]))
        n = r.random((sh, sw)).astype(np.float32)
        im = Image.fromarray((n * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out += amp * np.asarray(im, np.float32) / 255; tot += amp; amp *= 0.5
    out /= tot; return (out - out.min()) / (np.ptp(out) + 1e-6)

def to_img(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))

def lerp_col(t, c0, c1):
    t = np.clip(t, 0, 1)[..., None]; return np.array(c0) * (1 - t) + np.array(c1) * t

def tex_wood(seed=1):
    h = w = TEX; y = np.linspace(0, 1, h)[:, None] * np.ones((1, w))
    n = fbm(h, w, 5, 3, seed); streak = fbm(h, w, 6, 6, seed + 1, stretch=(1, 14))
    rings = 0.5 + 0.5 * np.sin(2 * np.pi * (y * 46 + n * 3.0))
    fine = fbm(h, w, 3, 96, seed + 2, stretch=(1, 24))
    t = 0.25 * rings ** 2 + 0.45 * streak + 0.2 * fine + 0.1 * n
    return to_img(lerp_col(t, (0.36, 0.25, 0.17), (0.52, 0.37, 0.25)))

def tex_linen(seed=2):
    h = w = TEX; x = np.arange(w)[None, :]; y = np.arange(h)[:, None]
    thread = 0.5 + 0.25 * np.sin(x * 2 * np.pi / 5.0) + 0.25 * np.sin(y * 2 * np.pi / 4.0)
    slub = fbm(h, w, 5, 8, seed, stretch=(1, 20)); n = fbm(h, w, 4, 4, seed + 1)
    v = 0.80 + 0.08 * thread + 0.10 * slub + 0.04 * n
    return to_img(np.repeat(v[..., None], 3, 2))

def tex_plaster(seed=3):
    n = fbm(TEX, TEX, 7, 4, seed); v = 0.93 + 0.07 * n
    return to_img(np.repeat(v[..., None], 3, 2))

def tex_travertine(seed=4):
    h = w = TEX; n = fbm(h, w, 6, 3, seed, stretch=(1, 6)); m = fbm(h, w, 6, 6, seed + 1)
    y = np.linspace(0, 1, h)[:, None]
    bands = 0.5 + 0.5 * np.sin(2 * np.pi * (y * 9 + n * 1.5))
    t = 0.55 * bands + 0.45 * m
    img = lerp_col(t, (0.62, 0.57, 0.50), (0.82, 0.77, 0.69))
    pores = (fbm(h, w, 3, 64, seed + 2, stretch=(1, 3)) > 0.82)
    img[pores] *= 0.78
    return to_img(img)

def tex_floor(seed=5):
    # 1.2 m tile repeat: two 1.2 x 0.6 porcelain planks, 3 mm grout
    h = w = TEX; n = fbm(h, w, 6, 3, seed); v = fbm(h, w, 6, 5, seed + 1, stretch=(1, 4))
    img = lerp_col(0.6 * n + 0.4 * v, (0.56, 0.52, 0.47), (0.70, 0.66, 0.61))
    g = 3
    img[:g, :] = img[h // 2 - g // 2:h // 2 + g // 2 + 1, :] = (0.40, 0.37, 0.34)
    img[:, :g] = (0.40, 0.37, 0.34)
    return to_img(img)

def tex_rug(seed=6):
    h = w = TEX; n = fbm(h, w, 7, 3, seed); s = fbm(h, w, 6, 5, seed + 1, stretch=(1, 8))
    pile = fbm(h, w, 2, 256, seed + 2)
    t = 0.5 * n + 0.35 * s + 0.15 * pile
    img = lerp_col(t, (0.38, 0.36, 0.34), (0.72, 0.69, 0.64))
    img *= (0.88 + 0.12 * fbm(h, w, 5, 4, seed + 3))[..., None]
    b = 22; img[:b, :] *= 0.7; img[-b:, :] *= 0.7; img[:, :b] *= 0.7; img[:, -b:] *= 0.7
    return to_img(img)

def tex_art(seed=7):
    w, h = TEX, TEX // 2
    n = fbm(h, w, 7, 4, seed); c = fbm(h, w, 4, 64, seed + 1)
    img = lerp_col(0.7 * n + 0.3 * c, (0.55, 0.49, 0.42), (0.80, 0.74, 0.66))
    def block(x0, y0, x1, y1, col, k):
        sub = img[y0:y1, x0:x1]; t = (0.6 + 0.4 * n[y0:y1, x0:x1])[..., None]
        img[y0:y1, x0:x1] = sub * (1 - k) + np.array(col) * t * k
    block(0, 60, 430, 470, (0.24, 0.17, 0.12), 0.9)
    block(330, 0, 760, 300, (0.62, 0.55, 0.47), 0.6)
    block(560, 220, 780, 512, (0.10, 0.09, 0.08), 0.85)
    block(780, 120, 1024, 400, (0.40, 0.31, 0.22), 0.7)
    block(120, 300, 620, 330, (0.72, 0.56, 0.30), 0.7)          # gold strip
    cr = fbm(h, w, 2, 128, seed + 3) > 0.7; img[cr] *= 0.88      # craquelure
    return to_img(img)

def tex_mountains(seed=8):
    w, h = TEX, TEX * 9 // 16; y = np.linspace(0, 1, h)[:, None]
    img = lerp_col(np.repeat(y, w, 1), (0.42, 0.55, 0.70), (0.86, 0.80, 0.74))
    r = np.random.default_rng(seed)
    for k, (base, amp, col) in enumerate([(0.42, 0.30, (0.62, 0.66, 0.72)), (0.55, 0.28, (0.40, 0.44, 0.50)),
                                          (0.72, 0.18, (0.22, 0.24, 0.27)), (0.88, 0.08, (0.12, 0.13, 0.12))]):
        prof = fbm(1, w, 6, 3, seed + k)[0]; ridge = base - amp * (prof ** 1.6)
        yy = np.linspace(0, 1, h)[:, None]; mask = yy > ridge[None, :]
        shade = np.clip((yy - ridge[None, :]) * 6, 0, 1)
        layer = np.array(col) * (1 - 0.25 * shade[..., None])
        if k < 2:
            snow = (yy - ridge[None, :] < 0.012 + 0.03 * fbm(h, w, 4, 16, seed + 9)) & (ridge[None, :] < base - amp * 0.45) & mask
            layer = np.where(snow[..., None], np.array((0.92, 0.93, 0.95)), layer)
        img = np.where(mask[..., None], layer, img)
    return to_img(img)

def tex_city(seed=9):
    w, h = 1536, 768; y = np.linspace(0, 1, h)[:, None]
    img = lerp_col(np.repeat(y, w, 1) / 0.6, (0.70, 0.74, 0.80), (0.95, 0.86, 0.76))
    im = to_img(img); d = ImageDraw.Draw(im); r = np.random.default_rng(seed)
    for layer, (hor, col, hmax) in enumerate([(0.62, (172, 172, 178), 0.20), (0.68, (140, 138, 142), 0.18),
                                               (0.76, (104, 100, 102), 0.14), (0.86, (70, 66, 66), 0.10)]):
        x = 0
        while x < w:
            bw = int(r.integers(18, 70)); bh = r.uniform(0.02, hmax) * h; top = int(hor * h - bh)
            d.rectangle([x, top, x + bw, h], fill=col)
            if layer >= 2:
                for wy in range(top + 6, int(hor * h + 40), 9):
                    for wx in range(x + 4, x + bw - 4, 8):
                        if r.random() < 0.18: d.rectangle([wx, wy, wx + 2, wy + 3], fill=(255, 214, 150))
            x += bw + int(r.integers(0, 6))
    d.rectangle([0, int(0.9 * h), w, h], fill=(60, 56, 54))
    return im.filter(ImageFilter.GaussianBlur(1.2))

PALETTE = {  # small solid-colour items share one palette texture (one draw call)
    'book1': (0.82, 0.78, 0.70), 'book2': (0.36, 0.27, 0.20), 'book3': (0.55, 0.50, 0.44), 'book4': (0.15, 0.14, 0.13),
    'book5': (0.70, 0.60, 0.48), 'white': (0.92, 0.91, 0.88), 'cream': (0.86, 0.81, 0.72), 'beige': (0.74, 0.67, 0.57),
    'taupe': (0.52, 0.46, 0.40), 'grey': (0.45, 0.45, 0.46), 'char': (0.20, 0.20, 0.21), 'navy': (0.20, 0.24, 0.32),
    'brown': (0.38, 0.27, 0.19), 'black': (0.06, 0.06, 0.06), 'ceramic': (0.27, 0.21, 0.17), 'sand': (0.78, 0.71, 0.60),
}
PKEYS = list(PALETTE)
def tex_palette():
    im = Image.new('RGB', (len(PKEYS) * 16, 16))
    for i, k in enumerate(PKEYS):
        im.paste(tuple(int(c * 255) for c in PALETTE[k]), (i * 16, 0, i * 16 + 16, 16))
    return im
def pal_uv(key):
    i = PKEYS.index(key); return ((i + 0.5) / len(PKEYS), 0.5)

# ---------------------------------------------------------------- materials
PBR = trimesh.visual.material.PBRMaterial
def M(name, color=(1, 1, 1), tex=None, rough=0.8, metal=0.0, alpha=1.0, emissive=None, etex=None, double=False):
    kw = dict(name=name, baseColorFactor=[*color, alpha], roughnessFactor=rough, metallicFactor=metal, doubleSided=double)
    if tex is not None: kw['baseColorTexture'] = tex
    if alpha < 1: kw['alphaMode'] = 'BLEND'
    if emissive is not None: kw['emissiveFactor'] = list(emissive)
    if etex is not None: kw['emissiveTexture'] = etex
    return PBR(**kw)

import io
def jpg(im, q=88):
    b = io.BytesIO(); im.convert('RGB').save(b, 'JPEG', quality=q); b.seek(0); return Image.open(b)
print('textures...', flush=True)
T = dict(wood=tex_wood(), linen=tex_linen(), plaster=tex_plaster(), stone=tex_travertine(), floor=tex_floor(),
         rug=tex_rug(), art=tex_art(), tv=tex_mountains(), city=tex_city(), pal=tex_palette())
T = {k: (v if k == 'pal' else jpg(v)) for k, v in T.items()}
# ---- real scanned PBR sets (CC0, Poly Haven / ambientCG; run fetch_textures.py once)
import os
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'textures_src')
def _ld(name, kind, size, mode='RGB'):
    p = os.path.join(SRC, name, kind + '.jpg')
    return Image.open(p).convert(mode).resize((size, size), Image.LANCZOS) if os.path.exists(p) else None
def gray_albedo(im, level=0.80, contrast=1.0):
    a = np.asarray(im.convert('L'), np.float32) / 255; a = level + (a - a.mean()) * contrast
    return to_img(np.repeat(a[..., None], 3, 2))
def orm_img(name, size, rough_mul=1.0, rough_add=0.0, ao_strength=1.0):
    r = _ld(name, 'rough', size, 'L'); ao = _ld(name, 'ao', size, 'L')
    r = np.asarray(r, np.float32) / 255 if r is not None else np.full((size, size), 0.8, np.float32)
    ao = np.asarray(ao, np.float32) / 255 if ao is not None else np.ones((size, size), np.float32)
    ao = 1 - (1 - ao) * ao_strength; r = np.clip(r * rough_mul + rough_add, 0.04, 1)
    return to_img(np.stack([ao, r, np.zeros_like(r)], 2))
def S(mat_name, src, color=(1, 1, 1), gray=None, csize=1024, nsize=1024, rough_mul=1.0, rough_add=0.0,
      alpha=1.0, double=False, albedo=None, normal=None, orm=None, ao_strength=1.0):
    alb = albedo or _ld(src, 'color', csize)
    if gray is not None and albedo is None: alb = gray_albedo(alb, *gray)
    kw = dict(name=mat_name, baseColorFactor=[*color, alpha], baseColorTexture=jpg(alb, 90), roughnessFactor=1.0,
              metallicFactor=0.0, doubleSided=double, normalTexture=jpg(normal or _ld(src, 'normal', nsize), 92))
    o = jpg(orm or orm_img(src, nsize, rough_mul, rough_add, ao_strength), 92)
    kw['metallicRoughnessTexture'] = o; kw['occlusionTexture'] = o
    if alpha < 1: kw['alphaMode'] = 'BLEND'
    return PBR(**kw)

def height_to_normal(hgt, strength):
    gy, gx = np.gradient(hgt.astype(np.float32)); nx, ny = -gx * strength, gy * strength
    n = np.stack([nx, ny, np.ones_like(nx)], 2); n /= np.linalg.norm(n, axis=2, keepdims=True)
    return to_img(n * 0.5 + 0.5)

def stone_set(size=2048):
    # polished scan has a flat normal map; the design shows a textured, honed/cleft stone: build relief from
    # the stone's own tone (veins sit lower), open pores and a soft large-scale undulation
    c = _ld('travertine_wall', 'color', size); lum = np.asarray(c.convert('L'), np.float32) / 255
    blur = np.asarray(c.convert('L').filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
    pores = fbm(size, size, 3, 160, 21, stretch=(1, 3)); pores = np.clip((pores - 0.80) * 5, 0, 1)
    hgt = 0.6 * blur + 0.25 * fbm(size, size, 6, 3, 22, stretch=(1, 4)) - 0.5 * pores
    orm = np.asarray(orm_img('travertine_wall', size, 1.0, 0.25), np.float32) / 255
    orm[..., 0] = np.clip(1 - 0.35 * pores, 0, 1); orm[..., 1] = np.clip(orm[..., 1] + 0.2 * pores, 0, 1)
    alb = np.asarray(c, np.float32) / 255; g = alb.mean(2, keepdims=True); alb = (g + (alb - g) * 0.35) * (1 - 0.12 * pores)[..., None]
    return to_img(alb), height_to_normal(hgt, 60.0), to_img(orm)

def floor_set(size=2048):
    # 1.2 m repeat = two 1.20 x 0.60 honed travertine-look tiles, 3 mm grout grooves
    c = np.asarray(_ld('travertine_floor', 'color', size), np.float32) / 255
    g = c.mean(2, keepdims=True); c = g + (c - g) * 0.45                         # calm the beige towards warm grey
    c = c * np.array((0.93, 0.90, 0.86)) * 0.95
    lum = np.asarray(_ld('travertine_floor', 'color', size).convert('L').filter(ImageFilter.GaussianBlur(2)), np.float32) / 255
    nm = np.asarray(height_to_normal(lum + 0.15 * fbm(size, size, 5, 4, 31), 6.0), np.float32) / 255   # honed: faint relief
    orm = np.asarray(orm_img('travertine_floor', size, 0.55, 0.0), np.float32) / 255
    gw = max(2, size // 400); half = size // 2
    for sl in (np.s_[:gw, :], np.s_[half - gw // 2:half + gw - gw // 2, :], np.s_[:, :gw]):
        c[sl] = (0.42, 0.39, 0.36); orm[sl][..., 1] = 0.95; orm[sl][..., 0] = 0.6
    # bevel normals at grout edges
    for rows, sgn in ((np.s_[gw:gw + 2, :], 1), (np.s_[half - gw // 2 - 2:half - gw // 2, :], -1),
                      (np.s_[half + gw - gw // 2:half + gw - gw // 2 + 2, :], 1), (np.s_[size - 2:, :], -1)):
        nm[rows][..., 1] = 0.5 + 0.35 * sgn
    return to_img(c), to_img(nm), to_img(orm)

def rug_set(size=2048):
    pat = np.asarray(T['rug'].resize((size, size), Image.LANCZOS), np.float32) / 255
    def tiled(kind, mode):
        im = _ld('carpet', kind, size // 2, mode); a = np.asarray(im, np.float32) / 255
        return np.tile(a, (2, 2) + ((1,) if a.ndim == 3 else ()))
    lum = tiled('color', 'L'); lum = 0.75 + (lum - lum.mean()) * 1.3
    alb = pat * lum[..., None]
    rough = np.clip(tiled('rough', 'L') * 1.0 + 0.1, 0, 1); ao = tiled('ao', 'L')
    return to_img(alb), to_img(tiled('normal', 'RGB')), to_img(np.stack([ao, rough, np.zeros_like(ao)], 2))

def leaf_tex(c_dark, c_light, size=512, seed=40):
    y, x = np.mgrid[0:size, 0:size] / (size - 1); t = 1 - y                       # t: 0 base -> 1 tip (uv v up)
    half = 0.48 * np.sin(np.pi * np.clip(t, 0, 1)) ** 0.8 * (1 - 0.25 * t)       # leaf outline (half width)
    d = np.abs(x - 0.5); inside = d < half
    vein = np.exp(-((x - 0.5) / 0.012) ** 2)                                     # midrib
    lat = np.abs(np.sin((t * 9 - d * 6) * np.pi)) ; side = np.exp(-(lat / 0.08) ** 2) * (d < half * 0.9)
    shade = 0.75 + 0.25 * (1 - d / (half + 1e-3)) + 0.1 * fbm(size, size, 4, 8, seed)
    col = lerp_col(np.clip(shade - 0.5, 0, 1) * 1.6, c_dark, c_light) * shade[..., None] * 0.9
    col = col * (1 - 0.15 * side)[..., None] + np.array(c_light) * (0.35 * vein)[..., None]
    rgba = np.concatenate([np.clip(col, 0, 1), inside[..., None].astype(np.float32)], 2)
    return Image.fromarray((rgba * 255).astype(np.uint8), 'RGBA')
def art_normal(size=1024):
    a = np.asarray(T['art'].convert('L').resize((size, size // 2)), np.float32) / 255
    weave = np.asarray(_ld('linen', 'normal', 512), np.float32)[:size // 2, :] if _ld('linen', 'normal', 512) is not None else None
    hgt = 0.5 * a + 0.4 * fbm(size // 2, size, 5, 16, 41)                         # impasto brush relief
    n = np.asarray(height_to_normal(hgt, 25.0), np.float32) / 255
    if weave is not None: n = np.clip(n + (np.tile(weave, (1, 2, 1)) / 255 - 0.5) * 0.5, 0, 1)
    return to_img(n)
print('PBR sets...', flush=True)
_f = floor_set(); _r = rug_set(); _s = stone_set()
MAT = {
    'wall': S('wall_paint_greige', 'wallpaint', (0.86, 0.81, 0.75), gray=(0.95, 1.0), csize=2048, nsize=1024, rough_mul=1.0),
    'ceiling': S('ceiling_paint', 'plaster', (0.94, 0.92, 0.89), gray=(0.95, 0.4), csize=1024, rough_mul=1.0),
    'floor': S('floor_travertine_honed', None, albedo=_f[0], normal=_f[1], orm=_f[2]),
    'stone': S('stone_travertine_wall', None, (0.84, 0.78, 0.71), albedo=_s[0], normal=_s[1], orm=_s[2]),
    'walnut': S('wood_walnut_veneer', 'walnut', (0.82, 0.74, 0.68), csize=2048, nsize=1024, rough_mul=0.9),
    'lacquer': M('lacquer_greige', (0.86, 0.82, 0.76), None, 0.45),
    'fab_bed': S('fabric_linen_beige', 'linen', (0.84, 0.77, 0.68), gray=(0.95, 1.2)),
    'fab_white': S('fabric_linen_white', 'linen', (0.96, 0.94, 0.90), gray=(0.97, 1.0)),
    'fab_taupe': S('fabric_velvet_taupe', 'velvet', (0.62, 0.54, 0.46), gray=(0.90, 1.4)),
    'fab_brown': S('fabric_wool_herringbone_brown', 'herringbone', (0.46, 0.35, 0.27), gray=(0.85, 1.3)),
    'drape': S('curtain_cotton_drape', 'jersey', (0.55, 0.47, 0.40), gray=(0.9, 1.3), double=True),
    'sheer': S('curtain_georgette_sheer', 'georgette', (0.98, 0.96, 0.92), gray=(0.97, 0.8), alpha=0.6, double=True),
    'rug': S('rug_wool_abstract', None, albedo=_r[0], normal=_r[1], orm=_r[2]),
    'metal': M('metal_black', (0.05, 0.05, 0.05), None, 0.4, 0.6),
    'bronze': M('metal_bronze', (0.22, 0.17, 0.12), None, 0.35, 0.8),
    'glass': M('glass_clear', (0.85, 0.92, 0.95), None, 0.05, alpha=0.12),
    'smoke': M('glass_smoked', (0.18, 0.15, 0.12), None, 0.05, alpha=0.38),
    'led': M('led_warm', (1.0, 0.82, 0.6), None, 1.0, emissive=(1.0, 0.68, 0.36)),
    'glow': M('lamp_glow', (1.0, 0.9, 0.75), None, 1.0, emissive=(1.0, 0.78, 0.50), double=True),
    'art': PBR(name='artwork_canvas', baseColorTexture=T['art'], normalTexture=jpg(art_normal(), 92), roughnessFactor=0.85, metallicFactor=0.0),
    'tv': M('tv_screen', (0.6, 0.6, 0.6), T['tv'], 0.15, emissive=(0.75, 0.75, 0.75), etex=T['tv']),
    'city': M('window_view', (0.4, 0.4, 0.4), T['city'], 1.0, emissive=(0.85, 0.85, 0.85), etex=T['city']),
    'screen': M('monitor_screen', (0.03, 0.04, 0.06), None, 0.1, emissive=(0.06, 0.08, 0.12)),
    'pal': M('palette_objects', (1, 1, 1), T['pal'], 0.7),
    'leaf': PBR(name='plant_leaf', baseColorTexture=leaf_tex((0.07, 0.17, 0.05), (0.30, 0.48, 0.18)), roughnessFactor=0.45,
                metallicFactor=0.0, doubleSided=True, alphaMode='MASK', alphaCutoff=0.5),
    'leaf_amber': PBR(name='dried_leaf_amber', baseColorTexture=leaf_tex((0.40, 0.20, 0.06), (0.78, 0.52, 0.22), seed=44),
                      roughnessFactor=0.7, metallicFactor=0.0, doubleSided=True, alphaMode='MASK', alphaCutoff=0.5),
    'twig': M('twig', (0.22, 0.15, 0.10), None, 0.9),
    'ceramic': S('ceramic_handmade_dark', 'clay', (0.34, 0.27, 0.22), gray=(0.8, 0.8), rough_mul=0.55),
    'mesh': S('chair_fabric_mesh', 'chairfabric', (0.22, 0.22, 0.23), gray=(0.8, 1.5)),
    'door': S('door_walnut_veneer', 'walnut', (0.66, 0.58, 0.52), csize=2048, nsize=1024, rough_mul=0.8),
}

# ---------------------------------------------------------------- geometry primitives
class Part:
    def __init__(s, v, f, n, uv): s.v, s.f, s.n, s.uv = np.asarray(v, float), np.asarray(f, int), np.asarray(n, float), np.asarray(uv, float)
    def xf(s, Mx):
        v = s.v @ Mx[:3, :3].T + Mx[:3, 3]; R = np.linalg.inv(Mx[:3, :3]).T
        n = s.n @ R.T; n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        return Part(v, s.f, n, s.uv)
    def mv(s, t): return s.xf(trans(t))
    def setuv(s, uv): s.uv = np.tile(np.array(uv, float), (len(s.v), 1)); return s

def trans(t): Mx = np.eye(4); Mx[:3, 3] = t; return Mx
def rot(axis, deg): return trimesh.transformations.rotation_matrix(math.radians(deg), axis)
def scale(sx, sy, sz): return np.diag([sx, sy, sz, 1.0])

def quad(o, U, V, tile=1.0, norm=False):
    o, U, V = map(lambda a: np.asarray(a, float), (o, U, V)); tile = 1.0
    v = [o, o + U, o + U + V, o + V]; n = np.cross(U, V); n /= np.linalg.norm(n)
    lu, lv = np.linalg.norm(U) / tile, np.linalg.norm(V) / tile
    if norm: return Part(v, [(0, 1, 2), (0, 2, 3)], [n] * 4, [(0, 0), (1, 0), (1, 1), (0, 1)])
    uv = [(0, 0), (lu, 0), (lu, lv), (0, lv)] if lu >= lv else [(0, 0), (0, lu), (lv, lu), (lv, 0)]
    return Part(v, [(0, 1, 2), (0, 2, 3)], [n] * 4, uv)

def merge(parts):
    vs, fs, ns, uvs, off = [], [], [], [], 0
    for p in parts:
        vs.append(p.v); fs.append(p.f + off); ns.append(p.n); uvs.append(p.uv); off += len(p.v)
    return Part(np.vstack(vs), np.vstack(fs), np.vstack(ns), np.vstack(uvs))

def box(lo, hi, tile=1.0, skip=()):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float); c = (lo + hi) / 2; h = (hi - lo) / 2; E = np.eye(3); ps = []
    for a in range(3):
        b, cc = (a + 1) % 3, (a + 2) % 3
        for s in (1, -1):
            if (a, s) in skip: continue
            U, V = 2 * h[b] * E[b], 2 * h[cc] * E[cc]
            if s < 0: U, V = V, U
            o = c + s * h[a] * E[a] - h[b] * E[b] - h[cc] * E[cc]
            ps.append(quad(o, U, V, tile))
    return merge(ps)

def _arc_samples(hh, r, k, mid=4):
    phi = np.linspace(math.pi / 4, 0, k + 1); left = -hh + r * (1 - np.tan(phi))
    middle = np.linspace(-hh + r, hh - r, mid + 2)[1:-1] if hh - r > 1e-6 else np.array([])
    return np.concatenate([left, middle, -left[::-1]])

def rbox(lo, hi, r=0.03, k=4, tile=1.0, puff=0.0):
    """rounded box (exact rounded edges) with optional top/bottom puff (cushions)."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float); c = (lo + hi) / 2; h = (hi - lo) / 2; tile = 1.0
    r = min(r, *(h * 0.999)); inner = h - r; E = np.eye(3); parts = []
    samp = [_arc_samples(h[i], r, k) for i in range(3)]
    for a in range(3):
        b, cc = (a + 1) % 3, (a + 2) % 3
        for s in (1, -1):
            sb, sc = samp[b], samp[cc]; B, C = np.meshgrid(sb, sc, indexing='ij')
            P = np.zeros(B.shape + (3,)); P[..., a] = s * h[a]; P[..., b] = B; P[..., cc] = C
            P = P.reshape(-1, 3); q = np.clip(P, -inner, inner); d = P - q
            nd = np.linalg.norm(d, axis=1, keepdims=True); nrm = d / (nd + 1e-12)
            pos = q + nrm * r
            if puff:
                fx = np.clip(1 - (pos[:, 0] / h[0]) ** 2, 0, 1); fz = np.clip(1 - (pos[:, 2] / h[2]) ** 2, 0, 1)
                pos[:, 1] *= 1 + puff * fx * fz
            nb, nc = len(sb), len(sc); idx = np.arange(nb * nc).reshape(nb, nc); f = []
            for i in range(nb - 1):
                for j in range(nc - 1):
                    A_, B_, C_, D_ = idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]
                    f += [(A_, B_, C_), (A_, C_, D_)] if s > 0 else [(A_, C_, B_), (A_, D_, C_)]
            uv = np.stack([pos[:, b], pos[:, cc]], 1) / tile
            parts.append(Part(pos + c, f, nrm, uv))
    p = merge(parts)
    if puff:  # recompute normals for puffed shape
        tm = trimesh.Trimesh(p.v, p.f, process=False); p.n = np.asarray(tm.vertex_normals)
    return p

def revolve(profile, seg=40, tile=1.0):
    pr = np.asarray(profile, float); n = len(pr); nr = np.zeros((n, 2)); tile = 1.0; circ = 2 * np.pi * max(pr[:, 0].max(), 1e-3)
    for i in range(n):
        same_next = i + 1 < n and np.allclose(pr[i + 1], pr[i]); same_prev = i > 0 and np.allclose(pr[i - 1], pr[i])
        if same_next: d = pr[i] - pr[i - 1]
        elif same_prev: d = pr[i + 1] - pr[i]
        else: d = pr[min(i + 1, n - 1)] - pr[max(i - 1, 0)]
        nr[i] = (d[1], -d[0]); nr[i] /= np.linalg.norm(nr[i]) + 1e-12
    th = np.linspace(0, 2 * np.pi, seg + 1); v, nn, uv = [], [], []
    for i in range(n):
        for t in th:
            v.append((pr[i, 0] * math.cos(t), pr[i, 1], pr[i, 0] * math.sin(t)))
            nn.append((nr[i, 0] * math.cos(t), nr[i, 1], nr[i, 0] * math.sin(t))); uv.append((t / (2 * np.pi) * circ, pr[i, 1] / tile))
    f = []; m = seg + 1
    for i in range(n - 1):
        for j in range(seg):
            a, b, c, d = i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j
            f += [(a, d, c), (a, c, b)]
    return Part(v, f, nn, uv)

def cyl(p0, p1, r, seg=16):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); d = p1 - p0; ln = np.linalg.norm(d)
    part = revolve([(0, 0), (r, 0), (r, 0), (r, ln), (r, ln), (0, ln)], seg)
    y = np.array([0, 1, 0.]); dn = d / ln; ax = np.cross(y, dn); s = np.linalg.norm(ax)
    R = np.eye(4) if s < 1e-9 else rot(ax / s, math.degrees(math.atan2(s, y @ dn)))
    if s < 1e-9 and dn[1] < 0: R = rot((1, 0, 0), 180)
    return part.xf(trans(p0) @ R)

def sphere(c, r, seg=16):
    prof = [(r * math.sin(a), -r * math.cos(a)) for a in np.linspace(0, np.pi, seg // 2 + 1)]
    return revolve(prof, seg).mv(c)

def pleat(x0, x1, y0, y1, z0, amp, period, nu=None, nv=6, sway=0.0):
    W_ = x1 - x0; nu = nu or max(8, int(W_ / period * 8)); k = 2 * np.pi / period
    xs = np.linspace(x0, x1, nu + 1); ys = np.linspace(y0, y1, nv + 1); v, n, uv = [], [], []
    for y in ys:
        for x in xs:
            a = amp * (0.75 + 0.25 * (y - y0) / (y1 - y0))
            v.append((x, y, z0 + a * math.sin(k * (x - x0)) + sway * ((y1 - y) / (y1 - y0)) ** 2))
            nn = np.array((-a * k * math.cos(k * (x - x0)), 0, 1.0)); n.append(nn / np.linalg.norm(nn))
            uv.append((x - x0, y))
    f = []; m = nu + 1
    for j in range(nv):
        for i in range(nu):
            a, b, c, d = j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i
            f += [(a, b, c), (a, c, d)]
    return Part(v, f, n, uv)

def leaf(base, direction, up, length, width):
    base, d, up = map(lambda a: np.asarray(a, float), (base, direction, up)); d /= np.linalg.norm(d)
    side = np.cross(d, up); side /= np.linalg.norm(side) + 1e-9; nrm = np.cross(side, d)
    fold = nrm * width * 0.15
    v = [base, base + d * length * 0.45 + side * width / 2, base + d * length + fold * 0.3, base + d * length * 0.45 - side * width / 2]
    v[0] = v[0] + 0; mid = base + d * length * 0.5 + fold
    v = [v[0], v[1], v[2], v[3], mid]
    f = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    return Part(v, f, [nrm] * 5, [(0.5, 0.0), (0.0, 0.45), (0.5, 1.0), (1.0, 0.45), (0.5, 0.5)])

# ---------------------------------------------------------------- scene assembly
GROUPS = {}
def add(group, mat, part, Mx=None):
    if Mx is not None: part = part.xf(Mx)
    GROUPS.setdefault(group, {}).setdefault(mat, []).append(part)

# ---- shell: floor, ceiling, walls (inward-facing so orbit viewers see in, "dollhouse")
add('Floor', 'floor', quad((0, 0, W), (L, 0, 0), (0, 0, -W), tile=1.2))
add('Ceiling', 'ceiling', quad((0, H, 0), (L, 0, 0), (0, 0, W), tile=1.5))
WIN = (1.40, 3.80, 0.10, 2.62)              # window x0,x1,y0,y1 on north wall (z=0)
x0, x1, y0, y1 = WIN
for o, U, V in [((0, 0, 0), (x0, 0, 0), (0, H, 0)), ((x1, 0, 0), (L - x1, 0, 0), (0, H, 0)),
                ((x0, 0, 0), (x1 - x0, 0, 0), (0, y0, 0)), ((x0, y1, 0), (x1 - x0, 0, 0), (0, H - y1, 0))]:
    add('Wall_North_Window', 'wall', quad(o, U, V, 1.5))
add('Wall_West_Bed', 'wall', quad((0, 0, W), (0, 0, -W), (0, H, 0), 1.5))
add('Wall_East_TV_Desk', 'wall', quad((L, 0, 0), (0, 0, W), (0, H, 0), 1.5))
DOOR = (3.60, 4.50, 2.20)
d0, d1, dh = DOOR
for o, U, V in [((L, 0, W), (-(L - d1), 0, 0), (0, H, 0)), ((d0, 0, W), (-d0, 0, 0), (0, H, 0)),
                ((d1, dh, W), (-(d1 - d0), 0, 0), (0, H - dh, 0))]:
    add('Wall_South_Door', 'wall', quad(o, U, V, 1.5))
# reveals (wall thickness 0.20 m) around window and door
for o, U, V in [((x0, y0, 0), (0, y1 - y0, 0), (0, 0, -0.2)), ((x1, y0, 0), (0, 0, -0.2), (0, y1 - y0, 0)),
                ((x0, y1, 0), (x1 - x0, 0, 0), (0, 0, -0.2)), ((x0, y0, 0), (0, 0, -0.2), (x1 - x0, 0, 0))]:
    add('Wall_North_Window', 'wall', quad(o, U, V, 1.0))
# skirting shadow-gap
for lo, hi in [((0, 0, 0.0), (x0, 0.06, 0.012)), ((x1, 0, 0), (L, 0.06, 0.012)), ((0, 0, 0), (0.012, 0.06, W)),
               ((L - 0.012, 0, 0), (L, 0.06, W)), ((0, 0, W - 0.012), (d0, 0.06, W)), ((d1, 0, W - 0.012), (L, 0.06, W))]:
    add('Skirting', 'metal', box(lo, hi))

# ---- window: frame, mullions, glass, outside view
add('Window', 'bronze', box((x0, y0, -0.12), (x1, y0 + 0.05, -0.06)))
add('Window', 'bronze', box((x0, y1 - 0.05, -0.12), (x1, y1, -0.06)))
for xm in np.linspace(x0, x1, 4):
    add('Window', 'bronze', box((xm - 0.025, y0, -0.12), (xm + 0.025, y1, -0.06)))
add('Window', 'bronze', box((x0, 2.18, -0.12), (x1, 2.22, -0.06)))
add('Window', 'glass', quad((x0, y0, -0.09), (x1 - x0, 0, 0), (0, y1 - y0, 0)))
add('Window_View_City', 'city', quad((-1.0, -1.2, -2.0), (7.2, 0, 0), (0, 4.4, 0), norm=True))
add('Window', 'stone', box((x0 - 0.02, y0 - 0.02, -0.2), (x1 + 0.02, y0, 0.0)))   # sill

# ---- curtains: ceiling track + sheers + side drapes
add('Curtains', 'metal', box((x0 - 0.6, H - 0.04, 0.06), (x1 + 0.6, H, 0.22)))
add('Curtains', 'sheer', pleat(x0 - 0.15, x1 + 0.15, 0.02, H - 0.04, 0.10, 0.035, 0.12, sway=0.01))
for a, b in [(x0 - 0.62, x0 + 0.02), (x1 - 0.02, x1 + 0.62)]:
    add('Curtains', 'drape', pleat(a, b, 0.01, H - 0.04, 0.18, 0.05, 0.16))

# ---- west (bed) feature wall: travertine panel, walnut slats, LEDs, artwork
SZ0, SZ1 = 0.95, 3.65
add('Bed_Wall_Feature', 'stone', box((0, 0, SZ0), (0.03, H, SZ1), tile=1.4))
for za, zb in [(0.20, SZ0), (SZ1, 4.40 - 0.0)]:
    add('Bed_Wall_Feature', 'walnut', box((0, 0, za), (0.012, H, zb), tile=0.8))
    for z in np.arange(za + 0.02, zb - 0.03, 0.075):
        add('Bed_Wall_Feature', 'walnut', box((0.012, 0, z), (0.045, H, z + 0.04), tile=0.8))
for z in (SZ0 - 0.01, SZ1 + 0.002):
    add('Bed_Wall_Feature', 'led', box((0.0, 0, z), (0.02, H, z + 0.008)))
add('Bed_Wall_Feature', 'led', box((0.0, H - 0.02, SZ0), (0.035, H - 0.01, SZ1)))
add('Artwork', 'walnut', box((0.03, 1.55, 1.48), (0.065, 2.39, 3.12)))
add('Artwork', 'art', quad((0.066, 1.57, 3.10), (0, 0, -1.60), (0, 0.80, 0), norm=True))

# ---- bed (1.80 x 2.10, platform 0.35, headboard 1.20)
BZ0, BZ1, BX1 = 1.40, 3.20, 2.30
add('Bed', 'fab_taupe', rbox((0.03, 0.0, 0.75), (0.15, 1.20, 3.85), r=0.05, tile=0.5))          # wide headboard
add('Bed', 'led', box((0.035, 1.195, 0.80), (0.10, 1.205, 3.80)))
for i, z in enumerate(np.linspace(BZ0 + 0.06, BZ1 - 0.06, 5)):                                    # channel tufting
    pass
add('Bed', 'metal', box((0.30, 0.0, BZ0 + 0.15), (BX1 - 0.15, 0.08, BZ1 - 0.15)))                  # recessed plinth
add('Bed', 'led', box((0.32, 0.075, BZ0 + 0.13), (BX1 - 0.17, 0.08, BZ1 - 0.13)))
add('Bed', 'fab_bed', rbox((0.15, 0.08, BZ0), (BX1, 0.35, BZ1), r=0.06, tile=0.5))                 # upholstered base
add('Bed', 'fab_white', rbox((0.20, 0.33, BZ0 + 0.05), (BX1 - 0.05, 0.56, BZ1 - 0.05), r=0.07, tile=0.5, puff=0.02))
add('Bed', 'fab_bed', rbox((0.95, 0.40, BZ0 - 0.03), (BX1 + 0.02, 0.60, BZ1 + 0.03), r=0.06, tile=0.5, puff=0.03))  # duvet
add('Bed', 'fab_bed', rbox((0.85, 0.52, BZ0 - 0.01), (1.10, 0.66, BZ1 + 0.01), r=0.06, tile=0.5))  # folded edge
# throw blanket across foot, draping off the south side
add('Bed', 'fab_brown', rbox((1.55, 0.60, BZ0 + 0.25), (2.05, 0.63, BZ1 + 0.03), r=0.012, tile=0.4))
add('Bed', 'fab_brown', rbox((1.55, 0.18, BZ1 + 0.03), (2.05, 0.63, BZ1 + 0.06), r=0.012, tile=0.4))
for i in range(12):                                                                                 # fringe
    x = 1.57 + i * 0.04
    add('Bed', 'fab_brown', cyl((x, 0.18, BZ1 + 0.045), (x, 0.10, BZ1 + 0.045), 0.006, 5))
def pillow(cz, w, h, d, lean, mat, x):
    p = rbox((-d / 2, -h / 2, -w / 2), (d / 2, h / 2, w / 2), r=min(d, h) * 0.45, k=4, tile=0.4, puff=0.0)
    p.v[:, 0] *= 1 + 0.25 * np.clip(1 - (p.v[:, 1] / (h / 2)) ** 2, 0, 1) * np.clip(1 - (p.v[:, 2] / (w / 2)) ** 2, 0, 1)
    tm = trimesh.Trimesh(p.v, p.f, process=False); p.n = np.asarray(tm.vertex_normals)
    add('Bed', mat, p, trans((x, 0.56 + h / 2 * math.cos(math.radians(lean)), cz)) @ rot((0, 0, 1), -lean))
for cz in (1.85, 2.75):
    pillow(cz, 0.80, 0.62, 0.17, 18, 'fab_white', 0.30)
    pillow(cz, 0.70, 0.48, 0.15, 22, 'fab_taupe', 0.45)
pillow(2.05, 0.48, 0.40, 0.13, 26, 'fab_brown', 0.60)
pillow(2.55, 0.48, 0.40, 0.13, 26, 'fab_brown', 0.60)
pillow(2.30, 0.50, 0.30, 0.12, 30, 'fab_bed', 0.70)

# ---- floating nightstands (0.50 x 0.50) + mushroom lamps + decor
def lamp(x, y, z, sc=1.0):
    base = revolve([(0, 0), (0.07, 0), (0.07, 0), (0.075, 0.02), (0.05, 0.035), (0.0, 0.035)], 32)
    stem = revolve([(0, 0), (0.035, 0), (0.035, 0.0), (0.05, 0.12), (0.03, 0.26), (0.0, 0.26)], 32)
    shade = revolve([(0.0, 0.40), (0.06, 0.398), (0.13, 0.38), (0.175, 0.34), (0.19, 0.30), (0.19, 0.30), (0.0, 0.30)], 40)
    glow = revolve([(0.0, 0.299), (0.185, 0.299)], 32)
    Mx = trans((x, y, z)) @ scale(sc, sc, sc)
    add('Lamps', 'ceramic', base, Mx); add('Lamps', 'ceramic', stem.mv((0, 0.035, 0)), Mx)
    add('Lamps', 'fab_taupe', shade, Mx); add('Lamps', 'glow', glow.xf(rot((1, 0, 0), 180) @ trans((0, -0.598, 0))), Mx)
    add('Lamps', 'glow', sphere((0, 0.29, 0), 0.04, 12), Mx)
for zc in (1.08, 3.52):
    lo, hi = (0.15, 0.10, zc - 0.25), (0.60, 0.55, zc + 0.25)
    add('Nightstands', 'walnut', box(lo, hi, tile=0.6))
    add('Nightstands', 'metal', box((0.59, 0.30, zc - 0.23), (0.602, 0.305, zc + 0.23)))        # drawer reveal
    add('Nightstands', 'led', box((0.20, 0.095, zc - 0.2), (0.55, 0.10, zc + 0.2)))
    lamp(0.38, 0.55, zc - 0.05)
# decor on north nightstand: books + vase
for i, (k, t) in enumerate([('book1', 0.035), ('book4', 0.03), ('book5', 0.025)]):
    yb = 0.55 + sum(tt for _, tt in [('book1', 0.035), ('book4', 0.03), ('book5', 0.025)][:i])
    add('Decor', 'pal', box((0.42, yb, 1.18), (0.57, yb + t, 1.30)).setuv(pal_uv(k)))
add('Decor', 'ceramic', revolve([(0, 0), (0.04, 0), (0.05, 0.05), (0.04, 0.10), (0.02, 0.13), (0.022, 0.14), (0, 0.14)], 24).mv((0.50, 0.64, 1.24)))
add('Decor', 'ceramic', revolve([(0, 0), (0.06, 0), (0.08, 0.10), (0.07, 0.18), (0.035, 0.24), (0.04, 0.26), (0, 0.26)], 28).mv((0.45, 0.55, 3.70)))

# ---- rug + bench at the foot of the bed
add('Rug', 'rug', box((1.00, 0.0, 0.95), (4.10, 0.012, 3.65)).setuv((0, 0)))
GROUPS['Rug']['rug'][-1].uv = np.c_[(GROUPS['Rug']['rug'][-1].v[:, 0] - 1.0) / 3.1, (GROUPS['Rug']['rug'][-1].v[:, 2] - 0.95) / 2.7]
add('Bench', 'fab_taupe', rbox((2.42, 0.30, 1.70), (2.82, 0.45, 2.90), r=0.04, tile=0.4, puff=0.02))
for z in (1.75, 2.85):
    add('Bench', 'walnut', box((2.45, 0, z - 0.02), (2.79, 0.30, z + 0.02), tile=0.5))

# ---- desk zone (east wall, near window): desk 1.60 x 0.60 x 0.75, shelves, monitor, chair
DZ0, DZ1, DX0 = 0.30, 1.90, L - 0.60
add('Desk', 'lacquer', box((DX0, 0.72, DZ0), (L, 0.76, DZ1)))
add('Desk', 'lacquer', box((DX0 + 0.02, 0.0, DZ0), (L, 0.72, DZ0 + 0.04)))                     # side panel
add('Desk', 'lacquer', box((DX0 + 0.02, 0.0, DZ1 - 0.45), (L, 0.72, DZ1)))                      # drawer pedestal
for yy in (0.24, 0.48):
    add('Desk', 'metal', box((DX0 + 0.015, yy, DZ1 - 0.44), (DX0 + 0.022, yy + 0.006, DZ1 - 0.01)))
for yy in (0.12, 0.36, 0.60):
    add('Desk', 'bronze', box((DX0 + 0.005, yy, DZ1 - 0.28), (DX0 + 0.02, yy + 0.012, DZ1 - 0.17)))
add('Desk', 'led', box((DX0 + 0.05, 0.715, DZ0 + 0.05), (DX0 + 0.06, 0.72, DZ1 - 0.47)))
for ys in (1.38, 1.78):                                                                          # floating shelves
    add('Desk_Shelves', 'walnut', box((L - 0.26, ys, DZ0), (L, ys + 0.04, DZ1), tile=0.8))
    add('Desk_Shelves', 'led', box((L - 0.24, ys - 0.004, DZ0 + 0.03), (L - 0.22, ys, DZ1 - 0.03)))
# books on shelves
z = DZ0 + 0.05
for i in range(14):
    k = PKEYS[[0, 1, 2, 3, 4, 7, 8, 2, 1, 0, 4, 3, 8, 7][i]]; t = 0.025 + 0.015 * RNG.random(); hb = 0.18 + 0.07 * RNG.random()
    if i == 7: z += 0.55
    add('Decor', 'pal', box((L - 0.22, 1.42, z), (L - 0.03, 1.42 + hb, z + t)).setuv(pal_uv(k))); z += t + 0.003
z = DZ0 + 0.80
for i in range(8):
    k = PKEYS[[3, 0, 1, 4, 2, 8, 0, 3][i]]; t = 0.03 + 0.012 * RNG.random(); hb = 0.17 + 0.06 * RNG.random()
    add('Decor', 'pal', box((L - 0.22, 1.82, z), (L - 0.03, 1.82 + hb, z + t)).setuv(pal_uv(k))); z += t + 0.003
add('Decor', 'ceramic', revolve([(0, 0), (0.05, 0), (0.07, 0.08), (0.05, 0.16), (0.025, 0.2), (0, 0.2)], 24).mv((L - 0.13, 1.42, DZ0 + 0.45)))
# hanging plant on upper shelf
PX, PZ = L - 0.13, DZ0 + 0.35
add('Plants', 'ceramic', revolve([(0, 0), (0.06, 0), (0.08, 0.12), (0.085, 0.13), (0.0, 0.13)], 24).mv((PX, 1.82, PZ)))
for s in range(16):
    ang = RNG.uniform(0, 2 * np.pi); ln = RNG.uniform(0.25, 0.75); n_leaf = int(ln / 0.045)
    p = np.array((PX + 0.07 * math.cos(ang), 1.94, PZ + 0.07 * math.sin(ang)))
    outd = np.array((math.cos(ang), 0, math.sin(ang)))
    if outd[0] > 0.3: outd[0] = -outd[0]
    for j in range(n_leaf):
        t = j / max(n_leaf - 1, 1); p = p + outd * 0.02 * (1 - t) + np.array((0, -0.045, 0)) * (0.3 + t)
        dirv = RNG.normal(size=3); dirv[1] = abs(dirv[1]) * 0.3; dirv += outd * 1.5
        add('Plants', 'leaf', leaf(p, dirv, (0, 1, 0), 0.065, 0.055))
# monitor, keyboard, mouse, desk lamp
MZ = 1.05
add('Desk_Items', 'metal', box((L - 0.22, 0.76, MZ - 0.10), (L - 0.12, 0.77, MZ + 0.10)))
add('Desk_Items', 'metal', box((L - 0.18, 0.77, MZ - 0.02), (L - 0.16, 1.00, MZ + 0.02)))
add('Desk_Items', 'metal', rbox((L - 0.21, 0.92, MZ - 0.33), (L - 0.18, 1.32, MZ + 0.33), r=0.008))
add('Desk_Items', 'screen', quad((L - 0.211, 0.935, MZ + 0.315), (0, 0, -0.63), (0, 0.37, 0)))
add('Desk_Items', 'pal', rbox((L - 0.44, 0.76, MZ - 0.21), (L - 0.30, 0.775, MZ + 0.21), r=0.005).setuv(pal_uv('char')))
add('Desk_Items', 'pal', rbox((L - 0.42, 0.76, MZ + 0.30), (L - 0.36, 0.78, MZ + 0.34), r=0.008).setuv(pal_uv('char')))
LZ = DZ0 + 0.22
add('Desk_Items', 'metal', cyl((L - 0.12, 0.76, LZ), (L - 0.12, 0.775, LZ), 0.07, 24))
add('Desk_Items', 'metal', cyl((L - 0.12, 0.775, LZ), (L - 0.20, 1.10, LZ), 0.008, 8))
add('Desk_Items', 'metal', cyl((L - 0.20, 1.10, LZ), (L - 0.34, 1.12, LZ), 0.008, 8))
add('Desk_Items', 'metal', revolve([(0, 0), (0.05, 0), (0.05, 0.0), (0.03, 0.09), (0.0, 0.09)], 24).xf(trans((L - 0.36, 1.13, LZ)) @ rot((0, 0, 1), 180)))
add('Desk_Items', 'glow', revolve([(0.0, 0.001), (0.048, 0.001)], 24).xf(trans((L - 0.36, 1.13, LZ)) @ rot((0, 0, 1), 180)))
# office chair (local frame, facing +x)
def chair(cx, cz, yaw):
    G = trans((cx, 0, cz)) @ rot((0, 1, 0), yaw)
    for k in range(5):
        a = 2 * np.pi * k / 5; tip = np.array((0.30 * math.cos(a), 0.07, 0.30 * math.sin(a)))
        add('Chair', 'metal', cyl((0, 0.09, 0), tip, 0.018, 8), G)
        add('Chair', 'metal', sphere(tip - (0, 0.04, 0), 0.03, 10), G)
    add('Chair', 'metal', cyl((0, 0.09, 0), (0, 0.42, 0), 0.025, 16), G)
    add('Chair', 'mesh', rbox((-0.24, 0.42, -0.25), (0.24, 0.50, 0.25), r=0.035, puff=0.03), G)
    back = rbox((-0.03, 0.0, -0.23), (0.0, 0.58, 0.23), r=0.015)
    add('Chair', 'mesh', back, G @ trans((-0.27, 0.56, 0)) @ rot((0, 0, 1), 10))
    add('Chair', 'metal', cyl((-0.22, 0.48, 0), (-0.30, 0.62, 0), 0.02, 8), G)
    for s in (-1, 1):
        add('Chair', 'metal', cyl((-0.05, 0.50, s * 0.25), (-0.05, 0.66, s * 0.25), 0.012, 8), G)
        add('Chair', 'mesh', rbox((-0.18, 0.65, s * 0.25 - 0.035), (0.12, 0.68, s * 0.25 + 0.035), r=0.012), G)
chair(L - 0.85, 1.10, 15)

# ---- TV wall: floating unit 2.00 x 0.35, TV, decor
TZ0, TZ1 = 2.30, 4.30
add('TV_Unit', 'lacquer', box((L - 0.42, 0.18, TZ0), (L, 0.53, TZ1)))
for z in np.linspace(TZ0, TZ1, 5)[1:-1]:
    add('TV_Unit', 'metal', box((L - 0.4205, 0.19, z - 0.002), (L - 0.42, 0.52, z + 0.002)))
add('TV_Unit', 'walnut', box((L - 0.43, 0.53, TZ0 - 0.01), (L, 0.555, TZ1 + 0.01), tile=0.8))
add('TV_Unit', 'led', box((L - 0.38, 0.175, TZ0 + 0.03), (L - 0.02, 0.18, TZ1 - 0.03)))
TVZ = 3.30
add('TV', 'metal', rbox((L - 0.05, 0.92, TVZ - 0.73), (L - 0.01, 1.76, TVZ + 0.73), r=0.006))
add('TV', 'tv', quad((L - 0.051, 0.935, TVZ - 0.715), (0, 0, 1.43), (0, 0.81, 0), norm=True))
add('TV', 'led', box((L - 0.01, 0.95, TVZ - 0.65), (L - 0.002, 1.73, TVZ + 0.65)))
for z, hh, rr in [(TZ0 + 0.25, 0.30, 0.07), (TZ0 + 0.42, 0.20, 0.06)]:
    add('Decor', 'ceramic', revolve([(0, 0), (rr * 0.6, 0), (rr, hh * 0.4), (rr * 0.5, hh * 0.85), (rr * 0.35, hh), (0, hh)], 28).mv((L - 0.2, 0.555, z)))
for i, k in enumerate(['book4', 'book1', 'book2']):
    add('Decor', 'pal', box((L - 0.32, 0.555 + i * 0.03, TZ1 - 0.40), (L - 0.06, 0.585 + i * 0.03, TZ1 - 0.18)).setuv(pal_uv(k)))
add('Decor', 'metal', sphere((L - 0.19, 0.69, TZ1 - 0.29), 0.05, 16))

# ---- wardrobe (south wall, 2.40 x 0.60 x 2.50) with smoked-glass doors and lit interior
WX0, WX1, WZ0 = 0.35, 2.75, W - 0.60
add('Wardrobe', 'walnut', box((WX0, 0, W - 0.02), (WX1, 2.50, W), tile=0.8))                # back
for xs in np.linspace(WX0, WX1, 5):                                                          # sides / dividers
    add('Wardrobe', 'walnut', box((xs - 0.012, 0, WZ0 + 0.02), (xs + 0.012, 2.50, W), tile=0.8))
add('Wardrobe', 'walnut', box((WX0, 2.46, WZ0 + 0.02), (WX1, 2.50, W), tile=0.8))
add('Wardrobe', 'walnut', box((WX0, 0, WZ0 + 0.02), (WX1, 0.10, W), tile=0.8))
add('Wardrobe', 'wall', box((WX0, 2.50, W - 0.62), (WX1, H, W)))                             # bulkhead to ceiling
secs = np.linspace(WX0, WX1, 5)
for i in range(4):
    a, b = secs[i] + 0.012, secs[i + 1] - 0.012
    add('Wardrobe', 'led', box((a, 2.44, WZ0 + 0.06), (b, 2.455, WZ0 + 0.08)))
    add('Wardrobe', 'led', box((a, 0.10, WZ0 + 0.04), (a + 0.01, 2.44, WZ0 + 0.05)))
    if i == 2:   # shelves + folded stacks
        for ys in (0.45, 0.85, 1.25, 1.65, 2.05):
            add('Wardrobe', 'walnut', box((a, ys, WZ0 + 0.05), (b, ys + 0.025, W), tile=0.8))
            for sx in (a + 0.04, a + 0.30):
                hst = 0.0
                for q in range(int(RNG.integers(3, 6))):
                    t = 0.04 + 0.02 * RNG.random(); k = ['white', 'cream', 'beige', 'taupe', 'grey', 'navy'][int(RNG.integers(0, 6))]
                    add('Wardrobe_Clothes', 'pal', rbox((sx, ys + 0.025 + hst, WZ0 + 0.12), (sx + 0.22, ys + 0.025 + hst + t, W - 0.12), r=0.012).setuv(pal_uv(k)))
                    hst += t
    else:        # hanging rail + garments
        add('Wardrobe', 'bronze', cyl((a, 2.20, W - 0.30), (b, 2.20, W - 0.30), 0.012, 12))
        n_g = int((b - a) / 0.07)
        for g in range(n_g):
            gx = a + 0.04 + g * (b - a - 0.08) / max(n_g - 1, 1); ln = RNG.uniform(0.75, 1.20)
            k = ['white', 'cream', 'beige', 'taupe', 'grey', 'char', 'sand', 'white'][int(RNG.integers(0, 8))]
            add('Wardrobe_Clothes', 'metal', cyl((gx, 2.20, W - 0.48), (gx, 2.16, W - 0.30), 0.003, 4))
            add('Wardrobe_Clothes', 'pal', rbox((gx - 0.012, 2.16 - ln, W - 0.52), (gx + 0.012, 2.16, W - 0.08), r=0.01, puff=0.0).setuv(pal_uv(k)))
        for sx in np.arange(a + 0.03, b - 0.12, 0.16):          # shoes
            add('Wardrobe_Clothes', 'pal', rbox((sx, 0.10, W - 0.45), (sx + 0.1, 0.18, W - 0.15), r=0.03).setuv(pal_uv('brown' if RNG.random() < .5 else 'black')))
for i in range(4):                                                                             # glass doors
    a, b = secs[i] + 0.004, secs[i + 1] - 0.004
    add('Wardrobe', 'smoke', quad((a, 0.02, WZ0 - 0.01), (0, 2.46, 0), (b - a, 0, 0)))
    for lo, hi in [((a, 0.02, WZ0 - 0.02), (a + 0.025, 2.48, WZ0)), ((b - 0.025, 0.02, WZ0 - 0.02), (b, 2.48, WZ0)),
                   ((a, 0.02, WZ0 - 0.02), (b, 0.05, WZ0)), ((a, 2.45, WZ0 - 0.02), (b, 2.48, WZ0))]:
        add('Wardrobe', 'bronze', box(lo, hi))
    hx = b - 0.06 if i % 2 == 0 else a + 0.05
    add('Wardrobe', 'bronze', box((hx, 0.9, WZ0 - 0.05), (hx + 0.012, 1.5, WZ0 - 0.02)))

# ---- door (south wall) + architrave + handle
add('Door', 'door', box((d0 + 0.01, 0.0, W - 0.08), (d1 - 0.01, dh - 0.005, W - 0.04), tile=1.0))
for lo, hi in [((d0 - 0.06, 0, W - 0.015), (d0, dh + 0.06, W)), ((d1, 0, W - 0.015), (d1 + 0.06, dh + 0.06, W)),
               ((d0 - 0.06, dh, W - 0.015), (d1 + 0.06, dh + 0.06, W))]:
    add('Door', 'walnut', box(lo, hi, tile=0.8))
for o, U, V in [((d0, 0, W), (0, 0, -0.2), (0, dh, 0)), ((d1, 0, W), (0, dh, 0), (0, 0, -0.2)), ((d0, dh, W), (0, 0, -0.2), (d1 - d0, 0, 0))]:
    add('Door', 'wall', quad(o, U, V))
add('Door', 'bronze', cyl((d1 - 0.08, 1.02, W - 0.08), (d1 - 0.08, 1.02, W - 0.13), 0.01, 10))
add('Door', 'bronze', cyl((d1 - 0.08, 1.02, W - 0.13), (d1 - 0.22, 1.02, W - 0.13), 0.009, 10))

# ---- plants: branch vase (NW corner) and floor plant (SE corner) and small pots
def branch_vase(x, z, height=1.25):
    add('Plants', 'ceramic', revolve([(0, 0), (0.12, 0), (0.17, 0.18), (0.15, 0.38), (0.07, 0.55), (0.065, 0.62), (0, 0.62)], 36).mv((x, 0, z)))
    for b in range(9):
        p = np.array((x, 0.6, z)); d = np.array((RNG.normal(0, 0.25), 1, RNG.normal(0, 0.25))); d /= np.linalg.norm(d)
        for seg_i in range(6):
            q = p + d * height / 6 * RNG.uniform(0.7, 1.1)
            add('Plants', 'twig', cyl(p, q, 0.006 * (1 - seg_i / 7), 5))
            for _ in range(3):
                add('Plants', 'leaf_amber', leaf(q, RNG.normal(size=3) + d * 0.5, (0, 1, 0), 0.06, 0.035))
            d = d + RNG.normal(0, 0.25, 3); d[1] = abs(d[1]) + 0.4; d /= np.linalg.norm(d); p = q
def floor_plant(x, z):
    add('Plants', 'ceramic', revolve([(0, 0), (0.14, 0), (0.17, 0.40), (0.175, 0.42), (0, 0.42)], 36).mv((x, 0, z)))
    for s in range(14):
        a = RNG.uniform(0, 2 * np.pi); tilt = RNG.uniform(0.1, 0.5); top = np.array((x + tilt * 0.5 * math.cos(a), RNG.uniform(1.0, 1.55), z + tilt * 0.5 * math.sin(a)))
        add('Plants', 'twig', cyl((x, 0.40, z), top, 0.006, 5))
        for j in range(6):
            t = 0.4 + 0.6 * j / 5; p = np.array((x, 0.40, z)) * (1 - t) + top * t
            add('Plants', 'leaf', leaf(p, (math.cos(a + j), 0.5, math.sin(a + j)), (0, 1, 0), 0.17, 0.10))
branch_vase(0.38, 0.45)
floor_plant(L - 0.25, W - 0.26 + 0.0 if False else 4.42)
add('Plants', 'ceramic', revolve([(0, 0), (0.07, 0), (0.08, 0.10), (0.0, 0.10)], 24).mv((L - 0.15, 0.76, DZ0 + 0.10)))
for j in range(10):
    add('Plants', 'leaf', leaf((L - 0.15, 0.85, DZ0 + 0.10), (RNG.normal(), 1.2, RNG.normal()), (0, 1, 0), 0.12, 0.05))

# ---- ceiling: two black tracks with spotlights, linear AC diffuser
SPOTS = []
for tx in (1.10, 4.15):
    add('Ceiling_Lights', 'metal', box((tx - 0.02, H - 0.035, 0.45), (tx + 0.02, H, 4.15)))
    for sz in (0.9, 1.9, 2.9, 3.8):
        aim = 12 if tx < 2 else -12
        G = trans((tx, H - 0.035, sz)) @ rot((0, 0, 1), aim)
        add('Ceiling_Lights', 'metal', cyl((0, 0, 0), (0, -0.05, 0), 0.008, 8), G)
        add('Ceiling_Lights', 'metal', cyl((0, -0.05, 0), (0, -0.17, 0), 0.032, 20), G)
        add('Ceiling_Lights', 'glow', revolve([(0, 0), (0.026, 0)], 16).xf(rot((1, 0, 0), 180)).mv((0, -0.171, 0)), G)
        SPOTS.append(((tx, H - 0.21, sz), aim))
add('Ceiling_Lights', 'metal', box((x0 - 0.2, H - 0.004, 0.32), (x1 + 0.2, H, 0.40)))

# ---------------------------------------------------------------- export
OFF = np.array((-L / 2, 0, -W / 2))   # centre the room on the origin
TILE = {'wall': 3.0, 'ceiling': 2.0, 'floor': 1.2, 'stone': 1.2, 'walnut': 1.8, 'door': 1.8, 'fab_bed': 0.27,
        'fab_white': 0.27, 'fab_taupe': 0.28, 'fab_brown': 0.27, 'drape': 0.26, 'sheer': 0.26, 'ceramic': 0.4, 'mesh': 0.12}
WOOD = {'walnut', 'door'}
scene = trimesh.Scene(); tris = 0
for g, mats in GROUPS.items():
    for mname, parts in mats.items():
        p = merge(parts); tris += len(p.f)
        if mname in WOOD: p.uv = np.c_[p.uv[:, 1], -p.uv[:, 0]]
        p.uv = p.uv / TILE.get(mname, 1.0)
        vis = trimesh.visual.TextureVisuals(uv=p.uv, material=MAT[mname])
        mesh = trimesh.Trimesh(p.v + OFF, p.f, vertex_normals=p.n, visual=vis, process=False)
        scene.add_geometry(mesh, geom_name=f'{g}__{mname}', node_name=f'{g}__{mname}')
out = sys.argv[1] if len(sys.argv) > 1 else 'bedroom.glb'
data = scene.export(file_type='glb', include_normals=True)

def add_lights(glb, lights):
    """append KHR_lights_punctual lights to a GLB (three.js, Blender, Babylon read them)."""
    jlen = struct.unpack_from('<I', glb, 12)[0]; js = json.loads(glb[20:20 + jlen]); rest = glb[20 + jlen:]
    js.setdefault('extensionsUsed', []).append('KHR_lights_punctual')
    js.setdefault('extensions', {})['KHR_lights_punctual'] = {'lights': [l[0] for l in lights]}
    root = js['scenes'][js.get('scene', 0)]['nodes']
    for i, (_, t, q, name) in enumerate(lights):
        node = {'name': name, 'translation': list(map(float, np.asarray(t) + OFF)), 'extensions': {'KHR_lights_punctual': {'light': i}}}
        if q is not None: node['rotation'] = list(map(float, q))
        js['nodes'].append(node); root.append(len(js['nodes']) - 1)
    jb = json.dumps(js, separators=(',', ':')).encode(); jb += b' ' * ((4 - len(jb) % 4) % 4)
    body = struct.pack('<II', len(jb), 0x4E4F534A) + jb + rest
    return struct.pack('<III', 0x46546C67, 2, 12 + len(body)) + body

WARM = [1.0, 0.78, 0.55]
lights = []
for zc in (1.03, 3.47):
    lights.append(({'type': 'point', 'color': WARM, 'intensity': 0.35, 'range': 3}, (0.45, 0.78, zc), None, 'Light_Bedside'))
lights.append(({'type': 'point', 'color': WARM, 'intensity': 1.2, 'range': 3}, (L - 0.36, 1.05, LZ), None, 'Light_DeskLamp'))
for (p, aim) in SPOTS:
    a = math.radians(-90); qx = (math.sin(a / 2), 0, 0, math.cos(a / 2))                  # point straight down
    lights.append(({'type': 'spot', 'color': WARM, 'intensity': 14, 'range': 8,
                    'spot': {'innerConeAngle': 0.35, 'outerConeAngle': 0.7}}, p, qx, 'Light_TrackSpot'))
lights.append(({'type': 'point', 'color': [0.92, 0.95, 1.0], 'intensity': 6, 'range': 7}, (2.6, 1.6, 0.6), None, 'Light_WindowDay'))
data = add_lights(data, lights)
open(out, 'wb').write(data)
print(f'wrote {out}: {len(data)/1e6:.2f} MB, {tris} triangles, {sum(len(m) for m in GROUPS.values())} meshes, {len(lights)} lights')
