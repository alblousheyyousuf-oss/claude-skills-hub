"""Procedural sound design library (synthesised, license-free). Each generator: (seed, intensity, **params) -> mono
float32 @ 48 kHz. Variation is seeded so repeated events (footsteps, impacts) never sound identical.

These are production-usable for previs, temp tracks and stylised work; for photoreal finals, layer or replace with
recorded libraries (see references/audio-sources.md) through the same event map.
"""
import numpy as np

from dsp import (SR, adsr, bp, env_exp, eq, fade, hp, lp, noise, osc, saturate, secs, sweep_bp, t_axis)


def R(seed):
    return np.random.default_rng(seed)


def mixdown(*parts):
    n = max(len(p) for p in parts)
    out = np.zeros(n, np.float32)
    for p in parts:
        out[: len(p)] += p
    return out


def norm(x, peak=0.9):
    return (x / (np.max(np.abs(x)) + 1e-9) * peak).astype(np.float32)


# ------------------------------------------------------------------ foley
SURF = {  # thump hz, crunch band, crunch amount, ring
    "stone": (110, (1800, 7000), 0.6, 0.0), "gravel": (90, (1500, 9000), 1.4, 0.0), "dirt": (80, (600, 3500), 0.5, 0.0),
    "wood": (180, (900, 4000), 0.4, 0.3), "metal": (220, (2000, 9000), 0.3, 1.0), "grass": (70, (2500, 9000), 0.8, 0.0),
    "water": (90, (400, 4000), 1.2, 0.0), "snow": (60, (300, 2500), 1.5, 0.0),
}


def footstep(seed=0, intensity=1.0, surface="stone", armor=0.0, heavy=1.0, run=False):
    r = R(seed)
    th, band, crunch, ring = SURF.get(surface, SURF["stone"])
    dur = 0.35 + 0.25 * heavy
    t = t_axis(dur)
    # heel then toe (two transients ~40-70 ms apart)
    gap = r.uniform(0.035, 0.07) * (0.6 if run else 1.0)
    def hit(off, amp):
        n = noise(dur, "pink", r)
        e = env_exp(dur, 0.012 * (1 + heavy), 0.001)
        e = np.roll(e, secs(off)); e[: secs(off)] = 0
        body = osc(th * r.uniform(0.85, 1.15) / max(0.6, heavy ** 0.4) * (1 - 0.3 * t / dur), dur) * env_exp(dur, 0.04 * heavy)
        body = np.roll(body, secs(off)); body[: secs(off)] = 0
        return amp * (bp(n * e, *band) * crunch + lp(n * e, 900) * 0.6 + body * 0.8 * heavy)
    x = hit(0, 1.0) + hit(gap, 0.55)
    if surface in ("gravel", "snow", "grass"):  # grain scatter
        g = np.zeros_like(x)
        for _ in range(int(25 * crunch)):
            k = secs(r.uniform(0, dur * 0.6))
            g[k:k + 40] += r.standard_normal(min(40, len(g) - k)) * r.uniform(0.1, 0.4)
        x += hp(g, 2500)
    if ring or armor:
        a = max(ring, armor)
        partials = [r.uniform(1200, 1500), r.uniform(2300, 2900), r.uniform(4100, 5200)]
        clink = sum(osc(f, dur) * env_exp(dur, r.uniform(0.05, 0.12)) * w for f, w in zip(partials, (0.5, 0.3, 0.2)))
        x += clink * 0.35 * a * r.uniform(0.7, 1.0)
    return fade(norm(x, 0.9 * min(1.0, intensity)), 0.001, 0.05)


def cloth(seed=0, intensity=1.0, dur=0.5, heavy=False):
    r = R(seed)
    n = noise(dur, "pink", r)
    e = adsr(dur, 0.08, 0.1, 0.6, dur * 0.5)
    am = 1 + 0.6 * np.sin(2 * np.pi * r.uniform(8, 18) * t_axis(dur))
    x = bp(n * e * am, 300 if heavy else 800, 4000 if heavy else 7000)
    return norm(x, 0.5 * intensity)


