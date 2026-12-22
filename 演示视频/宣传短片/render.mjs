// 渲染 promo.html。
//   node render.mjs frames <输出目录> [进程数] [起] [止]  渲染全部帧，或只重渲染指定秒数区间（frame_00000.jpg …），快速运动区间做多次采样的动态模糊
//   node render.mjs stills <输出目录> 1.5 4.2 …   只渲染指定秒数的静帧，用于审片
//   node render.mjs sheet  <输出目录> <起> <止> <步长>  按步长渲染小图，用于看运动过程
// 环境变量：PUPPETEER_CORE（puppeteer-core 的 ESM 入口）、CHROME_PATH、PYTHON（含 numpy、Pillow，默认 python3）
import { pathToFileURL, fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import path from 'node:path';
import fs from 'node:fs';

const here = path.dirname(fileURLToPath(import.meta.url));
const [, , mode = 'frames', outDir = path.join(here, 'out'), ...rest] = process.argv;
const core = process.env.PUPPETEER_CORE || 'puppeteer-core';
const { default: puppeteer } = await import(core.startsWith('/') ? pathToFileURL(core).href : core);
const SAMPLES = 14, SHUTTER = 0.55; // 约 200° 快门；采样要密，否则快速运动会看到一层层重影
fs.mkdirSync(outDir, { recursive: true });

async function open() {
  const browser = await puppeteer.launch({
    executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    headless: true, args: ['--allow-file-access-from-files', '--force-color-profile=srgb', '--hide-scrollbars', '--disable-checker-imaging'],
  });
  const page = await browser.newPage();
  page.on('console', m => m.type() === 'error' && console.error('[page]', m.text()));
  page.on('pageerror', e => console.error('[page]', e.message));
  await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(path.join(here, 'promo.html')).href + '?capture', { waitUntil: 'load' });
  await page.evaluate(() => window.promoReady);
  const shot = async (t, opt) => { await page.evaluate(tt => { window.render(tt); return new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }, t); return page.screenshot({ optimizeForSpeed: true, ...opt }); };
  return { browser, page, shot, info: await page.evaluate(() => window.PROMO) };
}

if (mode === 'stills' || mode === 'sheet') {
  const times = mode === 'stills' ? rest.map(Number) : (() => { const [a, b, s] = rest.map(Number), l = []; for (let t = a; t < b - 1e-6; t += s) l.push(t); return l; })();
  const { browser, shot } = await open();
  for (const t of times) await shot(t, { path: path.join(outDir, `still_${t.toFixed(3).padStart(6, '0')}.jpg`), type: 'jpeg', quality: 92 });
  await browser.close();
} else {
  const workers = Number(rest[0] || 5);
  const probe = await open(); const { FPS, DURATION, BLUR } = probe.info; await probe.browser.close();
  const [begin, end] = [rest[1] ?? 0, rest[2] ?? DURATION].map(v => Math.round(Number(v) * FPS)), total = end - begin, started = Date.now(); let next = begin, done = 0;
  const blurred = t => BLUR.some(([a, b]) => t >= a && t < b);
  await Promise.all(Array.from({ length: workers }, async () => {
    const { browser, shot } = await open();
    // 平均多次采样：把同一帧快门时间内的子帧交给 blend.py 求均值
    const py = spawn(process.env.PYTHON || 'python3', [path.join(here, 'blend.py'), outDir, String(SAMPLES)], { stdio: ['pipe', 'inherit', 'inherit'] });
    const send = (i, bufs) => new Promise(res => { const h = Buffer.alloc(8); h.writeUInt32LE(i, 0); h.writeUInt32LE(bufs.length, 4); const parts = [h]; for (const b of bufs) { const l = Buffer.alloc(4); l.writeUInt32LE(b.length); parts.push(l, Buffer.from(b)); } py.stdin.write(Buffer.concat(parts)) ? res() : py.stdin.once('drain', res); });
    while (next < end) {
      const from = next; next += 12; // 小块连续取帧，兼顾缓存与负载均衡
      for (let i = from; i < Math.min(end, from + 12); i++) {
        const t = i / FPS, name = path.join(outDir, `frame_${String(i).padStart(5, '0')}.jpg`);
        if (blurred(t)) {
          const bufs = []; for (let k = 0; k < SAMPLES; k++) bufs.push(await shot(t + (k / SAMPLES) * SHUTTER / FPS, { type: 'jpeg', quality: 96 }));
          await send(i, bufs);
        } else await shot(t, { path: name, type: 'jpeg', quality: 96 });
        if (++done % 300 === 0) console.log(`${done}/${total}  ${((Date.now() - started) / 1000).toFixed(0)}s`);
      }
    }
    const closed = new Promise(r => py.on('close', r)); py.stdin.end(); await closed;
    await Promise.race([browser.close(), new Promise(r => setTimeout(r, 5000))]); // 偶发关闭无响应，不让它卡住整轮渲染
    browser.process()?.kill();
  }));
  console.log(`done ${total} frames in ${((Date.now() - started) / 1000).toFixed(0)}s`);
  process.exit(0);
}
