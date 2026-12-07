// Master bedroom — WebXR walkthrough for Meta Quest 3 (three.js r187).
// VR: left stick = smooth walk (1.0 m/s, eased), right stick L/R = 30° snap turn, right stick forward + release = teleport,
// A / X = back to the door. Collision keeps you inside the room and out of the furniture. Comfort vignette while moving.
// Desktop: click to look (pointer lock), WASD to walk.  Test hooks: ?iwer (emulated Quest 3), ?record, window.__xrstats.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { VRButton } from 'three/addons/webxr/VRButton.js';
import { XRControllerModelFactory } from 'three/addons/webxr/XRControllerModelFactory.js';

const params = new URLSearchParams(location.search);
const errors = [];
addEventListener('error', (e) => errors.push(String(e.message)));
window.__xrstats = { ready: false, errors };
if (params.has('record')) document.body.classList.add('record');
if (params.has('iwer')) {
  const { XRDevice, metaQuest3 } = await import('./vendor/iwer/iwer.module.js');
  const dev = new XRDevice(metaQuest3); dev.installRuntime({ forceInstall: true }); window.__iwer = dev;
}

// ---------------------------------------------------------------- settings
const SPEED = 1.0;          // m/s — medium walking pace (comfortable in VR)
const ACCEL = 6.0;          // easing towards target speed (no sudden starts/stops)
const SNAP = Math.PI / 6;   // 30° snap turn
const BODY_R = 0.22;        // player radius for collision (m)
const SPAWN = new THREE.Vector3(1.45, 0, 1.70), LOOK = new THREE.Vector3(-0.9, 0, -1.0);

// room is centred on the origin: x -2.6..2.6, z -2.3..2.3 (window wall at -z, door at +z)
const RX = 2.6, RZ = 2.3;
const B = (x0, z0, x1, z1) => [x0 - RX, z0 - RZ, x1 - RX, z1 - RZ];       // boxes in plan coordinates (m)
const OBST = [
  B(0.00, 1.37, 2.32, 3.23),   // bed
  B(0.00, 0.75, 0.62, 3.85),   // headboard + nightstands
  B(2.42, 1.70, 2.82, 2.90),   // bench
  B(0.35, 4.00, 2.75, 4.60),   // wardrobe
  B(4.60, 0.30, 5.20, 1.90),   // desk
  B(4.05, 0.82, 4.65, 1.38),   // desk chair
  B(4.78, 2.30, 5.20, 4.30),   // TV unit
  B(0.18, 0.25, 0.58, 0.65),   // branch vase
  B(4.78, 4.25, 5.20, 4.60),   // floor plant
];
function blocked(x, z) {
  if (Math.abs(x) > RX - BODY_R || Math.abs(z) > RZ - BODY_R) return true;
  for (const [x0, z0, x1, z1] of OBST) if (x > x0 - BODY_R && x < x1 + BODY_R && z > z0 - BODY_R && z < z1 + BODY_R) return true;
  return false;
}

// ---------------------------------------------------------------- renderer / scene
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.xr.enabled = true;
renderer.xr.setReferenceSpaceType('local-floor');
renderer.xr.setFoveation(0.6);
renderer.xr.setFramebufferScaleFactor(params.has('lowres') ? 0.7 : 1.0);
document.body.appendChild(renderer.domElement);
document.body.appendChild(VRButton.createButton(renderer));
document.getElementById('hide').onclick = () => { const p = document.getElementById('panel'); p.style.display = p.style.display === 'none' ? '' : 'none'; };

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x14110e);
scene.add(new THREE.HemisphereLight(0xfff4e6, 0x6b5d50, 0.9));

