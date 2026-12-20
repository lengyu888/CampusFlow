# 安卓端

行简 Android 平台的宿主源码和构建入口，与根目录 `desktop-client` 同级。

## 工程关系

- `src/main/java` 包含应用入口、Activity、系统语音与平台桥接。
- `src/test/java` 和 `src/androidTest/java` 包含 Android 宿主测试。
- 业务页面、Agent 会话、本机历史、倒数日等使用 [共享 ArkTS](../arkui-x-client/entry/src/main/ets)。
- Gradle、Manifest 和资源保存在 ArkUI-X 工具要求的 [.arkui-x/android](../arkui-x-client/.arkui-x/android) 路径，Gradle 直接编译本目录的 Java 源码。

## 构建和安装

需准备 DevEco Studio / HarmonyOS SDK 6.1.1、ArkUI-X API 24、JDK 17、Android SDK Platform 33 和 Build Tools 30.0.3。详细版本与接口适配见 [Android 与 main 同步](../docs/project-documents/android-main-sync.md)。

在仓库根目录执行：

```powershell
npm --prefix arkui-x-client ci --ignore-scripts --audit=false --fund=false
npm --prefix 安卓端 run test
npm --prefix 安卓端 run check
ace check -v
npm --prefix 安卓端 run build
adb install -r arkui-x-client/.arkui-x/android/app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n com.campusflow.agent/.EntryEntryAbilityActivity
```

ACE 在共享工程中编译 ArkTS、准备依赖，再由 Gradle 生成 APK。调试包支持 Android 8.0 及以上的 ARM64、ARM32 和 x86_64 设备。

启动同版本后端后，安卓模拟器可连接 `http://10.0.2.2:8000`。也可执行 `adb reverse tcp:8000 tcp:8000` 后使用默认地址 `http://127.0.0.1:8000`。首次使用注册自己的账号，模型与地图服务通过个人设置配置。

正式发布时使用自己的发行签名。开发用 APK、SDK 和本机配置由构建环境生成。
