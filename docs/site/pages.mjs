const repo = 'https://github.com/lengyu888/CampusFlow'
const videoRelease = repo + '/releases/download/v3.2.0'
const windowsVersion = '3.2.3'
const zip = `${repo}/releases/download/v${windowsVersion}/CampusFlow-Windows-x64-V${windowsVersion}.zip`
const mobile = repo + '/blob/main/arkui-x-client/README.md'
const desktop = repo + '/blob/main/desktop-client/README.md'
const web = 'http://121.196.109.225:8000'
const paths = {
  arrow: 'M4 12h16m-7-7 7 7-7 7',
  out: 'M5 19 19 5M6 5h13v13',
  down: 'M12 3v13m-5-5 5 5 5-5M4 16v4h16v-4',
  play: 'M7 3.8v16.4L20 12Z',
  moon: 'M20.8 14.2A9 9 0 0 1 9.8 3.2a9 9 0 1 0 11 11Z',
  sun: 'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0',
  menu: 'M3 8h18M3 16h18',
  close: 'M5 5l14 14M19 5 5 19',
  github: 'M12 .7a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2.22c-3.21.7-3.89-1.36-3.89-1.36-.53-1.34-1.29-1.69-1.29-1.69-1.05-.72.08-.7.08-.7 1.17.08 1.78 1.2 1.78 1.2 1.04 1.78 2.72 1.27 3.38.97.1-.75.4-1.27.74-1.56-2.56-.29-5.25-1.28-5.25-5.69 0-1.26.45-2.29 1.19-3.1-.12-.29-.52-1.47.11-3.06 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.16-1.18 3.16-1.18.64 1.59.24 2.77.12 3.06.74.81 1.19 1.84 1.19 3.1 0 4.42-2.7 5.4-5.27 5.69.42.36.78 1.06.78 2.14v3.22c0 .31.21.67.79.56A11.5 11.5 0 0 0 12 .7Z',
  windows:'M2 5l8-1v7H2zm10-1.3L22 2v9H12zM2 13h8v7l-8-1zm10 0h10v9l-10-1.7z',
  handset:'M7 2h10q2 0 2 2v16q0 2-2 2H7q-2 0-2-2V4q0-2 2-2ZM11 5h2m-3 14h4',
  globe:'M22 12a10 10 0 1 0-20 0 10 10 0 0 0 20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20',
  check:'M4 12l5 5L20 6',
  plus:'M4 12h16M12 4v16',
  pin:'M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 0 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  copy:'M9 9h12v12H9zM15 6V3H3v12h3',
}
const icon = name => `<svg aria-hidden="true" class="icon ${name}" viewBox="0 0 24 24"><path d="${paths[name]}"/></svg>`

