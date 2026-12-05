// Room viewer: orbit (cut-away), walk (eye height), top, and WebXR (teleport + snap turn) for Meta Quest browser.
// Plan coordinates: x east, z north, metres from the SW inner corner. three/glTF: X = x, Z = -z.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRButton } from 'three/addons/webxr/VRButton.js';

const P = new URLSearchParams(location.search);
const SHOT = P.has('shot');
if (SHOT) document.body.classList.add('shot');

if (P.has('xrtest')) { // emulated Quest 3 for headless tests (IWER), served by the preview tool only
  const { XRDevice, metaQuest3 } = await import('./__iwer.js');
  const dev = new XRDevice(metaQuest3);
  dev.installRuntime({ forceInstall: true });
  window.__iwer = dev;
}

const meta = await fetch('meta.json').then((r) => r.json()).catch(() => ({}));
const [W, D, C] = meta.size || [4, 4, 2.8];
document.getElementById('title').textContent = meta.title || 'Room';
document.title = meta.title || 'Room viewer';

const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: SHOT });
renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = !P.has('noshadow');
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.xr.enabled = true;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color('#e9e6e1');
const camera = new THREE.PerspectiveCamera(Number(P.get('fov') || 60), innerWidth / innerHeight, 0.05, 100);
const dolly = new THREE.Group();
dolly.add(camera);
scene.add(dolly);

const hemi = new THREE.HemisphereLight('#fff8ee', '#d4c8b6', 1.7);
scene.add(hemi);
// light reflected by the floor onto the ceiling and the undersides (no light from above): without it the
// ceiling reads dark grey, which no real lit room does
const bounce = new THREE.HemisphereLight('#000000', '#efe4d4', 1.3);
scene.add(bounce);
const sun = new THREE.DirectionalLight('#fff3e2', 1.6);
const win = (meta.windows || [])[0];
const sunDir = win ? { S: [0, 1], N: [0, -1], W: [-1, 0], E: [1, 0] }[win.wall] : [-0.6, 0.8];
// light enters through the first window: place the sun outside that wall
sun.position.set(W / 2 + (win && win.wall === 'W' ? -6 : win && win.wall === 'E' ? 6 : -2), C + 3.5,
  -D / 2 + (win && win.wall === 'S' ? 6 : win && win.wall === 'N' ? -6 : 2));
sun.target.position.set(W / 2, 0, -D / 2);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -W, right: W, top: D, bottom: -D, near: 0.5, far: 30 });
sun.shadow.bias = -0.0005;
scene.add(sun, sun.target);

// Reflections: a small procedural room (bright window on the real window's side, ceiling panels, warm walls)
// prefiltered into an environment map, so oak, marble and lacquer catch light as in a real room. Nothing
// to download; it also lights the photo-scanned surfaces' relief (normal maps) from every side.
function roomEnvironment() {
  const env = new THREE.Scene();
  const box = new THREE.BoxGeometry(1, 1, 1);
  const basic = (k, c = '#ffffff') => { const m = new THREE.MeshBasicMaterial({ color: c }); m.color.multiplyScalar(k); return m; };
  const add = (mat, x, y, z, sx, sy, sz) => { const o = new THREE.Mesh(box, mat); o.position.set(x, y, z); o.scale.set(sx, sy, sz); env.add(o); };
  const shell = new THREE.Mesh(box, new THREE.MeshBasicMaterial({ color: '#8a847b', side: THREE.BackSide }));
  shell.scale.set(10, 4, 10); shell.position.y = 2; env.add(shell);
  add(basic(0.55, '#b9ab98'), 0, 0.02, 0, 9.8, 0.04, 9.8);                  // floor bounce
  const side = { W: [-4.95, 0, 0.1, 3], E: [4.95, 0, 0.1, 3], S: [0, 4.95, 3, 0.1], N: [0, -4.95, 3, 0.1] }[win ? win.wall : 'W'];
  add(basic(7, '#f4f7fb'), side[0], 1.9, side[1], side[2], 1.6, side[3]);    // daylight window
  add(basic(3.2, '#fff4e6'), -1.5, 3.95, 0, 1.2, 0.05, 1.2);                // ceiling panels
  add(basic(3.2, '#fff4e6'), 1.5, 3.95, 0, 1.2, 0.05, 1.2);
  return env;
}
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(roomEnvironment(), 0.04).texture;
pmrem.dispose();

