// 逐帧渲染 promo.html。
// 用法：
//   node render.mjs frames <输出目录>            渲染全部帧（frame_00000.jpg …）
//   node render.mjs stills <输出目录> 1.5 4.2 …   只渲染指定秒数的静帧（PNG），用于审片
// 环境变量：
//   PUPPETEER_CORE  puppeteer-core 的 ESM 入口（默认在仓库上两级的 node_modules 中查找）
//   CHROME_PATH     Chrome 可执行文件（默认 macOS 的 Google Chrome）
import { pathToFileURL, fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';

const here = path.dirname(fileURLToPath(import.meta.url));
const [, , mode = 'frames', outDir = path.join(here, 'out', 'frames'), ...times] = process.argv;
const coreEntry = process.env.PUPPETEER_CORE || 'puppeteer-core';
const { default: puppeteer } = await import(coreEntry.startsWith('/') ? pathToFileURL(coreEntry).href : coreEntry);
const chrome = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

fs.mkdirSync(outDir, { recursive: true });
const browser = await puppeteer.launch({
  executablePath: chrome,
  headless: true,
  args: ['--allow-file-access-from-files', '--force-color-profile=srgb', '--hide-scrollbars'],
});
const page = await browser.newPage();
await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
const url = pathToFileURL(path.join(here, 'promo.html')).href + '?capture';
await page.goto(url, { waitUntil: 'load' });
await page.evaluate(() => window.promoReady);
const { FPS, DURATION } = await page.evaluate(() => window.PROMO);
const stage = await page.$('#stage');

if (mode === 'stills') {
  for (const s of times) {
    const t = parseFloat(s);
    await page.evaluate(tt => window.render(tt), t);
    await stage.screenshot({ path: path.join(outDir, `still_${t.toFixed(2)}.png`) });
  }
} else {
  const total = Math.round(FPS * DURATION);
  const started = Date.now();
  for (let i = 0; i < total; i++) {
    await page.evaluate(tt => window.render(tt), i / FPS);
    await stage.screenshot({ path: path.join(outDir, `frame_${String(i).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 95 });
    if (i % 60 === 0) console.log(`frame ${i}/${total}  ${((Date.now() - started) / 1000).toFixed(1)}s`);
  }
  console.log(`done ${total} frames`);
}
await browser.close();
