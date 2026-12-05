---
name: room-makeover
description: >-
  يدير مشروع تحويل غرفة فارغة (من صور أو مخطط) إلى غرفة مصممة كاملة عبر خمس مراحل ببوابات موافقة:
  قياس الغرفة، بحث عن ديكورات حقيقية واختيارها وتحويرها، توزيع الأثاث، نموذج ثلاثي الأبعاد وواقع
  افتراضي، ثم مخططات التنفيذ. يملك أداة roomkit المشتركة وصيغة scene.json وملف PROGRESS.md.
  يُستدعى عند طلب المشروع كاملاً أو متابعته: «صمّم غرفتي الفاضية من الصفر»، «حوّل هذه الغرفة إلى
  مجلس»، «كمّل مشروع الغرفة». لطلب مرحلة واحدة تُستدعى مهارتها مباشرة (room-capture، decor-research،
  furniture-layout، room-3d-vr، decor-execution-pack). End-to-end makeover of an empty room: measure,
  research real decor, select and adapt, lay out furniture, build a 3D/VR model, produce execution
  drawings, with owner approval between stages. Use for "design my empty room", "turn this room into a
  majlis", "continue the room project". Not for a single stage, and not for architecture, structure or
  MEP engineering.
---

# Room makeover - the orchestrator

Turns an empty room into a decorated, measured, buildable room. Each stage has its own skill; this one
keeps them in order, owns the shared tool (`roomkit`) and the project files, and stops for the owner's
approval between stages. Why gates: every later stage is built on the previous one (a wrong wall length
moves every piece of furniture and every drawing), so a cheap "yes" early saves a full redo later.

## Tool

```bash
RK="python3 ${CLAUDE_SKILL_DIR}/scripts/roomkit.py"      # from the other skills: ${CLAUDE_SKILL_DIR}/../room-makeover/scripts/roomkit.py
$RK --help
```
Python 3.8+ only; Pillow for PNG output (grid, zoom, plan PNGs); Node 18+ with Playwright only for
`preview` (screenshots and the emulated VR test) and `refsheet` (photos of a reference page). Exit codes: 0 ok, 2 findings, 3 invalid input, 4 missing
dependency. Every command prints what it wrote; read the output instead of assuming.

## Project

```
<project>/
  PROGRESS.md      stages, decisions, open questions, next step   <- read first when resuming
  scene.json       the room, its finishes, furniture and lights    <- single source of truth
  design.json      brief, real references, options, scores, selection, adaptation, traced elements
  input/           the owner's photos, plans, sketches
  research/        notes.md (what was searched, what was found)
  out/             room.glb, viewer/, previews/, plan and elevation drawings, exec/ (the pack)
```
Create it with `$RK new <project> --use majlis|living|bedroom|dining|office|kids --label "..."`. It never
overwrites existing files.

## Stages

| # | Skill | Produces | Gate (owner approves before the next stage) |
|---|---|---|---|
| 1 | room-capture | `scene.json` room: size, ceiling, doors, windows, tolerance, sources | the dimensions and the "measure on site" list |
| 2 | decor-research | `design.json`: >= 3 real references, 2-4 options scored, selection, adaptation level | the chosen option and how much to change it |
| 3 | furniture-layout | `scene.json` items + lights, `out/plan-furniture.png`, `check` with 0 errors | the furniture plan |
| 4 | room-3d-vr | `out/room.glb`, `out/viewer/`, previews | the 3D walk-through |
| 5 | decor-execution-pack | `out/exec/index.html`: plans, elevations, schedules, BOQ | handed to the owner / contractor |

Run each stage by following that skill. After each stage update `PROGRESS.md` (status, output files,
decisions, open questions, next step), show the owner the key output (image or table, not a file list),
and ask the gate question. When the owner is not available, continue with stated assumptions and mark the
stage "provisional" in PROGRESS.md rather than stopping.

Fast path: when the owner asks for a quick concept, stages can run back to back with defaults, and
`$RK all scene.json` produces check + model + viewer + pack in one go. Still say which numbers are assumed.

## Rules for every stage

- **scene.json is the truth.** Change it, rerun the tool; never edit generated drawings or models by hand.
- **Real examples, not imagination.** Designs come from references that were actually opened (URL, date,
  what was observed). Generated images are never references. `$RK validate design.json` enforces it.
- **Every number has a source**: tape, plan, photo + reference (with +/-), or assumed. Assumed numbers go
  on the "measure on site" list.
- **Report honestly**: label results "measured", "estimated" or "not checked"; show tool output, not
  paraphrase.
- **Ask first** before sending email, publishing or hosting anything online, buying, or contacting anyone.
- **Later changes**: classify the request (minor / moderate / major, see decor-research) and go back to
  the earliest stage it affects; rerun the stages after it.

## Resuming

If `PROGRESS.md` exists, read it and continue from "Next step". Run `$RK validate scene.json` and
`$RK check scene.json` before touching anything, so you start from the real state of the files.

## Done when

- All five stages are "done" (or explicitly skipped by the owner) in PROGRESS.md.
- `check` reports 0 errors; the warnings left are listed with a reason to accept them.
- `design.json` validates; the pack and the viewer open; the "measure on site" list is delivered.

## Reference

- `references/scene-schema.md` - every field of scene.json and design.json, item types and default sizes,
  styles and finishes. Read it when writing or editing scene.json or design.json by hand, or when a
  `validate` message is unclear.