const centre = new THREE.Vector3(W / 2, 1.0, -D / 2);
const walls = {};
let ceiling = null, floor = null;
const pickables = [];
const punctual = [];
const skies = [];
const wallItems = [];
// Light units: the glTF carries real candela. 1 lux of illuminance = U scene units, so daylight
// (about 300 lux on the hemisphere) reads at intensity 1.7. Night raises exposure from the lux the
// fixtures actually deliver, so a dim room looks dim and a well-lit one looks lit.
const U = 1.7 / 300;
const WHITE = new THREE.Color('#ffffff');
let lightLux = 0;
let night = P.has('night');
let showCeil = P.has('ceiling');
let mode = P.get('view') || 'orbit';

const gltf = await new GLTFLoader().loadAsync('room.glb');
scene.add(gltf.scene);
gltf.scene.traverse((o) => {
  if (o.isMesh) {
    const m = o.material;
    const transparent = m && (m.transparent || m.alphaTest > 0);
    o.castShadow = !transparent && !(m && m.emissiveIntensity > 1);
    o.receiveShadow = true;
  }
  if (o.isLight) { o.castShadow = false; punctual.push(o); o.userData.base = o.intensity; o.color.lerp(WHITE, 0.35); }
  if (o.userData && o.userData.type === 'sky') skies.push(o);
  if (o.userData && o.userData.wall && o.userData.type !== 'wall' && o.userData.type !== 'sky') wallItems.push(o);
  if (o.userData && o.userData.type === 'light' && o.userData.lumens) lightLux += o.userData.lumens;
  if (o.name && o.name.startsWith('wall-')) walls[o.name.slice(5)] = o;
  if (o.name === 'ceiling') ceiling = o;
  if (o.name === 'floor') floor = o;
  if (o.userData && o.userData.type && !['wall', 'floor', 'ceiling', 'shadow'].includes(o.userData.type)) pickables.push(o);
});
punctual.sort((a, b) => b.userData.base - a.userData.base);
lightLux = lightLux * 0.36 / Math.max(1, W * D);   // utilisation 0.45 x maintenance 0.8, as rk_check

function applyLight() {
  hemi.intensity = night ? 8 * U : 1.0;
  bounce.intensity = night ? Math.min(1.2, lightLux * 0.5 * U * 3) : 1.3;
  scene.environmentIntensity = night ? 0.12 : 0.55;
  sun.intensity = night ? 0 : 1.6;
  renderer.toneMappingExposure = night ? Math.min(5, Math.max(1, 300 / (lightLux + 15))) : 1.0;
  scene.background.set(night ? '#1b1a1f' : '#e9e6e1');
  const cap = renderer.xr.isPresenting ? 4 : 8;
  punctual.forEach((l, i) => { l.visible = i < cap; l.intensity = l.userData.base * U; });
  document.getElementById('bNight').classList.toggle('on', night);
}

// ---------------------------------------------------------------- camera modes
const orb = { az: Number(P.get('az') ?? 225), el: Number(P.get('el') ?? 38), dist: Number(P.get('dist') || 0) };
const walk = { x: W / 2, z: D / 2, yaw: 0, pitch: -5, eye: Number(P.get('eye') || 1.6) };
function placeWalk(from) {
  const door = (meta.doors || [])[0];
  if (from === 'door' && door) {
    const a = door.pos, i = 0.6;
    const s = { S: [a, i, 0], N: [a, D - i, 180], W: [i, a, 90], E: [W - i, a, -90] }[door.wall];
    [walk.x, walk.z, walk.yaw] = s;
  } else if (from === 'far' && door) {
    const a = door.pos, i = 0.7;
    const s = { S: [W - a, D - i, 180], N: [W - a, i, 0], W: [W - i, D - a, -90], E: [i, D - a, 90] }[door.wall];
    [walk.x, walk.z, walk.yaw] = s;
  }
  const pos = P.get('pos');
  if (pos) { const [x, z] = pos.split(',').map(Number); walk.x = x; walk.z = z; }
  if (P.has('yaw')) walk.yaw = Number(P.get('yaw'));
  if (P.has('pitch')) walk.pitch = Number(P.get('pitch'));
}
placeWalk(P.get('from'));

