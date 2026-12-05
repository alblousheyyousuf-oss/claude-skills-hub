---
name: decor-research
description: >-
  يبحث عن أمثلة ديكور حقيقية منفّذة (مشاريع مصوّرة، مجلات تصميم، منتجات موجودة في السوق) تناسب
  الغرفة والبلد والمناخ والميزانية، ويوثّق كل مرجع برابطه وما شوهد فيه فعلاً، ثم يبني من 2 إلى 4
  خيارات تصميم ويقيّمها بمعايير موزونة ليختار المالك، ويحدد درجة التحوير (بسيط، متوسط، كبير). يُستدعى
  عند: «ابحث لي عن ديكورات مجلس عماني»، «اقترح تصاميم لغرفة النوم»، «أي ستايل يناسب غرفتي؟»، «اختر
  لي بين هذه الديكورات»، «عدّل هذا التصميم قليلاً». Researches real, built decor examples (photographed
  projects, design press, products on sale) for the room, country, climate and budget; records every
  reference with its URL and what was observed; builds 2-4 options scored on a weighted rubric for the
  owner to choose; sets the adaptation level (minor, moderate, major). Use for "find decor ideas for an
  Omani majlis", "which style suits my room", "choose between these designs", "adapt this design". Not
  for placing furniture in the room, and not for generating images.
---

# Decor research - find, select, adapt

Output: `design.json` (brief, references, scored options, the owner's choice, the adaptation, traced
elements) and `research/notes.md`. Why real examples: a design that exists has been built, lived in and
photographed, so its proportions, materials and costs are proven; an imagined one has not. Our job is to
find good precedents, choose well, and adapt them honestly to this room.

```bash
RK="python3 ${CLAUDE_SKILL_DIR}/../room-makeover/scripts/roomkit.py"
```

## Workflow

1. **Brief.** From the request and `scene.json`: use, users and capacity, country and city, budget and
   currency, likes, dislikes, things to keep. Ask at most five short questions for what is missing (in the
   owner's language); otherwise assume and write the assumption in the brief.
2. **Plan the search.** Read `references/regional-styles.md` for the location and the use: it gives the
   signals to look for and search terms in Arabic and English. Read `references/sources-and-rubric.md`
   section 1-3 for which sources count and the query recipes.
3. **Search and open.** Use the web search tool, then open each promising page (web fetch). Only a page
   you opened in this session can become a reference; a remembered project cannot. Social and pin boards
   are for discovery: follow them to the designer's or publisher's page. A text fetch does not show the
   photos, and a design is mostly in its photos: for each project you keep, run
   `$RK refsheet <url> --out research/refs/R1.jpg`, look at the numbered sheet it prints, and cite what
   you saw as "(photos 01-04) ...". The photos belong to their owners: `research/refs/` is a private
   working folder, never put it in deliverables or commits. Some sites refuse automated fetches (403/429);
   note them and move on.
4. **Record references** in `design.json`: `id`, `title`, `url`, `source`, `kind`, `region`, `accessed`
   (today), and `observed` = what is visible or stated (layout, seating type and height, materials,
   colours, ceiling, lighting, textiles, objects, dimensions when stated). Aim for 5-8, at least 3, at least
   one from the owner's region. Link to images; do not copy them into deliverables.
5. **Build 2-4 options**, each a coherent design drawn from the references: one close to the best
   reference, one variation, and one plain or lower-cost option. For each: summary, palette (60/30/10),
   key elements, the references it uses, and a rough fit check against the room (does the seating length
   fit the walls between openings?).
6. **Score** each option 1-5 on fit, function, culture, taste, budget, feasibility, with one sentence of
   evidence per score (anchors in the rubric file), then `$RK score design.json` for the weighted ranking.
7. **Present** a short table in the owner's language: option, one reference link, the key idea, total
   score, main trade-off; recommend one and say why. The owner chooses.
8. **Adaptation level** with the owner: minor (same design, sizes and colours fitted to the room),
   moderate (same concept, some elements replaced or rearranged), major (new combination from several
   references). Record each change: what, from which reference, why.
9. **Elements**: list the design's elements (seating, rug, wall treatment, ceiling, lighting, curtains,
   accents) each with `refs` or a `basis` (`rule:`, `user:`, `room:`), then `$RK validate design.json`.
10. **Notes**: `research/notes.md` = the queries, pages opened, pages refused or rejected and why, prices
   and dates (example: `examples/majlis-muscat/research/notes.md` in the studio folder).

## Acceptance

- `$RK validate design.json` has 0 errors; >= 70% of elements traced to references.
- Every reference was opened in this session and its `observed` list matches the page.
- Every option has six scores with evidence; the owner's choice and the adaptation level are recorded (or
  marked provisional with the reason).

## Check your work

- Re-open two references at random and compare with `observed`.
- Would the owner recognise the chosen option in the references? If the adaptation is "minor" but most
  elements have `rule:` or `user:` bases, the level is wrong: call it moderate or major.
- Prices and availability carry the date they were checked.

## Hand-off

furniture-layout turns the chosen option into items in `scene.json`, using `ref` on each item and real
products (`product`) where found. Changes asked for later: classify them as minor, moderate or major here,
then rerun the stages they affect (see room-makeover).

## References

- `references/regional-styles.md` - read at step 2 for the owner's country and room use: regional
  signals, climate and privacy needs, search terms, local sourcing.
- `references/sources-and-rubric.md` - read at step 2 (sources and queries) and at step 6 (score anchors,
  adaptation examples, the presentation table).
