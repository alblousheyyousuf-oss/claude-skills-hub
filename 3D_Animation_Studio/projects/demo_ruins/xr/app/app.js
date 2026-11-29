// 3D Animation Studio — WebXR runtime. Everything scene-specific comes from scene.glb + xr_manifest.json.
// Controls — VR: left stick move, right stick snap-turn, point + trigger on floor = teleport, trigger on object = interact,
// grip = grab. Hands: pinch = select. Desktop: click to look (pointer lock), WASD move, click = interact, H = HUD.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { VRButton } from 'three/addons/webxr/VRButton.js';
import { XRControllerModelFactory } from 'three/addons/webxr/XRControllerModelFactory.js';

const params = new URLSearchParams(location.search);
const TEST = params.has('test');
const errors = [];
window.addEventListener('error', (e) => errors.push(String(e.message)));
window.__xrstats = { ready: false, errors };

if (params.has('iwer')) {  // emulate a Meta Quest 3 when no headset/runtime exists (testing)
  const { XRDevice, metaQuest3 } = await import('./vendor/iwer/iwer.module.js');
  const dev = new XRDevice(metaQuest3);
  dev.installRuntime({ forceInstall: true });  // headless Chromium exposes a device-less navigator.xr
  window.__iwer = dev;
}

const man = await (await fetch('xr_manifest.json')).json();
const B2T = (p) => new THREE.Vector3(p[0], p[2], -p[1]);   // Blender Z-up -> three Y-up

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = man.exposure ?? 1.4;
renderer.xr.enabled = true;
renderer.xr.setFoveation(1.0);
renderer.xr.setFramebufferScaleFactor(params.has('lowres') ? 0.7 : 1.0);
document.body.appendChild(renderer.domElement);
document.body.appendChild(VRButton.createButton(renderer));

const scene = new THREE.Scene();
const bg = new THREE.Color(...(man.background || [0.05, 0.06, 0.09]));
scene.background = bg;
if (man.fog) scene.fog = new THREE.FogExp2(new THREE.Color(...man.fog.color).multiplyScalar(0.25), man.fog.density);
scene.add(new THREE.HemisphereLight(0x8899bb, 0x221a12, 0.6));

// player rig: move the rig, never the camera (WebXR owns the head pose)
const rig = new THREE.Group();
const camera = new THREE.PerspectiveCamera(70, innerWidth / innerHeight, 0.05, 500);
camera.position.set(0, 1.6, 0);
rig.add(camera);
scene.add(rig);
if (man.spawn) {
  rig.position.copy(B2T(man.spawn.pos)).setY(0);
  const tgt = B2T(man.spawn.look_at);
  rig.rotation.y = Math.atan2(-(tgt.x - rig.position.x), -(tgt.z - rig.position.z));
}

// lights from the film scene (sun -> directional, points -> point lights)
const namedLights = {};
for (const L of man.lights) {
  let l;
  const col = new THREE.Color(...L.color);
  if (L.type === 'SUN') {
    l = new THREE.DirectionalLight(col, Math.min(4, L.energy * 1.2));
    l.position.copy(B2T(L.pos)).sub(B2T(L.dir).multiplyScalar(30));
  } else {
    l = new THREE.PointLight(col, L.energy * 0.12, 0, 2);
    l.position.copy(B2T(L.pos));
  }
  namedLights[L.name] = l; l.userData.base = l.intensity; l.userData.parentName = L.parent;
  scene.add(l);
}

// audio
const listener = new THREE.AudioListener();
camera.add(listener);
const audioLoader = new THREE.AudioLoader();
const buffers = {};
const loadBuf = (n) => buffers[n] ??= audioLoader.loadAsync(`audio/${n}.ogg`).catch(() => null);
async function playAt(name, obj, { loop = false, ref = 2, vol = 1 } = {}) {
  const buf = await loadBuf(name); if (!buf) return null;
  const s = obj ? new THREE.PositionalAudio(listener) : new THREE.Audio(listener);
  s.setBuffer(buf); s.setLoop(loop); s.setVolume(vol);
  if (obj) { s.setRefDistance(ref); s.panner.panningModel = 'HRTF'; obj.add(s); }
  s.play(); return s;
}

