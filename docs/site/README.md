# 行简产品官网

在本目录用 Node.js 22 或 24 构建。`npm test` 需要本机安装 Google Chrome，会在回环地址的临时端口启动支持视频分段请求的预览服务，并在测试后自动关闭。

```powershell
npm ci --ignore-scripts
$env:CF_VIDEO = Join-Path $env:TEMP 'CampusFlow_60s_HD.mp4'
curl.exe -fL https://github.com/lengyu888/CampusFlow/releases/download/v3.2.0/CampusFlow_60s_HD.mp4 -o $env:CF_VIDEO
npm run build
npm test
```

- `pages.mjs` 生成首页、下载中心、文档和发行记录。`../demo/index.html` 是首页与独立演示页共用的播放器模板。
- `site.js` 管理播放器、主题、移动导航与可点击演示。`motion.js` 只增强首页动画。字体和 GSAP 由锁定依赖随站点发布。
- `shots/` 是三端演示实录中的静帧。首页另用 `../screenshots/` 下的两张「今日」示例。地图上的高亮路径对应当前实录画面，换图时需要一起核对。
- `build.mjs` 从 README 插画生成晨间和傍晚场景，校验发行原片 SHA-256 后写入 `_site/`。不要提交构建目录、MP4、依赖或临时截图。
- 更新原片时，同步修改工作流的下载地址、构建校验值、播放器链接和字幕、章节、测试中的时长与字节数。只更新发行附件不会触发 Pages 构建。
- 主分支相关路径变动后，`.github/workflows/demo-pages.yml` 先在 Chrome 中验证，再发布 `_site/`。可设置 `SITE_URL` 为带结尾斜杠的线上地址，执行 `npm test` 复测公开页面。
