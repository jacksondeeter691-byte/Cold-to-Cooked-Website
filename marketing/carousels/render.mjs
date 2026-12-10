// node marketing/carousels/render.mjs scripts/01-ranked-dinners.json
// Writes out/<name>/ig-01.jpg… (1080x1350, Instagram) and tt-01.jpg… (1080x1920, TikTok photo mode).
import { chromium } from '../reels/node_modules/playwright/index.mjs';
import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';

const here = path.dirname(fileURLToPath(import.meta.url));
const file = path.resolve(here, process.argv[2]);
const cfg = JSON.parse(fs.readFileSync(file, 'utf8'));
const name = path.basename(file, '.json'), out = path.join(here, 'out', name);
fs.mkdirSync(out, { recursive: true });

const browser = await chromium.launch();
for (const [tag, tall] of [['ig', false], ['tt', true]]) {
  const page = await browser.newPage({ viewport: { width: 1080, height: tall ? 1920 : 1350 } });
  await page.goto('file://' + path.join(here, cfg.template || 'carousel.html'));
  await page.evaluate(([c, t]) => window.build(c, t), [cfg, tall]);
  const slides = await page.$$('section.slide');
  for (let i = 0; i < slides.length; i++)
    await slides[i].screenshot({ path: path.join(out, `${tag}-${String(i + 1).padStart(2, '0')}.jpg`), type: 'jpeg', quality: 92 });
  await page.close();
}
await browser.close();
console.log(out);
