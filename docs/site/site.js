const $ = selector => document.querySelector(selector)
const root = document.documentElement
const reduced = matchMedia('(prefers-reduced-motion: reduce)')
const systemDark = matchMedia('(prefers-color-scheme: dark)')
const theme = $('#theme')
const menu = $('#menu')
const toggle = $('#toggle')
root.classList.add('js')
theme.hidden = toggle.hidden = false

function reflectTheme() {
  const dark = root.dataset.theme ? root.dataset.theme === 'dark' : systemDark.matches
  theme.classList.toggle('dark', dark)
  theme.title = dark ? '切换到浅色模式' : '切换到深色模式'
  theme.setAttribute('aria-label', theme.title)
}
reflectTheme()
systemDark.addEventListener('change', reflectTheme)
theme.onclick = () => {
  root.dataset.theme = theme.classList.contains('dark') ? 'light' : 'dark'
  try { localStorage.setItem('cf-theme', root.dataset.theme) } catch { /* private mode */ }
  reflectTheme()
}

function openMenu(open) {
  menu.classList.toggle('open', open)
  toggle.setAttribute('aria-expanded', String(open))
  toggle.setAttribute('aria-label', open ? '关闭菜单' : '展开菜单')
  if (open) menu.querySelector('a').focus()
}
toggle.onclick = () => openMenu(!menu.classList.contains('open'))
document.addEventListener('click', event => {
  if (!toggle.contains(event.target)) openMenu(false)
})
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.classList.contains('open')) {
    openMenu(false)
    toggle.focus()
  }
})
document.addEventListener('focusin', event => {
  if (!event.target.closest('.mast')) openMenu(false)
})

const progress = $('.progress')
const docLinks = [...document.querySelectorAll('.guide nav a')]
function scrollState() {
  const range = root.scrollHeight - innerHeight
  progress.style.transform = `scaleX(${range > 0 ? Math.min(1, Math.max(0,scrollY/range)) : 0})`
  const last = docLinks.filter(a => $(a.hash).getBoundingClientRect().top < 145).pop()
  for (const a of docLinks) {
    if (a === last) a.setAttribute('aria-current','location')
    else a.removeAttribute('aria-current')
  }
}
addEventListener('scroll', scrollState, {passive:true})
addEventListener('resize', scrollState)
scrollState()

if ($('#copy')) {
  $('#copy').onclick = async () => {
    const status = $('.manual [role=status]')
    try {
      await navigator.clipboard.writeText($('.server code').textContent)
      status.textContent = '已复制演示服务地址'
    } catch {
      status.textContent = '浏览器未允许复制，请选中上方地址手动复制。'
    }
  }
}

function player(video) {
  const list = $('.scene-list nav')
  const chapters = [...list.querySelectorAll('button')]
  const cover = $('.cover-play')
  function highlight() {
    const active = chapters.filter(b => Number(b.dataset.at) <= video.currentTime).pop()
    for (const button of chapters) {
      if (button === active) button.setAttribute('aria-current', 'time')
      else button.removeAttribute('aria-current')
    }
  }
  function play() {
    video.play().catch(() => { cover.hidden = true }) // Native controls are still available.
  }
  cover.hidden = false
  cover.onclick = play
  video.addEventListener('play', () => { cover.hidden = true })
  video.addEventListener('ended', () => { cover.hidden = false })
  for (const button of chapters) {
    button.onclick = () => {
      video.currentTime = Number(button.dataset.at)
      play()
      if (video.getBoundingClientRect().top < $('.mast').offsetHeight) video.scrollIntoView({block:'center'})
    }
  }
  list.hidden = false
  highlight()
  video.addEventListener('timeupdate',highlight)
  function showError() {
    $('.scene-list [role=status]').hidden = false
    list.hidden = cover.hidden = true
  }
  video.querySelector('source').addEventListener('error',showError)
  video.addEventListener('error',showError)
  // Chrome can report NETWORK_NO_SOURCE while it is still selecting a source.
  video.addEventListener('loadedmetadata', () => {
    $('.scene-list [role=status]').hidden = true
    list.hidden = false
  })
  if (video.error) showError()
  if ($('.standalone') && !reduced.matches && !navigator.connection?.saveData) play()
  if ($('.home')) {
    $('.watch').addEventListener('click', event => {
      if (!event.ctrlKey && !event.metaKey && !event.shiftKey) play()
    })
    new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting && !video.paused && !document.pictureInPictureElement) video.pause()
    }).observe(video)
  }
}
if ($('video')) player($('video'))

// The story can always be operated directly, including without scroll animation.
function screen(section, index) {
  section.querySelectorAll('.sequence img').forEach((image, i) => {
    image.style.opacity = i === index ? 1 : 0
    image.setAttribute('aria-hidden', String(i !== index))
  })
}
let confirmation
function showStep(index) {
  const assistant = $('#assistant')
  clearTimeout(confirmation)
  assistant.dataset.step = index
  assistant.querySelectorAll('.step').forEach((button, i) => button.setAttribute('aria-pressed', String(i===index)))
  screen(assistant,index)
  if (index === 2) {
    if (reduced.matches) screen(assistant,3)
    else confirmation = setTimeout(() => screen(assistant,3),1200)
  }
}
function route(open) {
  const section = $('#route')
  section.classList.toggle('routed',open)
  screen(section,open ? 1 : 0)
  $('#navigate span').textContent = open ? '返回对话' : '查看路线'
}

function displayFocus(fraction) {
  const seconds = Math.ceil(1500 * (1 - fraction))
  const clock = $('#count')
  clock.classList.toggle('done', seconds === 0)
  clock.textContent = seconds ? [Math.floor(seconds/60),seconds%60].map(n=>String(n).padStart(2,'0')).join(':') : '✓ 已完成'
  $('.elapsed').style.strokeDashoffset = 100 - fraction * 100
}
let replayFrame
let manualFocus = false
function replay() {
  cancelAnimationFrame(replayFrame)
  manualFocus = true
  const started = performance.now()
  const button = $('#replay')
  function frame(now) {
    const fraction = reduced.matches ? 1 : Math.min(1, Math.max(0, (now-started)/3600))
    displayFocus(fraction)
    if (fraction < 1) replayFrame = requestAnimationFrame(frame)
    else button.lastChild.textContent = ' 重新演示专注'
  }
  button.lastChild.textContent = ' 重新开始演示'
  replayFrame = requestAnimationFrame(frame)
}
if ($('.home')) {
  document.querySelectorAll('.step').forEach((button,i)=>{button.onclick = () => showStep(i)})
  showStep(0)
  route(false)
  $('#navigate').onclick = () => route(!$('#route').classList.contains('routed'))
  $('#replay').onclick = replay
}
