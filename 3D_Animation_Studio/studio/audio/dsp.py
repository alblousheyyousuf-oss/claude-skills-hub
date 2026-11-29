"""DSP core (numpy/scipy only): I/O, filters, dynamics, reverb, loudness (ITU-R BS.1770-4), spatial panning.

All audio is float32, shape (n,) mono or (n, ch). Default rate 48 kHz (film/VR standard).
"""
from __future__ import annotations

import math
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from scipy import signal

SR = 48000


# ------------------------------------------------------------------ io
def load(path, sr=SR, mono=False):
    import soundfile as sf
    x, r = sf.read(str(path), dtype="float32", always_2d=True)
    if r != sr:
        x = signal.resample_poly(x, sr, r, axis=0).astype(np.float32)
    if mono:
        x = x.mean(axis=1)
    elif x.shape[1] == 1:
        x = x[:, 0]
    return x


def save(path, x, sr=SR, subtype="PCM_24"):
    import soundfile as sf
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), np.asarray(x, dtype=np.float32), sr, subtype=subtype)
    return path


def secs(n, sr=SR):
    return int(round(n * sr))


def t_axis(dur, sr=SR):
    return np.arange(secs(dur, sr)) / sr


def stereo(x):
    return np.stack([x, x], 1) if x.ndim == 1 else x


def mono(x):
    return x if x.ndim == 1 else x.mean(axis=1)


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-12))


def undb(d):
    return 10 ** (d / 20)


def peak_norm(x, peak_db=-1.0):
    p = np.max(np.abs(x)) + 1e-12
    return (x / p * undb(peak_db)).astype(np.float32)


def fade(x, fin=0.005, fout=0.02, sr=SR):
    x = x.copy()
    a, b = secs(fin, sr), secs(fout, sr)
    if a:
        x[:a] *= np.linspace(0, 1, a)[:, None] if x.ndim > 1 else np.linspace(0, 1, a)
    if b:
        x[-b:] *= np.linspace(1, 0, b)[:, None] if x.ndim > 1 else np.linspace(1, 0, b)
    return x


# ------------------------------------------------------------------ generators
def noise(dur, color="white", rng=None, sr=SR):
    rng = rng or np.random.default_rng()
    n = secs(dur, sr)
    w = rng.standard_normal(n).astype(np.float32)
    if color == "white":
        return w
    f = np.fft.rfftfreq(n, 1 / sr)
    F = np.fft.rfft(w)
    f[0] = f[1] if len(f) > 1 else 1
    F /= np.sqrt(f) if color == "pink" else f
    y = np.fft.irfft(F, n).astype(np.float32)
    return y / (np.std(y) + 1e-9)


def env_exp(dur, decay, attack=0.002, sr=SR):
    t = t_axis(dur, sr)
    e = np.exp(-t / max(decay, 1e-4))
    a = secs(attack, sr)
    if a > 0:
        e[:a] *= np.linspace(0, 1, a)
    return e.astype(np.float32)


def adsr(dur, a=0.01, d=0.1, s=0.7, r=0.2, sr=SR):
    n = secs(dur, sr)
    A, D, R = secs(a, sr), secs(d, sr), secs(r, sr)
    S = max(0, n - A - D - R)
    e = np.concatenate([np.linspace(0, 1, A), np.linspace(1, s, D), np.full(S, s), np.linspace(s, 0, R)])
    return np.pad(e, (0, max(0, n - len(e))))[:n].astype(np.float32)


def osc(freq, dur, kind="sine", sr=SR, phase=0.0):
    """freq: scalar or per-sample array (glides). kind: sine|saw|square|tri."""
    n = secs(dur, sr)
    f = np.broadcast_to(np.asarray(freq, dtype=np.float64), (n,))
    ph = phase + 2 * np.pi * np.cumsum(f) / sr
    if kind == "sine":
        return np.sin(ph).astype(np.float32)
    p = (ph / (2 * np.pi)) % 1.0
    if kind == "saw":
        return (2 * p - 1).astype(np.float32)
    if kind == "square":
        return np.where(p < 0.5, 1.0, -1.0).astype(np.float32)
    return (4 * np.abs(p - 0.5) - 1).astype(np.float32)