// soft image-based lighting: a warm room with a bright window, baked once into a PMREM env map (cheap on Quest)
function makeEnv() {
  const s = new THREE.Scene(); const basic = (c, k) => new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.BackSide });
  s.add(new THREE.Mesh(new THREE.BoxGeometry(5.2, 2.8, 4.6), basic(0xb8a898, 0.6)));
  const panel = (w, h, pos, rotY, c, k) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k) })); m.position.set(...pos); m.rotation.y = rotY; s.add(m); };
  panel(2.4, 2.4, [0, 0, -2.28], 0, 0xdfe8f2, 6);               // window
  panel(4.0, 0.2, [0, 1.38, 0], 0, 0xffd7a8, 3);                 // ceiling glow
  s.children.at(-1).rotation.x = Math.PI / 2;
  panel(2.6, 0.1, [-2.58, 1.35, 0], Math.PI / 2, 0xffc98a, 4);   // LED behind headboard wall
  const env = new THREE.PMREMGenerator(renderer).fromScene(s, 0.04).texture; return env;
}
scene.environment = makeEnv();
scene.environmentIntensity = 0.55;

// player rig: we move the rig, WebXR owns the head pose inside it
const rig = new THREE.Group(); scene.add(rig);
const camera = new THREE.PerspectiveCamera(70, innerWidth / innerHeight, 0.05, 50);
camera.position.set(0, 1.6, 0); rig.add(camera);
addEventListener('resize', () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); });

const head = new THREE.Vector3(), tmp = new THREE.Vector3(), Y = new THREE.Vector3(0, 1, 0);
function headPos() { camera.getWorldPosition(head); return head; }
function headYaw() { camera.getWorldDirection(tmp); return Math.atan2(-tmp.x, -tmp.z); }
function spawn() {
  rig.rotation.set(0, 0, 0); rig.position.set(0, 0, 0); rig.updateMatrixWorld(true);
  const h = headPos().clone();
  rig.rotation.y = Math.atan2(-(LOOK.x - SPAWN.x), -(LOOK.z - SPAWN.z));
  rig.updateMatrixWorld(true); const h2 = headPos();
  rig.position.set(SPAWN.x - h2.x, 0, SPAWN.z - h2.z);
  void h;
}
spawn();
renderer.xr.addEventListener('sessionstart', () => { window.__xrstats.session = true; setTimeout(spawn, 50); });
renderer.xr.addEventListener('sessionend', () => { window.__xrstats.session = false; camera.position.set(0, 1.6, 0); camera.rotation.set(0, 0, 0); spawn(); });

// ---------------------------------------------------------------- comfort vignette (fades in only while moving)
const vigTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d');
  const gr = g.createRadialGradient(128, 128, 50, 128, 128, 128); gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(1, 'rgba(0,0,0,1)');
  g.fillStyle = gr; g.fillRect(0, 0, 256, 256); return new THREE.CanvasTexture(c); })();
const vignette = new THREE.Mesh(new THREE.PlaneGeometry(1.1, 1.1), new THREE.MeshBasicMaterial({ map: vigTex, transparent: true, opacity: 0, depthTest: false, depthWrite: false, toneMapped: false }));
vignette.position.z = -0.25; vignette.renderOrder = 999; vignette.visible = false; camera.add(vignette);

// ---------------------------------------------------------------- load the room
const status = document.getElementById('status'), bar = document.querySelector('#bar i');
const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
loader.load('./bedroom_vr.glb', (g) => {
  const drop = [];
  g.scene.traverse((o) => {
    if (o.isLight && /TrackSpot/.test(o.name + (o.parent ? o.parent.name : ''))) drop.push(o);
    if (o.isMesh) {
      const m = o.material; for (const k of ['map', 'normalMap', 'roughnessMap']) if (m[k]) m[k].anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
      if (/sheer|glass|smoked/.test(m.name)) o.renderOrder = 2;
    }
  });
  drop.forEach((o) => o.removeFromParent());                       // 8 track spots → dropped for Quest performance
  scene.add(g.scene);
  let tris = 0, meshes = 0; g.scene.traverse((o) => { if (o.isMesh) { meshes++; tris += o.geometry.index ? o.geometry.index.count / 3 : 0; } });
  status.textContent = 'الغرفة جاهزة — اضغط ENTER VR في النظارة، أو اضغط على الصورة للتجول على الكمبيوتر.'; bar.style.width = '100%';
  Object.assign(window.__xrstats, { ready: true, meshes, triangles: tris });
}, (e) => { if (e.total) { bar.style.width = (100 * e.loaded / e.total).toFixed(0) + '%'; status.textContent = `جارٍ تحميل الغرفة… ${(e.loaded / 1e6).toFixed(1)} / ${(e.total / 1e6).toFixed(1)} ميغابايت`; } },
(err) => { status.textContent = 'تعذّر تحميل النموذج: ' + err; errors.push(String(err)); });

