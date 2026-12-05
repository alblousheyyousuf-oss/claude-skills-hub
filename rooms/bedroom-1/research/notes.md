# Research notes - bedroom-1 (student room, Muscat), 2026-12-05

## Brief used
University student housing, two students (assumed from the two existing beds), 4.0 x 3.5 m, Muscat.
Budget open, style open "as long as the change is big, clear and tidy". Must keep: the split AC on the N wall.

## Searches
1. `student residence twin room interior built project desk wardrobe ArchDaily`
2. `IKEA Oman single bed 90x200 desk wardrobe price OMR`
3. `university dormitory double room design ideas small room 3.5 x 4 m two students layout`
4. `Sultan Qaboos University student housing room photos desk bed wardrobe`

## Pages opened (text read with the web-fetch agent; photos gathered with `roomkit refsheet`)
| page | result | used as |
|---|---|---|
| archdaily.com/1028386 Student Housing no. 7, Projekt Praga (Warsaw) | opened; photos 09-10 seen | R1 |
| archdaily.com/1157966 Don Ramon de la Cruz residence, Padilla Nicas (Madrid) | opened; photos 09, 10, 16 seen | R2 |
| casita.com The Myriad Muscat | opened; photos 04, 07, 08, 11 seen | R3 (local student housing) |
| ikea.com/om gallery "for sleeping, study or just spending time" | opened | R4 |
| archdaily.com/1034579 Suite 9, Delft (studioninedots) | opened; not close enough to a shared twin room | not used |
| domusweb.it (flat for two students, Milano) | refused (403) | - |
| dwell.com (Rotterdam student housing) | refused (403) | - |
| housing.unc.edu (corridor-style double) | refused (403) | - |
| ikea.com/om product pages P1-P8 | opened; names, sizes and OMR prices copied as shown | products |
| ikea.com/om category URLs guessed at first | several wrong; the agent found curtains-10700 and wall-shelves-10398 | - |

Photo contact sheets are in `research/refs/` (private, git-ignored: third-party photos, for this study only).
Local file names differ from the design ids: R2.jpg = Madrid (R2), R3.jpg = Warsaw (R1), R5.jpg = Myriad
Muscat (R3), R4.jpg = IKEA gallery (R4), R1.jpg = Delft (not used).

## Method
- Three options scored in `design.json` (A 86, C 72, B 62); A chosen by the designer because the owner
  delegated the style; adaptation level major (6 changes, each with its source and reason).
- Layout changed after the first check: desk 2's chair and a plant left under 50 cm from the door to the
  beds (CIRC-01). Wardrobe 2 moved west, desk 2 and bed 2 moved north, plant removed: routes now 76 cm.
- Not researched: mattresses and slatted bases (TARVA is a frame only), nightstands, slat panels, pinboard,
  light fittings - all on the BOQ without price.

## Product models for the 3D (2026-12-05, after "install the real product models")
- Product pages P1-P8 re-read for measurements and photos (sizes per page; photo sheets in `research/refs/P1..P8`,
  private, git-ignored).
- Manufacturer 3D files: none used. IKEA's product-page 3D/AR files carry no licence that allows reuse, and
  IKEA's open dataset (github.com/IKEA/IKEA3DAssemblyDataset, CC BY-NC-SA 4.0, non-commercial) holds 5
  products, none of ours. Community "downloader" pages only scrape those same unlicensed files - not used.
- Instead each product is drawn by roomkit as a parametric form from the published sizes and the photos
  (`style` in scene.json): TARVA `post-slat`, MICKE `panel-loop`, ANKARUDDEN `sliding`, FLINTAN `office`,
  SKURUP `task`; LACK shelves keep the box form with decor. A licensed GLB can replace any of them with `asset`.
- Observed on the pages: TARVA in Oman is sold white-stained (not natural pine) -> bed colour changed;
  the KORGMOTT pair is 145x300 cm -> to be shortened to 163 cm (sill length); the earlier hem at 0.8 m
  cut through the 0.9 m slat panel and the desk.
