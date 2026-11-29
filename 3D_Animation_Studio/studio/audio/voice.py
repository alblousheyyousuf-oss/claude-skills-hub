"""Voice production: cleanup, character/creature presets, TTS (scratch), lip-sync curves.

Presets are chains of DSP steps; add your own in PRESETS (no code changes elsewhere).
Consent: only process voices you own or are licensed to use; never clone a real person's voice without consent.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

import dsp
from dsp import SR

PRESETS = {
    "cleanup":   [("hp", 80), ("denoise", 0.6), ("deess",), ("comp", -20, 3), ("eq", [("peak", 3000, 2, 1.0)])],
    "broadcast": [("hp", 70), ("denoise", 0.4), ("eq", [("lowshelf", 150, 2, 0.7), ("peak", 3500, 3, 1.0)]), ("comp", -18, 4), ("limit",)],
    "radio":     [("bp", 400, 3000), ("drive", 3.0), ("comp", -20, 6), ("noise", -38)],
    "walkie":    [("bp", 500, 2600), ("crush", 10, 2), ("drive", 4.0), ("noise", -30), ("squelch",)],
    "telephone": [("bp", 300, 3400), ("drive", 1.5), ("comp", -20, 4)],
    "helmet":    [("eq", [("peak", 900, 6, 2.0)]), ("reverb", "helmet", 0.35), ("lp", 7000)],
    "megaphone": [("bp", 600, 4000), ("drive", 6.0), ("reverb", "outdoor", 0.25)],
    "robot":     [("ring", 50), ("pitch", -2), ("chorus",), ("crush", 12, 1), ("eq", [("peak", 2000, 4, 1.5)])],
    "android":   [("formant", 0.9), ("ring", 30), ("delay", 0.012, 0.6, 0.3), ("hp", 120)],
    "monster":   [("pitch", -7, True), ("formant", 0.72), ("sub",), ("drive", 2.5), ("reverb", "cave", 0.25)],
    "giant":     [("pitch", -5, True), ("formant", 0.78), ("sub",), ("reverb", "hall", 0.3)],
    "demon":     [("layer", [("pitch", -12, True)], 0.7), ("formant", 0.8), ("drive", 3.0), ("reverb", "cathedral", 0.3)],
    "ghost":     [("hp", 300), ("chorus",), ("reverse_reverb", "cathedral"), ("reverb", "cathedral", 0.5)],
    "alien":     [("ring", 120), ("vibrato", 7, 0.6), ("formant", 1.25), ("delay", 0.09, 0.4, 0.3)],
    "elf":       [("pitch", 3, True), ("formant", 1.12), ("reverb", "forest", 0.15)],
    "child":     [("pitch", 5, False), ("formant", 1.2)],
    "cave_echo": [("reverb", "cave", 0.45), ("delay", 0.32, 0.35, 0.3)],
    "whisper":   [("hp", 200), ("eq", [("highshelf", 5000, 4, 0.7)]), ("comp", -26, 3)],
}


def _step(x, st):
    op = st[0]
    if op == "hp":
        return dsp.hp(x, st[1], 2)
    if op == "lp":
        return dsp.lp(x, st[1], 2)
    if op == "bp":
        return dsp.bp(x, st[1], st[2], 2)
    if op == "eq":
        return dsp.eq(x, [(k, f, g, q) for k, f, g, q in st[1]])
    if op == "comp":
        return dsp.compress(x, st[1], st[2], 0.005, 0.15, makeup_db=abs(st[1]) * (1 - 1 / st[2]) * 0.5)
    if op == "limit":
        return dsp.limiter(x, -1.0)
    if op == "drive":
        return dsp.saturate(x * 1.2, st[1]) * 0.7
    if op == "crush":
        return dsp.bitcrush(x, st[1], st[2])
    if op == "ring":
        return x * 0.4 + dsp.ringmod(x, st[1]) * 0.8
    if op == "pitch":
        return dsp.rubberband(x, st[1], formant=bool(st[2]) if len(st) > 2 else False)
    if op == "formant":
        return dsp.formant_shift(x, st[1])
    if op == "chorus":
        return dsp.chorus(x)
    if op == "delay":
        return dsp.delay(x, st[1], st[2], st[3])
    if op == "reverb":
        return dsp.mono(dsp.reverb(x, st[1], st[2]))
    if op == "reverse_reverb":
        r = dsp.mono(dsp.reverb(x[::-1], st[1], 0.9))[::-1]
        return x * 0.7 + r * 0.5
    if op == "sub":
        y = dsp.rubberband(x, -12)
        return x + dsp.lp(y[: len(x)] if len(y) >= len(x) else np.pad(y, (0, len(x) - len(y))), 300) * 0.6
    if op == "layer":
        y = x
        for s2 in st[1]:
            y = _step(y, s2)
        n = min(len(x), len(y))
        return x[:n] + y[:n] * st[2]
    if op == "vibrato":
        n = len(x)
        t = np.arange(n) / SR
        idx = np.clip(np.arange(n) + st[2] / 1000 * SR * np.sin(2 * np.pi * st[1] * t), 0, n - 1)
        return np.interp(idx, np.arange(n), x).astype(np.float32)
    if op == "noise":
        return x + np.random.default_rng(1).standard_normal(len(x)).astype(np.float32) * dsp.undb(st[1])
    if op == "squelch":
        tail = dsp.hp(np.random.default_rng(2).standard_normal(dsp.secs(0.18)).astype(np.float32), 1500) * 0.15
        return np.concatenate([x, tail])
    if op == "denoise":
        return spectral_gate(x, st[1])
    if op == "deess":
        s = dsp.bp(x, 5000, 9000)
        env = np.convolve(np.abs(s), np.ones(480) / 480, "same")
        g = np.clip(1 - (env / (np.percentile(env, 95) + 1e-9) - 0.6), 0.4, 1.0)
        return (x - s + s * g).astype(np.float32)
    raise ValueError(f"unknown voice step {op}")


def spectral_gate(x, amount=0.6, n_fft=1024):
    """Noise reduction: estimate noise floor from the quietest 10% of frames, subtract with smoothing."""
    from scipy import signal
    f, t, Z = signal.stft(x, SR, nperseg=n_fft)
    mag = np.abs(Z)
    energy = mag.mean(0)
    noise = np.median(mag[:, energy <= np.percentile(energy, 10)], axis=1, keepdims=True)
    gain = np.clip(1 - amount * noise / (mag + 1e-9) * 1.5, 0.05, 1.0)
    gain = signal.convolve2d(gain, np.ones((3, 5)) / 15, mode="same")
    _, y = signal.istft(Z * gain, SR, nperseg=n_fft)
    return y[: len(x)].astype(np.float32)


def process(x, preset):
    chain = PRESETS[preset] if isinstance(preset, str) else preset
    y = dsp.mono(x).astype(np.float32)
    for st in chain:
        y = _step(y, st)
    return dsp.peak_norm(y, -1.0)


def tts(text, out, voice=None, engine="auto"):
    """Scratch dialogue. Engines (first available): kokoro (Apache-2.0, needs torch), piper (CLI), espeak-ng (robotic, for timing only)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if engine in ("auto", "kokoro"):
        try:
            from kokoro import KPipeline  # optional
            pipe = KPipeline(lang_code="a")
            audio = np.concatenate([a for _, _, a in pipe(text, voice=voice or "af_heart")])
            dsp.save(out, np.asarray(audio, np.float32), 24000)
            return {"engine": "kokoro", "file": str(out)}
        except Exception:
            if engine == "kokoro":
                raise
    if engine in ("auto", "piper") and shutil.which("piper") and voice:
        subprocess.run(["piper", "--model", voice, "--output_file", str(out)], input=text.encode(), check=True, capture_output=True)
        return {"engine": "piper", "file": str(out)}
    if shutil.which("espeak-ng"):
        subprocess.run(["espeak-ng", "-v", voice or "en-us+m3", "-s", "150", "-w", str(out), text], check=True, capture_output=True)
        return {"engine": "espeak-ng (scratch quality)", "file": str(out)}
    raise RuntimeError("no TTS engine: pip install kokoro (+torch) or install piper / espeak-ng")


def lipsync(x, fps=24, t0=0.0, smooth=2):
    """Amplitude + spectral-tilt lip-sync -> [(t, jawOpen)] per frame. For phoneme-accurate visemes use
    Rhubarb Lip Sync (MIT) if installed; this is the dependency-free fallback."""
    xm = dsp.mono(x)
    hop = SR // fps
    frames = len(xm) // hop + 1
    out = []
    rms = np.array([np.sqrt(np.mean(xm[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(frames)])
    ref = np.percentile(rms, 95) + 1e-9
    v = np.clip((dsp.db(rms) - dsp.db(np.array([ref]))[0] + 30) / 30, 0, 1)
    v = np.convolve(v, np.ones(2 * smooth + 1) / (2 * smooth + 1), "same")
    for i, a in enumerate(v):
        out.append((round(t0 + i / fps, 4), round(float(a) * 0.85, 3)))
    return out