function updateCamera() {
  if (renderer.xr.isPresenting) return;
  dolly.position.set(0, 0, 0); dolly.rotation.set(0, 0, 0);
  if (mode === 'walk') {
    camera.position.set(walk.x, walk.eye, -walk.z);
    const yaw = THREE.MathUtils.degToRad(walk.yaw), pit = THREE.MathUtils.degToRad(walk.pitch);
    // yaw 0 = looking north (-Z), 90 = east (+X)
    const dir = new THREE.Vector3(Math.sin(yaw) * Math.cos(pit), Math.sin(pit), -Math.cos(yaw) * Math.cos(pit));
    camera.lookAt(camera.position.clone().add(dir));
  } else {
    const top = mode === 'top';
    const el = THREE.MathUtils.degToRad(top ? 89.5 : orb.el), az = THREE.MathUtils.degToRad(top ? 180 : orb.az);
    const fit = Math.max(W, D) * (top ? 1.15 : 1.25) / Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) / 2 + (top ? C : 1.2);
    const r = orb.dist || fit;
    // azimuth measured in plan: 0 = from north, 90 = from east, 180 = from south, 225 = from south-west
    const px = Math.sin(az), pz = Math.cos(az);
    camera.position.set(centre.x + r * Math.cos(el) * px, (top ? 0 : centre.y) + r * Math.sin(el), centre.z - r * Math.cos(el) * pz);
    camera.lookAt(centre.x, top ? 0 : 0.6, centre.z);
  }
  cutaway();
}

function cutaway() {
  const inside = mode === 'walk' || renderer.xr.isPresenting;
  const p = camera.getWorldPosition(new THREE.Vector3());
  const hide = { S: p.z > 0.05, N: p.z < -D - 0.05, W: p.x < -0.05, E: p.x > W + 0.05 };
  for (const k in walls) walls[k].visible = inside || !hide[k];
  for (const o of wallItems) o.visible = inside || !hide[o.userData.wall];
  for (const o of skies) o.visible = inside;
  if (ceiling) ceiling.visible = inside ? true : (showCeil && mode !== 'top' ? !(p.y > C) : false);
}

function setMode(m) {
  mode = m;
  document.querySelectorAll('#bar [data-mode]').forEach((b) => b.classList.toggle('on', b.dataset.mode === m));
  document.getElementById('move').style.display = m === 'walk' && matchMedia('(pointer: coarse)').matches ? 'flex' : 'none';
  updateCamera();
}

// ---------------------------------------------------------------- input
let drag = null, moved = 0;
const pointers = new Map();
renderer.domElement.addEventListener('pointerdown', (e) => {
  pointers.set(e.pointerId, [e.clientX, e.clientY]);
  drag = { x: e.clientX, y: e.clientY }; moved = 0;
  renderer.domElement.setPointerCapture(e.pointerId);
});
renderer.domElement.addEventListener('pointermove', (e) => {
  if (!drag) return;
  const prev = pointers.get(e.pointerId);
  if (pointers.size === 2 && prev) {
    const pts = [...pointers.values()];
    const d0 = Math.hypot(pts[0][0] - pts[1][0], pts[0][1] - pts[1][1]);
    pointers.set(e.pointerId, [e.clientX, e.clientY]);
    const q = [...pointers.values()];
    const d1 = Math.hypot(q[0][0] - q[1][0], q[0][1] - q[1][1]);
    zoom(d0 / Math.max(1, d1));
    return;
  }
  pointers.set(e.pointerId, [e.clientX, e.clientY]);
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  drag = { x: e.clientX, y: e.clientY }; moved += Math.abs(dx) + Math.abs(dy);
  if (mode === 'walk') { walk.yaw += dx * 0.25; walk.pitch = THREE.MathUtils.clamp(walk.pitch - dy * 0.2, -70, 60); }
  else if (mode === 'orbit') { orb.az -= dx * 0.35; orb.el = THREE.MathUtils.clamp(orb.el + dy * 0.25, 5, 85); }
  updateCamera();
});
const endPtr = (e) => {
  pointers.delete(e.pointerId);
  if (drag && moved < 6 && pointers.size === 0) pick(e);
  if (pointers.size === 0) drag = null;
};
renderer.domElement.addEventListener('pointerup', endPtr);
renderer.domElement.addEventListener('pointercancel', endPtr);
function zoom(f) {
  if (mode === 'walk') { camera.fov = THREE.MathUtils.clamp(camera.fov * f, 30, 90); camera.updateProjectionMatrix(); return; }
  const cur = orb.dist || camera.position.distanceTo(centre);
  orb.dist = THREE.MathUtils.clamp(cur * f, 1.5, 40);
  updateCamera();
}
renderer.domElement.addEventListener('wheel', (e) => { e.preventDefault(); zoom(e.deltaY > 0 ? 1.1 : 0.9); }, { passive: false });

