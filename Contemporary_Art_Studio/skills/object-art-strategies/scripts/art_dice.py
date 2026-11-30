#!/usr/bin/env python3
"""art_dice — roll creative constraints for object art / installation ideation.

usage:
  art_dice.py [--n 3] [--lang en|ar|both] [--axes operation,material,...] [--lock axis=value ...] [--seed N]
  art_dice.py --list
Standard library only. Data: dice.json next to this file.
"""
import argparse, json, random, sys
from pathlib import Path

DATA = json.loads((Path(__file__).with_name("dice.json")).read_text(encoding="utf-8"))
ORDER = ["operation", "material", "scale", "site", "duration", "viewer", "constraint"]
LABELS = {"operation": ("operation", "العملية"), "material": ("material", "المادة"), "scale": ("scale", "المقياس"),
          "site": ("site", "الموقع"), "duration": ("duration", "المدة"), "viewer": ("viewer", "المتلقي"),
          "constraint": ("constraint", "القيد")}


def fmt(pair, lang):
    en, ar = pair
    return en if lang == "en" else ar if lang == "ar" else f"{en} / {ar}"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--n", type=int, default=1, help="number of rolls")
    p.add_argument("--lang", choices=["en", "ar", "both"], default="both")
    p.add_argument("--axes", default=",".join(ORDER), help="comma list of axes to roll")
    p.add_argument("--lock", action="append", default=[], help='fix an axis, e.g. material="salt"')
    p.add_argument("--seed", type=int, help="reproducible roll")
    p.add_argument("--list", action="store_true", help="print all axes and values")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    a = p.parse_args()

    if a.list:
        for ax in ORDER:
            print(f"## {ax} ({len(DATA[ax])})")
            for v in DATA[ax]:
                print("  -", fmt(v, a.lang))
        return

    axes = [x.strip() for x in a.axes.split(",") if x.strip()]
    bad = [x for x in axes if x not in DATA]
    if bad:
        sys.exit(f"unknown axis: {', '.join(bad)} (choose from {', '.join(ORDER)})")
    locks = {}
    for l in a.lock:
        if "=" not in l:
            sys.exit(f"--lock needs axis=value, got {l!r}")
        k, v = l.split("=", 1)
        if k not in DATA:
            sys.exit(f"unknown axis in --lock: {k}")
        locks[k] = v.strip().strip('"')
        if k not in axes:
            axes.append(k)

    rng = random.Random(a.seed)
    rolls = []
    for _ in range(max(1, a.n)):
        r = {}
        for ax in axes:
            r[ax] = locks[ax] if ax in locks else fmt(rng.choice(DATA[ax]), a.lang)
        rolls.append(r)

    if a.json:
        print(json.dumps(rolls, ensure_ascii=False, indent=1))
        return
    for i, r in enumerate(rolls, 1):
        print(f"— roll {i} —")
        for ax in axes:
            en, ar = LABELS[ax]
            lab = en if a.lang == "en" else ar if a.lang == "ar" else f"{en}/{ar}"
            print(f"  {lab}: {r[ax]}")
    en = ("Prompt: if the seed had to <operation> using <material> at <scale> in <site> for <duration>, "
          "where the viewer <viewer>, under <constraint> — what is the work, and what is its second reading?")
    ar = ("السؤال: لو كان على البذرة أن تمرّ بـ<العملية> بمادة <المادة> بمقياس <المقياس> في <الموقع> لمدة <المدة>، "
          "والمتلقي <المتلقي>، تحت <القيد> — فما العمل، وما قراءته الثانية؟")
    print("\n" + (en if a.lang == "en" else ar if a.lang == "ar" else en + "\n" + ar))


if __name__ == "__main__":
    main()
