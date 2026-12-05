# Sources and licences

## Code included in this studio

| what | where | licence | notes |
|---|---|---|---|
| three.js (build, GLTFLoader, BufferGeometryUtils, SkeletonUtils, VRButton) | `skills/room-makeover/assets/viewer/vendor/three/` | MIT (`LICENSE` there) | copied from `3D_Animation_Studio/projects/demo_ruins/xr/app/vendor/three` in this repository |
| IWER - Immersive Web Emulation Runtime (Meta), includes gl-matrix | `skills/room-makeover/assets/viewer-test/iwer.module.js` | MIT (`LICENSE` there) | test only (emulated Quest 3 for `preview --xr`); not shipped in the viewer; copied from the same project |

Everything else (roomkit and its modules, the viewer, the skills, the tests) is written for this studio.

## Methods and numbers adapted (no code copied)

| from | licence | used for |
|---|---|---|
| gitkvash/home-design-toolkit (`tools/survey`, `tools/clash-audit`, `tools/quantities`) | MIT | survey-from-photos method, raster clash audit with routes and door arcs, quantity reserves and the wallpaper roll method |
| pepuscz/planhaus (`scripts/rules/clearances.yaml`, research protocol) | MIT | clearance rule ids, values and their book/guideline sources; reference-first research protocol |

The sources behind the clearance numbers (Karlen, *Space Planning Basics*; Panero & Zelnik, *Human
Dimension & Interior Space*; NKBA planning guidelines; Lifetime Homes; RTINGS/THX) are cited in
`skills/furniture-layout/references/layout-rules.md`.

## Facts checked on the web (2026-12-05)

- Al Sadu UNESCO inscriptions: https://ich.unesco.org/en/RL/01586 and https://ich.unesco.org/en/decisions/15.COM/8.B.4
  (Saudi Arabia and Kuwait, 2020), https://ich.unesco.org/en/decisions/20.COM/7.B.54 (2025 extension with Qatar),
  https://ich.unesco.org/en/RL/00517 (UAE, Urgent Safeguarding List, 2011).
- IKEA in Oman: https://www.ikea.com/om/en/stores/ and
  https://www.ikea.com/global/en/newsroom/retail/welcome-to-the-family-ikea-muscat-220619

## Bundled data (not code)

- Photo-scanned PBR textures in `skills/room-makeover/assets/textures/`: Poly Haven (oak_veneer_01,
  coated_pine_02, rough_linen, cotton_jersey, leather_white, beige_wall_001, plastered_wall_04,
  laminate_floor_02) and ambientCG (Marble021). All CC0 1.0. Downloaded 2026-12-05 and prepared by
  `tools/fetch_textures.py`; details in that folder's `SOURCE.md` and `library.json`.
- No manufacturer 3D files are bundled. The product forms in `rk_models.py` are drawn by roomkit from the
  sizes published on the product pages (IKEA Oman, read 2026-12-05) and proportions seen in their photos.
  IKEA's own open dataset (github.com/IKEA/IKEA3DAssemblyDataset, CC BY-NC-SA 4.0, 5 products) was checked
  and not used: non-commercial licence, and none of the products needed.

## Candidates evaluated and not used as code

Read but not run (third-party code is not executed without the owner's approval): gitkvash/home-design-toolkit,
pepuscz/planhaus, Nyxera0x/blueprint, Wangtielong/cad-to-3d, magicjacky/homeplan-studio,
manson-space/interior-moodboard-generator, ww-w-ai/interior-studio, curiositech/some_claude_skills.
