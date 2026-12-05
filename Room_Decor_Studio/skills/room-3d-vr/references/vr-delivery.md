# Delivering the 3D room - devices, hosting, real models

Contents: 1 open it (computer, phone, Quest) - 2 hosting and privacy - 3 real product models -
4 performance budget - 5 troubleshooting - 6 for the future app

## 1. Open it

The viewer loads `room.glb` with a web request, so it must be served over http(s); double-clicking
`index.html` (file://) shows an empty page.

| device | how |
|---|---|
| the same computer | `python3 -m http.server 8000 -d out/viewer`, then open http://localhost:8000 |
| a phone on the same Wi-Fi | same server; open http://<computer's local IP>:8000 on the phone (viewing works; VR does not, it needs HTTPS) |
| Meta Quest, hosted | open the HTTPS address in the Quest Browser, tap "Enter VR" |
| Meta Quest, private (no hosting) | Quest in developer mode, USB cable, `adb reverse tcp:8000 tcp:8000`, then http://localhost:8000 in the Quest Browser (localhost counts as secure for WebXR) |

WebXR only starts on a secure origin: https:// or localhost.

## 2. Hosting and privacy

Ask the owner before putting the room online: a published model reveals the layout of their home.
Options when they agree:
- A private repository's GitHub Pages site, Netlify or Cloudflare Pages: upload the `out/viewer` folder
  as is (static files, HTTPS by default). The address is public unless the service offers access control.
- Their own hosting or a password-protected page.
Remove anything they do not want shared first: owner photos are not part of the viewer, but references
and product links in `meta.json` are.

## 3. Real product models

- Formats: `asset` takes a binary glTF (`.glb`) without Draco or meshopt compression. A `.gltf` + `.bin`,
  `.fbx` or `.obj` file must be converted first (Blender: File > Import, then Export > glTF 2.0, format
  "glTF Binary", compression off, "+Y up", apply transforms).
- Orientation and size: glTF is in metres, +Y up, and the model's front should face +Z. roomkit scales it
  into the item's box (`fit: contain`, or `fit: height`) and turns it to the item's `facing`, so a wrong
  front shows up as a piece facing the wall: fix the source file or swap `facing`.
- Where models come from: the manufacturer (some publish 3D files for designers), model libraries with a
  clear licence (CC0, or CC-BY with credit), or a model made for the project. Record source, licence and
  credit for each; do not use models whose licence forbids redistribution if the viewer will be hosted.
  Retailers' web 3D/AR previews are not a source: checked 2026-12, IKEA publishes no licence for the GLB
  files its product pages load (third-party "download" scripts exist; using them is not licensed), and its
  own open dataset (github.com/IKEA/IKEA3DAssemblyDataset) is CC BY-NC-SA 4.0 - non-commercial, share-alike
  - and holds only 5 products. For a bought piece without a licensed model, use the product forms
  (`style`, scene-schema section 4): built to the page's published sizes, with details read from its photos.
- Generated 3D (image-to-3D services) can stand in for a piece when no model exists; check the scale,
  the polygon count and the service's terms, and label it "approximate" for the owner.

## 4. Performance budget (standalone headsets)

Aim for under ~300k triangles, under ~60 MB of textures, and few draw calls; the procedural room alone is
a few thousand triangles. In VR the viewer keeps the 4 strongest lights and turns shadows off, because
each extra light costs every pixel twice per frame on a mobile GPU. A heavy product model (millions of
triangles from a scan) should be decimated (Blender: Decimate modifier) before use.

## 5. Troubleshooting

| symptom | cause / fix |
|---|---|
| empty page | opened as file:// - serve over http |
| "VR not supported" button | not HTTPS / localhost, or the browser has no WebXR (use the Quest Browser) |
| model loads, all black | lights missing in scene.json and night mode on - add lights or switch to day |
| a piece faces the wall | `facing` wrong, or the asset's front is not +Z |
| a piece floats or sinks | wrong `h` or `y0`, or an asset with its origin far from its base |
| slow on the headset | heavy assets, see section 4 |

## 6. For the future app

The same `room.glb` works in other engines (Unity, Unreal, Godot import glTF) and in Apple Vision Pro /
iOS AR after conversion to USDZ. A web viewer such as this one, served from the app's own backend, keeps
one model for phone, desktop and headset.