// scene
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const gltf = await loader.loadAsync('scene.glb');
const world = gltf.scene;
scene.add(world);
const floorMeshes = [];
world.traverse((o) => {
  if (o.isMesh) {
    o.frustumCulled = true;
    if (/^Ground/.test(o.name)) floorMeshes.push(o);
    if (o.material && o.material.emissive && o.material.emissiveIntensity > 0) o.userData.glow = o.material.emissiveIntensity;
  }
});
for (const l of Object.values(namedLights)) {  // re-parent orb lights to their (possibly animated) objects
  const p = l.userData.parentName && world.getObjectByName(l.userData.parentName);
  if (p) { p.add(l); l.position.set(0, 0, 0); }
}

// animation: one mixer per actor/prop with clips named after objects
const mixer = new THREE.AnimationMixer(world);
const actions = gltf.animations.map((clip) => { const a = mixer.clipAction(clip); a.clampWhenFinished = true; a.setLoop(THREE.LoopOnce); return a; });
const actorAction = (id) => actions.filter((a) => a.getClip().name.startsWith(id) || a.getRoot?.().name === id);
let timelineStarted = false;
function playTimeline() { if (timelineStarted) return; timelineStarted = true; actions.forEach((a) => a.reset().play()); }

// particles (rain / dust motes / embers) — cheap Points, recycled on the GPU-friendly path
const particleSystems = [];
for (const P of man.particles) {
  const n = P.count, pos = new Float32Array(n * 3), c = B2T(P.center), r = P.radius;
  for (let i = 0; i < n; i++) { pos[i * 3] = c.x + (Math.random() * 2 - 1) * r; pos[i * 3 + 1] = Math.random() * (P.type === 'rain' ? 10 : 4); pos[i * 3 + 2] = c.z + (Math.random() * 2 - 1) * r; }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const color = P.type === 'rain' ? 0x8899aa : P.type === 'embers' ? 0xff7722 : 0xffe8c0;
  const m = new THREE.PointsMaterial({ color, size: P.type === 'rain' ? 0.03 : 0.02, transparent: true, opacity: P.type === 'rain' ? 0.5 : 0.8, depthWrite: false, blending: THREE.AdditiveBlending });
  const pts = new THREE.Points(g, m); pts.userData = P; scene.add(pts); particleSystems.push(pts);
}
function updateParticles(dt, t) {
  for (const p of particleSystems) {
    const a = p.geometry.attributes.position.array, P = p.userData;
    for (let i = 0; i < a.length; i += 3) {
      if (P.type === 'rain') { a[i + 1] -= 9 * dt; if (a[i + 1] < 0) a[i + 1] += 10; }
      else { a[i] += Math.sin(t * 0.3 + i) * 0.002; a[i + 1] += (P.type === 'embers' ? 0.25 : 0.02) * dt; if (a[i + 1] > 4) a[i + 1] = 0; }
    }
    p.geometry.attributes.position.needsUpdate = true;
  }
}

// lightning: replay film flashes on a loop with delayed thunder
const sun = Object.values(namedLights).find((l) => l.isDirectionalLight);
let nextFlash = 6, flashT = -1;
function updateLightning(t) {
  if (!man.lightning) return;
  if (t > nextFlash) { flashT = t; nextFlash = t + 8 + Math.random() * 10; setTimeout(() => playAt('thunder', null, { vol: 0.8 }), 1500 + Math.random() * 2500); }
  const k = flashT > 0 ? Math.max(0, 1 - (t - flashT) * 3) * (Math.sin((t - flashT) * 60) > -0.3 ? 1 : 0.2) : 0;
  if (sun) sun.intensity = (sun.userData.base || 1) + k * 8;
  scene.background.copy(bg).lerp(new THREE.Color(0.7, 0.75, 0.9), k * 0.5);
}

