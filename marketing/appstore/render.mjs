// node marketing/appstore/render.mjs → marketing/appstore/out/1.png … 6.png (1290x2796)
import { chromium } from '../reels/node_modules/playwright/index.mjs';
import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url)), out = path.join(here, 'out');
fs.mkdirSync(out, { recursive: true });
const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1290, height: 2796 } });
await p.goto('file://' + path.join(here, 'shots.html')); await p.evaluate(() => window.__ready);
const shots = await p.$$('section.shot');
for (let i = 0; i < shots.length; i++) await shots[i].screenshot({ path: path.join(out, `${i + 1}.png`) });
await b.close(); console.log(out);
