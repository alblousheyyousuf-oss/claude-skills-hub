# Claude Skills Hub

> **جديد: [Room_Decor_Studio/](Room_Decor_Studio/README.md)** — من غرفة فارغة إلى غرفة مزيّنة بنموذج ثلاثي الأبعاد وواقع افتراضي: قياس الغرفة من الصور، البحث عن ديكورات حقيقية وانتقاؤها وتحويرها، توزيع الأثاث، نموذج GLB وعارض WebXR للنظارة، ومخططات تنفيذ وجدول كميات. 6 مهارات + أداة `roomkit`، مع مثال كامل لمجلس في مسقط. التثبيت: `./install.sh room` (أو `/plugin marketplace add` لهذا المستودع ثم `room-decor-studio`).

> **جديد: [Contemporary_Art_Studio/](Contemporary_Art_Studio/README.md)** — استوديو لصياغة الأفكار الفنية وتطويرها: فن الشيء، التركيب، المفاهيمي، الأداء والفن المعاصر. 16 مهارة من تأليفنا + 26 مختارة من GitHub + مكتبة 56 حركة فنية. التثبيت: `cd Contemporary_Art_Studio && ./install.sh` (أو `./install.sh art` هنا).

> **New: [3D_Animation_Studio/](3D_Animation_Studio/README.md)** — a production studio for cinematic 3D animation, VFX, sound design and WebXR: 26 skills + the `studio` CLI (Blender 5.3 headless). Install: `cd 3D_Animation_Studio && ./install.sh` (or `./install.sh studio` here for skills only; or `/plugin marketplace add` this repo and install `3d-animation-studio`).

مهارات لـ Claude لإنتاج أسرع وأعلى كفاءة في الثري دي، ويونيتي، والواقع الافتراضي (Meta Quest)، والفن الضوئي.

- **15 مهارة من تأليفنا** مستخلصة من مشروع حقيقي، في `skills/`.
- **252 مهارة مختارة من GitHub** برخص مفتوحة، في `vendor/`، ومع كل مصدر رخصته و`SOURCE.md`.
- **دراسة الاستهلاك**: `ANALYSIS-AR.md` (أين ذهبت التوكينز وكيف نوفّرها).
- **الفهرس**: `CATALOG.md` (كل مهارة ولماذا، وأدوات مفيدة نشير إليها فقط).

## التثبيت
كل مهارة مثبّتة يُحمَّل وصفها في **كل** جلسة، فثبّت الحزم التي تحتاجها فقط:
```bash
git clone <رابط هذا المستودع> && cd claude-skills-hub
./install.sh list                # عرض الحزم
./install.sh core unity          # المقترح لمشروع يونيتي للنظارة
```
الحزم: `core` · `art` · `art-extra` · `room` · `unity` · `blender` · `blender-extra` · `webxr` · `vfx` · `godot` · `ai3d` · `tokens` · `optional`.
تُثبَّت في `~/.claude/skills`، أو في مجلد تختاره بـ `DEST=... ./install.sh core`.

## أهم أداة لمشروع يونيتي
مهارة `unity-mcp-skill` تعمل مع **MCP for Unity** (CoplayDev/unity-mcp): يتحكم Claude في محرر يونيتي على جهازك مباشرة (ينشئ المشاهد والمواد والسكربتات)، بدل أن تضغط الأزرار بنفسك. تحتاج تثبيتها على الكمبيوتر مرة واحدة مع Claude Code أو Claude Desktop هناك.
