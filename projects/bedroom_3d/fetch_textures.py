"""Download the CC0 scanned PBR materials used by build_bedroom.py into ./textures_src/<name>/
(color.jpg, normal.jpg [OpenGL], rough.jpg, ao.jpg). Sources: Poly Haven and ambientCG (both CC0).
Run once: python3 fetch_textures.py
"""
import io, os, sys, json, zipfile, urllib.request
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'textures_src')
UA = {'User-Agent': 'Mozilla/5.0 (texture-fetch)'}
# name: (source, asset id, resolution)
ASSETS = {
    'walnut':     ('ph', 'walnut_veneer', '2k'),
    'linen':      ('ph', 'rough_linen', '1k'),
    'velvet':     ('ph', 'velour_velvet', '1k'),
    'herringbone': ('ph', 'poly_wool_herringbone', '1k'),
    'georgette':  ('ph', 'crepe_georgette', '1k'),
    'jersey':     ('ph', 'cotton_jersey', '1k'),
    'wallpaint':  ('ph', 'beige_wall_001', '2k'),
    'clay':       ('ph', 'clay_plaster', '1k'),
    'travertine_wall':  ('acg', 'Travertine001', '2K'),
    'travertine_floor': ('acg', 'Travertine009', '2K'),
    'carpet':     ('acg', 'Carpet016', '1K'),
    'chairfabric': ('acg', 'Carpet012', '1K'),
    'plaster':    ('acg', 'Plaster001', '1K'),
}

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()

def save(data, path):
    Image.open(io.BytesIO(data)).convert('RGB').save(path, 'JPEG', quality=92)

def fetch_ph(aid, res, d):
    files = json.loads(get(f'https://api.polyhaven.com/files/{aid}'))
    for key, name in [('Diffuse', 'color'), ('nor_gl', 'normal'), ('Rough', 'rough'), ('AO', 'ao')]:
        if key in files:
            save(get(files[key][res]['jpg']['url']), os.path.join(d, name + '.jpg'))

def fetch_acg(aid, res, d):
    z = zipfile.ZipFile(io.BytesIO(get(f'https://ambientcg.com/get?file={aid}_{res}-JPG.zip')))
    for suffix, name in [('_Color', 'color'), ('_NormalGL', 'normal'), ('_Roughness', 'rough'), ('_AmbientOcclusion', 'ao')]:
        m = [n for n in z.namelist() if suffix in n and n.lower().endswith('.jpg')]
        if m: save(z.read(m[0]), os.path.join(d, name + '.jpg'))

if __name__ == '__main__':
    for name, (src, aid, res) in ASSETS.items():
        d = os.path.join(OUT, name); os.makedirs(d, exist_ok=True)
        if os.path.exists(os.path.join(d, 'color.jpg')): continue
        (fetch_ph if src == 'ph' else fetch_acg)(aid, res, d)
        print(name, sorted(os.listdir(d)), flush=True)
