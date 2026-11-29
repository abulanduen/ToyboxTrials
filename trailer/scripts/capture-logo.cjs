/* Saves the game's own title sign (main menu: "Toybox / Trials" and the tagline) as a transparent PNG
   for the trailer's title card. Needs the game's preview: npx vite preview --port 4173 --strictPort
   Run: node trailer/scripts/capture-logo.cjs → trailer/assets/trailer-logo.png */
const { chromium } = require('playwright');
const path = require('node:path');
(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const ctx = await browser.newContext({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2 });
  await ctx.addInitScript(() => localStorage.setItem('toybox-trials:prototype:v1', JSON.stringify({ state: { tourSeen: true, tutorials: false, coachSeen: ['menu'] }, version: 2 })));
  const page = await ctx.newPage();
  page.setDefaultTimeout(900000);
  await page.goto((process.env.BASE_URL || 'http://localhost:4173/') + '?debug');
  await page.waitForSelector('.loading', { state: 'detached', timeout: 900000 });
  await page.waitForSelector('.menu-sign');
  await page.waitForTimeout(2500); // the sign's entrance animation
  // Only the sign: hide everything else so the PNG keeps a transparent background.
  await page.addStyleTag({ content: 'canvas, .menu-buttons, .menu-foot, .hud-sign, .look-hint { visibility: hidden !important; } html, body, #root, .menu-layer { background: transparent !important; } .menu-sign { animation: none !important; }' });
  await page.waitForTimeout(500);
  const out = path.join(__dirname, '..', 'assets', 'trailer-logo.png');
  await page.locator('.menu-sign').screenshot({ path: out, omitBackground: true });
  console.log('saved', out);
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