export function layout({path, title, body, player, logo}) {
  const base = path ? '../' : './'
  const link = (url, text) => `<a href="${base}${url}/"${url === path ? ' aria-current="page"' : ''}>${text}</a>`
  const brand = `<a class="brand" href="${base}" aria-label="行简 CampusFlow 首页">${logo.replace('<svg ', '<svg aria-hidden="true" ')}行简 <span>CampusFlow</span></a>`
  const nav = `<a href="${base}#assistant">产品</a>${link('demo','演示视频')}${link('download','下载中心')}${link('docs','使用文档')}${link('changelog','更新日志')}`
  const movieLink = path ? `<a href="${base}">返回首页</a>` : `<a href="demo/">独立播放 ${icon('out')}</a>`
  return `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>行简 CampusFlow · ${title}</title>
  <meta name="description" content="用行简 CampusFlow 在鸿蒙手机、Windows 和 Web 之间同步课表与待办。请 AI 安排复习、记录专注、查看校园步行路线。">
  <link rel="canonical" href="https://lengyu888.github.io/CampusFlow/${path ? path+'/' : ''}">
  <link rel="icon" href="${base}assets/mark.svg">
  <script>try{const theme=localStorage.getItem('cf-theme');if(theme==='dark'||theme==='light')document.documentElement.dataset.theme=theme}catch{}</script>
  <link rel="stylesheet" href="${base}assets/site.css">
  <script defer src="${base}assets/site.js"></script>
  ${path ? '' : ['gsap.min','ScrollTrigger.min','motion'].map(file=>`<script defer src="./assets/${file}.js"></script>`).join('\n  ')}
</head>
<body id="top" class="${path || 'home'}">
<a class="skip" href="#main">跳至正文</a>
<header class="mast">
  <div class="wrap bar">
    ${brand}
    <nav id="menu" aria-label="主导航">${nav}</nav>
    <div class="actions">
      <a href="${repo}" class="github-link" aria-label="GitHub 项目仓库">${icon('github')}<span>GitHub</span></a>
      <button id="theme" class="round" aria-label="切换外观" hidden>${icon('moon')}${icon('sun')}</button>
      <button id="toggle" class="round" aria-expanded="false" aria-label="展开菜单" aria-controls="menu" hidden>${icon('menu')}${icon('close')}</button>
    </div>
  </div>
  <div class="progress"></div>
</header>
<main id="main">
${body.replace('{{player}}',player)}
</main>
<footer>
  ${path ? '' : `<div class="sunset">
    <h2>行简，陪你走好校园里的每一步。</h2>
    <img src="assets/dusk.svg" alt="" width="1440" height="408" loading="lazy">
  </div>`}
  <div class="wrap foot">
    ${brand}
    <nav aria-label="页脚">${nav}<a href="${repo}">GitHub ${icon('out')}</a></nav>
    <a class="round up" href="#top" aria-label="返回顶部">${icon('arrow')}</a>
  </div>
</footer>
</body>
</html>`.replaceAll('{{base}}',base).replaceAll('{{heading}}',path ? 'h1' : 'h2')
    .replace('{{preload}}',path ? 'metadata' : 'none').replace('{{play}}',icon('play'))
    .replace('{{movieLink}}',movieLink).replace('{{release}}',videoRelease)
}

const shot = (name, alt) => `<img loading="lazy" src="assets/${name}.jpg" alt="${alt}">`
const sequence = (list, overlay='') => `<div class="phone sequence">${list.map(([id, alt])=>shot(id,alt)).join('')}${overlay}</div>`
const step = (heading, detail, i) => `<button class="step" aria-pressed="${i===0}">
  <span>0${i+1}</span><strong>${heading}</strong><small>${detail}</small></button>`