const keys = new Set();
addEventListener('keydown', (e) => keys.add(e.key.toLowerCase()));
addEventListener('keyup', (e) => keys.delete(e.key.toLowerCase()));
let hold = 0;
for (const [id, v] of [['fw', 1], ['bk', -1]]) {
  const b = document.getElementById(id);
  b.addEventListener('pointerdown', () => { hold = v; });
  b.addEventListener('pointerup', () => { hold = 0; });
  b.addEventListener('pointerleave', () => { hold = 0; });
}
function stepWalk(dt) {
  let f = hold, s = 0;
  if (keys.has('w') || keys.has('arrowup')) f += 1;
  if (keys.has('s') || keys.has('arrowdown')) f -= 1;
  if (keys.has('a') || keys.has('arrowleft')) s -= 1;
  if (keys.has('d') || keys.has('arrowright')) s += 1;
  if (!f && !s) return;
  const yaw = THREE.MathUtils.degToRad(walk.yaw), v = 1.3 * dt;
  walk.x = THREE.MathUtils.clamp(walk.x + (Math.sin(yaw) * f + Math.cos(yaw) * s) * v, 0.25, W - 0.25);
  walk.z = THREE.MathUtils.clamp(walk.z + (Math.cos(yaw) * f - Math.sin(yaw) * s) * v, 0.25, D - 0.25);
  updateCamera();
}

const ray = new THREE.Raycaster();
function pick(e) {
  const r = renderer.domElement.getBoundingClientRect();
  ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), camera);
  const hit = ray.intersectObjects(pickables, true).find((h) => h.object.visible);
  const box = document.getElementById('info');
  if (!hit) { box.style.display = 'none'; return; }
  let o = hit.object;
  while (o && !(o.userData && o.userData.type && pickables.includes(o))) o = o.parent;
  if (!o) return;
  const u = o.userData, ref = u.ref && meta.refs ? meta.refs[u.ref] : null, prod = u.product || {};
  const size = u.size_m ? u.size_m.map((v) => Math.round(v * 100)).join(' × ') + ' سم' : '';
  box.innerHTML = `<b>${esc(u.label || o.name)}</b><br>${esc(u.type)} ${size ? '· ' + size : ''}`
    + (ref ? `<br>المرجع: <a href="${esc(ref.url)}" target="_blank" rel="noopener">${esc(ref.title || u.ref)}</a>` : (u.ref ? `<br>المرجع: ${esc(u.ref)}` : ''))
    + (prod.url ? `<br>المنتج: <a href="${esc(prod.url)}" target="_blank" rel="noopener">${esc(prod.name || 'رابط')}</a>` : (prod.name ? `<br>المنتج: ${esc(prod.name)}` : ''))
    + (u.lumens ? `<br>${u.lumens} lm · ${u.kelvin} K` : '');
  box.style.display = 'block';
}
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

document.querySelectorAll('#bar [data-mode]').forEach((b) => b.addEventListener('click', () => setMode(b.dataset.mode)));
document.getElementById('bCeil').addEventListener('click', (e) => { showCeil = !showCeil; e.target.classList.toggle('on', showCeil); cutaway(); });
document.getElementById('bNight').addEventListener('click', () => { night = !night; applyLight(); });
addEventListener('resize', () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); updateCamera(); });

