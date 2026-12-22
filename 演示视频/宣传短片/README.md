# 行简 CampusFlow 宣传短片源文件

成片：`../行简CampusFlow_宣传短片_2026-12-22.mp4`（竖屏 1080×1920，60fps，52 秒，H.264 + AAC 立体声）。
封面：`../宣传短片封面.jpg`。

## 内容

全片 120 BPM，一拍 0.5 秒，转场和动作都落在拍点上。一部立体手机贯穿始终，转身时在背面换屏。

| 时间 | 场景 | 画面 | 进入方式 |
| --- | --- | --- | --- |
| 0–4 s | 开场 | 课表、作业、复习、考试一拍一词，接「时间怎么排？」，随后全部向中心坍缩 | 重击快切 |
| 4–6 s | 品牌 | 图标三条竖线依次长出，图标变成手机背面 | 闪白 |
| 6–10 s | 今日 | 「下节课在哪上」，弹出下一节课卡片，点加号 | 手机转身 + 圆形展开 |
| 10–14 s | 记待办 | 「一句话记待办」，逐字输入 → 识别时间 → 点应用 → 时间已填好 | 从点按处展开 |
| 14–18 s | AI 助手 | 「复习时间帮你排」，提问 → 输入中 → 两段复习安排 | 斜条纹 + 转一圈 |
| 18–22 s | 计划 | 「一周日程全看清」，周视图，推近勾选两条待办 | 横向推移 |
| 22–26 s | 专注 | 「专心做完」，计时圆环延时，配乐只留心跳和时钟声 | 纵向翻转 |
| 26–29 s | 倒数日 | 「考试还有几天」，置顶考试和四条日子 | 镜头穿过计时圆环 |
| 29–32 s | 回看 | 「回看一目了然」，三块统计和已完成事项 | 反向条纹 |
| 32–36 s | 校园 | 「校园生活随手查」，导航、实时服务，定位针落在地图上 | 纵向推移 |
| 36–40 s | 配色 | 「两套配色随心换」，同一页面被斜刀口划成清透蓝和纸页绿 | 斜条纹 + 转一圈 |
| 40–44 s | 跨端 | 「换个设备接着看」，电脑开盖，标出鸿蒙、安卓、iOS、Windows | 圆形展开 |
| 44–46 s | 快切 | 八个功能，每个 0.25 秒 | 硬切 |
| 46–52 s | 结尾 | 图标、名称、标语、五台手机扇形展开并停留 | 重击闪白 |

## 素材来源

- 鸿蒙端画面：`docs/screenshots/phone-*.jpg`（今日、助手、计划、校园）。
- iOS 端画面：iOS 客户端在模拟器里连接临时演示库的截图（一句话记待办、专注、倒数日、回看、配色）。这些功能在鸿蒙 / 安卓端也有对应页面，版式略有不同；iOS 客户端代码在 `feat/minimal-ui-study-toolkit` 分支。
- 电脑画面：`docs/screenshots/desktop-today.png`。
- 处理方式：`prep_assets.py` 只统一尺寸并清掉系统状态栏，状态栏由动画页面统一绘制，时间为示意。弹出卡片按截图坐标直接裁切。逐字输入、AI 逐段出现、勾选动作是在真实截图上做的动画演示。
- 专注圆环：真实运行计时器时连续截取的 40 帧。
- 插画与图标：App 自带的 `xj_*.png` 和行简品牌标志。
- 字体：思源黑体（Source Han Sans SC），需本机已安装；缺失时回退到苹方。
- 音乐与音效：`make_audio.py` 现场合成，不含外部音频素材。
- 风格参考了一段校园 App 宣传短片的节奏和版式，没有使用其中的画面、文字或音乐。

## 重新生成

需要 Node（含 `puppeteer-core`）、Google Chrome、Python 3（numpy、scipy、Pillow）和 ffmpeg。

```bash
cd 演示视频/宣传短片
export PUPPETEER_CORE=/path/to/puppeteer-core/lib/esm/puppeteer/puppeteer-core.js
node render.mjs frames /tmp/promo/frames 6
python3 make_audio.py /tmp/promo/audio.wav
ffmpeg -y -framerate 60 -i /tmp/promo/frames/frame_%05d.jpg -i /tmp/promo/audio.wav \
  -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:v libx264 -preset slow -crf 22 -profile:v high -c:a aac -b:a 320k \
  -movflags +faststart ../行简CampusFlow_宣传短片_2026-12-22.mp4
```

- 预览：用浏览器打开 `promo.html` 会循环播放；加 `?t=12.5` 停在指定秒数。部分浏览器限制本地文件读取图片，可在仓库根目录运行 `python3 -m http.server` 后打开。
- 审片：`node render.mjs stills <目录> 1.5 8.0` 导出静帧；`node render.mjs sheet <目录> 13.7 14.7 0.05` 按步长导出一段运动过程。
- 只改了某一段：`node render.mjs frames <目录> 6 18 22` 只重渲染第 18–22 秒。
- 动态模糊：`promo.html` 的 `BLUR` 列出快速运动区间，渲染时每帧采样 14 次，由 `blend.py` 求平均。
- 换成鸿蒙端截图：把同尺寸（1320×2856）图片放进 `assets/`，改 `promo.html` 的 `IMG`、弹卡坐标和 `TAGS` 标识。
- 改场景时间时，`promo.html` 的 `T` 与 `make_audio.py` 中对应的秒数要一起改，声音才能对上画面。
