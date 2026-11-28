// Headless WebXR smoke test: desktop render + scripted interactions, then an emulated Meta Quest 3 session via IWER.
// usage: node xr_test.mjs <url> <screenshot.png>   -> prints one JSON line
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const [url, shot] = process.argv.slice(2);
const res = { desktop: {}, xr: {}, console_errors: [] };
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  page.on('console', (m) => { if (m.type() === 'error') res.console_errors.push(m.text().slice(0, 200)); });
  page.on('pageerror', (e) => res.console_errors.push(String(e).slice(0, 200)));
  await page.goto(url + '?test=1&nomodels=1&iwer=1&lowres=1');
  await page.waitForFunction(() => window.__xrstats && window.__xrstats.ready, null, { timeout: 120000 });
  await page.waitForTimeout(2500);
  res.desktop = await page.evaluate(() => ({ ...window.__xrstats, errors: undefined }));
  await page.evaluate(() => window.__runTest && window.__runTest());
  await page.waitForFunction(() => window.__xrstats.testDone, null, { timeout: 30000 }).catch(() => {});
  res.desktop.interactions = await page.evaluate(() => window.__xrstats.interactions || 0);
  res.desktop.surges = await page.evaluate(() => window.__xrstats.surges || 0);
  await page.screenshot({ path: shot });
  // enter an emulated immersive-vr session (IWER provides navigator.xr)
  const btn = page.locator('#VRButton');
  res.xr.button = (await btn.count()) ? (await btn.textContent()) : 'missing';
  if (await btn.count()) {
    await btn.click();
    await page.waitForFunction(() => window.__xrstats.session === true, null, { timeout: 20000 }).catch(() => {});
    await page.waitForTimeout(2500);
    res.xr = { ...res.xr, ...(await page.evaluate(() => ({ session: !!window.__xrstats.session, presenting: window.__xrstats.presenting, fps: window.__xrstats.fps, calls: window.__xrstats.calls, triangles: window.__xrstats.triangles }))) };
    await page.screenshot({ path: shot.replace('.png', '_xr.png') });
  }
} catch (e) {
  res.error = String(e).slice(0, 300);
} finally {
  await browser.close();
  console.log(JSON.stringify(res));
}
