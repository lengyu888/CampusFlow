# 行简 CampusFlow 宣传短片源文件

成片：`../行简CampusFlow_宣传短片_2026-12-17.mp4`（竖屏 1080×1920，30fps，26 秒，H.264 + AAC 立体声）。
封面：`../宣传短片封面.jpg`。

## 内容

| 时间 | 场景 | 画面 |
| --- | --- | --- |
| 0:00–0:03 | 开场 | 「课表、作业、复习 / 时间怎么排？」，校园地图插画与定位针落下 |
| 0:03–0:06.5 | 今日 | 「下节课一眼看到」，弹出下一节课卡片 |
| 0:06.5–0:10.5 | AI 助手 | 「复习时间帮你排」，弹出提问气泡、输入中提示和两段复习安排 |
| 0:10.5–0:14 | 计划 | 「一周日程全看清」，弹出周视图，勾选一条待办 |
| 0:14–0:17.5 | 校园 | 「校园导航随手查」，弹出校园导航与服务卡片 |
| 0:17.5–0:21 | 跨端 | 「数据多端同步」，电脑与手机同屏，标出鸿蒙、安卓、Windows |
| 0:21–0:26 | 结尾 | 应用图标、「行简 CampusFlow 1.0」、标语「你的跨端 AI 校园助手」、三台手机扇形展示 |

## 素材来源

- 手机与电脑画面：`docs/screenshots/` 中的真实应用截图（演示账号「小满」）。弹出卡片按截图坐标直接裁切，未改动界面内容。
- 插画：App 自带的 `arkui-x-client/entry/src/main/resources/base/media/xj_*.png`。
- 图标：与 App、桌面端一致的行简品牌标志（`promo.html` 内联 SVG）。
- 字体：思源黑体（Source Han Sans SC），需本机已安装；缺失时回退到苹方。
- 音乐与音效：`make_audio.py` 用 numpy/scipy 现场合成，不含任何外部音频素材。
- 画面风格参考了一段校园 App 宣传短片的节奏和版式（大标题 + 倾斜手机 + 卡片弹出 + 斜向条纹转场），没有使用其中的任何画面、文字或音乐。

## 重新生成

需要 Node（含 `puppeteer-core`）、Google Chrome、Python 3（numpy、scipy）和 ffmpeg。

```bash
cd 演示视频/宣传短片
PUPPETEER_CORE=/path/to/puppeteer-core/lib/esm/puppeteer/puppeteer-core.js node render.mjs frames /tmp/cf-promo/frames
python3 make_audio.py /tmp/cf-promo/audio.wav
ffmpeg -y -framerate 30 -i /tmp/cf-promo/frames/frame_%05d.jpg -i /tmp/cf-promo/audio.wav \
  -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -profile:v high \
  -c:a aac -b:a 192k -shortest -movflags +faststart ../行简CampusFlow_宣传短片_2026-12-17.mp4
```

- 预览：用浏览器直接打开 `promo.html` 会循环播放；加 `?t=12.5` 停在指定秒数。部分浏览器限制本地文件读取图片，可用 `python3 -m http.server` 从仓库根目录打开。
- 审片：`node render.mjs stills <目录> 1.5 8.0 20.3` 只导出指定秒数的静帧。
- 改动场景时间时，`promo.html` 的 `T` / `SCENE_LEAD` 与 `make_audio.py` 的 `SCENES` / `SCENE_LEAD` 要一起改，音效才能对上画面。
