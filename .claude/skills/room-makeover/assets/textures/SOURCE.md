# Texture library - sources and licence

Photo-scanned PBR materials used by `roomkit build` for realistic surfaces. All are **CC0 1.0 (public
domain)**: free for any use, including commercial, with no attribution required. Credit is kept here anyway.

| key | source asset | real size | used for |
|---|---|---|---|
| wood | Poly Haven `oak_veneer_01` - https://polyhaven.com/a/oak_veneer_01 | 1.83 m | furniture wood, slats, frames |
| linen | Poly Haven `rough_linen` - https://polyhaven.com/a/rough_linen | 0.27 m | upholstery, curtains, cushions |
| cotton | Poly Haven `cotton_jersey` - https://polyhaven.com/a/cotton_jersey | 0.26 m | bed linen, pillows |
| leather | Poly Haven `leather_white` - https://polyhaven.com/a/leather_white | 0.30 m | leather upholstery |
| plaster | Poly Haven `plastered_wall_04` - https://polyhaven.com/a/plastered_wall_04 | 3.2 m | painted walls, ceilings |
| laminate | Poly Haven `laminate_floor_02` - https://polyhaven.com/a/laminate_floor_02 | 1.7 m | wood / parquet / laminate floors |
| marble | ambientCG `Marble021` - https://ambientcg.com/view?id=Marble021 | 1.0 m (assumed) | porcelain, ceramic, marble floors |

Authors per asset (photography / processing) are listed in `library.json`.

The files are not the originals: `Room_Decor_Studio/tools/fetch_textures.py` downloads the 1K JPG maps and
prepares them (colour turned into a neutral detail map that the builder tints with each item's colour;
roughness and occlusion packed as glTF ORM; sizes reduced for VR). Rerun it to rebuild or extend the set.
