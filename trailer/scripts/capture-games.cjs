/*
 * Records real gameplay from the game's own production build for the trailer: each trial is opened
 * through its practice card with bots, played with real key input, and recorded frame by frame on
 * Playwright's fake clock (exact timing however slowly this machine renders). The HUD is the game's
 * own; nothing is staged or edited in the game. Frames go to trailer/footage/<clip>/00000.png …
 *
 * Needs the game's preview:  npm run build && npx vite preview --port 4173 --strictPort
 * Run:  node trailer/scripts/capture-games.cjs [clip,clip…] [fps=30] [seconds=3]
 */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const BASE = process.env.BASE_URL || 'http://localhost:4173/';
const fps = +(process.argv[3] || 30);
const SECONDS = +(process.argv[4] || 3);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/**
 * Each clip: the trial, an optional set-up on the intro card, keys held from the start, how long to
 * run it before recording (game seconds, fast-forwarded with the match time scale), an optional
 * condition to start recording at, and per-frame input while recording.
 */
const CLIPS = {
  // from the start gun: the whole field sprints off the line (hops the low steps)
  dash: { id: 'wind-up-dash', hold: ['KeyW', 'ShiftLeft'], warm: 0.2, frame: (i) => (i % 24 === 12 ? ['Space'] : []) },
  redlight: {
    id: 'red-light-green-light',
    hold: ['KeyW'],
    warm: 2,
    // record from the Signalman's turn: holding on into STOP! gets this toy caught (a real "Out!")
    until: (s) => s && s.phase === 'warn',
    maxWarm: 30,
  },
  copycat: { id: 'copycat-conductor', warm: 0.4 },
  hoopclash: { id: 'hoop-clash', hold: ['KeyW'], warm: 7 },
  siege: { id: 'toybox-siege', cls: 'mage', hold: ['KeyD'], warm: 28, cards: true, frame: (i) => (i % 40 === 0 ? ['KeyW'] : i % 40 === 20 ? ['KeyS'] : []) },
  blink: { id: 'blink-duel', hold: ['KeyW'], warm: 4, frame: (i) => (i % 12 === 0 ? ['Space'] : i % 12 === 6 ? ['KeyJ'] : []) },
  midnight: { id: 'midnight-hunger', hold: ['KeyA'], warm: 4, frame: (i) => (i % 6 === 0 ? ['Space'] : []) },
  hoophustle: { id: 'hoop-hustle', warm: 3, frame: (i) => (i === 4 ? ['down:Space'] : i === 30 ? ['up:Space'] : []) },
};

async function record(browser, name, c) {
  const out = path.join(__dirname, '..', 'footage', name + (process.env.SUFFIX || ''));
  fs.mkdirSync(out, { recursive: true });
  const ctx = await browser.newContext({ viewport: { width: +(process.env.W || 1920), height: +(process.env.H || 1080) }, deviceScaleFactor: 1 });
  await ctx.addInitScript(() => localStorage.setItem('toybox-trials:prototype:v1', JSON.stringify({ state: { tourSeen: true, quality: 'high', autoQuality: false, tutorials: false, coachSeen: ['menu', 'pavilion', 'intro', 'workshop', 'shop', 'scoreboard', 'jukebox', 'lobby'], contenderName: 'Ticker' }, version: 2 })));
  const page = await ctx.newPage();
  page.setDefaultTimeout(1800000);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.clock.install(); // runs at real speed until paused
  const t0 = Date.now();
  await page.goto(BASE + '?debug#play');
  await page.waitForSelector('.loading', { state: 'detached', timeout: 1800000 });
  await sleep(1500);
  await page.evaluate((id) => window.__toybox.match.practice(id), c.id);
  await page.waitForSelector('.match-intro', { timeout: 600000 });
  await sleep(1200);
  await page.click('[data-testid=match-start]');
  if (c.cls) {
    await page.getByTestId('siege-class-card').waitFor({ timeout: 600000 });
    await page.getByTestId(`siege-class-${c.cls}`).click();
  }
  await page.waitForFunction(() => window.__toybox.match.phase() === 'playing', null, { timeout: 600000, polling: 250 });
  for (const k of c.hold ?? []) await page.keyboard.down(k);
  // Run on (fast) to the moment worth recording.
  await page.evaluate(() => window.__toybox.match.timeScale(4));
  const warmEnd = Date.now();
  const gameT = async () => page.evaluate(() => window.__toybox.match.state()?.t ?? 0);
  const startT = await gameT();
  while (true) {
    const s = await page.evaluate(() => { const s = window.__toybox.match.state(); return s ? { t: s.t, phase: s.phase, card: !!(s.players?.find?.((p) => p.choice)) } : null; });
    if (c.cards) await page.getByTestId('siege-option-0').click({ timeout: 200 }).catch(() => {});
    const t = ((s?.t ?? 0) - startT) / 1000;
    if (c.until ? t >= c.warm && c.until(s) : t >= c.warm) break;
    if (t > (c.maxWarm ?? 60) || Date.now() - warmEnd > 1500000) break;
    await sleep(300);
  }
  await page.evaluate(() => window.__toybox.match.timeScale(1));
  await page.clock.pauseAt(Date.now() + 1000);
  const n = Math.round(SECONDS * fps);
  let ms = 0;
  for (let i = 0; i < n; i++) {
    for (const k of c.frame ? c.frame(i) : []) {
      if (k.startsWith('down:')) await page.keyboard.down(k.slice(5));
      else if (k.startsWith('up:')) await page.keyboard.up(k.slice(3));
      else await page.keyboard.press(k);
    }
    if (c.cards) await page.getByTestId('siege-option-0').click({ timeout: 100 }).catch(() => {});
    await page.clock.fastForward(1000 / fps); // one render a frame (runFor would fire every 16 ms frame)
    const s = Date.now();
    await page.screenshot({ path: path.join(out, String(i).padStart(5, '0') + '.png') });
    ms += Date.now() - s;
  }
  console.log(`${name}: ${n} frames, ${(ms / n / 1000).toFixed(1)} s/frame, ${((Date.now() - t0) / 60000).toFixed(1)} min; errors ${JSON.stringify(errors.slice(0, 3))}`);
  await ctx.close();
}

(async () => {
  const names = (process.argv[2] || Object.keys(CLIPS).join(',')).split(',');
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  for (const name of names) {
    try {
      await record(browser, name, CLIPS[name]);
    } catch (e) {
      console.log(`${name}: FAILED ${e.message.split('\n')[0]}`);
    }
  }
  await browser.close();
})();
