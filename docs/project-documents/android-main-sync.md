# Android 与 main 同步

本次基于 `main` 提交 `c402f215e4b610fda73deec09b1f71699ab42d36`，对应用户提供的 `CampusFlow-main (2).zip`。Android 通过 ArkUI-X 编译同一份 `arkui-x-client/entry/src/main`，采用 main 的页面、交互和业务逻辑。

## 源码位置

| 路径 | 内容 |
| --- | --- |
| `arkui-x-client/entry/src/main/ets` | 与鸿蒙共用的页面、会话、记忆、规划、校园导航和倒数日 |
| `安卓端/src` | Android 应用入口、语音与计时桥接、宿主测试 |
| `安卓端/package.json` | 根目录安卓端构建、检查和测试入口 |
| `arkui-x-client/.arkui-x/android` | ArkUI-X 固定位置的 Gradle、Manifest 和资源配置，直接引用根目录安卓 Java 源码 |
| `arkui-x-client/scripts/build-native.mjs` | 调用 ACE 的跨平台构建入口及 APK 结果校验 |
| `agent-service` | 两端共用的账户、模型、工具和数据服务 |

## 本次适配

- Android 宿主补齐 ArkUI-X API 24 使用的 AndroidX 依赖，使用三种运行架构 `arm64-v8a`、`armeabi-v7a` 和 `x86_64`，包名与版本沿用共享 AppScope。
- Android 的技能启停、待办状态、倒数日编辑和置顶调用 `PUT`。后端同一处理函数兼容 `PUT` 和原有 `PATCH`，沿用现有权限和局部更新语义。
- 登录页依据平台安全存储能力展示「保持登录」。Android 使用手动登录，并提供本机历史回看。
- 构建入口在 ACE 明确报告成功且输出实际 APK 后才写本机构建回执。运行库和资源由工具链生成，纳入现有忽略规则。

main 中的手机提醒删除、登录切换回顶、地图坐标算路、会话和记忆逻辑均随本次基线使用。

## 构建环境

| 工具 | 版本 |
| --- | --- |
| HarmonyOS / ArkUI-X | 6.1.1，API 24 |
| Hvigor / ArkUI-X 插件 | 6.24.2 / 4.24.2 |
| JDK / Gradle / Android Gradle Plugin | 17 / 8.4 / 7.4.1 |
| Android SDK | Platform 33、Build Tools 30.0.3、Platform Tools |
| Node 逻辑测试 | Node 24，TypeScript 由锁定依赖安装 |

使用匹配的 DevEco Studio 和 SDK，在 `arkui-x-client` 执行：

```powershell
npm ci --ignore-scripts --audit=false --fund=false
npm test
npm run check
ace check -v
npm run build:android
```

ACE 会编译共享 ArkTS、同步资源与所需官方 SDK 库，再调用 Android Gradle。调试产物为 `.arkui-x/android/app/build/outputs/apk/debug/app-debug.apk`。

```powershell
adb install -r .arkui-x/android/app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n com.campusflow.agent/.EntryEntryAbilityActivity
```

本地联调时启动同版本 `agent-service`，模拟器服务地址填 `http://10.0.2.2:8000`。也可执行 `adb reverse tcp:8000 tcp:8000` 后使用应用默认的 `http://127.0.0.1:8000`。真机使用实际可访问的后端地址，Android 最低版本为 8.0（API 26）。

## 仓库接入

根目录的 `安卓端` 与 `desktop-client` 同级，保存实际 Android Java 源码和构建入口。请克隆完整仓库，保留共享 `arkui-x-client`、隐藏的 `.arkui-x` 目录与 `agent-service`；单独下载 `安卓端` 文件夹不能构建完整应用。

在仓库根目录可执行 `npm --prefix 安卓端 run build`，完整环境准备见上文。本机修改报告按仓库规则保存在被忽略的 `修改日志/` 中。

源码包的构建需要上述开发环境。APK、模拟器、SDK、账号数据库和模型密钥按运行交付分别管理。

## 2026-12-21 验证

根目录整合后，从独立源码副本重新编译未签名 HAP 和三架构 Android APK，APK 的 v2 调试签名、对齐、包名、启动 Activity 和架构检查通过。Android JVM 单元测试 1 项通过，仪器测试 Java 编译通过。接入本次 Hvigor 编译结果后，客户端 1,448 项通过、1 项 macOS 检查跳过；工程预检通过（122 个 ArkTS/TS 文件、22 个配置文件）。后端 API 与倒数日专项 35 项及相关 Ruff 检查通过。此轮目录调整未重新执行设备操作，未执行仪器测试。

目录整合前的 Android 适配已实际生成三架构调试 APK 和未签名 HAP，APK 签名、对齐、字节码及官方 SDK 库核验通过。客户端 1,448 项、后端离线 2,119 项测试通过，14 步本地 API 联调通过。客户端 macOS plist 检查跳过，后端真实服务用例 2 项未执行。

在独立 Android 13 x86_64 模拟器上，已验证安装、冷启动、健康检查、登录、倒数日置顶与编辑、两轮文本对话及实际课表工具调用。移除后端转发并断网重开后，本机历史可读取完整四条消息。设备测试使用合成账号和模型替身。

实际构建采用匹配版本的命令行工具编译共享 ArkTS 后同步官方运行库，再执行 Gradle。真实云模型、Android 真机和在线百度路网仍需使用有效配置单独验收。
