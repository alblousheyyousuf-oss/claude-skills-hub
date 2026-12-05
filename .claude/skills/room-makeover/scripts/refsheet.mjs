// Open a reference page in headless Chromium (pages that load their photos with JavaScript included), collect
// its large photos, and save them to a private working folder so a contact sheet can be made for viewing.
// Prints one JSON line. Usage: node refsheet.mjs <url> <outDir> [--max 12] [--min 400]
import { createRequire } from 'node:module';
import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch {
  console.log(JSON.stringify({ ok: false, error: 'playwright not installed' })); process.exit(4);
}
const args = process.argv.slice(2);
const [url, outDir] = args;
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? Number(args[i + 1]) : d; };
const max = opt('--max', 12), min = opt('--min', 400);
if (!/^https?:\/\//.test(url || '') || !outDir) { console.log('usage: node refsheet.mjs <http(s) url> <outDir> [--max 12] [--min 400]'); process.exit(1); }
await mkdir(outDir, { recursive: true });
const browser = await chromium.launch();
const res = { ok: false, url, title: '', status: null, images: [] };
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const resp = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
  res.status = resp ? resp.status() : null;
  await page.waitForTimeout(3000);
  for (let i = 0; i < 8; i++) { await page.mouse.wheel(0, 900); await page.waitForTimeout(500); }   // lazy-loaded photos
  res.title = await page.title();
  const srcs = await page.evaluate((mn) => [...new Set([...document.images]
    .filter((i) => i.naturalWidth >= mn && i.naturalHeight >= mn * 0.5)
    .map((i) => ({ src: i.currentSrc || i.src, alt: (i.alt || '').slice(0, 120) }))
    .map((o) => JSON.stringify(o)))].map((s) => JSON.parse(s)), min);
  let n = 0;
  for (const { src, alt } of srcs) {
    if (n >= max || !/^https?:/.test(src) || /\.svg(\?|$)/i.test(src)) continue;
    try {
      const r = await page.request.get(src, { timeout: 30000 });
      const type = r.headers()['content-type'] || '';
      if (!r.ok() || !/^image\/(jpeg|png|webp)/.test(type)) continue;
      n += 1;
      const file = path.join(outDir, `${String(n).padStart(2, '0')}.${type.split('/')[1].replace('jpeg', 'jpg')}`);
      await writeFile(file, await r.body());
      res.images.push({ n, file, src, alt });
    } catch { /* skip one image */ }
  }
  res.ok = true;
} catch (e) { res.error = String(e).slice(0, 300); }
await browser.close();
console.log(JSON.stringify(res));
process.exit(res.ok ? 0 : 2);
