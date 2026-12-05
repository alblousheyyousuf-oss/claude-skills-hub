# Texture library - sources and licence

Photo-scanned PBR materials used by `roomkit build` for realistic surfaces. All are **CC0 1.0 (public
domain)**: free for any use, including commercial, with no attribution required. Credit is kept here anyway.

| key | source asset | real size | used for |
|---|---|---|---|
| wood | Poly Haven `oak_veneer_01` - https://polyhaven.com/a/oak_veneer_01 | 1.83 m | furniture wood, slats, frames |
| linen | Poly Haven `rough_linen` - https://polyhaven.com/a/rough_linen | 0.27 m | upholstery, curtains, cushions |
| cotton | Poly Haven `cotton_jersey` - https://polyhaven.com/a/cotton_jersey | 0.26 m | bed linen, pillows |
| leather | Poly Haven `leather_white` - https://polyhaven.com/a/leather_white | 0.30 m | leather upholstery |
| paint | Poly Haven `beige_wall_001` - https://polyhaven.com/a/beige_wall_001 | 1.02 m (1 m cut of the 3 m scan, made tileable) | painted walls, ceilings, beams |
| plaster | Poly Haven `plastered_wall_04` - https://polyhaven.com/a/plastered_wall_04 | 3.2 m | plaster finishes |
| pine_pale | Poly Haven `coated_pine_02` - https://polyhaven.com/a/coated_pine_02 | 1.05 m | white-stained / pale solid pine (beds) |
| laminate | Poly Haven `laminate_floor_02` - https://polyhaven.com/a/laminate_floor_02 | 1.7 m | wood / parquet / laminate floors |
| marble | ambientCG `Marble021` - https://ambientcg.com/view?id=Marble021 | 1.0 m (assumed) | porcelain, ceramic, marble floors |

Authors per asset (photography / processing) are listed in `library.json`.

The files are not the originals: `Room_Decor_Studio/tools/fetch_textures.py` downloads the 1K JPG maps and
prepares them (colour turned into a neutral detail map that the builder tints with each item's colour;
roughness and occlusion packed as glTF ORM; sizes reduced for VR). `paint` is cut from the 4K maps and
cross-faded with itself so it tiles; `pine_pale` keeps only the grain's brightness, turned warm in the dark
parts, so a white stain shows its grain and knots. Rerun it to rebuild or extend the set.
