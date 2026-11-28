"""Event-driven audio post: events.json (+ spec.audio) -> spatialised stems -> mix -> master -> deliverables.

Every animation / VFX event becomes one or more sound layers placed at the exact frame time, spatialised relative to
the camera that is live at that frame (so sound perspective changes with each cut, like a real film mix).
Outputs: stems/{dialogue,foley,sfx,ambience,music}.wav, mix_stereo.wav, optional mix_binaural / mix_51 / mix_foa,
cue_sheet.json (every placed sound: time, generator, gain, azimuth) for sync QC.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

import dsp
import sfx
from dsp import SR

# event type -> list of (generator, params, bus, time_offset_s, gain_db). params may reference event fields via "$field".
EVENT_MAP = {
    "footstep": [("footstep", {"surface": "$surface", "heavy": "$weight", "run": "$run"}, "foley", 0.0, -6),
                 ("cloth", {"dur": 0.35}, "foley", -0.05, -22)],
    "knee_impact": [("impact", {"material": "stone", "size": 0.35}, "foley", 0.0, -10), ("cloth", {"dur": 0.6, "heavy": True}, "foley", -0.3, -14)],
    "grab": [("scrape", {"dur": 0.35}, "foley", 0.0, -14), ("cloth", {"dur": 0.4}, "foley", -0.15, -18)],
    "react": [("cloth", {"dur": 0.5, "heavy": True}, "foley", 0.0, -10), ("whoosh", {"dur": 0.35, "low": 200, "high": 1500}, "foley", 0.0, -16)],
    "jump_takeoff": [("footstep", {"surface": "$surface", "heavy": 1.6}, "foley", 0.0, -6), ("cloth", {"dur": 0.5, "heavy": True}, "foley", 0.0, -12)],
    "land": [("impact", {"material": "earth", "size": "$intensity"}, "foley", 0.0, -4), ("footstep", {"surface": "$surface", "heavy": 2.0}, "foley", 0.02, -6)],
    "body_fall": [("body_fall", {"surface": "$surface"}, "foley", 0.0, -3)],
    "strike_contact": [("whoosh", {"dur": 0.3, "sharp": True, "low": 300, "high": 3500}, "foley", -0.16, -8), ("$weapon_sound", {}, "sfx", 0.0, -2)],
    "sparks": [("sparks_sizzle", {"dur": 0.7}, "sfx", 0.0, -14)],
    "energy_burst": [("energy_burst", {}, "sfx", 0.0, -2)],
    "explosion": [("explosion", {"distance": "$distance"}, "sfx", "$sound_delay", 0)],
    "lightning": [("lightning_crack", {}, "sfx", 0.0, "$near_gain")],
    "thunder": [("thunder", {"distance": "$distance"}, "sfx", 0.0, -3)],
    "debris_fall": [("debris_fall", {"dur": 2.0}, "sfx", 0.0, -8)],
    "dust": [("whoosh", {"dur": 0.6, "low": 120, "high": 700}, "sfx", 0.0, -20)],
    "ground_impact": [("impact", {"material": "earth", "size": 1.2}, "sfx", 0.0, -3), ("sub_drop", {"dur": 1.2}, "sfx", 0.0, -8)],
    "destruction": [("impact", {"material": "stone", "size": 2.0}, "sfx", 0.0, 0), ("debris_fall", {"dur": 3.0, "count": 70}, "sfx", 0.15, -4)],
    "magic_hum": [("magic_hum", {"dur": "$length"}, "sfx", 0.0, -14)],
    "fire_loop": [("fire_loop", {"dur": "$length"}, "ambience", 0.0, -8)],
    "rain_loop": [],  # rain bed comes from ambience list (full-length, wide)
}
WEAPON = {"fist": "punch", "sword": "sword_clash", "blade": "sword_clash", "staff": "impact"}
LOUD = {"explosion": 25.0, "thunder": 150.0, "lightning": 60.0, "energy_burst": 6.0, "ground_impact": 6.0, "destruction": 12.0}


def seed_of(*a):
    return int(hashlib.md5(json.dumps(a, default=str).encode()).hexdigest()[:8], 16)


class Listener:
    """Camera pose per frame from events.json camera_track."""
    def __init__(self, track, fps):
        self.fps = fps
        self.by_f = {r[0]: r for r in track}
        self.frames = sorted(self.by_f)

    def at(self, t):
        f = int(round(t * self.fps)) + 1
        if not self.frames:
            return np.zeros(3), np.array([1, 0, 0, 0.0])
        f = min(self.frames, key=lambda x: abs(x - f)) if f not in self.by_f else f
        r = self.by_f[f]
        return np.array(r[1:4]), np.array(r[4:8])

    def relative(self, pos, t):
        """-> azimuth (+left), elevation, distance of a world position relative to the live camera."""
        c, q = self.at(t)
        v = np.asarray(pos, float) - c
        w, x, y, z = q
        # rotate v by q^-1 (camera local: -Z forward, +Y up, +X right)
        qv = np.array([x, y, z])
        tt = 2 * np.cross(-qv, v)
        loc = v + w * tt + np.cross(-qv, tt)
        az = math.atan2(-loc[0], -loc[2])
        el = math.atan2(loc[1], math.hypot(loc[0], loc[2]))
        return az, el, float(np.linalg.norm(loc))


def render_layer(gen, params, ev, length_cap):
    p = {}
    for k, v in params.items():
        if isinstance(v, str) and v.startswith("$"):
            key = v[1:]
            v = ev.get(key)
            if key == "weight":
                v = ev.get("weight", 1.0)
            if key == "length":
                v = min(length_cap, ev.get("t_end", ev["t"] + 8) - ev["t"])
            if v is None:
                continue
        p[k] = v
    if gen == "$weapon_sound":
        gen = WEAPON.get(ev.get("weapon", "fist"), "punch")
    f = sfx.GEN[gen]
    return f(seed=seed_of(ev.get("type"), ev.get("t"), gen, ev.get("side")), intensity=min(1.0, float(ev.get("intensity", 1.0))), **p)


def spatialise(x, az, el, d, mode, loud_ref=2.0):
    g = dsp.distance_model(d, ref=loud_ref, rolloff=1.0)
    x = dsp.air_absorb(x, d) * g
    out = {}
    if "stereo" in mode:
        gl, gr = dsp.pan_gains(az * 0.85)
        out["stereo"] = np.stack([x * gl, x * gr], 1)
    if "binaural" in mode:
        out["binaural"] = dsp.binaural(x, az, el)
    if "51" in mode:
        out["51"] = dsp.surround51(x, az)
    if "foa" in mode:
        out["foa"] = dsp.foa(x, az, el)
    return out, g


def mix(events_path, spec, out_dir, modes=("stereo",), target_lufs=None, extra_dialogue=None, root=None):
    ev = json.load(open(events_path))
    fps, dur = ev["fps"], ev["duration"]
    N = dsp.secs(dur + 0.5)
    au = spec.get("audio", {})
    room = ev.get("acoustics", "outdoor")
    L = Listener(ev.get("camera_track", []), fps)
    chans = {"stereo": 2, "binaural": 2, "51": 6, "foa": 4}
    buses = {b: {m: np.zeros((N, chans[m]), np.float32) for m in modes} for b in ("dialogue", "foley", "sfx", "ambience", "music")}
    sends = {m: np.zeros((N, chans[m]), np.float32) for m in modes}
    cues = []
    actor_w = {a["id"]: a.get("weight", 1.0) for a in spec.get("actors", [])}

    def place(x, t, bus, pos=None, gain_db=0.0, gen="", loud_ref=2.0, send=0.15):
        i0 = dsp.secs(max(0.0, t))
        if i0 >= N:
            return
        x = x[: N - i0] * dsp.undb(gain_db)
        if pos is not None:
            az, el, d = L.relative(pos, t)
            sp, g = spatialise(x, az, el, d, modes, loud_ref)
            snd = send * min(3.0, 0.6 + d / 10)
        else:
            az = el = 0.0
            d, g = 0.0, 1.0
            sp = {m: (np.stack([x, x], 1) if x.ndim == 1 else x) if chans[m] == 2 else
                  (dsp.surround51(x, 0) if m == "51" else dsp.foa(x, 0)) for m in modes}
            snd = send
        for m in modes:
            y = sp[m]
            n = len(y)
            buses[bus][m][i0:i0 + n] += y
            sends[m][i0:i0 + n] += y * snd
        cues.append({"t": round(t, 3), "frame": int(round(t * fps)) + 1, "gen": gen, "bus": bus, "gain_db": round(gain_db + dsp.db(np.array([g]))[0], 1),
                     "az_deg": round(math.degrees(az)), "dist": round(d, 1)})

    # ---- events
    for e in ev["events"]:
        typ = e["type"]
        if typ not in EVENT_MAP:
            continue
        e = dict(e)
        e.setdefault("weight", actor_w.get(e.get("actor"), 1.0))
        if e.get("pos") is not None and typ in ("explosion",):
            _, _, d = L.relative(e["pos"], e["t"])
            e["distance"] = d
            e["sound_delay"] = d / 343.0 if au.get("speed_of_sound", True) else 0.0
        if typ == "lightning":
            _, _, d = L.relative(e["pos"], e["t"])
            e["near_gain"] = 0 if d < 150 else -60
        if typ == "strike_contact" and e.get("pos") is None and e.get("actor") in ev.get("actor_track", {}):
            tr = ev["actor_track"][e["actor"]]
            e["pos"] = tr[min(len(tr) - 1, int(e["t"] * fps / ev["actor_track"]["step"]))]
        for gen, params, bus, toff, gdb in EVENT_MAP[typ]:
            toff = e.get(toff[1:], 0.0) if isinstance(toff, str) else toff
            gdb = e.get(gdb[1:], 0.0) if isinstance(gdb, str) else gdb
            if gdb <= -59:
                continue
            x = render_layer(gen, params, e, dur - e["t"] + 1)
            place(x, e["t"] + toff, bus, e.get("pos"), gdb, gen, LOUD.get(typ, 2.0), 0.35 if typ in LOUD else 0.18)
    # ---- dialogue (processed voice files; spatialised at the speaking actor's head)
    import voice
    for dl in list(au.get("dialogue", [])) + list(extra_dialogue or []):
        fpath = Path(dl["file"]) if Path(dl["file"]).is_absolute() or root is None else Path(root) / dl["file"]
        x = dsp.load(fpath, mono=True)
        if dl.get("fx"):
            x = voice.process(x, dl["fx"])
        x = dsp.mono(x)
        pos = None
        if dl.get("actor") in ev.get("actor_track", {}):
            tr = ev["actor_track"][dl["actor"]]
            pos = tr[min(len(tr) - 1, int(dl["t"] * fps / ev["actor_track"]["step"]))]
        place(x, dl["t"], "dialogue", pos, dl.get("gain_db", -3), "dialogue", 3.0, 0.12)
    # ---- manual cues: {"t", "gen", "params", "actor"|"pos", "gain_db", "bus", "voice_fx"}
    for c in au.get("cues", []):
        x = sfx.GEN[c["gen"]](seed=seed_of("cue", c["t"], c["gen"]), **c.get("params", {}))
        if c.get("voice_fx"):
            x = voice.process(x, c["voice_fx"])
        pos = c.get("pos")
        if c.get("actor") in ev.get("actor_track", {}):
            tr = ev["actor_track"][c["actor"]]
            pos = tr[min(len(tr) - 1, int(c["t"] * fps / ev["actor_track"]["step"]))]
        place(dsp.mono(x), c["t"], c.get("bus", "sfx"), pos, c.get("gain_db", -3), c["gen"], c.get("loud_ref", 6.0), 0.3)
    # ---- ambience beds (wide, decorrelated, not tied to camera)
    for k, name in enumerate(au.get("ambience", [])):
        gen = {"wind": "wind", "rain": "rain", "room": "room_tone", "room_tone": "room_tone", "fire": "fire_loop"}.get(name, name)
        Ls = sfx.GEN[gen](dur=dur + 0.5, seed=11 + k)
        Rs = sfx.GEN[gen](dur=dur + 0.5, seed=97 + k)
        st = np.stack([Ls, Rs], 1)
        for m in modes:
            if chans[m] == 2:
                buses["ambience"][m][: len(st)] += st[:N] * dsp.undb(-6)
            elif m == "51":
                q = np.zeros((len(st), 6), np.float32)
                q[:, 0], q[:, 1], q[:, 4], q[:, 5] = st[:, 0], st[:, 1], st[:, 1] * 0.8, st[:, 0] * 0.8
                buses["ambience"][m][: len(q)] += q[:N] * dsp.undb(-8)
            else:
                buses["ambience"][m][: len(st)] += dsp.foa(st.mean(1), 0)[:N] * dsp.undb(-8)
        cues.append({"t": 0, "gen": gen, "bus": "ambience", "gain_db": -6})
    # ---- temp score
    sc = au.get("score")
    if au.get("music"):
        mus = dsp.stereo(dsp.load(au["music"]))
        for m in modes:
            if chans[m] == 2:
                buses["music"][m][: min(N, len(mus))] += mus[:N] * dsp.undb(au.get("music_gain_db", -8))
        cues.append({"t": 0, "gen": "music_file", "bus": "music"})
    elif sc:
        dr = sfx.drone(dur + 0.5, seed=5, mood="dark" if "dark" in sc.get("style", "dark") else "light")
        place(dr, 0.0, "music", None, -10, "drone", send=0.05)
        for h in sc.get("hits", []):
            place(sfx.riser(seed=seed_of("riser", h), dur=1.6), h - 1.6, "music", None, -12, "riser", send=0.1)
            place(sfx.braam(seed=seed_of("braam", h)), h, "music", None, -4, "braam", send=0.2)
    # ---- bus processing
    for m in modes:
        if room != "none":
            wet = dsp.reverb(sends[m][:, :2] if chans[m] >= 2 else sends[m], room, 1.0) if chans[m] == 2 else None
            if wet is not None:
                buses["sfx"][m] += wet[:N] * 0.5
        d = buses["dialogue"][m]
        if np.any(d):  # duck music + ambience under dialogue (sidechain)
            env = np.convolve(np.abs(d).max(1), np.ones(dsp.secs(0.15)) / dsp.secs(0.15), "same")
            duck = dsp.undb(-9 * np.clip(env / (env.max() + 1e-9) * 4, 0, 1))[:, None]
            buses["music"][m] *= duck
            buses["ambience"][m] *= 0.5 + 0.5 * duck
    out = Path(out_dir)
    (out / "stems").mkdir(parents=True, exist_ok=True)
    report = {"modes": list(modes), "cues": len(cues)}
    tgt = target_lufs if target_lufs is not None else au.get("target_lufs", -16)
    for m in modes:
        for b in buses:
            if m == "stereo" and np.any(buses[b][m]):
                dsp.save(out / "stems" / f"{b}.wav", buses[b][m])
        fx = buses["foley"][m] + buses["sfx"][m]
        if chans[m] == 2:
            fx = dsp.compress(fx, -20, 2.0, 0.01, 0.2)
        mixed = buses["dialogue"][m] * 1.0 + fx + buses["ambience"][m] + buses["music"][m]
        if chans[m] == 2:
            mixed = dsp.compress(mixed, -14, 1.8, 0.02, 0.3, 1.0)  # glue
            mixed = dsp.loudness_normalize(mixed, tgt)
        else:
            mixed = dsp.limiter(mixed * dsp.undb(tgt - dsp.lufs(mixed[:, :2])), -1.3)
        name = {"stereo": "mix_stereo.wav", "binaural": "mix_binaural.wav", "51": "mix_51.wav", "foa": "mix_foa_ambix.wav"}[m]
        dsp.save(out / name, mixed[: dsp.secs(dur)])
        report[name] = {"lufs": round(dsp.lufs(mixed[:, :2]), 1), "true_peak_db": round(dsp.true_peak_db(mixed[:, :2]), 1)}
    json.dump(cues, open(out / "cue_sheet.json", "w"), indent=0)
    return report