// interactions
const interactive = new Map();
for (const I of man.interactions) { const o = world.getObjectByName(I.object); if (o) { o.userData.interaction = I; interactive.set(o, I); } }
const interactiveList = [...interactive.keys()];
function rootInteractive(o) { while (o && !o.userData.interaction) o = o.parent; return o; }
function surge(obj, I) {
  const l = obj.children.find((c) => c.isLight) || namedLights[obj.name + '_light'];
  if (l) { const b = l.userData.base || l.intensity; l.intensity = b * 15; setTimeout(() => (l.intensity = b), 700); }
  obj.scale.multiplyScalar(1.6); setTimeout(() => obj.scale.multiplyScalar(1 / 1.6), 500);
  if (I.sound) playAt(I.sound, obj, { ref: 3 });
  window.__xrstats.surges = (window.__xrstats.surges || 0) + 1;
}
function activate(obj, controller) {
  const I = obj.userData.interaction;
  if (I.do === 'surge') surge(obj, I);
  else if (I.do === 'grab' && controller) controller.attach(obj);
  else if (I.do === 'play_timeline') playTimeline();
  window.__xrstats.interactions = (window.__xrstats.interactions || 0) + 1;
}

// controllers: ray, teleport, grab
const ray = new THREE.Raycaster();
const tmp = new THREE.Matrix4();
const cmf = params.has('nomodels') ? null : new XRControllerModelFactory();
const controllers = [0, 1].map((i) => {
  const c = renderer.xr.getController(i);
  const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3(0, 0, -1)]), new THREE.LineBasicMaterial({ color: 0x66ccff }));
  line.scale.z = 5; c.add(line);
  c.addEventListener('selectstart', () => onSelect(c));
  c.addEventListener('squeezestart', () => { const h = hit(c, interactiveList); if (h) { const o = rootInteractive(h.object); if (o.userData.interaction.do === 'grab') c.attach(o); } });
  c.addEventListener('squeezeend', () => { for (const ch of [...c.children]) if (ch.userData.interaction) world.attach(ch); });
  c.addEventListener('connected', (e) => (c.userData.source = e.data));
  rig.add(c);
  if (cmf) { const g = renderer.xr.getControllerGrip(i); g.add(cmf.createControllerModel(g)); rig.add(g); }
  rig.add(renderer.xr.getHand(i));
  return c;
});
function hit(c, list) {
  tmp.identity().extractRotation(c.matrixWorld);
  ray.ray.origin.setFromMatrixPosition(c.matrixWorld);
  ray.ray.direction.set(0, 0, -1).applyMatrix4(tmp);
  return ray.intersectObjects(list, true)[0];
}
function onSelect(c) {
  const h = hit(c, interactiveList);
  if (h) return activate(rootInteractive(h.object), c);
  const f = hit(c, floorMeshes);
  if (f) { const head = new THREE.Vector3(); camera.getWorldPosition(head); rig.position.add(f.point.clone().sub(head).setY(0)); }
}

// desktop fallback
const keys = {};
addEventListener('keydown', (e) => { keys[e.code] = true; if (e.code === 'KeyH') hud.hidden = !hud.hidden; });
addEventListener('keyup', (e) => (keys[e.code] = false));
renderer.domElement.addEventListener('click', () => {
  if (renderer.xr.isPresenting) return;
  if (document.pointerLockElement !== renderer.domElement) { renderer.domElement.requestPointerLock?.(); if (listener.context.state !== 'running') listener.context.resume(); return; }
  ray.setFromCamera(new THREE.Vector2(0, 0), camera);
  const h = ray.intersectObjects(interactiveList, true)[0]; if (h) activate(rootInteractive(h.object), null);
});
addEventListener('mousemove', (e) => { if (document.pointerLockElement) { rig.rotation.y -= e.movementX * 0.002; camera.rotation.x = Math.max(-1.4, Math.min(1.4, camera.rotation.x - e.movementY * 0.002)); } });
addEventListener('resize', () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); });

