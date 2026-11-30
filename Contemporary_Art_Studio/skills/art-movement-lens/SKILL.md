---
name: art-movement-lens
description: Place an idea or artwork in art-historical lineage — find its ancestor movements (Dada, Nouveau Réalisme, Fluxus, Arte Povera, Minimalism, Conceptual, Land art, Mono-ha, Hurufiyya, UAE conceptual art, Gulf Futurism…), borrow their moves and avoid pastiche. Reads a library of 56 movement guides on demand. Use when the artist asks "what tradition is this?", wants to learn from a movement, or must position the work in a proposal. السلالة الفنية والحركات كعدسة.
---

# Art-movement lens (عدسة الحركات الفنية)

Two sources, read only the file you need:
- `../art-idea-director/references/movements-postwar.md` — object/conceptual lineage after 1945 (with Arab and Gulf entries).
- `library/movements/<name>.md` — 56 detailed movement guides (MIT, Lixxx1/AffectLens; see `library/SOURCE.md`). Mostly painting history; useful files for object art: `dada`, `new-realism`, `pop-art`, `neo-pop-art`, `constructivism`, `art-informel`, `abstract`, `concretism-concrete-art`, `islamic-image`, `surrealism`. List them with `ls library/movements`.
  Note: those guides were written for emotion-recognition of images; use their history and visual features, ignore arousal/valence scoring unless asked.

## Procedure
1. From the idea's operation and material, name 1–3 candidate ancestors.
2. Read the relevant entries (table row first; the long guide only if needed).
3. Output:
   - ANCESTRY: movement → the move it shares with the idea.
   - BORROW: 1–2 methods worth taking further (not looks).
   - AVOID: what would make it pastiche of that movement.
   - DIFFERENCE: what this idea adds — context, material, time, place.
4. If the user wants to *make in the style of* a movement, steer to its method (e.g. Arte Povera's humble energetic matter), not its surface.
