# ![行简 CampusFlow · 你的跨端 AI 校园助手](docs/readme/campusflow.svg)

<p align="center">
  <a href="https://github.com/lengyu888/CampusFlow/releases/download/v3.2.3/CampusFlow-Windows-x64-V3.2.3.zip"><img src="docs/readme/windows.svg" width="172" alt="下载 Windows x64 V3.2.3 压缩包"></a>
  &nbsp;
  <a href="http://121.196.109.225:8000"><img src="docs/readme/web.svg" width="109" alt="体验网页版（公网 HTTP 演示）"></a>
  &nbsp;
  <a href="https://lengyu888.github.io/CampusFlow/demo/" title="在线播放鸿蒙、Windows 与 Web 三端演示"><img src="docs/readme/demo.svg" width="109" alt="在线观看 60 秒三端演示"></a>
</p>

<p align="center">
  <a href="https://lengyu888.github.io/CampusFlow/">产品官网</a> &nbsp;·&nbsp;
  <a href="arkui-x-client/README.md">手机端构建</a> &nbsp;·&nbsp;
  <a href="#连接服务">连接服务</a> &nbsp;·&nbsp;
  <a href="#本地运行与开发">本地运行</a>
</p>

<p align="center"><sub>HTTP 演示站明文传输，请用独立的测试密码。</sub></p>

## 下节课前，留 25 分钟复习

**行简 CampusFlow** 在手机、Web 和 Windows 之间同步课表与待办。你可以请 AI 根据课表找个空档，核对时间和地点后再决定是否保存。

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/today.png">
    <img src="docs/readme/focus.gif" alt="Web 工作台上，下一节课在 17 点。点击「整理软件工程笔记」旁的「专注」，填入目标 25 分钟并开始计时。">
  </picture>
</p>

在「今日待办」点 **专注**，任务名称会自动带入。计时结束后，选择是否标记完成，再到「日 / 周回顾」查看已同步的专注时长。[放大查看 Web 操作演示](docs/readme/focus.gif)（示例数据）。

## 手机端

在电脑上排好计划，出门用手机查课表、看待办。

<p align="center">
  <img src="docs/screenshots/phone-today.jpg" width="140" alt="今日，下一节课的时间、地点和当天待办">
  <img src="docs/screenshots/phone-assistant.jpg" width="140" alt="助手，按时间段列出的复习建议">
  <img src="docs/screenshots/phone-plan.jpg" width="140" alt="计划，在同一天查看课程与待办">
  <img src="docs/screenshots/phone-campus.jpg" width="140" alt="校园，步行导航、实时服务和校园指南">
</p>

### 第一次使用

1. **录入课表**　注册时填写昵称、邮箱和密码。确认学校、校区与学期，手动添加课程或导入课表订阅，核对后保存。管理课表和待办无需模型密钥。
2. **记下安排**　在「今日」点右上角的 **＋** 添加待办，或在「计划」按日期查看日程。在「今日 → 常用工具 → 倒数日」查看已同步的考试，或手动添加答辩日期。
3. **请助手规划**　在「个人设置 → 模型连接」配置可用模型。试着问「今天下午下课后，帮我找 25 分钟复习计算机网络」。有工具记录时，可在回复下方查看来源。助手提出的安排经你确认后才会写入计划。

<details>
<summary>语音、专注与校园服务</summary>

- **语音**　助手支持语音输入与播报。识别后可以编辑文字再发送。当前手机端不提供系统提醒。
- **专注**　在「今日 → 开始专注」选择待办，计时结束后可到「日 / 周回顾」查看完成情况。
- **校园**　在「校园 → 校园指南」按分类浏览或按问题检索，点击来源核对原文。空闲教室、寝室电费等服务依赖校园授权。步行导航需先确认起点和终点入口。

校园功能主要面向杭州电子科技大学下沙校区，资料范围和更新时间以页面来源为准。以上截图来自 HarmonyOS Phone 模拟器，助手回复为离线示例。

</details>

<a name="windows-桌面端"></a>

## Web 与 Windows 工作台

按 <kbd>Ctrl</kbd> + <kbd>K</kbd> 搜索功能，或从侧栏切换今日、助手、计划、课表、倒数日、专注、回顾、校园服务和能力。窄屏下点「更多」查找其余入口。

**想自己选时间？** 在「今日」展开「找一段学习时间」，选中空档后把时间带入待办草稿，核对后保存。

**考试还有几天？** 连接 HDUHelp 后，「倒数日」会显示已同步的考试。点「同步考试」获取最新安排，按时间核对同一天的多场考试、考场和座位。手机打开「只看考试」，Web 和 Windows 选择「考试」即可筛选。其他设备重新打开页面或点「刷新」即可看到变化。

