#!/usr/bin/env python3
"""idea_bank — a plain-Markdown bank of art ideas.

commands:
  new TITLE [--seed S] [--operation O] [--material M] [--site X] [--tags a,b] [--status seed]
  list [--status S] [--tag T]
  search TEXT
  show SLUG
  status SLUG NEW_STATUS
  cross [--tag T] [--seed N]
global: --dir PATH (default: $IDEA_BANK or ./ideas)
Standard library only.
"""
import argparse, datetime as dt, os, random, re, sys
from pathlib import Path

STATUSES = ["seed", "developing", "ready", "made", "dropped"]
FIELDS = ["title", "created", "status", "seed", "operation", "material", "site", "tags"]
BODY = """
## Seed / البذرة
{seed}

## Concept / المفهوم

## Precedents & clichés / الأسبقية والكليشيه

## Materials / المواد

## Open questions / أسئلة مفتوحة

## Log / السجل
- {created}: card created
"""


def slugify(t):
    s = re.sub(r"[^\w؀-ۿ]+", "-", t.strip().lower(), flags=re.UNICODE).strip("-")
    return s or dt.datetime.now().strftime("idea-%Y%m%d%H%M%S")


def parse(path):
    txt = path.read_text(encoding="utf-8")
    meta = {}
    m = re.match(r"---\n(.*?)\n---\n", txt, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    meta["slug"] = path.stem
    meta["_text"] = txt
    return meta


def cards(d):
    return sorted((parse(p) for p in d.glob("*.md")), key=lambda c: c.get("created", ""), reverse=True)


def tags_of(c):
    return [t.strip() for t in c.get("tags", "").split(",") if t.strip()]


def find(d, slug):
    p = d / f"{slug}.md"
    if p.exists():
        return p
    hits = [q for q in d.glob("*.md") if slug in q.stem]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"no unique card for {slug!r}" + (f": {', '.join(h.stem for h in hits)}" if hits else ""))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dir", default=os.environ.get("IDEA_BANK", "ideas"))
    sub = p.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new"); n.add_argument("title")
    for f in ["seed", "operation", "material", "site", "tags"]:
        n.add_argument(f"--{f}", default="")
    n.add_argument("--status", default="seed", choices=STATUSES)
    l = sub.add_parser("list"); l.add_argument("--status", choices=STATUSES); l.add_argument("--tag")
    s = sub.add_parser("search"); s.add_argument("text")
    sh = sub.add_parser("show"); sh.add_argument("slug")
    st = sub.add_parser("status"); st.add_argument("slug"); st.add_argument("new", choices=STATUSES)
    c = sub.add_parser("cross"); c.add_argument("--tag"); c.add_argument("--seed", type=int)
    a = p.parse_args()
    d = Path(a.dir)

    if a.cmd == "new":
        d.mkdir(parents=True, exist_ok=True)
        slug, i = slugify(a.title), 2
        base = slug
        while (d / f"{slug}.md").exists():
            slug, i = f"{base}-{i}", i + 1
        created = dt.date.today().isoformat()
        meta = {"title": a.title, "created": created, "status": a.status, "seed": a.seed, "operation": a.operation,
                "material": a.material, "site": a.site, "tags": a.tags}
        head = "---\n" + "\n".join(f"{k}: {meta[k]}" for k in FIELDS) + "\n---\n"
        (d / f"{slug}.md").write_text(head + f"\n# {a.title}\n" + BODY.format(seed=a.seed, created=created), encoding="utf-8")
        print(f"created {d / (slug + '.md')}")
        return

    if not d.exists():
        sys.exit(f"no idea bank at {d} (create a card with `new` first, or pass --dir)")

    if a.cmd == "list":
        cs = [x for x in cards(d) if (not a.status or x.get("status") == a.status) and (not a.tag or a.tag in tags_of(x))]
        for x in cs:
            print(f"{x.get('created',''):10}  {x.get('status',''):10}  {x['slug']:30}  {x.get('title','')}  [{x.get('tags','')}]")
        print(f"{len(cs)} card(s)")
    elif a.cmd == "search":
        q = a.text.lower()
        for x in cards(d):
            lines = [ln.strip() for ln in x["_text"].splitlines() if q in ln.lower()]
            if lines:
                print(f"{x['slug']}: " + " | ".join(lines[:3]))
    elif a.cmd == "show":
        print(find(d, a.slug).read_text(encoding="utf-8"))
    elif a.cmd == "status":
        path = find(d, a.slug)
        txt = path.read_text(encoding="utf-8")
        txt = re.sub(r"^status: .*$", f"status: {a.new}", txt, count=1, flags=re.M)
        txt = txt.rstrip("\n") + f"\n- {dt.date.today().isoformat()}: status → {a.new}\n"
        path.write_text(txt, encoding="utf-8")
        print(f"{path.stem}: {a.new}")
    elif a.cmd == "cross":
        cs = [x for x in cards(d) if x.get("status") != "dropped" and (not a.tag or a.tag in tags_of(x))]
        if len(cs) < 2:
            sys.exit("need at least 2 cards (not dropped) to cross")
        x, y = random.Random(a.seed).sample(cs, 2)
        print(f"A: {x.get('title')}  — seed: {x.get('seed')} · operation: {x.get('operation')} · material: {x.get('material')}")
        print(f"B: {y.get('title')}  — seed: {y.get('seed')} · operation: {y.get('operation')} · material: {y.get('material')}")
        print("\nHybrid prompts / أسئلة التهجين:")
        print(f"  1. A's seed through B's operation ({y.get('operation') or '?'}) — what is the work?")
        print(f"  2. B's seed in A's material ({x.get('material') or '?'}) — what changes?")
        print("  3. What tension do A and B share that neither shows alone?")


if __name__ == "__main__":
    main()
