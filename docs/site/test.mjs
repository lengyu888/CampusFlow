import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { once } from 'node:events'
import sirv from 'sirv'
import { chromium } from 'playwright-core'

// Serve exactly the subpath used by Pages, including MP4 byte ranges.
const serve = sirv('_site')
const server = createServer((req,res)=>{
  if (!req.url.startsWith('/CampusFlow/')) return res.writeHead(404).end()
  req.url = req.url.slice('/CampusFlow'.length)
  serve(req,res)
})
if (!process.env.SITE_URL) {
  server.listen(0,'127.0.0.1')
  await once(server,'listening')
  server.unref()
}
const baseURL = process.env.SITE_URL || `http://127.0.0.1:${server.address().port}/CampusFlow/`
const browser = await chromium.launch({channel:'chrome', headless:true})
const errors = []
const movies = []
const view = (width,height) => ({width,height})
const page = await browser.newPage({baseURL, viewport:view(1440,900)})
page.setDefaultTimeout(30000)
page.on('pageerror',error=>errors.push(error.message))
page.on('request',request=>{
  if (request.url().endsWith('.mp4')) movies.push(request.url())
})
page.on('response',response=>{
  if (response.status()>=400) errors.push([response.url(),response.status()])
})
async function visit(path) {
  const response = await page.goto(path,{waitUntil:'domcontentloaded'})
  assert.equal(response.status(),200)
  await page.evaluate(()=>document.fonts.ready)
  assert.equal(await page.locator('h1').count(),1)
  const invalid = await page.evaluate(()=>[...document.links].filter(a=>
    a.origin===location.origin && a.pathname===location.pathname && a.hash &&
    !document.getElementById(a.hash.slice(1))).map(a=>a.href))
  assert.deepEqual(invalid,[])
}
async function layout() {
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
  const width = await page.evaluate(()=>document.documentElement.scrollWidth)
  assert.ok(width<=page.viewportSize().width, `Overflow at ${page.url()} with ${width}px`)
}
const click = selector => page.locator(selector).click()
const waitForStep = step => page.waitForFunction(n=>document.querySelector('#assistant').dataset.step===String(n),step)
try {
  await visit('./')
  await page.waitForFunction(()=>window.ScrollTrigger?.getAll().length>0)
  await page.waitForSelector('.pin-spacer')
  await layout()
  assert.equal(movies.length,0,'The homepage should not load the movie on arrival')
  const scrollTo = fraction => page.evaluate(f=>{
    const story = window.ScrollTrigger.getAll().find(t=>t.pin)
    window.scrollTo({top:story.start+f*(story.end-story.start),behavior:'instant'})
  },fraction)
  await scrollTo(.5)
  await waitForStep(1)
  await scrollTo(.96)
  await waitForStep(2)
  await page.waitForSelector('img[src$="agenda.jpg"][aria-hidden=false]')
  await scrollTo(0)
  await waitForStep(0)
  await page.setViewportSize(view(390,844))
  await page.waitForSelector('.pin-spacer',{state:'detached'})
  await layout()
  await click('#toggle')
  await page.waitForSelector('#menu.open')
  await page.keyboard.press('Escape')
  assert.equal(await page.locator('#toggle').getAttribute('aria-expanded'),'false')
  await click('#theme')
  const color = await page.locator('html').getAttribute('data-theme')
  assert.ok(['light','dark'].includes(color))
  console.log('Scroll story, mobile menu, no initial MP4 fetch and theme toggle passed')

  await page.emulateMedia({reducedMotion:'reduce'})
  await visit('./')
  assert.equal(await page.locator('html').getAttribute('data-theme'),color)
  assert.equal(await page.locator('.pin-spacer').count(),0)
  await click('.step:nth-child(2)')
  await waitForStep(1)
  await click('.step:nth-child(3)')
  await waitForStep(2)
  await click('#replay')
  await page.waitForSelector('#count.done')
  await click('#navigate')
  await page.waitForSelector('.routed img[src$="route.jpg"][aria-hidden=false]')
  await click('#navigate')
  assert.equal(await page.locator('#navigate span').innerText(),'查看路线')
  for (const tile of await page.locator('.tiles summary').all()) {
    await tile.click()
    assert.ok(await tile.locator('..').evaluate(el=>el.open))
    await tile.click()
  }
  await click('.watch')
  await page.waitForFunction(()=>document.querySelector('video').currentTime>0)
  await page.locator('video').evaluate(v=>v.pause())
  await click('#toggle')
  await click('#menu a[href$="download/"]')
  await page.waitForURL('**/download/')
  console.log('Manual steps, focus, route, feature tiles and on-demand playback passed')

  for (const path of ['./','download/','docs/','changelog/','demo/']) {
    await visit(path)
    for (const dimensions of [[320,568],[390,844],[844,390],[1024,768],[1440,900],[2560,1440],[3840,2160]]) {
      await page.setViewportSize(view(...dimensions))
      await layout()
    }
    const releases = 'https://github.com/lengyu888/CampusFlow/releases'
    const zip = releases + '/download/v3.2.3/CampusFlow-Windows-x64-V3.2.3.zip'
    if (path==='./' || path==='download/') {
      const button = page.locator('.platforms a[href$=".zip"]')
      assert.equal(await button.getAttribute('href'), zip)
      assert.ok((await button.innerText()).includes('V3.2.3'))
    }
    if (path==='download/') {
      assert.equal(await page.locator('a[href$=".sha256"]').getAttribute('href'), zip + '.sha256')
      assert.equal(await page.locator('a[href$=".hap"]').count(),0)
    }
    if (path==='changelog/') {
      assert.match(await page.locator('.log article').first().innerText(), /考试安排自动加入倒数日/)
      assert.deepEqual(await page.locator('.log article a').evaluateAll(links=>links.map(a=>a.href)),
        ['3.2.3','3.2.2','3.2.1','3.2.0','3.1.0','3.0.0','2.0.0'].map(v=>releases+'/tag/v'+v))
    }
    if (path==='demo/') {
      assert.equal(await page.locator('.movie-links a[download]').getAttribute('href'),
        releases + '/download/v3.2.0/CampusFlow_60s_HD.mp4')
    }
    if (path==='docs/') {
      await click('.guide nav a[href="#map"]')
      assert.ok(page.url().endsWith('#map'))
    }
  }
  console.log('Five routes and seven viewport sizes passed')
  assert.ok(await page.locator('video').evaluate(video=>video.paused))
  await page.setViewportSize(view(1280,800))
  await page.emulateMedia({reducedMotion:'no-preference'})
  // A cached page may briefly report NETWORK_NO_SOURCE before choosing the MP4.
  await page.reload({waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>document.querySelector('video').currentTime>.1)
  assert.ok(await page.locator('.scene-list nav').isVisible())
  await visit('demo/')
  const range = await page.request.get('CampusFlow_60s_HD.mp4',{headers:{Range:'bytes=0-511'}})
  assert.equal(range.status(),206)
  assert.match(range.headers()['content-type'],/^video\/mp4/)
  assert.equal(range.headers()['content-range'],'bytes 0-511/58651850')
  await page.waitForFunction(()=>document.querySelector('video').currentTime>.1)
  assert.deepEqual(await page.locator('video').evaluate(video=>{
    video.textTracks[0].mode='hidden'
    return [video.duration,video.videoWidth,video.videoHeight,video.controls,video.muted]
  }),[60,1080,1920,true,true])
  await page.waitForFunction(()=>document.querySelector('track').readyState===2)
  assert.equal(await page.locator('video').evaluate(v=>v.textTracks[0].cues.length),15)
  for (const start of [9,18,25,38,47,0]) {
    await click(`[data-at="${start}"]`)
    await page.waitForFunction(t=>{
      const v=document.querySelector('video')
      return !v.seeking && v.currentTime>t && v.currentTime<t+3 &&
        document.querySelector('[aria-current=time]')?.dataset.at===String(t)
    },start)
  }
  assert.deepEqual(errors,[])
  console.log('Autoplay, 15 captions, all six chapter seeks and error checks passed')
} finally {
  await browser.close()
  if (server.listening) server.close()
}
