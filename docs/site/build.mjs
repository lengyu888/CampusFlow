import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { fileURLToPath } from 'node:url'
import { layout, home, download, guide, changes } from './pages.mjs'

process.chdir(fileURLToPath(new URL('.', import.meta.url)))
const read = file => readFileSync(file, 'utf8')
const out = '_site'
for (const dir of ['assets', 'demo', 'docs', 'download', 'changelog']) {
  mkdirSync(`${out}/${dir}`, {recursive: true})
}

// Publish only the site's assets, never the rest of docs/ or the working directory.
for (const asset of ['site.css', 'site.js', 'motion.js']) copyFileSync(asset, `${out}/assets/${asset}`)
for (const key of ['reply','proposal','confirm','agenda','completed','chat','route','review','before','after']) {
  copyFileSync(`shots/${key}.jpg`, `${out}/assets/${key}.jpg`)
}
const copies = {
  '../demo/captions.vtt': 'demo/captions.vtt',
  '../demo/poster.jpg': 'demo/poster.jpg',
  '../screenshots/desktop-today.png': 'assets/today.png',
  '../screenshots/phone-today.jpg': 'assets/today.jpg',
  'node_modules/gsap/dist/gsap.min.js': 'assets/gsap.min.js',
  'node_modules/gsap/dist/ScrollTrigger.min.js': 'assets/ScrollTrigger.min.js',
  'node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2': 'assets/inter.woff2',
  'node_modules/@fontsource-variable/inter/LICENSE': 'assets/inter-license.txt',
}
for (const [file, path] of Object.entries(copies)) copyFileSync(file, `${out}/${path}`)

const logo = read('../../agent-service/src/campusflow_agent/web/desktop-logo.svg')
writeFileSync(`${out}/assets/mark.svg`, logo)

// Reuse the README's animated artwork, without its overlaid title or rounded frame.
const banner = read('../readme/campusflow.svg')
const [background, title] = banner.split('<!-- The same three bars')
if (!title || !background.includes('id="wing"')) throw Error('Check the campus illustration layers')
const scene = background.replace('rx="28"', '').replace(/<title.*<\/desc>/s,
  '<title id="name">行简</title><desc id="description">钟楼、湖面和骑车过桥的学生</desc>') + '</g></svg>'
// Let the sky of the hero show through. Place the tower between the two devices and copy.
const dawn = scene.replace('<path fill="url(#sky)" d="M0 0H1440V408H0Z"/>', '')
  .replace(/(<use xlink:href="#wing"[\s\S]*?)(?=<path fill="var\(--pine\)" d="M718)/,
    '<g transform="translate(-72 114) scale(.62)">$1</g>')
  .replace(/(<circle cx="1231"[\s\S]*?)(?=<g class="cloud")/, '<g transform="translate(-215 180) scale(.54)">$1</g>')
  .replace('<g fill="var(--bird)">','<g fill="var(--bird)" transform="translate(-106 134) scale(.63)">')
  .replace('animation-delay:-8.8s', 'animation-delay:-6s')
const dusk = scene.replace('</style>', `
  :root {--sky:#ebad98;--horizon:#ffedb6;--sun:#ffdb74;--wall:#ffc581;--leaf:#627e63;
    --ridge:#c19287;--hill:#e4ae8e;--tree:#376059;--deep:#092d2b;--pine:#174440;--pane:#ffe793;
    --water:#ce8772;--glint:#ffdb93;--distant:#897a73;--bridge:#db9875;--stone:#af7265}
  </style>`)
writeFileSync(`${out}/assets/dawn.svg`, dawn)
writeFileSync(`${out}/assets/dusk.svg`, dusk)

const player = read('../demo/index.html')
const pages = [
  ['', '你的跨端 AI 校园助手', home()],
  ['demo', '60 秒演示', '<section class="movie standalone">{{player}}</section>'],
  ['download', '下载中心', download()],
  ['docs', '使用文档', guide()],
  ['changelog', '更新日志', changes()],
]
for (const [path, title, body] of pages) {
  const html = layout({path, title, body, player, logo})
  if (html.includes('{{')) throw Error('Unresolved template in ' + path)
  writeFileSync(`${out}/${path ? path + '/' : ''}index.html`, html)
}

const film = process.env.CF_VIDEO
if (!film) throw Error('Set CF_VIDEO to the local CampusFlow_60s_HD.mp4 from Release v3.2.0')
const digest = createHash('sha256').update(readFileSync(film)).digest('hex')
if (digest !== '96a0b8aff8c8f4d29bc98c09290fd13eba41cd53ef6cc8141fc4cdcecb778e6f') {
  throw Error('Release video checksum mismatch')
}
copyFileSync(film, `${out}/CampusFlow_60s_HD.mp4`)
console.log('Verified release video, built five pages in docs/site/_site')
