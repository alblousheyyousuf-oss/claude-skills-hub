// Render a "photo" of a roomkit viewer scene from a given camera and return the true pixel position of
// given room points (ground truth for the measurement test). Usage:
//   node synth_photo.mjs <viewerDir> "<query>" <out.png> '<[[x,y,z],...]>' [WxH]
import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const [root, query, out, ptsJson, size = '1600x1200'] = process.argv.slice(2);
const [vw, vh] = size.split('x').map(Number);
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary' };
const server = http.createServer(async (req, res) => {
  try {
    const u = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    const file = path.join(root, u === '/' ? 'index.html' : u);
    if (!path.resolve(file).startsWith(path.resolve(root))) { res.writeHead(403); res.end(); return; }
    const data = await readFile(file);
    res.writeHead(200, { 'content-type': TYPES[path.extname(file)] || 'application/octet-stream' });
    res.end(data);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const browser = await chromium.launch({ args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: vw, height: vh }, deviceScaleFactor: 1 });
await page.goto(`http://127.0.0.1:${server.address().port}/index.html?${query}&shot=1`, { waitUntil: 'load', timeout: 60000 });
await page.waitForFunction(() => window.__ready === true, null, { timeout: 120000 });
await page.waitForTimeout(300);
await page.screenshot({ path: out });
const px = await page.evaluate((p) => window.__project(p), JSON.parse(ptsJson));
await browser.close();
server.close();
console.log(JSON.stringify({ out, px }));
