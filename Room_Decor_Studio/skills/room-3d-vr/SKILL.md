---
name: room-3d-vr
description: >-
  يبني نموذجاً ثلاثي الأبعاد (glTF/GLB) للغرفة بديكورها وأثاثها وإضاءتها من scene.json، مع عارض ويب
  للتجوّل داخلها على الجوال أو الكمبيوتر وللدخول إليها بنظارة الواقع الافتراضي (WebXR، مثل Meta Quest)،
  ويصوّر لقطات آلية ويختبر جلسة VR مُحاكاة قبل التسليم. يُستدعى عند: «اعمل نموذج ثري دي للغرفة»،
  «أبغى أشوف الغرفة 3D»، «حوّلها إلى واقع افتراضي»، «كيف أفتحها في نظارة كويست؟»، «ركّب موديل الكنبة
  الحقيقي». Builds a 3D model (glTF/GLB) of the decorated room from scene.json, with a web viewer to walk
  through it on a phone or computer and enter it in VR (WebXR, e.g. Meta Quest); renders automatic
  screenshots and tests an emulated VR session before delivery. Use for "make a 3D model of the room",
  "show me the room in 3D", "turn it into VR", "open it on my Quest", "use the real sofa model". Not for
  placing furniture (furniture-layout) or for photorealistic marketing renders.
---

# Room 3D and VR

Output: `out/room.glb`, `out/viewer/` (a folder that opens in any modern browser and in the Quest browser),
screenshots in `out/previews/`, and the steps for the owner to open it. Why a model you can walk in: the
owner judges scale, colours and the view from the door far better inside the room than on a plan, and it
is the cheapest place to catch a mistake before anything is bought or built.

```bash
RK="python3 ${CLAUDE_SKILL_DIR}/../room-makeover/scripts/roomkit.py"
```
Build and viewer need only Python. Screenshots and the VR test need Node 18+ and Playwright with Chromium.

## Workflow

1. **Start from a checked layout**: `$RK check scene.json` with 0 errors (or the owner accepted them).
2. **Build**: `$RK build scene.json` - prints bytes, triangles, materials, lights, the photo-scanned
   `surfaces` used and warnings (for example an asset that could not be merged). Furniture is drawn from the
   item types; real product models can replace them (step 6). Surfaces are realistic by default: each
   `material` gets a CC0 photo-scanned set (wood grain, linen weave, painted wall, marble; colour + relief +
   roughness) at its real size, tinted with the item's own colour, plus soft contact shadows and shading in
   the room's corners that also show in VR. Very light colours stay smooth (white laminate is not grained).
   `--plain` gives flat colours.
   Sources and licence: `room-makeover/assets/textures/SOURCE.md`.
3. **Viewer**: `$RK viewer scene.json --design design.json` - copies the viewer with the model; clicking a
   piece shows its label, size, reference and product link.
4. **Preview**: `$RK preview out/viewer --xr` - renders views (perspective from two corners, top, walk from
   the door, walk from the far corner), writes a contact sheet, and starts an emulated Quest 3 VR session
   with a teleport test. The JSON result lists JavaScript errors and the VR result.
5. **Look at the contact sheet** (open the image) and check: nothing floating or sunk into the floor,
   seats facing the right way, nothing through a wall, colours and patterns as the design, light level
   believable (day; add `night-sw` to `--views` for the evening look), the walk view from the door is what
   the owner was promised. For a close look at surfaces or one piece, add a view as a query string and
   separate the views with `;`, e.g. `--views "persp-sw;view=walk&pos=1.6,1.3&yaw=-35&pitch=-24&eye=1.45"`
   (pos = x,z in metres from the SW corner, yaw 0 = north, 90 = east). Fix in `scene.json`, rebuild, preview again.
6. **Real products**: for a bought piece, give the item the maker's published size and the product form
   that matches it (`style`, e.g. a TARVA-type bed `post-slat`, an office chair `office`: table in
   `room-makeover/references/scene-schema.md` section 4), then compare a close-up with the product photo.
   A real 3D file replaces the form when its licence allows: `asset` = an uncompressed `.glb`, scaled into
   the item's box and turned to its `facing`; record source and licence. Retailers' web 3D previews are not
   licensed for reuse: `references/vr-delivery.md` section 3.
7. **Deliver**: give the owner the way to open it that fits their device (`references/vr-delivery.md`
   sections 1-2). Ask before publishing anything online.

## Acceptance

- `build` without warnings (or each explained); `preview` with no JavaScript errors.
- VR test: session started and the teleport landed where asked (emulated - say so; a real headset test is
  the owner's).
- The contact sheet was opened and looked at; issues found were fixed or listed.
- The owner has working instructions for their device.

## Viewer controls (tell the owner)

Computer: drag to orbit, wheel to zoom, buttons for view / walk / top / ceiling / day-night; in walk mode
W/A/S/D or arrows. Phone: one finger orbits, two fingers zoom, arrow buttons walk. VR: "Enter VR", point
at the floor and pull the trigger to teleport, push the thumbstick left or right to turn 30 degrees.

## References

- `references/vr-delivery.md` - read at step 7 (opening on a computer, phone, or Quest; local and hosted
  options; HTTPS), at step 6 (real product models, licences, size budget), and when the model is slow on
  the headset.
