/*
 * Renders one cinematic shot of the trailer stage (trailer/stage/) frame by frame.
 *
 * The page runs on Playwright's fake clock: each frame the clock steps exactly 1/FPS s and the
 * canvas is screenshotted, so motion is exact however slowly this machine renders (no GPU here:
 * about 6 s a 1080p frame). Frames go to trailer/cinematics/<shot>/00000.png …; frames already on
 * disk are kept, so an interrupted run can resume (the page replays up to the first missing frame
 * without screenshotting).
 *
 * Needs the stage served:  npx vite build --config trailer/vite.config.ts && npx vite preview --config trailer/vite.config.ts
 * Run:  node trailer/scripts/capture-stage.cjs <shot> [fps=30] [width=1920] [height=1080]
 *       (STAGE_URL=http://localhost:4400/, FROM=<frame>, TO=<frame> to render part of a shot)
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const shotList = (process.argv[2] || '').split(',').filter(Boolean);
const fps = +(process.argv[3] || 30);
const W = +(process.argv[4] || 1920);
const H = +(process.argv[5] || 1080);
if (!shotList.length) throw new Error('usage: capture-stage.cjs <shot>[,<shot>…] [fps] [w] [h]');
// Extra frames past each shot's end, so the edit can stretch a shot when the voiceover runs long.
const HANDLE = +(process.env.HANDLE ?? 0.6);

(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-gpu-vsync'] });
  const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await ctx.addInitScript(() => localStorage.setItem('toybox-trials:prototype:v1', JSON.stringify({ state: { tourSeen: true, quality: 'high', autoQuality: false, tutorials: false }, version: 2 })));
  const page = await ctx.newPage();
  page.setDefaultTimeout(1800000);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.clock.install();
  const t0 = Date.now();
  await page.goto((process.env.STAGE_URL || 'http://localhost:4400/') + `?shot=${shotList[0]}`);
  await page.waitForFunction(() => window.__trailer?.ready, null, { timeout: 1800000, polling: 500 });
  await page.clock.pauseAt(Date.now() + 2000);
  console.log(`loaded in ${((Date.now() - t0) / 1000).toFixed(0)} s, ${W}x${H} at ${fps} fps`);
  const step = 1000 / fps;
  for (const shot of shotList) {
    const out = path.join(__dirname, '..', 'cinematics', shot + (process.env.SUFFIX || ''));
    fs.mkdirSync(out, { recursive: true });
    await page.evaluate((id) => window.__trailer.setShot(id), shot);
    await page.clock.runFor(100); // settle a couple of frames on the new shot
    await page.evaluate(() => window.__trailer.start());
    const duration = await page.evaluate(() => window.__trailer.duration);
    const n = Math.round((duration + HANDLE) * fps);
    const from = +(process.env.FROM || 0);
    const to = Math.min(n, +(process.env.TO || n));
    let shotMs = 0, shots = 0;
    for (let i = 0; i < to; i++) {
      const file = path.join(out, String(i).padStart(5, '0') + '.png');
      // Frame i shows time (i + 1)/fps after the start: every frame is a fresh render.
      await page.clock.fastForward(step); // jumps: due animation frames fire once, so one render a frame
      if (i < from || fs.existsSync(file)) continue;
      const s = Date.now();
      await page.screenshot({ path: file });
      shotMs += Date.now() - s;
      shots++;
      if (shots % 15 === 0) console.log(`  ${shot} ${i + 1}/${to}  ${(shotMs / shots / 1000).toFixed(1)} s/frame`);
    }
    console.log(`${shot}: ${n} frames (${duration}s + ${HANDLE}s handle), ${shots} rendered now${shots ? `, ${(shotMs / shots / 1000).toFixed(1)} s/frame` : ''}; errors so far: ${JSON.stringify(errors.slice(0, 5))}`);
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
