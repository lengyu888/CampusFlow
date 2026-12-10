# 行简（CampusFlow）iOS 原生客户端

SwiftUI 实现的 iOS 客户端，复现 `arkui-x-client`（鸿蒙 ArkTS）的主要流程，连接同一个 `agent-service` FastAPI 后端，账号、课表、待办、计划和会话数据互通。

## 环境

- macOS + Xcode 16 或更高版本（工程使用文件夹同步分组，objectVersion 77）
- iOS 18.0+（模拟器或真机）
- 已按仓库根目录 README 启动 `agent-service`

## 运行

```bash
cd agent-service && .venv/bin/python -m uvicorn campusflow_agent.main:app --host 0.0.0.0 --port 8000
```

用 Xcode 打开 `ios-client/CampusFlow.xcodeproj`，选择 iPhone 模拟器后运行；也可以用命令行构建：

```bash
xcodebuild -project ios-client/CampusFlow.xcodeproj -scheme CampusFlow -destination 'platform=iOS Simulator,name=iPhone 17' CODE_SIGN_IDENTITY=- CODE_SIGN_STYLE=Manual build
```

命令行构建需保留临时签名（`CODE_SIGN_IDENTITY=-`）；若使用 `CODE_SIGNING_ALLOWED=NO`，应用没有钥匙串权限，「保持登录」会静默失效。

登录页「服务地址」：模拟器填 `http://127.0.0.1:8000`；真机填写电脑的局域网 IP。

## 与鸿蒙端的对应关系

| 鸿蒙端（ArkTS） | iOS 端（SwiftUI） | 说明 |
| --- | --- | --- |
| `LoginPage.ets` + `SessionCoordinator` | `LoginView` + `AppModel.restore()` | 登录/注册、匿名连接检查；保持登录使用 Keychain（鸿蒙端为 Asset 安全存储），冷启动由原服务重新验证 |
| `OnboardingPage.ets` | `OnboardingView` | 学校/校区/学期 → 校园地点（内置杭电下沙数据包）→ 手动录课（支持按周重复） |
| `HomePage.ets` | `TodayView` | 接下来、今日日程（课程 + 定时待办）、逾期、待安排、目标进展、空档提示、天气 |
| `AgentPage.ets` + `AgentRun` | `AssistantView` | 模型选择、agent-runs 轮询、工具进度、计划提案确认/取消、历史会话（搜索/改名/删除）、Markdown |
| `PlanCenterPage.ets` + `TimetablePage.ets` | `PlanView` | 待办分组、带回执的完成/恢复、目标计划与里程碑、按周课表增删改（带版本核对） |
| `CampusPage` / `CampusServicesPage` / `SkillsPage` | `CampusView` + `CampusServicesViews` | 校园地点搜索与分类、通知、HDUHelp 令牌连接与校园档案、空闲教室与教室占用、寝室电费、图书馆与校园卡、官方 Skills 安装（逐项权限）/启停/卸载 |
| `ProfilePage.ets` | `ProfileView` | 资料、DeepSeek Key、清透蓝/纸页绿主题、减少动态效果、连接检查、退出 |
| `FocusPage.ets` | `FocusView` | 关联待办的专注计时（暂停/继续），结束时按区间提交专注记录 |
| `ReviewPage.ets` | `ReviewView` | 日/周回看 |

所有业务日期按 `Asia/Shanghai`（UTC+8）解释，与后端 `fixed_utc_plus_08` 策略一致。

## 尚未覆盖

- 百度地图 ArkWeb 路线页（需要百度 AK）：iOS 端改为通过助手查询路线
- 课表图片识别、HDUHelp 订阅链接导入、OAuth2 授权流程
- 本机离线历史缓存、系统提醒、语音输入
- 专注的跨设备接续与未知间隔上报
