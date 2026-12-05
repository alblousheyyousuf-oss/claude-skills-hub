#!/usr/bin/env python3
"""Structural check of the Room Decor Studio skills (no third-party packages).

For every skills/*/SKILL.md: YAML frontmatter with name (kebab-case, <= 64, matches the folder, no reserved
words) and description (<= 1024 chars); body < 500 lines; every `references/...`, `scripts/...`, `assets/...`
path the body mentions exists; every reference file is mentioned by its SKILL.md (no orphans) and has a
contents line when > 100 lines. Then: every roomkit sub-command answers --help, the JSON templates parse.
Usage: python3 check_structure.py [skills_dir]   (default: ../skills next to this file). Exit 1 on any error.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "..", "skills")
errors, notes = [], []


def frontmatter(text):
    if not text.startswith("---\n"):
        return None, text
    end = text.index("\n---", 4)
    head, body = text[4:end], text[end + 4:].lstrip("\n")
    meta, key, buf, folded = {}, None, [], False
    for line in head.splitlines():
        m = re.match(r"^([a-z_-]+):\s*(.*)$", line)
        if m and not line.startswith(" "):
            if key:
                meta[key] = " ".join(buf).strip() if folded else "\n".join(buf).strip()
            key, val = m.group(1), m.group(2)
            folded = val in (">-", ">", "|", "|-")
            buf = [] if folded else [val.strip().strip('"').strip("'")]
        elif key:
            buf.append(line.strip())
    if key:
        meta[key] = " ".join(buf).strip() if folded else "\n".join(buf).strip()
    return meta, body


skills = sorted(d for d in os.listdir(ROOT) if os.path.isfile(os.path.join(ROOT, d, "SKILL.md")))
rows = []
for s in skills:
    d = os.path.join(ROOT, s)
    text = open(os.path.join(d, "SKILL.md"), encoding="utf-8").read()
    meta, body = frontmatter(text)
    if meta is None:
        errors.append(f"{s}: no YAML frontmatter")
        continue
    name, desc = meta.get("name", ""), meta.get("description", "")
    if name != s:
        errors.append(f"{s}: name {name!r} does not match the folder")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
        errors.append(f"{s}: name must be kebab-case, <= 64 chars")
    if "anthropic" in name or "claude" in name:
        errors.append(f"{s}: name contains a reserved word")
    if not desc:
        errors.append(f"{s}: empty description")
    if len(desc) > 1024:
        errors.append(f"{s}: description {len(desc)} chars (> 1024)")
    if re.search(r"<[a-z]+>", desc):
        errors.append(f"{s}: description contains an XML-like tag")
    lines = body.count("\n") + 1
    if lines >= 500:
        errors.append(f"{s}: SKILL.md body {lines} lines (>= 500)")
    # paths mentioned in the body
    for p in sorted(set(re.findall(r"`((?:\.\./[a-z-]+/)?(?:references|scripts|assets)/[A-Za-z0-9_./-]+)`", body))):
        full = os.path.normpath(os.path.join(d, p))
        if not os.path.exists(full):
            errors.append(f"{s}: mentions {p} which does not exist")
    refdir = os.path.join(d, "references")
    for f in sorted(os.listdir(refdir)) if os.path.isdir(refdir) else []:
        if f"references/{f}" not in body:
            errors.append(f"{s}: references/{f} is never mentioned in SKILL.md (orphan)")
        rt = open(os.path.join(refdir, f), encoding="utf-8").read()
        n = rt.count("\n")
        if n > 100 and "Contents" not in rt[:600]:
            errors.append(f"{s}: references/{f} has {n} lines but no contents line at the top")
    rows.append((s, len(desc), lines, len(os.listdir(refdir)) if os.path.isdir(refdir) else 0))

# roomkit commands
rk = os.path.join(ROOT, "room-makeover", "scripts", "roomkit.py")
cmds = ["new", "grid", "zoom", "measure", "validate", "score", "check", "plan", "elevation", "build", "viewer",
        "refsheet", "preview", "boq", "pack", "all"]
r = subprocess.run([sys.executable, rk, "--help"], capture_output=True, text=True)
if r.returncode != 0:
    errors.append("roomkit --help failed: " + r.stderr[-300:])
ok_cmds = 0
for c in cmds:
    r = subprocess.run([sys.executable, rk, c, "--help"], capture_output=True, text=True)
    if r.returncode != 0 or "usage" not in r.stdout:
        errors.append(f"roomkit {c} --help failed")
    else:
        ok_cmds += 1
for t in ("scene.template.json", "design.template.json"):
    try:
        json.load(open(os.path.join(ROOT, "room-makeover", "assets", "templates", t), encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        errors.append(f"template {t}: {e}")
for f in ("index.html", "viewer.js", "vendor/three/build/three.module.js", "vendor/three/examples/jsm/loaders/GLTFLoader.js",
          "vendor/three/examples/jsm/webxr/VRButton.js"):
    if not os.path.exists(os.path.join(ROOT, "room-makeover", "assets", "viewer", f)):
        errors.append(f"viewer file missing: {f}")

print(f"{'skill':<24} {'desc chars':>10} {'body lines':>10} {'refs':>5}")
for s, dl, bl, rf in rows:
    print(f"{s:<24} {dl:>10} {bl:>10} {rf:>5}")
print(f"roomkit sub-commands answering --help: {ok_cmds}/{len(cmds)}")
for e in errors:
    print("ERROR", e)
print("OK" if not errors else f"{len(errors)} error(s)")
sys.exit(1 if errors else 0)