// HUD
const hud = document.getElementById('hud');
let frames = 0, acc = 0, fps = 0, snapReady = true;
renderer.xr.addEventListener('sessionstart', () => { window.__xrstats.session = true; listener.context.resume(); startAmbient(); });
let ambientStarted = false;
function startAmbient() {
  if (ambientStarted) return; ambientStarted = true;
  for (const A of man.audio) {
    if (A.ambient) playAt(A.sound, null, { loop: true, vol: 0.5 });
    else { const o = (A.follow && world.getObjectByName(A.follow)) || Object.assign(new THREE.Object3D(), { position: B2T(A.pos || [0, 0, 1]) }); if (!o.parent) scene.add(o); playAt(A.sound, o, { loop: A.loop, ref: A.ref_distance || 2 }); }
  }
}

const clock = new THREE.Clock();
const head = new THREE.Vector3();
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.05), t = clock.elapsedTime;
  mixer.update(dt);
  updateParticles(dt, t);
  updateLightning(t);
  // locomotion from gamepads
  const session = renderer.xr.getSession();
  if (session) for (const src of session.inputSources) {
    const gp = src.gamepad; if (!gp || gp.axes.length < 4) continue;
    const [x, y] = [gp.axes[2], gp.axes[3]];
    if (src.handedness === 'left' && Math.hypot(x, y) > 0.15) { const dir = new THREE.Vector3(x, 0, y).applyAxisAngle(new THREE.Vector3(0, 1, 0), camera.getWorldDirection(new THREE.Vector3()).setY(0).angleTo(new THREE.Vector3(0, 0, -1)) * Math.sign(-camera.getWorldDirection(new THREE.Vector3()).x)); rig.position.addScaledVector(dir, dt * 1.6); }
    if (src.handedness === 'right') { if (Math.abs(x) > 0.7 && snapReady) { rig.rotation.y -= Math.sign(x) * Math.PI / 6; snapReady = false; } if (Math.abs(x) < 0.3) snapReady = true; }
  }
  if (!renderer.xr.isPresenting) {
    const v = new THREE.Vector3((keys.KeyD ? 1 : 0) - (keys.KeyA ? 1 : 0), 0, (keys.KeyS ? 1 : 0) - (keys.KeyW ? 1 : 0)).applyAxisAngle(new THREE.Vector3(0, 1, 0), rig.rotation.y);
    rig.position.addScaledVector(v, dt * 2.0);
  }
  // proximity triggers
  camera.getWorldPosition(head);
  for (const [o, I] of interactive) if (I.on === 'proximity' && !I.fired) { const p = new THREE.Vector3(); o.getWorldPosition(p); if (p.distanceTo(head) < (I.radius || 4)) { I.fired = true; activate(o, null); } }
  renderer.render(scene, camera);
  frames++; acc += dt;
  if (acc > 0.5) { fps = frames / acc; frames = 0; acc = 0; const i = renderer.info.render; Object.assign(window.__xrstats, { fps: Math.round(fps), calls: i.calls, triangles: i.triangles, presenting: renderer.xr.isPresenting }); if (hud) hud.textContent = `${Math.round(fps)} fps | ${i.calls} draws | ${(i.triangles / 1000).toFixed(0)}k tris${renderer.xr.isPresenting ? ' | XR' : ''}`; }
});
window.__xrstats.ready = true;

if (TEST) {  // scripted self-test: walk toward the first interactive object and trigger every interaction
  const targets = interactiveList.slice();
  window.__runTest = async () => {
    for (const o of targets) { const p = new THREE.Vector3(); o.getWorldPosition(p); rig.position.lerp(p.setY(0), 0.6); activate(o, null); await new Promise((r) => setTimeout(r, 400)); }
    window.__xrstats.testDone = true;
  };
}
