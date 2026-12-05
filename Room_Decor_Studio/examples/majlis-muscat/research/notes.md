# Research notes - majlis-muscat (2026-12-05)

What was searched, what opened, what was seen. The references themselves (url, what was observed, date) are in
`../design.json` -> `references`. Photos of other people's projects were looked at in a private working folder
and are **not** in this repository (rights belong to their owners).

## Searches (WebSearch)

| # | query | useful result |
|---|---|---|
| 1 | `Al Sadu traditional weaving UNESCO intangible cultural heritage list inscribed Saudi Arabia Kuwait UAE` | UNESCO element 01586 (R3) |
| 2 | `furniture home decor stores Muscat Oman Home Centre IKEA Danube Home` | IKEA Oman has an online catalogue with OMR prices (P1-P3) |
| 3 | `Omani majlis interior design project ArchDaily OR Dezeen OR "AD Middle East"` | nothing Omani; general Gulf projects |
| 4 | `archello majlis interior project floor seating Sadu cushions Gulf villa` | Architect Magazine projects (R1, R4), Algedra blog (R2) |
| 5 | `تصميم مجلس عربي أرضي حديث مشروع منفذ مسقط` | no built majlis in Muscat; Archello link (blocked, below) |

Lesson: Arabic queries for interiors return news and competitions, not projects. English queries naming a
publisher (Architect Magazine, Archello, Architizer) plus "majlis" find projects.

## Pages opened

| page | result | used as |
|---|---|---|
| architectmagazine.com/?p=248975 (Algedra, Muscat villa) | 200; text + photos via `roomkit refsheet` | R1 |
| algedra.ae/fitout-projects/dubai/modern-villa-interior-design-project-in-muscat-oman | 200; text | R1 (second source) |
| algedra.ae/blog/the-arabian-sittings-in-modern-islamic-styles | 200; text | R2 |
| ich.unesco.org/en/RL/01586 | 404 on the first try, 200 on retry | R3 |
| architectmagazine.com/?p=292739 (UR Designs, Abu Dhabi) | 200; text + photos via `roomkit refsheet` | R4 |
| ikea.com/om/en/cat/rugs-10653, coffee-tables-10705, side-tables-10707 | 200; names, sizes, OMR prices | P1, P2, P3 |
| archinect.com (Antonovich, Oman majlis) | 200 | not used: renders only, no data on site or materials |
| archello.com (2 projects), architizer.com (2 projects) | **403** - these sites refuse automated fetches | not used |
| artemest.com (majlis floor seating) | **429**, then 404 | not used |
| ich.unesco.org/en/RL/00517 | redirect loop | not used |

## Method notes

- A text fetch cannot see photos, so "what the reference looks like" could not be observed from text alone.
  `roomkit refsheet <url>` was written for this: a headless browser opens the page, collects its large photos
  into a private folder and makes one numbered contact sheet; `observed` lines then cite "(photos 01-06)".
- R1 says "Project Status: Built" but its photos look like renders; R4 says "On the Boards" and is a render.
  Both are used as design precedents only, never as proof of cost or of how it was built.
- Prices are from the IKEA Oman category listings on the date above; re-check before ordering.
- Nothing was found that shows Sadu weaving used in a built Omani majlis; Sadu (R3) is a Gulf textile
  tradition (inscribed for Saudi Arabia, Kuwait and Qatar). The design uses it as cushion bands, which is an
  adaptation, stated as such in `design.json`.