# ------------------------------------------------------------------ filters
def _sos(kind, f, sr, order=2):
    f = np.clip(np.asarray(f, float), 10, sr / 2 * 0.95)
    return signal.butter(order, f, btype=kind, fs=sr, output="sos")


def lp(x, f, order=2, sr=SR):
    return signal.sosfilt(_sos("lowpass", f, sr, order), x, axis=0).astype(np.float32)


def hp(x, f, order=2, sr=SR):
    return signal.sosfilt(_sos("highpass", f, sr, order), x, axis=0).astype(np.float32)


def bp(x, lo, hi, order=2, sr=SR):
    return signal.sosfilt(_sos("bandpass", [lo, hi], sr, order), x, axis=0).astype(np.float32)


def biquad(kind, f0, gain_db=0.0, q=0.707, sr=SR):
    """RBJ cookbook peaking/lowshelf/highshelf -> (b, a)."""
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / sr
    al = np.sin(w) / (2 * q)
    c = np.cos(w)
    if kind == "peak":
        b = [1 + al * A, -2 * c, 1 - al * A]
        a = [1 + al / A, -2 * c, 1 - al / A]
    elif kind == "lowshelf":
        sq = 2 * np.sqrt(A) * al
        b = [A * ((A + 1) - (A - 1) * c + sq), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - sq)]
        a = [(A + 1) + (A - 1) * c + sq, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - sq]
    else:  # highshelf
        sq = 2 * np.sqrt(A) * al
        b = [A * ((A + 1) + (A - 1) * c + sq), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - sq)]
        a = [(A + 1) - (A - 1) * c + sq, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - sq]
    return np.array(b) / a[0], np.array(a) / a[0]


def eq(x, bands, sr=SR):
    """bands: list of (kind, freq, gain_db, q)."""
    for kind, f0, g, q in bands:
        b, a = biquad(kind, f0, g, q, sr)
        x = signal.lfilter(b, a, x, axis=0)
    return x.astype(np.float32)


