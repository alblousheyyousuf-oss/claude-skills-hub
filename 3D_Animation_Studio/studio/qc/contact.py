"""Contact sheets: many frames -> ONE small labelled image (the only image Claude should usually read)."""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def sheet(paths, out, cols=None, width=1024, labels=None, max_tiles=24):
    paths = [Path(p) for p in paths][:max_tiles]
    if not paths:
        raise ValueError("no images")
    n = len(paths)
    cols = cols or min(6, math.ceil(math.sqrt(n * 1.5)))
    rows = math.ceil(n / cols)
    im0 = Image.open(paths[0])
    tw = width // cols
    th = int(tw * im0.height / im0.width)
    S = Image.new("RGB", (tw * cols, th * rows), (12, 12, 12))
    d = ImageDraw.Draw(S)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", max(10, tw // 16))
    except Exception:
        font = ImageFont.load_default()
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)
        x, y = (i % cols) * tw, (i // cols) * th
        S.paste(im, (x, y))
        lab = labels[i] if labels else p.stem
        d.rectangle([x, y, x + len(lab) * (tw // 28) + 8, y + tw // 12], fill=(0, 0, 0))
        d.text((x + 3, y + 1), lab, fill=(255, 230, 120), font=font)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    S.save(out, quality=82)
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        raise SystemExit("usage: contact.py OUT.jpg IMG... (or a directory)")
    out, src = a[0], a[1:]
    if len(src) == 1 and Path(src[0]).is_dir():
        src = sorted(list(Path(src[0]).glob("*.png")) + list(Path(src[0]).glob("*.jpg")))
    print(sheet(src, out))
