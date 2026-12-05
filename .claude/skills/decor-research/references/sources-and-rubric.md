# Sources, queries and the selection rubric

Contents: 1 source tiers - 2 what to observe - 3 query recipes - 4 images and rights - 5 rubric -
6 adaptation levels - 7 presenting options

## 1. Source tiers

| tier | examples | counts as reference? |
|---|---|---|
| A built project, credited | architecture/interior press (ArchDaily, Dezeen, Archello, Architizer, designboom, AD Middle East), a design studio's own project page, Houzz projects with the professional named | yes - best |
| B real product | manufacturer or retailer page with dimensions and price (IKEA, local stores, makers) | yes - for items and sizes |
| C article or guide | magazine "how to" pieces, trade guides | yes - for rules and style signals, not as the design |
| D discovery | Pinterest, Instagram, image search | no - follow to the origin (tier A/B) and cite that |
| X | AI-generated images, renders presented without a built project, memory | never |

A render or concept (Behance, a studio's "proposal") may be used as `kind: "article"` with "render, not
built" in `observed`, never as proof of how something looks or costs when built.

## 2. What to observe

Write facts, not praise. Per reference, the signals the next stages reuse:
- layout: seating arrangement (U, L, facing pairs), focal wall, circulation, zones
- seating: type (floor majlis, low majlis, sofa), seat height, depth, back cushions, arms
- surfaces: floor, wall finish and feature wall, ceiling (cove, coffers, beams), skirting
- colour: dominant / secondary / accent, warm or cool, contrast
- textiles: rug pattern and size against the seating, curtains (sheer + blackout), cushions
- lighting: layers (ambient, task, accent), fitting types, colour temperature if visible
- objects: incense burner, coffee set, lanterns, art, plants, screens
- numbers stated on the page: room size, dimensions, prices, budget

## 3. Query recipes

Use both languages; add the city or country; add the room use.
- Arabic: `تصميم مجلس عماني حديث`، `مجلس رجال مسقط ديكور`، `جلسة عربية أرضية تصميم داخلي`، `غرفة نوم
  رئيسية فيلا مسقط`
- English: `"majlis" interior design Muscat villa project`, `Omani majlis contemporary interior`, `Gulf
  majlis interior architecture`, `<style> living room <city> project`
- Narrow to credited projects with `site:archdaily.com`, `site:archello.com`, `site:architizer.com`,
  `site:dezeen.com`, `site:houzz.com` (allowed_domains in the search tool).
- Products: `<item> dimensions price <country>`, the retailer's own site for the country.
Log every query in `research/notes.md`, including the ones that found nothing.

What worked in the Muscat example (2026-12): Arabic queries returned news and competitions, not interiors;
English queries naming a publisher plus "majlis" found projects. Archello and Architizer answered 403 to
automated fetches and Artemest 429: search results can still point to the designer, whose own page or a
magazine page (Architect Magazine) usually opens. Retailer category pages (IKEA Oman) give names, sizes and
prices in one fetch. Check what a page says about status: "Built" pages can still show renders.

## 4. Images and rights

Link to pages; do not download others' photos into the deliverables or the viewer. `roomkit refsheet`
saves a page's photos only so you can look at them (numbered contact sheet in `research/refs/`, a private
working folder); cite them by number in `observed`, and keep that folder out of deliverables and commits.
The owner's own photos (`kind: "user-photo"`, `path`) can be used. Artwork inside the 3D model must be the owner's or
generated in the palette.

## 5. Rubric (weights sum to 100; each score 1-5)

| criterion | weight | 1 | 3 | 5 |
|---|---|---|---|---|
| fit | 25 | needs a bigger room or blocks openings | fits with trimming | fits the measured walls and openings as is |
| function | 20 | misses the main use (seats, storage, sleep) | covers it with compromises | covers use and capacity fully |
| culture | 15 | clashes with local customs (privacy, guests, prayer, family use) | neutral | rooted in the region's own practice |
| taste | 15 | against the stated likes or a stated "avoid" | neutral | matches likes and the photos they shared |
| budget | 15 | > 130% of budget | about the budget | < 85% of budget with room for accessories |
| feasibility | 10 | needs imports or rare craft with long lead times | partly local | all available locally or made by local trades |

Evidence = one sentence per score pointing at the reference, the room or the brief. `$RK score` prints the
ranking out of 100.

## 6. Adaptation levels

| level | what stays | what changes | example |
|---|---|---|---|
| minor | the reference design | sizes, colours within the palette, quantities | an L-shaped majlis from R1 shortened to the 5.0 m wall, cushions in the owner's colour |
| moderate | the concept and the main pieces | some elements swapped or rearranged, from other refs | R1's seating and ceiling with R3's mashrabiya screen instead of curtains |
| major | the intent | a new composition from several references | Sadu textiles from R2, low seating from R1, the lighting plan of R5, in a new layout |

Higher levels need more care: each change in `adaptation.changes` names its source and reason, and the
3D model is the place to check that the combination works.

## 7. Presenting options (owner's language)

```
| الخيار | المرجع الأساسي | الفكرة | الدرجة /100 | أهم مقايضة |
|---|---|---|---|---|
| A مجلس تقليدي حديث | [R1](url) | جلسة أرضية L بنقشة السدو وسقف بإضاءة مخفية | 86 | تكلفة التنجيد المفصّل |
| B ... | | | | |
| C بسيط واقتصادي | | | | |
التوصية: A لأن ... ; اختر خياراً ودرجة التحوير (بسيط / متوسط / كبير).
```