// ---------------------------------------------------------------- WebXR: stand in the room, teleport, snap turn
const vrBtn = VRButton.createButton(renderer, { optionalFeatures: ['local-floor', 'bounded-floor', 'hand-tracking'] });
document.body.appendChild(vrBtn);
const tmpM = new THREE.Matrix4();
const marker = new THREE.Mesh(new THREE.RingGeometry(0.18, 0.24, 32).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.85 }));
marker.visible = false; scene.add(marker);
const controllers = [0, 1].map((i) => {
  const c = renderer.xr.getController(i);
  const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3(0, 0, -1)]), new THREE.LineBasicMaterial({ color: '#ffffff' }));
  line.scale.z = 6; c.add(line);
  c.addEventListener('selectend', () => { const h = floorHit(c); if (h) teleport(h.x, h.z); });
  dolly.add(c);
  return c;
});
function floorHit(c) {
  if (!floor) return null;
  tmpM.identity().extractRotation(c.matrixWorld);
  ray.ray.origin.setFromMatrixPosition(c.matrixWorld);
  ray.ray.direction.set(0, 0, -1).applyMatrix4(tmpM);
  const h = ray.intersectObject(floor, true)[0];
  return h ? h.point : null;
}
function teleport(X, Z) { // world target for the head position
  const head = camera.getWorldPosition(new THREE.Vector3());
  dolly.position.x += X - head.x;
  dolly.position.z += Z - head.z;
}
function snapTurn(deg) {
  const head = camera.getWorldPosition(new THREE.Vector3());
  const a = THREE.MathUtils.degToRad(deg);
  dolly.position.sub(head).applyAxisAngle(new THREE.Vector3(0, 1, 0), a).add(head);
  dolly.rotation.y += a;
}
let turnLatch = false;
renderer.xr.addEventListener('sessionstart', () => {
  dolly.position.set(W / 2, 0, -D / 2 - 0.0);
  const door = (meta.doors || [])[0];
  if (door) { // start just inside the main door, looking into the room
    const a = door.pos, i = 0.8;
    const s = { S: [a, i, 0], N: [a, D - i, Math.PI], W: [i, a, -Math.PI / 2], E: [W - i, a, Math.PI / 2] }[door.wall];
    dolly.position.set(s[0], 0, -s[1]); dolly.rotation.y = s[2];
  }
  for (const k in walls) walls[k].visible = true;
  for (const o of [...wallItems, ...skies]) o.visible = true;
  if (ceiling) ceiling.visible = true;
  renderer.shadowMap.enabled = false;
  applyLight();
  window.__xr = 'started';
});
renderer.xr.addEventListener('sessionend', () => { dolly.position.set(0, 0, 0); dolly.rotation.set(0, 0, 0); renderer.shadowMap.enabled = !P.has('noshadow'); applyLight(); setMode(mode); window.__xr = 'ended'; });
// room metres (x east, y up, z north) -> canvas pixels; used by tests that need ground truth for a rendered photo
window.__project = (pts) => pts.map(([x, y, z]) => {
  const v = new THREE.Vector3(x, y, -z).project(camera);
  // third value: NDC depth, > 1 means the point is behind the camera
  return [(v.x + 1) / 2 * renderer.domElement.clientWidth, (1 - v.y) / 2 * renderer.domElement.clientHeight, v.z];
});
window.__teleportTest = (x, z) => { teleport(x, -z); const h = camera.getWorldPosition(new THREE.Vector3()); return [h.x, -h.z]; };

// ---------------------------------------------------------------- loop
const clock = new THREE.Clock();
let frames = 0;
renderer.setAnimationLoop(() => {
  const dt = Math.min(0.05, clock.getDelta());
  if (renderer.xr.isPresenting) {
    const s = renderer.xr.getSession();
    for (const src of s ? s.inputSources : []) {
      const ax = src.gamepad && src.gamepad.axes.length >= 4 ? src.gamepad.axes[2] : 0;
      if (Math.abs(ax) > 0.7 && !turnLatch) { snapTurn(ax > 0 ? -30 : 30); turnLatch = true; }
      if (Math.abs(ax) < 0.3 && src.handedness === 'right') turnLatch = false;
    }
    const h = floorHit(controllers[1]) || floorHit(controllers[0]);
    marker.visible = !!h; if (h) marker.position.set(h.x, 0.01, h.z);
  } else if (mode === 'walk') stepWalk(dt);
  renderer.render(scene, camera);
  if (++frames === 3) {
    window.__stats = { triangles: renderer.info.render.triangles, calls: renderer.info.render.calls, lights: punctual.length };
    window.__ready = true;
  }
});
applyLight();
setMode(mode);