// ---------------------------------------------------------------- controllers
const cmf = new XRControllerModelFactory();
const ctrl = { left: null, right: null };
const rayGeo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0), new THREE.Vector3(0, 0, -1)]);
for (let i = 0; i < 2; i++) {
  const c = renderer.xr.getController(i);
  const ray = new THREE.Line(rayGeo, new THREE.LineBasicMaterial({ color: 0xffe2b8, transparent: true, opacity: 0.6 }));
  ray.scale.z = 2; ray.visible = false; c.add(ray); c.userData.ray = ray;
  c.addEventListener('connected', (e) => { c.userData.src = e.data; ctrl[e.data.handedness] = c; });
  c.addEventListener('disconnected', () => { for (const k in ctrl) if (ctrl[k] === c) ctrl[k] = null; });
  rig.add(c);
  const grip = renderer.xr.getControllerGrip(i); grip.add(cmf.createControllerModel(grip)); rig.add(grip);
}
const marker = new THREE.Mesh(new THREE.RingGeometry(0.18, 0.24, 40).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x9be89b, transparent: true, opacity: 0.85, toneMapped: false }));
marker.visible = false; scene.add(marker);

// ---------------------------------------------------------------- locomotion
const vel = new THREE.Vector3();
function locomote(ix, iy, dt) {
  const mag = Math.min(1, Math.hypot(ix, iy)); const dz = 0.15;
  const tgt = new THREE.Vector3();
  if (mag > dz) { const k = (mag - dz) / (1 - dz) / mag; tgt.set(ix * k, 0, iy * k).applyAxisAngle(Y, headYaw()).multiplyScalar(SPEED); }
  vel.lerp(tgt, 1 - Math.exp(-ACCEL * dt));
  if (vel.lengthSq() < 1e-6) { vel.set(0, 0, 0); return; }
  // slide along obstacles; if the player physically stepped inside one (room-scale), let them walk out
  const h = headPos(); const dx = vel.x * dt, dzv = vel.z * dt; const stuck = blocked(h.x, h.z);
  let nx = h.x;
  if (stuck || !blocked(h.x + dx, h.z)) { rig.position.x += dx; nx += dx; } else vel.x = 0;
  if (stuck || !blocked(nx, h.z + dzv)) rig.position.z += dzv; else vel.z = 0;
}
function snapTurn(dir) {
  const h = headPos().clone(); const off = rig.position.clone().sub(h).applyAxisAngle(Y, -dir * SNAP);
  rig.position.copy(h.add(off)); rig.rotation.y -= dir * SNAP;
}
function teleportTo(p) { const h = headPos(); rig.position.x += p.x - h.x; rig.position.z += p.z - h.z; vel.set(0, 0, 0); }
let snapReady = true, aiming = false; const aimHit = new THREE.Vector3(); let aimOK = false;
function aim(c) {
  const o = new THREE.Vector3(), d = new THREE.Vector3(0, 0, -1);
  c.getWorldPosition(o); d.applyQuaternion(c.getWorldQuaternion(new THREE.Quaternion()));
  if (d.y > -0.05) { aimOK = false; marker.visible = false; return; }
  const t = -o.y / d.y; aimHit.copy(o).addScaledVector(d, t); aimHit.y = 0.01;
  aimOK = t < 8 && !blocked(aimHit.x, aimHit.z);
  marker.position.copy(aimHit); marker.material.color.set(aimOK ? 0x9be89b : 0xe88b7b); marker.visible = true;
  c.userData.ray.scale.z = t; c.userData.ray.visible = true;
}
const prevBtn = {};
function handleGamepads(dt) {
  let moved = false;
  for (const hand of ['left', 'right']) {
    const c = ctrl[hand]; const gp = c && c.userData.src && c.userData.src.gamepad; if (!gp) continue;
    const ax = gp.axes.length >= 4 ? [gp.axes[2], gp.axes[3]] : [gp.axes[0] || 0, gp.axes[1] || 0];
    if (hand === 'left') { locomote(ax[0], ax[1], dt); moved = true; }
    else {
      if (Math.abs(ax[0]) > 0.7 && snapReady && !aiming) { snapTurn(Math.sign(ax[0])); snapReady = false; }
      if (Math.abs(ax[0]) < 0.3 && Math.abs(ax[1]) < 0.3) snapReady = true;
      if (ax[1] < -0.6 && Math.abs(ax[0]) < 0.6) { aiming = true; aim(c); }
      else if (aiming && Math.abs(ax[1]) < 0.3) { if (aimOK) teleportTo(aimHit); aiming = false; marker.visible = false; c.userData.ray.visible = false; }
    }
    const a = gp.buttons[4] && gp.buttons[4].pressed;                   // A (right) / X (left)
    if (a && !prevBtn[hand]) spawn(); prevBtn[hand] = a;
  }
  if (!moved) locomote(0, 0, dt);
}

