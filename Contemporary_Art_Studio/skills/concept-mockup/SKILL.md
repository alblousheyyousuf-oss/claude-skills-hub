---
name: concept-mockup
description: Visualise an art idea before making it — thumbnail descriptions, collage plans, image-generation prompts in documentation-photo register (installation view, not AI glamour), and to-scale 3D gallery mockups with a human figure using the repo's Blender/three.js skills; always labelled as visualisation. Use when the artist wants to see the work, needs images for a proposal, or must test scale. تصوّر العمل الفني قبل تنفيذه.
---

# Concept mockup (تصوّر العمل)

Pick the cheapest form that answers the question:
| Question | Form |
|---|---|
| Does the idea read at all? | 3 thumbnail descriptions (what is drawn, from where) |
| What does the material feel like? | collage plan from real photos of the material |
| How big is it next to a person? | 3D scale model with a 1.7 m figure |
| What will a juror see? | 1–3 "installation view" images |

## Image prompts — documentation-photo register
Write prompts as if describing a real installation photograph:
`installation view, [work described physically with materials and dimensions], in a [white-cube gallery / specific site], concrete floor, even diffuse gallery lighting, wide shot at eye level, 35 mm, a person standing for scale, documentary photograph, neutral colour`.
Avoid (they read as AI and as cliché): glowing particles, god rays, teal-orange, mist, "ethereal", "dramatic", lone figure from behind, perfect symmetry, glossy everything. Specify the imperfections that make it real (dust, cable, label on the wall).
Generate several, then judge cold with `studio-crit`; check full-size crops for melted details.

## 3D scale model
Use the repo's `procedural-3d-glb` (numpy/trimesh → GLB) or the Blender skills (`blender` bundle, 3D Animation Studio) to block the room at true dimensions, add a 1.7 m figure, and render eye-level views; `headless-preview-capture` for contact sheets. WebXR/Quest viewing: `webxr-quest-art`.

## Honesty
Every mockup shown to a jury or curator is captioned "visualisation / تصوّر مبدئي" with real intended dimensions. Never present a generated image as documentation of an existing work.
