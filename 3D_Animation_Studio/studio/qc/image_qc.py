"""Image/sequence QC on rendered frames (downscaled numpy analysis, no images sent to the model).

Checks: black frames, clipped highlights, crushed shadows, flicker (unexplained luminance jumps), frozen frames,
fireflies (isolated hot pixels = undersampled Cycles), noise level, planned-vs-detected cuts.
Lightning/flash/explosion events and planned cuts are whitelisted so storm flashes are not reported as flicker.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image


def load_small(p, w=320):
    im = Image.open(p).convert("RGB")
    h = int(im.height * w / im.width)
    return np.asarray(im.resize((w, h), Image.BILINEAR), dtype=np.float32) / 255.0


def fireflies(a):
    lum = a.mean(-1)
    from scipy.ndimage import median_filter
    med = median_filter(lum, size=3)
    return int(((lum > 0.9) & (med < 0.35)).sum())


def analyse(frames_dir, events=None, fps=24, thresholds=None):
    T = {"black": 0.02, "clip_pct": 4.0, "crush_pct": 35.0, "flicker": 0.06, "freeze": 0.0015, "fireflies": 25, **(thresholds or {})}
    files = sorted(Path(frames_dir).glob("f*.png"))
    if not files:
        return {"verdict": "FAIL", "issues": [{"level": "FAIL", "msg": f"no frames in {frames_dir}"}]}
    whitelist = set()
    planned_cuts = set()
    if events:
        for e in events.get("events", []):
            if e["type"] in ("lightning", "explosion", "energy_burst", "sparks", "cut", "ground_impact", "destruction"):
                f = e.get("frame", int(e["t"] * fps) + 1)
                dur = {"explosion": 2.0, "energy_burst": 0.9, "destruction": 1.5, "lightning": 0.6}.get(e["type"], 0.5)
                whitelist.update(range(f - 2, f + int(dur * fps) + 2))  # the effect's visible life, plus rounding
                if e["type"] == "cut" and f > 1:
                    planned_cuts.add(f)
    stats, issues = [], []
    prev = None
    lum_series, cut_like = [], []
    for p in files:
        f = int(p.stem[1:])
        a = load_small(p)
        lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        s = {"f": f, "mean": float(lum.mean()), "clip": float((lum > 0.985).mean() * 100), "crush": float((lum < 0.015).mean() * 100),
             "ff": fireflies(a)}
        if prev is not None:
            s["diff"] = float(np.abs(a - prev).mean())
            h1 = np.histogram(lum, 32, (0, 1))[0] + 1
            h0 = np.histogram(prev_l, 32, (0, 1))[0] + 1
            s["hist_d"] = float(0.5 * np.abs(h1 / h1.sum() - h0 / h0.sum()).sum())
        stats.append(s)
        lum_series.append(s["mean"])
        prev, prev_l = a, lum
    consec = len(files) > 1 and all(int(b.stem[1:]) - int(a.stem[1:]) == 1 for a, b in zip(files, files[1:]))
    def add(level, msg, frames):
        issues.append({"level": level, "msg": msg, "frames": frames[:8]})
    blk = [s["f"] for s in stats if s["mean"] < T["black"]]
    if blk:
        add("FAIL" if len(blk) > 2 else "WARN", f"{len(blk)} black/near-black frames", blk)
    clip = [s["f"] for s in stats if s["clip"] > T["clip_pct"] and s["f"] not in whitelist]
    if clip:
        add("WARN", f"{len(clip)} frames with >{T['clip_pct']}% clipped highlights (lower exposure/key)", clip)
    crush = [s["f"] for s in stats if s["crush"] > T["crush_pct"]]
    if crush:
        add("WARN", f"{len(crush)} frames with >{T['crush_pct']}% crushed blacks (raise fill/exposure)", crush)
    ff = [s["f"] for s in stats if s["ff"] > T["fireflies"]]
    if ff:
        add("WARN", f"{len(ff)} frames with fireflies (raise samples / clamp indirect / enable denoise)", ff)
    detected_cuts = []
    if consec:
        diffs = np.array([s.get("diff", 0.0) for s in stats])
        hists = np.array([s.get("hist_d", 0.0) for s in stats])
        for k in range(1, len(stats)):
            a, b = stats[k - 1], stats[k]
            lo_, hi_ = max(1, k - 6), min(len(stats), k + 7)
            md = np.median(np.delete(diffs[lo_:hi_], k - lo_)) if hi_ - lo_ > 1 else 0
            mh = np.median(np.delete(hists[lo_:hi_], k - lo_)) if hi_ - lo_ > 1 else 0
            if diffs[k] > max(0.04, 4 * md) or hists[k] > max(0.12, 4 * mh):  # spike vs local motion = a cut
                detected_cuts.append(b["f"])
            elif abs(b["mean"] - a["mean"]) > T["flicker"] and b["f"] not in whitelist:
                add("WARN", f"luminance jump {abs(b['mean'] - a['mean']):.2f} at frame {b['f']} (flicker?)", [b["f"]])
        # frozen picture: only sustained runs (>= 8 frames) of near-identical frames inside a shot
        runs, cur = [], []
        for s_ in stats[1:]:
            if s_.get("diff", 1) < T["freeze"] and s_["f"] not in planned_cuts:
                cur.append(s_["f"])
            else:
                if len(cur) >= 8:
                    runs.append(cur)
                cur = []
        if len(cur) >= 8:
            runs.append(cur)
        if runs:
            add("WARN", f"{len(runs)} frozen-picture runs (>=8 identical frames): held pose or stalled render?", [r[0] for r in runs])
        miss = [c for c in planned_cuts if not any(abs(c - d) <= 1 for d in detected_cuts)]
        extra = [d for d in detected_cuts if not any(abs(c - d) <= 1 for c in planned_cuts) and d not in whitelist]
        if extra:
            add("WARN", f"{len(extra)} unplanned hard changes (pops/teleports?)", extra)
        cut_info = {"planned": len(planned_cuts), "detected_matching": len(planned_cuts) - len(miss)}
    else:
        cut_info = {"note": "sampled frames: temporal checks skipped"}
    lv = [i["level"] for i in issues]
    return {"verdict": "FAIL" if "FAIL" in lv else ("WARN" if lv else "PASS"), "frames": len(stats),
            "mean_luma": round(float(np.mean(lum_series)), 3), "cuts": cut_info, "issues": issues}


if __name__ == "__main__":
    import sys
    ev = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None
    print(json.dumps(analyse(sys.argv[1], ev), indent=1))