def sweep_bp(x, f_start, f_end, q=4.0, sr=SR, block=512, curve=None):
    """Time-varying band-pass (whooshes, wind gusts): block-wise biquads with carried state.
    curve: optional array (len = n_blocks) of centre frequencies overriding the start->end sweep."""
    n = len(x)
    nb = max(1, n // block + 1)
    fs = curve if curve is not None else np.geomspace(max(f_start, 20), max(f_end, 20), nb)
    y = np.zeros_like(x)
    zi = np.zeros((1, 2))
    for k, i in enumerate(range(0, n, block)):
        f0 = float(np.clip(fs[min(k, len(fs) - 1)], 30, sr / 2.5))
        bw = f0 / q
        sos = signal.butter(1, [max(20, f0 - bw / 2), min(sr / 2.2, f0 + bw / 2)], btype="bandpass", fs=sr, output="sos")
        y[i:i + block], zi = signal.sosfilt(sos, x[i:i + block], zi=zi)
    return y.astype(np.float32)


# ------------------------------------------------------------------ dynamics & colour
def compress(x, thresh_db=-18, ratio=4.0, attack=0.005, release=0.12, makeup_db=0.0, knee_db=6.0, sr=SR):
    """Feed-forward soft-knee compressor with an RMS detector (attack/release one-pole smoothing of the gain)."""
    m2 = mono(x).astype(np.float64) ** 2
    a_det = np.exp(-1 / (0.01 * sr))
    lv = 10 * np.log10(signal.lfilter([1 - a_det], [1, -a_det], m2) + 1e-12)
    over = lv - thresh_db
    gr = np.where(over <= -knee_db / 2, 0.0,
                  np.where(over >= knee_db / 2, over * (1 - 1 / ratio), (1 - 1 / ratio) * (over + knee_db / 2) ** 2 / (2 * knee_db)))
    # attack when gain reduction rises, release when it falls
    a_att, a_rel = np.exp(-1 / (attack * sr)), np.exp(-1 / (release * sr))
    g = np.empty_like(gr)
    acc = 0.0
    step = 64  # control-rate smoothing for speed
    for i in range(0, len(gr), step):
        tgt = gr[i:i + step].max()
        k = a_att ** step if tgt > acc else a_rel ** step
        acc = tgt + (acc - tgt) * k
        g[i:i + step] = acc
    gain = undb(-g + makeup_db).astype(np.float32)
    return (x * (gain[:, None] if x.ndim > 1 else gain)).astype(np.float32)


def limiter(x, ceiling_db=-1.0, lookahead=0.005, release=0.08, sr=SR):
    """Look-ahead brickwall peak limiter (sample peak; use true-peak margin of ~1 dB)."""
    c = undb(ceiling_db)
    m = np.abs(mono(x)) if x.ndim == 1 else np.max(np.abs(x), axis=1)
    la = secs(lookahead, sr)
    need = np.minimum(1.0, c / np.maximum(m, 1e-9))
    # min over lookahead window
    from scipy.ndimage import minimum_filter1d
    g = minimum_filter1d(need, size=2 * la + 1, origin=0)
    a = np.exp(-1 / (release * sr))
    g = signal.lfilter([1 - a], [1, -a], g - 1.0) + 1.0  # smooth recovery
    g = np.minimum(g, minimum_filter1d(need, size=2 * la + 1))
    y = x * (g[:, None] if x.ndim > 1 else g)
    return np.clip(y, -c, c).astype(np.float32)


def saturate(x, drive=2.0, kind="tanh"):
    if kind == "tanh":
        return (np.tanh(x * drive) / np.tanh(drive)).astype(np.float32)
    if kind == "fold":
        return np.sin(x * drive * np.pi / 2).astype(np.float32)
    if kind == "hard":
        return np.clip(x * drive, -1, 1).astype(np.float32)
    return x


def bitcrush(x, bits=8, down=4):
    q = 2 ** (bits - 1)
    y = np.round(x * q) / q
    if down > 1:
        y = np.repeat(y[::down], down, axis=0)[:len(x)]
    return y.astype(np.float32)


def ringmod(x, f, sr=SR):
    m = np.sin(2 * np.pi * f * np.arange(len(x)) / sr).astype(np.float32)
    return (x * (m[:, None] if x.ndim > 1 else m)).astype(np.float32)


def delay(x, t, fb=0.35, mix=0.3, lp_hz=5000, sr=SR):
    d = secs(t, sr)
    y = x.astype(np.float32).copy()
    buf = np.zeros_like(x)
    for k in range(1, 8):
        tap = np.zeros_like(x)
        if d * k < len(x):
            tap[d * k:] = x[:-d * k] * (fb ** k)
            buf += lp(tap, lp_hz, 1, sr) if lp_hz else tap
    return (x * (1 - mix) + (x + buf) * mix).astype(np.float32)


def chorus(x, depth_ms=6, rate=0.8, mix=0.5, voices=3, sr=SR):
    n = len(x)
    t = np.arange(n) / sr
    out = np.zeros_like(mono(x), dtype=np.float32)
    xm = mono(x)
    for v in range(voices):
        d = (depth_ms / 1000) * (1 + 0.5 * np.sin(2 * np.pi * rate * (1 + 0.3 * v) * t + v)) * sr
        idx = np.clip(np.arange(n) - d - 0.01 * sr, 0, n - 1)
        out += np.interp(idx, np.arange(n), xm)
    return (xm * (1 - mix) + out / voices * mix).astype(np.float32)


# ------------------------------------------------------------------ reverb
ROOMS = {  # rt60 s, predelay s, early density, damping (HF loss), width
    "outdoor": (0.35, 0.01, 0.2, 0.7, 1.0),
    "ruins_open": (1.4, 0.025, 0.5, 0.55, 1.0),
    "forest": (0.6, 0.015, 0.3, 0.8, 1.0),
    "small_room": (0.45, 0.004, 0.9, 0.5, 0.6),
    "hall": (2.2, 0.03, 0.7, 0.45, 1.0),
    "cathedral": (4.5, 0.05, 0.6, 0.4, 1.0),
    "cave": (3.0, 0.02, 0.9, 0.6, 0.9),
    "metal_corridor": (1.6, 0.008, 1.0, 0.25, 0.7),
    "helmet": (0.08, 0.001, 1.0, 0.3, 0.3),
}


def impulse(room="ruins_open", sr=SR, seed=7):
    rt, pre, dens, damp, width = ROOMS.get(room, ROOMS["ruins_open"])
    rng = np.random.default_rng(seed)
    n = secs(rt * 1.3 + pre + 0.05, sr)
    t = np.arange(n) / sr
    out = np.zeros((n, 2), np.float32)
    decay = np.exp(-6.91 * np.maximum(t - pre, 0) / rt)  # -60 dB at rt
    for ch in range(2):
        tail = rng.standard_normal(n).astype(np.float32) * decay
        # frequency-dependent decay: progressively low-passed tail
        hi = hp(tail, 3000, 1, sr)
        tail = tail - hi * np.clip(t / (rt * damp + 1e-3), 0, 1)
        tail[: secs(pre, sr)] = 0
        out[:, ch] = tail
        # early reflections
        for k in range(int(6 + 14 * dens)):
            d = pre + rng.uniform(0.002, 0.06 + 0.04 * (1 - dens))
            i = secs(d, sr)
            if i < n:
                out[i, ch] += rng.uniform(0.3, 0.8) * (1 - d * 4) * (1 if rng.random() > 0.5 else -1)
    out[:, 1] = out[:, 0] * (1 - width) + out[:, 1] * width
    return out / (np.sqrt(np.sum(out ** 2)) + 1e-9)


def reverb(x, room="ruins_open", wet=0.25, sr=SR):
    ir = impulse(room, sr)
    xs = stereo(x)
    y = np.stack([signal.fftconvolve(xs[:, c], ir[:, c])[: len(xs)] for c in range(2)], 1).astype(np.float32)
    y *= np.sqrt(np.mean(xs ** 2) + 1e-12) / (np.sqrt(np.mean(y ** 2)) + 1e-12)
    return (xs * (1 - wet) + y * wet).astype(np.float32)


# ------------------------------------------------------------------ loudness (ITU-R BS.1770-4)
def k_weight(x, sr=SR):
    b1, a1 = biquad("highshelf", 1681.97, 4.0, 0.7072, sr)
    b2, a2 = signal.butter(2, 38.13, "highpass", fs=sr)
    return signal.lfilter(b2, a2, signal.lfilter(b1, a1, x, axis=0), axis=0)


def lufs(x, sr=SR):
    xs = stereo(x).astype(np.float64)
    y = k_weight(xs, sr)
    blk, hop = secs(0.4, sr), secs(0.1, sr)
    if len(y) < blk:
        return -70.0
    ms = np.array([np.sum(np.mean(y[i:i + blk] ** 2, axis=0)) for i in range(0, len(y) - blk + 1, hop)])
    L = -0.691 + 10 * np.log10(ms + 1e-12)
    g = ms[L > -70]
    if not len(g):
        return -70.0
    rel = -0.691 + 10 * np.log10(np.mean(g)) - 10
    g2 = ms[(L > -70) & (L > rel)]
    return float(-0.691 + 10 * np.log10(np.mean(g2) + 1e-12))


def true_peak_db(x, sr=SR):
    up = signal.resample_poly(stereo(x), 4, 1, axis=0)
    return float(db(np.max(np.abs(up))))


def loudness_normalize(x, target=-16.0, tp_ceiling=-1.0, sr=SR):
    g = undb(target - lufs(x, sr))
    y = x * g
    return limiter(y, tp_ceiling - 0.3, sr=sr)


# ------------------------------------------------------------------ spatial
def pan_gains(az):
    """Equal-power stereo. az radians: 0 front, +pi/2 left, -pi/2 right."""
    p = np.clip(-np.sin(az), -1, 1)  # -1 left .. +1 right
    th = (p + 1) * np.pi / 4
    return np.cos(th), np.sin(th)


def binaural(x, az, el=0.0, sr=SR):
    """Lightweight HRTF approximation: ITD (Woodworth), ILD + head-shadow low-pass, pinna notch for elevation."""
    a = 0.0875
    s = np.sin(az)
    itd = a / 343 * (abs(np.arcsin(np.clip(s, -1, 1))) + abs(s))
    d = secs(itd, sr)
    xm = mono(x)
    near = xm
    far = np.concatenate([np.zeros(d, np.float32), xm])[: len(xm)]
    shade = 1.0 - 0.45 * abs(s)
    far = lp(far, 1200 + 16000 * shade, 1, sr) * (0.55 + 0.45 * shade)
    if az >= 0:
        L, R = near, far
    else:
        L, R = far, near
    if abs(np.cos(az)) > 0 and np.cos(az) < 0:  # behind: subtle HF dip
        L, R = lp(L, 9000, 1, sr), lp(R, 9000, 1, sr)
    if el:
        nb, na = biquad("peak", 7000 + 3000 * el, -6 * abs(el), 3.0, sr)
        L, R = signal.lfilter(nb, na, L), signal.lfilter(nb, na, R)
    return np.stack([L, R], 1).astype(np.float32)


def surround51(x, az):
    """VBAP-style pairwise pan to L R C LFE Ls Rs (SMPTE order)."""
    spk = {"L": 30, "R": -30, "C": 0, "Ls": 110, "Rs": -110}
    deg = math.degrees(az)
    order = sorted(spk.items(), key=lambda kv: kv[1])
    angs = [v for _, v in order] + [order[0][1] + 360]
    names = [k for k, _ in order] + [order[0][0]]
    d = ((deg - angs[0]) % 360) + angs[0]
    g = {k: 0.0 for k in spk}
    for i in range(len(angs) - 1):
        if angs[i] <= d <= angs[i + 1]:
            f = (d - angs[i]) / (angs[i + 1] - angs[i])
            g[names[i]] += math.cos(f * math.pi / 2)
            g[names[i + 1]] += math.sin(f * math.pi / 2)
    xm = mono(x)
    out = np.zeros((len(xm), 6), np.float32)
    for k, ch in zip(("L", "R", "C"), (0, 1, 2)):
        out[:, ch] = xm * g[k]
    out[:, 3] = lp(xm, 120, 4) * 0.5
    out[:, 4], out[:, 5] = xm * g["Ls"], xm * g["Rs"]
    return out


def foa(x, az, el=0.0):
    """First-order ambisonics, AmbiX (ACN order W Y Z X, SN3D) for 360 video / VR."""
    xm = mono(x)
    return np.stack([xm, xm * np.sin(az) * np.cos(el), xm * np.sin(el), xm * np.cos(az) * np.cos(el)], 1).astype(np.float32)


def distance_model(d, ref=1.0, rolloff=1.0):
    return ref / (ref + rolloff * max(0.0, d - ref))


def air_absorb(x, d, sr=SR):
    """Distant sounds lose highs (simplified ISO 9613)."""
    if d < 8:
        return x
    return lp(x, max(1800, 20000 / (1 + d / 60)), 1, sr)


# ------------------------------------------------------------------ external helpers (optional quality)
def rubberband(x, pitch_semitones=0.0, tempo=1.0, formant=False, sr=SR):
    """Pitch/time with rubberband CLI if present (high quality); else resample fallback (pitch only)."""
    if shutil.which("rubberband"):
        with tempfile.TemporaryDirectory() as d:
            i, o = Path(d) / "i.wav", Path(d) / "o.wav"
            save(i, x, sr, "FLOAT")
            cmd = ["rubberband", "-q", "-p", str(pitch_semitones), "-T", str(tempo), "--fine"]
            if formant:
                cmd.append("--formant")
            subprocess.run(cmd + [str(i), str(o)], check=True, capture_output=True)
            return load(o, sr)
    r = 2 ** (pitch_semitones / 12)
    return signal.resample(x, int(len(x) / r), axis=0).astype(np.float32)


def formant_shift(x, factor, sr=SR):
    """Shift formants by `factor` keeping pitch: resample (moves both) then pitch back with formant preservation."""
    y = signal.resample(x, int(len(x) / factor), axis=0).astype(np.float32)  # pitch&formants * factor
    return rubberband(y, -12 * math.log2(factor), tempo=1 / factor, formant=True, sr=sr)
