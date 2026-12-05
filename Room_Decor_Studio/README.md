# Room Decor Studio - من غرفة فارغة إلى غرفة مصممة

ست مهارات لـ Claude Code وأداة واحدة (`roomkit`) تحوّل غرفة فارغة، من صورها أو مخططها، إلى تصميم ديكور
مبني على أمثلة حقيقية، ثم إلى نموذج ثلاثي الأبعاد تتجوّل فيه بالمتصفح أو بنظارة الواقع الافتراضي، ثم إلى
مخططات تنفيذ للمقاول.

Six Claude Code skills and one tool (`roomkit`) that turn an empty room, from photos or a plan, into a decor
design built on real references, a 3D model you can walk through in a browser or a VR headset, and an
execution pack for the contractor.

## المهارات

| المهارة | تفعل | مثال طلب |
|---|---|---|
| `room-makeover` | تدير المشروع كاملاً بخمس مراحل وبوابات موافقة، وتملك الأداة | «حوّل غرفتي الفاضية إلى مجلس» |
| `room-capture` | تقيس الغرفة من الصور أو المخطط بهامش خطأ معلن | «قِس غرفتي من هذه الصور» |
| `decor-research` | تبحث عن ديكورات حقيقية منفذة، وتبني خيارات وتقيّمها، وتحدد التحوير | «ابحث لي عن ديكورات مجلس عماني» |
| `furniture-layout` | توزّع الأثاث والإضاءة وتفحص الممرات والمسافات وتحسب المقاعد | «وزّع الأثاث وافحص الممرات» |
| `room-3d-vr` | تبني نموذج GLB وعارض ويب وواقع افتراضي، وتختبره آلياً | «أبغى أشوف الغرفة في نظارة كويست» |
| `decor-execution-pack` | مخططات ومواقع وإضاءة وواجهات وجداول كميات قابلة للطباعة | «جهّز المخططات للمقاول» |

## roomkit

```bash
python3 skills/room-makeover/scripts/roomkit.py --help
python3 skills/room-makeover/scripts/roomkit.py new my-room --use majlis
python3 skills/room-makeover/scripts/roomkit.py all my-room/scene.json      # check + 3D + viewer + pack
```
Pure Python 3.8+ (glTF writer, drawings, quantities, measurement). Pillow for PNG output. Node 18+ and
Playwright only for automatic screenshots and the emulated VR test (`preview`) and for looking at a
reference page's photos (`refsheet`).

Realistic surfaces: the 3D model uses a small library of photo-scanned materials (oak, white-stained pine,
linen, cotton, leather, painted wall, plaster, marble, laminate; 1.6 MB) in
`skills/room-makeover/assets/textures/`, all CC0 from Poly Haven and ambientCG (`SOURCE.md` there).
Bought pieces can be drawn as product forms (`style`: post-and-slat bed, panel-and-loop desk, sliding-door
wardrobe, office chair, task lamp...) built to the maker's published sizes. `tools/fetch_textures.py` rebuilds it (maintainers only; needs
network, Pillow, numpy).

## Install

- From this repository: `./install.sh room` installs the six skills into `~/.claude/skills` (or set `DEST`).
- Into a project: copy `skills/*` into `<project>/.claude/skills/`.
- As a plugin: `/plugin marketplace add` this repository, then install `room-decor-studio`.
The skills call each other's files by relative path, so keep the six folders side by side.

## Tested

| test | result |
|---|---|
| `tests/check_structure.py` - frontmatter, sizes, referenced files, every command's `--help` | OK: 6 skills, 16/16 commands |
| `tests/test_measure_synthetic.py` - measuring a rendered room from two photos | tiles: median 1.3-1.7 cm, rug: 3.0-3.4 cm, A4 alone: unusable and flagged by the tool |
| `roomkit preview --xr` - screenshots + emulated Quest 3 session + teleport | passes on the example (emulated; no real headset) |
| `examples/majlis-muscat/` - a full run with real references | see that folder's README |

## Files

```
Room_Decor_Studio/
  skills/room-makeover/        SKILL.md, references/scene-schema.md, scripts/ (roomkit + modules), assets/ (viewer, templates)
  skills/room-capture/         SKILL.md, references/measure-guide.md
  skills/decor-research/       SKILL.md, references/regional-styles.md, references/sources-and-rubric.md
  skills/furniture-layout/     SKILL.md, references/layout-rules.md
  skills/room-3d-vr/           SKILL.md, references/vr-delivery.md
  skills/decor-execution-pack/ SKILL.md, references/execution-notes.md
  tests/  examples/  SOURCES.md  PROGRESS.md
```

Limits: decor and furniture only (no structure, electrical or plumbing design); measurements from photos
are estimates with a stated +/-; the 3D furniture is schematic unless real product models are added.