export function home() {
  return `
  <section class="hero">
    <img class="morning" alt="" src="assets/dawn.svg" fetchpriority="high">
    <div class="wrap stage">
      <div class="intro">
        <a class="release" href="changelog/"><i></i> Windows V${windowsVersion} 已发布 ${icon('arrow')}</a>
        <h1><span>让校园生活，</span><span>从容有序。<svg viewBox="0 0 340 28" aria-hidden="true"><path d="M4 23Q119 -5 334 13Q134 11 25 27Z"/></svg></span></h1>
        <p>行简 CampusFlow，你的跨端 AI 校园助手。<br>从下一节课到下一段专注，让安排一目了然。</p>
        <div class="ctas"><a class="btn primary" href="#start">立即体验 ${icon('arrow')}</a>
          <a class="btn watch" href="#film">${icon('play')} 观看 60 秒演示</a>
        </div>
      </div>
      <div class="devices">
        <div class="laptop"><div><img src="assets/today.png" width="1418" height="858" fetchpriority="high" alt="Windows 今日工作台显示课表、学习建议和待办"></div></div>
        <div class="phone foreground"><img src="assets/today.jpg" width="1320" height="2856" alt="鸿蒙手机今日页显示下一节计算机网络课"></div>
      </div>
    </div>
  </section>
  <section id="film" class="movie">{{player}}</section>
  <section class="assistant wrap chapter" id="assistant">
    <div class="chapter-copy">
      <h2>说出想法，<br>剩下的交给行简。</h2>
      <p class="lead">“今天能找 25 分钟复习操作系统吗？”</p>
      <div class="steps">
        ${step('对照课表找空档','助手核对已有课程和待办，列出本次参考的工具与来源。',0)}
        ${step('先看看安排','建议今晚 19:00 到 19:25 去图书馆自习区。时间不合适，还可以调整。',1)}
        ${step('由你确认，再写进计划','确认后，复习任务出现在当天的日程里。',2)}
      </div>
    </div>
    <div class="frame">
      ${sequence([['reply','助手核对课表和已有待办'],['proposal','复习操作系统的待办提案'],['confirm','助手确认已创建任务'],['agenda','计划页显示 19 点的待办']])}
      <div class="callout sources"><b>工具与来源</b><span>${icon('check')} 已核对课表</span><span>${icon('check')} 已核对待办</span></div>
      <div class="callout saved">${icon('check')} 已添加到日程</div>
      <div class="callout result"><b>复习操作系统</b><span>19:00 – 19:25</span><span>${icon('pin')} 图书馆自习区</span></div>
    </div>
  </section>
  <section class="study">
    <div class="wrap chapter">
      <div class="dial">
        <svg viewBox="0 0 300 300" aria-hidden="true">
          <circle cx="150" cy="150" r="135" class="ticks"/>
          <circle cx="150" cy="150" r="119" class="track"/>
          <circle cx="150" cy="150" r="119" pathLength="100" class="elapsed"/>
        </svg>
        <div><span id="count">25:00</span><strong>复习操作系统</strong></div>
      </div>
      <div class="chapter-copy"><h2>把计划，<br>变成完成。</h2>
        <p class="lead">从待办直接开始专注。结束时，决定要不要标记完成，再去回顾里看看时间花在了哪里。</p>
        <button class="btn primary" id="replay">${icon('play')} 演示 25 分钟专注</button>
        <p class="hint">加速演示，不会创建真实记录。</p>
      </div>
    </div>
  </section>
  <section class="route wrap chapter" id="route">
    <div class="chapter-copy">
      <h2>从一句话，<br>到一条路。</h2>
      <p class="lead">“帮我导航，从校医院到南大门。”</p>
      <div class="distance"><strong>724 <small>米</small></strong><strong>约 11 <small>分钟</small></strong></div>
      <button class="btn" id="navigate">${icon('pin')} <span>查看路线</span></button>
      <p class="hint">杭州电子科技大学下沙校区 · 百度地图步行实录<br>校门开放和通行情况以现场为准。</p>
    </div>
    <div class="frame">
      ${sequence([['chat','助手生成校医院至南大门的步行路线'],['route','百度地图，校医院至南大门的步行路线与分段指引']],
        `<svg class="trail" viewBox="0 0 440 952" preserveAspectRatio="none" aria-hidden="true">
          <path d="M240 412L248 426L240 431H225V485L227 506L224 549L213 550V565Q200 563 191 577L212 599" pathLength="100"/>
          <circle cx="212" cy="599" r="10"/>
        </svg>`)}
      <svg class="itinerary" viewBox="0 0 340 110" aria-hidden="true">
        <path pathLength="100" d="M16 62C72 -47 97 125 166 61S234 -5 321 57"/>
        <circle cx="16" cy="62" r="6"/><circle cx="321" cy="57" r="6"/>
        <text x="0" y="94">校医院</text><text x="340" y="94" text-anchor="end">南大门</text>
      </svg>
    </div>
  </section>
  <section class="sync">
    <div class="wrap">
      <h2>换个设备，继续刚才的事。</h2>
      <p class="lead">同一个账号，连接同一服务。手机标记完成，电脑回顾专注时长，网页刷新查看进度。</p>
      <div class="trio">
        <div class="monitor">${shot('review','Windows 回顾中已同步 25 分 40 秒的专注记录')}</div>
        <div class="phone">${shot('completed','手机端已完成复习任务')}</div>
        <div class="browser">${shot('before','Web 计划进度 95%')}${shot('after','刷新后 Web 计划进度 100%')}</div>
        <svg viewBox="0 0 1000 450" aria-hidden="true"><path d="M152 337 Q267 370 365 211 T771 305"/></svg>
      </div>
      <div class="metrics"><span>HarmonyOS<b>待办已完成</b></span><span>Windows<b>25 分 40 秒</b></span><span>Web<b id="percent">100%</b></span></div>
    </div>
  </section>
  ${features()}
  <section id="start" class="wrap platform"><h2>下一段校园生活，从这里开始。</h2>
    ${platforms()}<a class="text-link" href="download/">下载中心与安装说明 ${icon('arrow')}</a>
  </section>`
}