// ---------------------------------------------------------------- desktop fallback
const keys = {};
addEventListener('keydown', (e) => (keys[e.code] = true)); addEventListener('keyup', (e) => (keys[e.code] = false));
renderer.domElement.addEventListener('click', () => { if (!renderer.xr.isPresenting) renderer.domElement.requestPointerLock(); });
addEventListener('mousemove', (e) => {
  if (document.pointerLockElement !== renderer.domElement) return;
  rig.rotation.y -= e.movementX * 0.0022; camera.rotation.x = Math.max(-1.3, Math.min(1.3, camera.rotation.x - e.movementY * 0.0022));
});

// ---------------------------------------------------------------- loop + test hooks
window.__move = (ix, iy, secs) => { const n = Math.round(secs * 72); for (let i = 0; i < n; i++) { locomote(ix, iy, 1 / 72); rig.updateMatrixWorld(true); } return headPos().toArray().map((v) => +v.toFixed(3)); };
window.__snap = (d) => { snapTurn(d); rig.updateMatrixWorld(true); return +rig.rotation.y.toFixed(3); };
window.__head = () => { rig.updateMatrixWorld(true); return headPos().toArray().map((v) => +v.toFixed(3)); };
window.__view = (p, yaw, pitch = 0) => { rig.position.set(p[0], 0, p[2]); rig.rotation.y = yaw; camera.position.y = p[1]; camera.rotation.x = pitch; };
const clock = new THREE.Clock(); let frames = 0, acc = 0;
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.05);
  if (renderer.xr.isPresenting) handleGamepads(dt);
  else {
    const ix = (keys.KeyD ? 1 : 0) - (keys.KeyA ? 1 : 0), iy = (keys.KeyS ? 1 : 0) - (keys.KeyW ? 1 : 0);
    locomote(ix, iy, dt);
  }
  const sp = Math.min(1, vel.length() / SPEED); vignette.material.opacity = 0.55 * sp; vignette.visible = renderer.xr.isPresenting && sp > 0.02;
  renderer.render(scene, camera);
  frames++; acc += dt; if (acc > 1) { window.__xrstats.fps = Math.round(frames / acc); frames = 0; acc = 0; }
  const info = renderer.info.render; window.__xrstats.calls = info.calls; window.__xrstats.presenting = renderer.xr.isPresenting;
});