def body_fall(seed=0, intensity=1.0, surface="dirt"):
    r = R(seed)
    x = mixdown(footstep(seed, 1.0, surface, heavy=2.2), np.pad(footstep(seed + 1, 0.7, surface, heavy=1.6), (secs(0.09), 0)),
                np.pad(cloth(seed, 0.6, 0.4, True), (secs(0.02), 0)))
    return norm(x, 0.95 * intensity)


def scrape(seed=0, intensity=1.0, dur=0.6):
    r = R(seed)
    n = noise(dur, "white", r)
    stick = (r.random(secs(dur)) > 0.985).astype(np.float32) * 3
    x = sweep_bp(n * 0.4 + stick, 1500, 3500, 6) * adsr(dur, 0.03, 0.1, 0.7, 0.15)
    return norm(x, 0.6 * intensity)


def whoosh(seed=0, intensity=1.0, dur=0.45, low=250, high=2600, sharp=False):
    r = R(seed)
    n = noise(dur, "pink", r)
    t = t_axis(dur)
    peak = r.uniform(0.45, 0.65)
    curve = np.interp(np.linspace(0, 1, secs(dur) // 512 + 1), [0, peak, 1], [low, high, low * 0.8])
    e = np.exp(-((t / dur - peak) ** 2) / (0.02 if sharp else 0.05))
    x = sweep_bp(n, low, high, 3.0, curve=curve) * e
    return fade(norm(x, 0.8 * intensity))


def impact(seed=0, intensity=1.0, material="stone", size=1.0):
    r = R(seed)
    dur = 0.6 + 0.8 * size
    t = t_axis(dur)
    f0 = {"stone": 70, "metal": 120, "wood": 140, "flesh": 90, "earth": 55}.get(material, 70) / size ** 0.3
    body = osc(f0 * (1 + 1.5 * np.exp(-t / 0.03)), dur) * env_exp(dur, 0.12 * size)
    crack = hp(noise(dur, "white", r) * env_exp(dur, 0.008), 1500) * 0.7
    grit = bp(noise(dur, "pink", r) * env_exp(dur, 0.18 * size), 300, 4000) * 0.4
    x = body + crack + grit
    if material == "metal":
        x += sum(osc(f, dur) * env_exp(dur, r.uniform(0.2, 0.6)) * 0.25 for f in r.uniform(600, 4500, 5))
    if material == "flesh":
        x = lp(x, 2500) + bp(noise(dur, "pink", r) * env_exp(dur, 0.05), 200, 1200) * 0.5
    return fade(norm(saturate(x, 1.5), 0.95 * intensity), 0.0005, 0.1)


def debris_fall(seed=0, intensity=1.0, dur=2.0, count=40):
    r = R(seed)
    out = np.zeros(secs(dur), np.float32)
    for k in range(count):
        tt = dur * (r.random() ** 1.6) * 0.9
        s = impact(seed * 100 + k, r.uniform(0.1, 0.6), "stone", r.uniform(0.2, 0.6))[: secs(0.4)]
        i = secs(tt)
        out[i:i + len(s)] += s[: len(out) - i]
    return norm(out, 0.8 * intensity)


# ------------------------------------------------------------------ combat
def sword_clash(seed=0, intensity=1.0):
    r = R(seed)
    dur = 1.4
    t = t_axis(dur)
    inh = [r.uniform(800, 1100), r.uniform(2100, 2600), r.uniform(3300, 3900), r.uniform(5200, 6400), r.uniform(7600, 8900)]
    ringx = sum(osc(f * (1 + 0.002 * np.sin(2 * np.pi * 5 * t)), dur) * env_exp(dur, r.uniform(0.15, 0.6)) * (1 / (k + 1)) for k, f in enumerate(inh))
    sizzle = hp(noise(dur, "white", r) * env_exp(dur, 0.05), 5000) * 0.5
    x = mixdown(ringx + sizzle, impact(seed, 0.6, "metal", 0.4)[: secs(dur)] * 0.6)
    return norm(x, 0.95 * intensity)


def punch(seed=0, intensity=1.0):
    return norm(mixdown(impact(seed, 1.0, "flesh", 0.5), np.pad(cloth(seed, 0.5, 0.2), (0, 0))), 0.9 * intensity)


def sparks_sizzle(seed=0, intensity=1.0, dur=0.8):
    r = R(seed)
    n = np.zeros(secs(dur), np.float32)
    for _ in range(int(120 * intensity)):
        k = secs(r.uniform(0, dur) ** 1.5 * dur)
        L = r.integers(20, 120)
        n[k:k + L] += r.standard_normal(min(L, len(n) - k)) * r.uniform(0.2, 1.0)
    return norm(hp(n, 3500) * env_exp(dur, dur * 0.4), 0.6 * intensity)


# ------------------------------------------------------------------ big FX
def explosion(seed=0, intensity=1.0, distance=10.0, dur=5.0):
    r = R(seed)
    t = t_axis(dur)
    sub = osc(55 * np.exp(-t / 0.8) + 28, dur) * env_exp(dur, 0.9) * 1.2
    crack = hp(noise(dur, "white", r) * env_exp(dur, 0.02), 800)
    roar = lp(noise(dur, "brown", r) * env_exp(dur, 1.2, 0.01), 700) * 1.2
    crackle = np.zeros_like(t, dtype=np.float32)
    for _ in range(140):
        k = secs(r.uniform(0.05, dur * 0.7))
        L = r.integers(30, 300)
        crackle[k:k + L] += r.standard_normal(min(L, len(t) - k)) * r.uniform(0.05, 0.4) * np.exp(-k / (SR * 1.5))
    x = sub + crack * max(0.1, 1 - distance / 80) + roar + hp(crackle, 1200) * 0.6
    x = saturate(x, 2.2)
    if distance > 20:
        x = lp(x, max(900, 9000 - distance * 60))
    return norm(x, 0.98 * intensity)


def thunder(seed=0, intensity=1.0, distance=1000.0, dur=7.0):
    r = R(seed)
    t = t_axis(dur)
    close = distance < 600
    crack = hp(noise(dur, "white", r) * env_exp(dur, 0.06, 0.002), 1200) * (1.0 if close else 0.15)
    rumble = lp(noise(dur, "brown", r), 300 if not close else 600)
    # rolling: random swells as sound arrives from different parts of the bolt
    swell = np.zeros_like(t)
    for _ in range(9):
        c = r.uniform(0.1, dur * 0.7)
        swell += r.uniform(0.3, 1.0) * np.exp(-((t - c) ** 2) / (2 * r.uniform(0.08, 0.6) ** 2))
    x = crack + rumble * (swell * env_exp(dur, dur * 0.45)) * 1.5
    return fade(norm(saturate(x, 1.4), 0.95 * intensity), 0.002, 0.8)


def lightning_crack(seed=0, intensity=1.0):
    r = R(seed)
    dur = 1.2
    z = hp(noise(dur, "white", r), 2000) * env_exp(dur, 0.04, 0.0005)
    buzz = osc(60, dur, "saw") * env_exp(dur, 0.08) * 0.3
    return norm(z + hp(buzz, 300), 0.95 * intensity)


def electric_zap(seed=0, intensity=1.0, dur=0.6):
    r = R(seed)
    t = t_axis(dur)
    gate = (np.sin(2 * np.pi * r.uniform(25, 60) * t) > r.uniform(-0.2, 0.4)).astype(np.float32)
    x = osc(120 + 30 * r.standard_normal(), dur, "saw") * gate + hp(noise(dur, "white", r), 4000) * gate * 0.4
    return norm(saturate(x, 3) * env_exp(dur, dur * 0.5), 0.8 * intensity)


def energy_burst(seed=0, intensity=1.0):
    r = R(seed)
    dur = 3.0
    t = t_axis(dur)
    boom = osc(48 + 60 * np.exp(-t / 0.15), dur) * env_exp(dur, 0.9)
    shimmer = sum(osc(f * (1 + 0.004 * np.sin(2 * np.pi * 6 * t + k)), dur) * 0.15 for k, f in enumerate([880, 1320, 1760, 2640, 3520]))
    shimmer *= env_exp(dur, 1.0, 0.02)
    wh = np.pad(whoosh(seed, 1.0, 0.6, 300, 6000, True), (0, secs(dur) - secs(0.6)))
    return norm(boom * 1.2 + shimmer + wh * 0.5, 0.95 * intensity)


def magic_hum(seed=0, intensity=1.0, dur=8.0, base=110.0):
    """Sustained resonant hum (relic/orb). Loopable texture with slow beating partials."""
    r = R(seed)
    t = t_axis(dur)
    x = sum(osc(base * m * (1 + 0.003 * np.sin(2 * np.pi * (0.2 + 0.1 * k) * t)), dur) * w
            for k, (m, w) in enumerate([(1, 0.5), (2.01, 0.25), (3.0, 0.15), (4.98, 0.08), (8.0, 0.05)]))
    air = bp(noise(dur, "pink", r), 2000, 6000) * 0.05 * (1 + np.sin(2 * np.pi * 0.3 * t))
    return fade(norm(x * (0.8 + 0.2 * np.sin(2 * np.pi * 0.5 * t)) + air, 0.5 * intensity), 0.5, 0.5)


def creature_roar(seed=0, intensity=1.0, dur=2.6, size=1.5):
    """Source-filter creature vocal: glottal saw + subharmonic + noise through moving formants, then distortion."""
    r = R(seed)
    t = t_axis(dur)
    f0 = (70 / size) * (1 + 0.35 * np.sin(np.pi * t / dur)) * (1 + 0.03 * r.standard_normal(len(t)).cumsum() / np.sqrt(len(t)))
    src = osc(f0, dur, "saw") + 0.6 * osc(f0 / 2, dur, "saw") + 0.5 * noise(dur, "pink", r)
    out = np.zeros(len(t), np.float32)
    for f, g in [(400, 1.0), (800, 0.7), (1400, 0.45), (2600, 0.25)]:
        curve = f / size ** 0.5 * (1 + 0.25 * np.sin(2 * np.pi * np.linspace(0, 1.5, secs(dur) // 512 + 1)))
        out += sweep_bp(src, 0, 0, 5.0, curve=curve) * g
    out = saturate(out * 2.5, 2.5) * adsr(dur, 0.25, 0.3, 0.85, 0.6)
    return norm(lp(out, 6000), 0.95 * intensity)


def growl(seed=0, intensity=1.0, dur=1.6):
    return creature_roar(seed, intensity, dur, 2.2)


def mech_servo(seed=0, intensity=1.0, dur=0.8):
    r = R(seed)
    t = t_axis(dur)
    f = 300 + 500 * np.sin(np.pi * t / dur)
    x = osc(f, dur, "square") * 0.3 + osc(f * 2.01, dur, "saw") * 0.2
    return norm(bp(x, 200, 3000) * adsr(dur, 0.05, 0.05, 0.8, 0.1), 0.6 * intensity)


def gear_ratchet(seed=0, intensity=1.0, dur=1.0, rate=18):
    r = R(seed)
    out = np.zeros(secs(dur), np.float32)
    for k in range(int(dur * rate)):
        c = impact(seed + k, 0.5, "metal", 0.15)[: secs(0.05)]
        i = secs(k / rate)
        out[i:i + len(c)] += c[: len(out) - i]
    return norm(out, 0.6 * intensity)


# ------------------------------------------------------------------ ambience beds (long, loopable)
def wind(dur=10.0, seed=0, intensity=1.0, gust=0.6):
    r = R(seed)
    n = noise(dur, "pink", r)
    nb = secs(dur) // 512 + 1
    slow = np.cumsum(r.standard_normal(nb)) * 0.05
    slow = (slow - slow.min()) / (np.ptp(slow) + 1e-9)
    curve = 250 + 900 * slow * gust + 150 * np.sin(np.linspace(0, 20, nb))
    x = sweep_bp(n, 0, 0, 1.4, curve=curve)
    amp = np.interp(np.arange(secs(dur)), np.linspace(0, secs(dur), nb), 0.4 + 0.6 * slow)
    howl = sweep_bp(n, 0, 0, 12, curve=curve * 1.8) * 0.3
    return fade(norm((x + howl) * amp + lp(n, 120) * 0.2, 0.5 * intensity), 1.0, 1.0)


def rain(dur=10.0, seed=0, intensity=1.0, density=1.0):
    r = R(seed)
    bed = bp(noise(dur, "pink", r), 400, 9000) * 0.35
    drops = np.zeros(secs(dur), np.float32)
    for _ in range(int(900 * dur * density)):
        k = r.integers(0, len(drops) - 200)
        L = r.integers(30, 160)
        drops[k:k + L] += r.standard_normal(L) * np.exp(-np.arange(L) / (L / 4)) * r.uniform(0.05, 0.5)
    return fade(norm(bed + hp(drops, 1500), 0.45 * intensity), 1.0, 1.0)


def room_tone(dur=10.0, seed=0, intensity=1.0, low=60, high=800):
    r = R(seed)
    x = bp(noise(dur, "brown", r), low, high) + bp(noise(dur, "pink", r), 1000, 4000) * 0.05
    return fade(norm(x, 0.2 * intensity), 1.0, 1.0)


def fire_loop(dur=8.0, seed=0, intensity=1.0):
    r = R(seed)
    roar = lp(noise(dur, "brown", r), 500) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.4 * t_axis(dur)))
    pops = np.zeros(secs(dur), np.float32)
    for _ in range(int(30 * dur)):
        k = r.integers(0, len(pops) - 600)
        pops[k:k + 600] += impact(r.integers(1e6), r.uniform(0.05, 0.3), "wood", 0.1)[:600]
    return fade(norm(roar + hp(pops, 900), 0.6 * intensity), 0.5, 0.5)


# ------------------------------------------------------------------ score elements (temp music)
def drone(dur=16.0, seed=0, intensity=1.0, root=55.0, mood="dark"):
    r = R(seed)
    t = t_axis(dur)
    iv = [1, 1.5, 2, 2.38] if mood == "dark" else [1, 1.25, 1.5, 2]  # minor-ish 6th colour vs major
    x = sum(lp(osc(root * m * (1 + 0.004 * np.sin(2 * np.pi * 0.07 * (k + 1) * t)), dur, "saw"), 600 + 200 * k) * (0.5 / (k + 1)) for k, m in enumerate(iv))
    x *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.05 * t) ** 2
    return fade(norm(x + bp(noise(dur, "pink", r), 3000, 8000) * 0.02, 0.4 * intensity), 2.0, 2.0)


def braam(seed=0, intensity=1.0, dur=4.0, root=41.2):
    r = R(seed)
    t = t_axis(dur)
    x = sum(osc(root * m * (1 + d), dur, "saw") for m in (1, 2, 3, 4) for d in (-0.006, 0.0, 0.007))
    e = env_exp(dur, 0.6)
    x = lp(x, 300) * (1 - e) + lp(x, 2700) * e  # filter opens on the hit, then closes
    x = saturate(x * 0.4, 2.5) * adsr(dur, 0.02, 0.4, 0.6, 1.8)
    return norm(x + osc(root / 2, dur) * env_exp(dur, 1.2) * 0.8, 0.95 * intensity)


def riser(seed=0, intensity=1.0, dur=3.0):
    r = R(seed)
    t = t_axis(dur)
    x = sweep_bp(noise(dur, "pink", r), 200, 8000, 3.0) * (t / dur) ** 2 + osc(200 * 2 ** (3 * t / dur), dur, "saw") * 0.15 * (t / dur) ** 3
    return norm(x, 0.7 * intensity)


def sub_drop(seed=0, intensity=1.0, dur=2.0):
    t = t_axis(dur)
    return norm(osc(90 * np.exp(-t / 0.5) + 30, dur) * env_exp(dur, 0.8), 0.95 * intensity)


GEN = {k: v for k, v in globals().items() if callable(v) and not k.startswith("_") and k not in
       ("R", "mixdown", "norm", "adsr", "bp", "env_exp", "eq", "fade", "hp", "lp", "noise", "osc", "saturate", "secs", "sweep_bp", "t_axis")}
