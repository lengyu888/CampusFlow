# 行简 · CampusFlow

把课表、待办和专注记录放在一起的校园学习助手。打开「今日」看下一节课，找一段空闲时间，或让助手结合已有安排给出计划。你可以逐项核对时间和地点，再决定是否保存。

**[下载 Windows x64 · V3.1](https://github.com/lengyu888/CampusFlow/releases/download/v3.1.0/CampusFlow-Windows-x64-V3.1.zip)**　·　[发行说明与校验文件](https://github.com/lengyu888/CampusFlow/releases/tag/v3.1.0)　·　[打开网页版](http://121.196.109.225:8000)　·　[手机端构建说明](arkui-x-client/README.md)

## 连接服务

手机端和 Windows 端的 **服务地址** 请填写以下内容，保留端口，不加 `/api` 或 `/health`。

```text
http://121.196.109.225:8000
```

> [!IMPORTANT]
> 公网演示地址使用 HTTP，密码、登录令牌和业务数据会明文传输。体验时请用独立的测试密码和示例资料。使用个人课表、模型密钥或校园授权前，请切换到可信的 HTTPS 服务。

| 平台 | 如何开始 |
| --- | --- |
| **Windows x64** | 解压整个 ZIP，运行 `CampusFlow.exe`。如有旧地址，打开「连接 → 设置服务器地址」（`Ctrl+,`），替换后连接。 |
| **HarmonyOS 手机** | 打开行简，在登录页填入服务地址，点「检查连接」。从源码运行请使用 DevEco Studio 和 ArkUI-X SDK。 |
| **Web** | 打开[公网演示站](http://121.196.109.225:8000)注册或登录。当前标签页刷新后会恢复会话。使用完毕请点击「退出」。也可[在本机运行](#本地运行与开发)。 |

使用**同一服务地址和同一账号**，可在不同设备查看已保存的课表、待办、计划、倒数日、会话和已同步的专注记录。主题、未提交的草稿和回顾笔记保留在本机。更换服务器后，原账号及数据不会自动迁移。

## 手机端

| 今日 | 助手 | 计划 | 校园 |
| :---: | :---: | :---: | :---: |
| ![今日显示下一节课、地点和当天待办](docs/screenshots/phone-today.jpg) | ![助手按时间段列出复习建议](docs/screenshots/phone-assistant.jpg) | ![计划按选定日期合并展示课程与待办](docs/screenshots/phone-plan.jpg) | ![校园里的步行导航、实时服务和指南入口](docs/screenshots/phone-campus.jpg) |

### 第一次使用

1. **录入课表**　注册时先填昵称、邮箱和密码。确认学校、校区和学期，手动添加课程或导入课表订阅，核对后保存。管理课表和待办无需模型密钥。
2. **安排今天**　在「今日」点右上角的 **＋** 添加待办，也可以从「计划」选择日期、查看日程。在「今日 → 常用工具 → 倒数日」记录考试或答辩日期。
3. **请助手规划**　在「个人设置 → 模型连接」配置可用模型。试着问「今天下午下课后，帮我找 25 分钟复习计算机网络」。有工具记录时，可在回复下方查看来源。收到可执行提案后，核对并确认才会写入计划。
4. **专注和回顾**　在「今日 → 开始专注」选择待办，结束计时后再决定是否标记完成。打开「日 / 周回顾」查看完成情况与已同步时长。
5. **查校园信息**　在「校园 → 校园指南」按分类浏览或按问题检索资料，核对原文出处。空闲教室、寝室电费等服务依赖校园授权。步行导航需先确认起点和终点入口。

手机端支持助手语音输入与播报。语音识别后可编辑再发送。当前手机端不提供系统提醒。校园功能主要面向杭州电子科技大学下沙校区，资料范围和更新时间以页面来源为准。

## Windows 桌面端

用 `Ctrl+K` 查找功能。左侧切换工作区，右侧可以对照一周课程、当天待办和接下来的安排。

![Windows 清新主题，今日工作台显示本周日期、今日课程和两项待办](docs/screenshots/desktop-today.png)

<details>
<summary>查看高级主题下的课表与月历</summary>

![Windows 高级主题，按月查阅课程及选中日期的日程](docs/screenshots/desktop-timetable.png)

</details>

以上截图来自 HarmonyOS Phone 模拟器和 Windows Electron 客户端，使用同一套演示数据。助手回复为离线示例。V3.1 下载包适用于 Windows x64，手机端提供 [ArkUI-X 源码](arkui-x-client/)。

## Web 与 Windows 工作台

登录后，用侧栏或 `Ctrl+K` 进入课表、计划、倒数日、专注、回顾、助手、校园服务与能力。窄屏下点「更多」查找其余入口。浏览器语音输入需要支持语音识别的安全环境和麦克风授权。系统凭据和本机离线历史仅在 Windows 客户端提供。

公网 HTTP 网页通过 Bearer 令牌访问同源 API，登录状态保存在当前标签页的 `sessionStorage` 中。退出或登录过期后会清除令牌。若浏览器禁用存储，刷新后需重新登录。HTTPS 和本机回环地址仍使用原有 Cookie 登录流程。

在「倒数日」添加考试、截止日期、活动或假期，可置顶、编辑或删除。「今日」展示按置顶顺序排在最前的未过期记录。手机、Windows 与 Web 连到同一服务并使用同一账号时，切回页面或点击「刷新」即可读取最新记录，天数按北京时间计算。

Windows 从 V3.1 开始支持倒数日。升级时请退出旧版，将新版 ZIP 解压到独立目录，再运行其中的 `CampusFlow.exe`。自建服务需要同步更新后端和 Web 资源，并提供 `/api/v1/toolkit/countdowns` 接口。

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

[后端配置与测试](agent-service/README.md) · [桌面端使用与打包](desktop-client/README.md) · [校园指南维护](docs/project-documents/campus-guide-maintenance.md) · [地图配置](docs/project-documents/baidu-campus-map.md) · [长期记忆](docs/project-documents/long-term-memory.md) · [工程文档](docs/project-documents/README.md) · [参与贡献](CONTRIBUTING.md)