function features() {
  const bars = (name, values) => `<div class="${name}" aria-hidden="true">${values.map((v,i)=>`<i style="--h:${v}%;--i:${i}"></i>`).join('')}</div>`
  const feature = (title, txt, art) => `<details><summary><span>${title}${icon('plus')}</span>${art}</summary><p>${txt}</p></details>`
  return `<section class="wrap abilities">
    <h2>还有这些校园日常。</h2>
    <div class="tiles">
      ${feature('智能课表','导入课表订阅或手动录入课程，在「今日」查看下一节课的时间和地点。',`<div class="calendar"><span>周一<br>14</span><span>周二<br>15</span><span>周三<br>16</span><span>周四<br>17</span><span>周五<br>18</span></div>`)}
      ${feature('考试倒数日','连接 HDUHelp，在倒数日查看考试时间、考场和座位。同一天的考试按时间排列。','<div class="exam">距期末考试 <b>12</b> 天</div>')}
      ${feature('语音输入','在助手里说出问题，识别后还能编辑再发送。需要系统或浏览器支持和麦克风授权。',bars('wave',[9,16,32,20,26,56,75,42,16,24,18,44,77,92,69,33,24,52,25,12,6]))}
      ${feature('工具与来源','在助手回复下方展开工具记录，核对查了哪些资料，再决定是否采用建议。',`<div class="tools"><span>${icon('check')} 读取课表</span><span>${icon('check')} 核对待办</span></div>`)}
      ${feature('校园服务','查询空闲教室、寝室电费或办事指南。部分服务需要校园授权，当前主要覆盖杭电下沙校区。',`<div class="places">${icon('pin')} 空闲教室　·　寝室电费　·　校园指南</div>`)}
      ${feature('学习回顾','按日或按周回看完成的任务和专注时间，写下复习心得。回顾笔记保存在当前设备。',bars('chart',[35,62,34,87,52,71,46]))}
    </div></section>`
}

function platforms() {
  const item = (id, name, info, action, href, extra) => `<article>${icon(id)}<h3>${name}</h3><p>${info}</p>
    <a class="btn ${id==='windows' ? 'primary' : ''}" href="${href}">${action} ${icon(id==='windows'?'down':'out')}</a>
    <small>${extra}</small></article>`
  return `<div class="platforms">
    ${item('handset','HarmonyOS','随手查看日程，随时问助手。','查看构建指南',mobile,'DevEco Studio · ArkUI-X SDK<br>目前仅提供源码构建')}
    ${item('windows','Windows','用完整工作台安排一周。','下载 V'+windowsVersion,zip,'Windows x64 · 便携版 ZIP · 158.5 MB<br>未签名，解压后运行 CampusFlow.exe')}
    ${item('globe','Web','浏览器打开工作台即可体验。','体验网页版',web,'HTTP 明文演示站<br>仅使用独立测试密码和示例数据')}
  </div>`
}

export function download() {
  return `<section class="wrap platform sub">
    <h1>下载中心</h1><p class="lead">按你的设备选择使用方式。</p>${platforms()}
    <div class="manual">
      <h2>Windows 安装与升级</h2>
      <ol><li>下载 ZIP，核对 SHA-256。升级前先从系统托盘退出旧版。</li>
      <li>将完整压缩包解压至独立文件夹，打开 <code>CampusFlow.exe</code>。</li>
      <li>按 <kbd>Ctrl</kbd> + <kbd>,</kbd> 设置服务器地址，使用与手机相同的账号登录。</li></ol>
      <div class="links"><a href="${zip}.sha256">下载校验文件</a><a href="${desktop}">桌面端指南</a><a href="../changelog/">版本说明</a></div>
      <h2>先连接，再同步</h2>
      <p>手机和桌面端需要连接同一服务。请使用可信的 HTTPS 服务处理个人课表、模型密钥与校园授权。</p>
      <a href="../docs/#connect">查看连接步骤 ${icon('arrow')}</a>
    </div></section>`
}

