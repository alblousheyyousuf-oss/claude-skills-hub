"""Audio analysis: onsets, tempo/beat grid (to cut picture on music), sync verification against events."""
from __future__ import annotations

import numpy as np
from scipy import signal

import dsp
from dsp import SR


def onset_envelope(x, hop=512):
    f, t, Z = signal.stft(dsp.mono(x), SR, nperseg=2048, noverlap=2048 - hop)
    mag = np.log1p(np.abs(Z))
    flux = np.maximum(0, np.diff(mag, axis=1)).sum(0)
    return flux / (flux.max() + 1e-9), hop


def onsets(x, thresh=0.25, min_gap=0.06):
    env, hop = onset_envelope(x)
    peaks, _ = signal.find_peaks(env, height=thresh, distance=max(1, int(min_gap * SR / hop)))
    return [round(float(p * hop / SR), 4) for p in peaks]


def tempo_beats(x):
    env, hop = onset_envelope(x)
    fr = SR / hop
    ac = np.correlate(env - env.mean(), env - env.mean(), "full")[len(env) - 1:]
    lo, hi = int(fr * 60 / 180), int(fr * 60 / 60)
    lag = lo + int(np.argmax(ac[lo:hi]))
    bpm = 60 * fr / lag
    phase = int(np.argmax([env[k::lag].sum() for k in range(lag)]))
    beats = [round((phase + k * lag) / fr, 4) for k in range((len(env) - phase) // lag + 1)]
    return round(bpm, 1), beats


def sync_check(stem_path, events, fps, types=("footstep", "land", "strike_contact", "knee_impact", "ground_impact"), window=0.25, tol_frames=1.0):
    """For each picture event, look for an audio onset within +-window s. Matched events report frame offsets;
    events with no onset (masked/quiet/distant) are counted separately instead of polluting the offset stats."""
    x = dsp.load(stem_path, mono=True)
    ons = np.array(onsets(x, 0.08, 0.03))
    offs, unmatched = [], 0
    for e in events:
        if e["type"] not in types:
            continue
        d = ons - e["t"] if len(ons) else np.array([])
        near = d[np.abs(d) <= window] if len(d) else d
        if not len(near):
            unmatched += 1
            continue
        offs.append(float(near[np.argmin(np.abs(near))]) * fps)
    if not offs:
        return {"checked": 0, "unmatched": unmatched}
    a = np.abs(np.array(offs))
    return {"checked": len(offs), "unmatched": unmatched, "median_offset_frames": round(float(np.median(offs)), 2),
            "within_tol": int((a <= tol_frames).sum()), "max_abs_offset_frames": round(float(a.max()), 2)}