校方考试只读，天数按北京时间计算。手动添加的考试、截止日期、活动或假期仍可置顶、编辑和删除。Web 与 Windows 的「今日」优先显示已置顶的未过期日期。

<details>
<summary>查看 Windows 桌面端的清新与高级主题</summary>

**清新主题**　今日课程、接下来的安排和待办。

![Windows 清新主题的今日工作台](docs/screenshots/desktop-today.png)

**高级主题**　按月翻看课表，选中一天查看日程。

![Windows 高级主题的课表与月历](docs/screenshots/desktop-timetable.png)

以上为 Windows Electron 客户端的界面示例，与手机截图使用同一套演示数据。Windows 从 V3.1 开始支持倒数日。

</details>

<details>
<summary>浏览器登录、语音和 Windows 专属功能</summary>

- **Web 登录**　公网 HTTP 网页通过 Bearer 令牌访问同源 API，登录状态保存在当前标签页的 `sessionStorage` 中。刷新当前标签页可恢复会话，退出或登录过期后会清除令牌。禁用存储时，刷新后需重新登录。HTTPS 和本机回环地址仍使用 Cookie。
- **语音**　浏览器语音输入需要支持语音识别的安全环境和麦克风授权。
- **Windows**　桌面版支持使用系统凭据保持登录，也可以在本机离线查看已缓存的会话。详见[桌面端说明](desktop-client/README.md)。

</details>

## 连接服务

手机和 Windows 客户端的 **服务地址** 请保留端口，末尾不加 `/api` 或 `/health`。

```text
http://121.196.109.225:8000
```

> [!IMPORTANT]
> 公网演示地址使用 HTTP，密码、登录令牌和业务数据会明文传输。体验时请用独立的测试密码和示例资料。使用个人课表、模型密钥或校园授权前，请切换到可信的 HTTPS 服务。

| 平台 | 如何开始 |
| --- | --- |
| Windows x64 | [V3.2.3 发行说明](https://github.com/lengyu888/CampusFlow/releases/tag/v3.2.3) · [SHA-256 校验文件](https://github.com/lengyu888/CampusFlow/releases/download/v3.2.3/CampusFlow-Windows-x64-V3.2.3.zip.sha256)。完整解压 ZIP，运行 `CampusFlow.exe`。按 `Ctrl+,` 或打开「连接 → 设置服务器地址」更换服务。升级时先退出旧版，再把新版解压到独立目录。 |
| [HarmonyOS](arkui-x-client/README.md) | 使用 DevEco Studio 和 ArkUI-X SDK 从源码构建。在手机登录页填写服务地址，点「检查连接」。 |
| [Web](http://121.196.109.225:8000) | 在演示站注册或登录，使用完毕请点「退出」。也可以[在本机运行](#本地运行与开发)。 |

使用**同一服务地址和同一账号**，手机、Web 和 Windows 可以共用课表、待办、计划、倒数日、会话和已同步的专注记录。切回倒数日页面或点击「刷新」即可读取最新记录。主题、未提交的草稿和回顾笔记保留在本机。更换服务器后，原账号和数据不会自动迁移。

## 本地运行与开发

使用上方已有服务时可以跳过本节。自行运行后端需要 Python 3.11 或更高版本。在仓库根目录打开 PowerShell，执行以下命令。

```powershell
cd agent-service
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn campusflow_agent.main:app --host 127.0.0.1 --port 8000
```

- **本机访问**　打开 [网页版](http://127.0.0.1:8000) 或 [健康检查](http://127.0.0.1:8000/health)。Phone 模拟器可用 `hdc rport tcp:8000 tcp:8000` 映射后填写 `http://127.0.0.1:8000`。
- **更新依赖**　拉取新版后，若提示缺少 `langmem` 等模块，请在 `agent-service` 目录用上面同一虚拟环境重新执行安装依赖的命令。
- **自行部署**　配置独立的 `APP_SECRET_KEY` 和 HTTPS，妥善保管数据库与加密密钥。请勿将个人凭据、订阅链接或运行数据提交到仓库。
- **升级服务**　同步更新后端和 Web 资源。倒数日需要服务端提供 `/api/v1/toolkit/countdowns` 接口。

### 开发文档

- [后端配置与测试](agent-service/README.md) · [桌面端使用与打包](desktop-client/README.md) · [ArkUI-X 手机端](arkui-x-client/README.md)
- [校园指南维护](docs/project-documents/campus-guide-maintenance.md) · [地图配置](docs/project-documents/baidu-campus-map.md) · [长期记忆](docs/project-documents/long-term-memory.md)
- [工程文档](docs/project-documents/README.md) · [参与贡献](CONTRIBUTING.md) · [跨平台构建与测试](https://github.com/lengyu888/CampusFlow/actions/workflows/compatibility.yml)