export function guide() {
  return `<div class="wrap sub">
    <h1>使用文档</h1><p class="lead">从第一次连接到完成一次复习。</p>
    <div class="guide">
      <nav aria-label="使用文档目录">
        <a href="#connect">连接服务</a><a href="#schedule">录入课表</a><a href="#agent">请助手安排复习</a>
        <a href="#focus">开始专注</a><a href="#map">校园导航</a><a href="#sharing">三端同步</a>
      </nav>
      <div class="manual">
        <h2 id="connect">连接服务</h2>
        <p>在手机登录页填写服务地址并点「检查连接」。Windows 在「连接 → 设置服务器地址」中填写。保留端口，不要在末尾添加 <code>/api</code> 或 <code>/health</code>。</p>
        <aside>公网演示站使用 HTTP 明文传输。请仅用独立的测试密码和示例数据，勿输入个人资料、模型密钥或校园凭据。</aside>
        <div class="server"><code>${web}</code><button class="round" id="copy" aria-label="复制演示服务地址">${icon('copy')}</button></div>
        <span role="status"></span>
        <h2 id="schedule">录入课表</h2><p>注册或登录，确认学校、校区和学期。手动添加课程或导入课表订阅，核对时间和地点后保存。「今日」会显示下一节课。基础课表和待办无需模型密钥。</p>
        <h2 id="agent">请助手安排复习</h2><p>在可信服务中打开「个人设置 → 模型连接」，配置可用模型。试着问「请结合今天的课表和待办，帮我安排 25 分钟复习操作系统」。核对来源、时间和地点，确认提案后才会写入日程。</p>
        <h2 id="focus">开始专注</h2><p>在「今日」选择待办并开始专注，设置目标时长。结束后可以标记待办完成，再到日回顾或周回顾查看已同步的记录。</p>
        <h2 id="map">校园导航</h2><p>告诉助手起点和终点，点回复下的「查看路线」。也可进入「校园服务 → 校园导航」核对入口与分段指引。示例位于杭电下沙校区，地图服务需后端配置。出入口以现场通行情况为准。</p>
        <h2 id="sharing">三端同步</h2><p>在同一服务使用同一账号，课表、待办、计划、倒数日、会话和已同步的专注记录可以跨端读取。切回页面或点「刷新」查看最新状态。草稿、主题和回顾笔记留在当前设备。</p>
        <p>连接 HDUHelp 后，在「倒数日」点「同步考试」获取最新安排。手机打开「只看考试」，Web 或 Windows 选择「考试」即可筛选。校方考试只读，手动记录仍可编辑。</p>
        <div class="links"><a href="../demo/">观看演示</a><a href="../download/">下载中心</a><a href="${repo}#本地运行与开发">本地部署</a></div>
      </div>
    </div></div>`
}

export function changes() {
  return `<section class="wrap sub log">
    <h1>更新日志</h1><p class="lead">行简 Windows 发行记录</p>
    ${[
      [windowsVersion,'2026-12-24','考试安排自动加入倒数日','连接 HDUHelp 后，在倒数日核对考试时间、考场和座位。点「同步考试」更新安排，其他设备刷新即可查看。手动添加的日期仍可编辑。'],
      ['3.2.2','2026-12-22','找到自习教室，排好本周计划','按楼栋查空闲教室，助手优先展示带自习标记的地点。周计划分步读取课表与待办，生成提案前检查时间，提醒已过时提示调整。'],
      ['3.2.1','2026-12-21','查找空闲教室不再漏页','即使一整页都是通知，也能继续加载后面的教室。助手会排除楼栋信息冲突的教室，安排今天的复习时也会检查时段是否已过。'],
      ['3.2','2026-12-18','从对话直接查看路线','助手生成路线后，打开校园导航即可查看起终点和分段指引。会话工具、朗读、历史和语音输入改用小图标。'],
      ['3.1','2026-12-15','重要日期，三端共享','新增考试、截止日期、活动和假期倒数日。Web 工作台上线，可用快捷键快速查找功能。'],
      ['3.0','2026-12-05','看见一周的学习进度','计划按状态筛选，专注页显示目标进度，回顾新增七天趋势。校园办事指南支持分类、检索和查看官方来源。'],
      ['2.0','2026-11-19','行简来到 Windows','在 Windows x64 电脑上解压运行桌面客户端，连接服务并使用行简账号。'],
    ].map(([version,date,heading,detail])=>`<article><time datetime="${date}">${date}</time>
      <div><strong>V${version}</strong><h2>${heading}</h2><p>${detail}</p>
      <a href="${repo}/releases/tag/v${version.split('.').length === 2 ? version + '.0' : version}">查看发行说明 ${icon('out')}</a></div></article>`).join('')}
    <a href="../download/" class="btn primary">获取当前版本 ${icon('down')}</a>
  </section>`
}
