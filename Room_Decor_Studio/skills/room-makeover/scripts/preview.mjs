// Headless previews of a viewer folder (Playwright + Chromium) and an optional WebXR smoke test with an
// emulated Quest 3 (IWER). Prints one JSON line. Usage:
//   node preview.mjs <viewerDir> <outDir> [--views a,b,c] [--xr] [--iwer path/to/iwer.module.js] [--size 1280x800]
import http from 'node:http';
import { readFile, mkdir } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch {
  try { ({ chromium } = await import('playwright')); } catch {
    console.log(JSON.stringify({ ok: false, error: 'playwright not installed: npm i -g playwright && npx playwright install chromium' }));
    process.exit(4);
  }
}

const args = process.argv.slice(2);
const [root, outDir] = args;
if (!root || !outDir) { console.log('usage: node preview.mjs <viewerDir> <outDir> [--views ...] [--xr] [--iwer file]'); process.exit(1); }
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const [vw, vh] = opt('--size', '1280x800').split('x').map(Number);
const VIEWS = {
  'persp-sw': 'view=orbit&az=225&el=38', 'persp-ne': 'view=orbit&az=45&el=38', 'persp-se': 'view=orbit&az=135&el=38',
  'persp-nw': 'view=orbit&az=315&el=38', top: 'view=top', 'walk-door': 'view=walk&from=door',
  'walk-far': 'view=walk&from=far', 'night-sw': 'view=orbit&az=225&el=30&night=1&ceiling=1',
};
// views are separated by ';' when any is given (a query string may then use pos=x,z), else by ','
const rawViews = opt('--views', 'persp-sw,persp-ne,top,walk-door,walk-far');
const views = rawViews.split(rawViews.includes(';') ? ';' : ',').filter(Boolean);
const iwer = opt('--iwer', '');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary', '.png': 'image/png', '.jpg': 'image/jpeg' };

const server = http.createServer(async (req, res) => {
  try {
    const u = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const file = u === '/__iwer.js' && iwer ? iwer : path.join(root, u === '/' ? 'index.html' : u);
    if (!path.resolve(file).startsWith(path.resolve(root)) && file !== iwer) { res.writeHead(403); res.end(); return; }
    const data = await readFile(file);
    res.writeHead(200, { 'content-type': TYPES[path.extname(file)] || 'application/octet-stream' });
    res.end(data);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}/index.html`;
await mkdir(outDir, { recursive: true });

const browser = await chromium.launch({ args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--ignore-gpu-blocklist'] });
const ctx = await browser.newContext({ viewport: { width: vw, height: vh }, deviceScaleFactor: 1 });
const result = { ok: true, shots: [], errors: [], stats: null, xr: null };

async function open(q) {
  const page = await ctx.newPage();
  page.on('console', (m) => { if (m.type() === 'error') result.errors.push(m.text().slice(0, 300)); });
  page.on('pageerror', (e) => result.errors.push(String(e).slice(0, 300)));
  await page.goto(`${base}?${q}`, { waitUntil: 'load', timeout: 60000 });
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 120000 });
  return page;
}

for (const v of views) {
  const q = (VIEWS[v] || v) + '&shot=1';
  try {
    const page = await open(q);
    await page.waitForTimeout(300);
    const file = path.join(outDir, `${v.replace(/[^a-z0-9-]/gi, '_')}.png`);
    await page.screenshot({ path: file });
    result.shots.push(file);
    if (!result.stats) result.stats = await page.evaluate(() => window.__stats);
    await page.close();
  } catch (e) { result.ok = false; result.errors.push(`${v}: ${String(e).slice(0, 200)}`); }
}

if (args.includes('--xr')) {
  const xr = { started: false, presenting: false, teleport: null, shot: null };
  try {
    if (!iwer || !existsSync(iwer)) throw new Error('--iwer file missing');
    const page = await open('xrtest=1&shot=1&view=orbit');
    await page.evaluate(() => { document.body.classList.remove('shot'); });
    await page.locator('#VRButton').click({ timeout: 10000 });
    await page.waitForFunction(() => window.__xr === 'started', null, { timeout: 30000 });
    xr.started = true;
    await page.waitForTimeout(800);
    xr.presenting = await page.evaluate(() => !!document.querySelector('canvas') && window.__xr === 'started');
    xr.teleport = await page.evaluate(() => window.__teleportTest(1.0, 1.0));
    await page.waitForTimeout(400);
    xr.shot = path.join(outDir, 'xr-quest3-emulated.png');
    await page.screenshot({ path: xr.shot });
    await page.close();
  } catch (e) { xr.error = String(e).slice(0, 300); result.ok = false; }
  result.xr = xr;
}

await browser.close();
server.close();
console.log(JSON.stringify(result));
process.exit(result.ok && result.errors.length === 0 ? 0 : 2);
