"""Color grading + finishing. Looks are generated as .cube 3D LUTs (portable to Resolve/Premiere/Nuke/ffmpeg) and
applied in an ffmpeg finishing chain: LUT -> bloom -> vignette -> grain -> letterbox -> fades -> encode + mux.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

LOOKS = {
    # lift (shadow add), gamma, gain (per RGB), saturation, contrast, split-tone shadows/highlights (RGB tint, amount)
    "neutral":       dict(lift=(0, 0, 0), gamma=(1, 1, 1), gain=(1, 1, 1), sat=1.0, con=1.0),
    "teal_orange":   dict(lift=(-0.01, 0.01, 0.03), gamma=(1.0, 1.0, 1.02), gain=(1.04, 1.0, 0.94), sat=1.12, con=1.08, sh=((0.0, 0.45, 0.55), 0.12), hi=((1.0, 0.65, 0.35), 0.10)),
    "cold_night":    dict(lift=(0.0, 0.01, 0.035), gamma=(0.96, 1.0, 1.06), gain=(0.9, 0.97, 1.08), sat=0.8, con=1.12, sh=((0.1, 0.2, 0.45), 0.15)),
    "warm_film":     dict(lift=(0.02, 0.01, 0.0), gamma=(1.03, 1.0, 0.97), gain=(1.05, 1.0, 0.9), sat=0.95, con=1.05, hi=((1.0, 0.8, 0.55), 0.12)),
    "bleach_bypass": dict(lift=(0, 0, 0), gamma=(1, 1, 1), gain=(1, 1, 1), sat=0.45, con=1.3),
    "noir":          dict(lift=(0, 0, 0), gamma=(1, 1, 1), gain=(1, 1, 1), sat=0.0, con=1.35),
    "day_for_night": dict(lift=(-0.02, -0.01, 0.02), gamma=(0.8, 0.85, 1.0), gain=(0.55, 0.65, 0.85), sat=0.55, con=1.1),
    "horror_green":  dict(lift=(-0.01, 0.015, -0.005), gamma=(1.0, 0.97, 1.0), gain=(0.95, 1.02, 0.9), sat=0.75, con=1.15, sh=((0.15, 0.35, 0.2), 0.15)),
    "fantasy_glow":  dict(lift=(0.015, 0.0, 0.03), gamma=(1.0, 1.0, 1.0), gain=(1.03, 0.98, 1.04), sat=1.15, con=1.04, hi=((1.0, 0.85, 0.95), 0.12)),
}


def apply_look(rgb, L):
    x = np.clip(rgb, 0, 1)
    lift, gamma, gain = np.array(L["lift"]), np.array(L["gamma"]), np.array(L["gain"])
    x = np.clip(gain * (x + lift * (1 - x)), 0, 1) ** (1 / gamma)
    lum = (x * [0.2126, 0.7152, 0.0722]).sum(-1, keepdims=True)
    x = lum + (x - lum) * L["sat"]
    c = L["con"]
    x = np.clip(0.5 + (x - 0.5) * c, 0, 1)  # clip before the power curve (negative ** fractional = NaN in the LUT)
    x = np.where(x < 0.5, 0.5 * (2 * x) ** c, 1 - 0.5 * (2 * (1 - x)) ** c) * 0.5 + x * 0.5  # soft S-curve blend
    if "sh" in L:
        tint, a = L["sh"]
        x = x + (np.array(tint) - 0.5) * a * (1 - lum) ** 2
    if "hi" in L:
        tint, a = L["hi"]
        x = x + (np.array(tint) - 0.5) * a * lum ** 2
    return np.clip(x, 0, 1)


def make_lut(name, out_dir, size=33):
    L = LOOKS[name]
    g = np.linspace(0, 1, size)
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")  # .cube: red fastest
    rgb = np.stack([r, gg, b], -1).reshape(-1, 3)
    y = apply_look(rgb, L)
    p = Path(out_dir) / f"{name}.cube"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w") as f:
        f.write(f'TITLE "{name}"\nLUT_3D_SIZE {size}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
        f.write("\n".join(f"{a:.6f} {b_:.6f} {c:.6f}" for a, b_, c in y))
    return p


def finish(frames_glob, fps, out, look=None, lut_dir=None, audio=None, letterbox_to=None, size=None, grain=0.0, vignette=0.0,
           bloom=0.0, fade_in=0.5, fade_out=0.8, crf=18, duration=None, title=None, log=None):
    """frames_glob: printf pattern like dir/f%05d.png (start number auto). Returns output path."""
    filt = []
    if look and look != "none":
        lut = make_lut(look, lut_dir or Path(out).parent / "luts")
        filt.append(f"lut3d=file='{lut}'")
    if bloom > 0:
        filt.append(f"split[a][b];[b]curves=all='0/0 0.7/0 1/1',gblur=sigma=12[g];[a][g]blend=all_mode=screen:all_opacity={bloom}")
    if vignette > 0:
        filt.append(f"vignette=angle={0.35 + vignette:.2f}")
    if grain > 0:
        filt.append(f"noise=alls={int(grain * 100)}:allf=t")
    if size:
        filt.append(f"scale={size[0]}:-2:flags=lanczos")
    if letterbox_to:  # pad the scope frame to a delivery aspect (e.g. 16:9) with black bars
        filt.append(f"pad=iw:'max(ih,ceil(iw/{letterbox_to}/2)*2)':(ow-iw)/2:(oh-ih)/2:black")
    if fade_in:
        filt.append(f"fade=t=in:st=0:d={fade_in}")
    if fade_out and duration:
        filt.append(f"fade=t=out:st={max(0, duration - fade_out)}:d={fade_out}")
    if title:
        t = title.replace("'", "").replace(":", " ")
        filt.append(f"drawtext=text='{t}':fontcolor=white@0.85:fontsize=h/18:x=(w-tw)/2:y=h*0.82:enable='between(t,0.4,3.2)':alpha='if(lt(t,0.9),(t-0.4)/0.5,if(gt(t,2.7),(3.2-t)/0.5,1))'")
    filt.append("scale=trunc(iw/2)*2:trunc(ih/2)*2")  # x264 needs even dimensions (scope frames often are odd)
    filt.append("format=yuv420p")
    start = sorted(Path(frames_glob).parent.glob("f*.png"))
    sn = int(start[0].stem[1:]) if start else 1
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-start_number", str(sn), "-i", str(frames_glob)]
    if audio:
        cmd += ["-i", str(audio)]
    cmd += ["-vf", ",".join(filt), "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-movflags", "+faststart"]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "320k", "-shortest"]
    cmd.append(str(out))
    p = subprocess.run(cmd, capture_output=True, text=True)
    if log:
        Path(log).write_text(" ".join(cmd) + "\n" + p.stderr)
    if p.returncode:
        raise RuntimeError("ffmpeg failed: " + p.stderr[-800:])
    return out
