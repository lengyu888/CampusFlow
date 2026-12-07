# 百度校园地图 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在原校园导航页显示百度交互地图与真实路网步行规划，移除旧地图图片，统一页面与 Agent 算路来源。

**Architecture:** ArkUI Web 容器加载后端同源地图页面，百度 JSAPI 4.0 负责地图与折线；后端百度服务负责真实地点解析和步行算路。保留现有校园地点 ID、课程入口和账号/页面请求隔离；新请求不降级到人工图，旧历史数据仍可读取。

**Tech Stack:** ArkUI-X/API 24、ArkWeb、百度 JSAPI 4.0、FastAPI、httpx、现有 LangChain 工具。

**Spec:** 用户已批准本聊天上一轮方案 A，并确认第一版仅手选起终点；2026-11-05 明确授权实施。AK 由用户稍后本地配置，不写入代码。

## Global Constraints

- 不创建 Git 提交或推送；在 `codex/baidu-campus-map` 任务分支工作，基线 `41a95a86c388b09555f82b6cee1971b9ee2b0f20`。
- 保留两份根目录文档修改与演示视频 6 个文件，任务前 SHA-256 清单存于系统 TEMP。
- 不读取或输出用户密钥；配置名称为 `BAIDU_MAP_BROWSER_AK`、`BAIDU_MAP_SERVER_AK`。
- 不增加定位权限或持续导航；不生成或伪装经纬度；校园坐标须由百度 POI 或显式 BD-09 配置取得。
- 网络请求须有预算、失败须可重试；隐藏页面、账号/服务切换、起终点变化后不得显示过期路线。
- 完成后创建独立本地修改日志，并更新共享累计变更说明及配置/回退文档。

## Shared Interfaces

- `CampusGeoPoint`: `{ lat: number, lng: number }`，有限数值、合法经纬度范围，百度 BD-09。
- `CampusDataPlace` 保留现有字段，新增可选 `location: CampusGeoPoint | null`、`baidu_uid: string | null`。
- `CampusRoute` 保留旧字段用于兼容：`package_id/package_version/origin/destination/total_minutes/estimated_distance_meters/path/steps/note/is_estimate/evidence`。
- 新增路线字段：`provider: "baidu" | "reference"`（旧数据默认 reference）、`coordinate_system: "bd09ll" | "image"`、`polyline: CampusGeoPoint[]`、`distance_meters: int | null`、`duration_seconds: int | null`、`queried_at: ISO datetime | null`。百度路线的旧 `path` 为空，不把经纬度塞入 x/y；旧字段分钟为百度秒数向上取整、距离为百度米数。
- `GET /api/v1/campus-data/route?origin=<place_id>&destination=<place_id>` 保留登录和校区校验，返回新版 `CampusRoute`。运行时使用共享 `CampusStore.plan_campus_route`，网络在 API/async Agent 边界放到线程池。
- `GET /api/v1/maps/baidu/config` 为公开地图渲染配置，仅含 `browser_ak`、`configured`（浏览器 AK 是否存在）、`route_configured`、`campus_query`、`city`；不包含服务端 AK、登录令牌或个人信息。响应 no-store。
- 地图页：`/static/baidu-map.html`，通过同源配置加载 JSAPI 4.0。地图资源直连百度，服务端密钥仅后端算路使用。
- H5 桥接：`window.CampusFlowMap.setState({ active, route, origin, destination })`，`window.CampusFlowMap.clear()`；在初始化完成前保留最新状态。`route` 为完整新版路线；`origin/destination` 可为 null。桥接只接收数据，不传登录令牌。
- ArkUI `RouteMap` 接口：`baseUrl: string`、`active: boolean`、`route: CampusRoute | null`、`origin: CampusDataPlace | null`、`destination: CampusDataPlace | null`；原页面无需先算路即可展示地图。
- 统一错误代码：`MAP_NOT_CONFIGURED`、`MAP_UPSTREAM_TIMEOUT`、`MAP_UPSTREAM_ERROR`、`MAP_NO_ROUTE`、`MAP_PLACE_UNRESOLVED`、`MAP_PLACE_AMBIGUOUS`。界面只显示可理解的安全文案。

## Review Focus

- POI 同名/多校区/多个候选：拒绝任取首项，支持按地点 ID 配置明确 BD-09 入口坐标。
- 百度返回错误、畸形数据、空路径或预算耗尽：不返回人工旧路线，也不泄漏 AK/请求 URL。
- 地图 SDK 未加载与地图外层隐藏：保留最新状态，拒绝陈旧回包，不在后台反复初始化。
- Agent 大段坐标和历史旧路线：只向模型提供摘要，旧历史不解析成新百度路线。
- 原有课程目的地预选、账号/服务范围与测试覆盖保持有效，构建和真实地图联调分别报告。

## Task 1: 后端地点解析和步行路线服务

**Files:** 新增 `agent-service/src/campusflow_agent/baidu_maps.py`、`agent-service/tests/test_baidu_maps.py`；修改 `config.py`、`schemas.py`、`store.py`、`campus_data.py`、`api.py` 及直接相关测试。

**Interfaces:** 实现上述共享模型、配置接口和 store 路线入口。`BaiduMapsError` 提供 `code/message/status_code`，只输出安全文案。

- [x] 先写并运行失败测试：未配置不联网；百度路线响应转换；BD-09 坐标与经纬顺序；真实路径校验；POI 歧义；错误和超时脱敏；重复查询短时复用。
- [x] 实现固定 HTTPS 百度源、5 秒单请求/15 秒整次查询默认预算（可配置），包括冷启动两个地点解析与算路；网络等待不持有数据库锁。
- [x] 使用官方 Place API v3 或受支持 v2 解析现有地点，严格限制杭州市、当前杭电校区和候选匹配；不把模糊结果自动取第一条。提供可选 `BAIDU_MAP_PLACE_OVERRIDES_JSON` 的 BD-09 坐标/UID 校准。
- [x] 启用共享 provider；页面与工具走同一入口。地点列表不再返回人工图分钟数；需要步行时间时显式算路。
- [x] 保留历史模型兼容和无配置可运行状态；加入上述公开地图配置接口，API 通过线程池调用同步提供服务。
- [x] 运行相关后端测试；报告真实结果与未验证的真实 AK 情况。不得修改工具、agent.py 或前端文件（由其他任务负责）。

## Task 2: 原生地图容器与页面生命周期

**Files:** `arkui-x-client/entry/src/main/ets/components/RouteMap.ets`、`pages/RoutePage.ets`、`model/ApiModels.ets`、必要的服务/工具辅助及相关测试；删除旧地图 JPG 和不再使用的图片几何辅助。

**Interfaces:** 使用 Shared Interfaces 中 RouteMap props 与 H5 桥接；地图 URL 由当前已校验的 baseUrl 生成。

- [x] 先为新桥接数据、真实路线校验和页面竞态写失败测试，并实际运行。
- [x] 用 ArkWeb Web 组件替代 Image/Canvas；仅受信任的本地服务页面可使用桥接，不把登录令牌传入网页。
- [x] 在原页面显示初始地图；选点、交换、重试、课程意图与上下文恢复继续有效；隐藏/切账号清理地图状态和延迟请求。
- [x] 移除旧资源、几何引用和人工示意文案，保留百度预计耗时/数据来源说明。
- [x] 运行前端相关测试并适配原有测试的真实变化；不修改 H5 和后端文件。

## Task 3: 共用 H5 地图与 Web 对话展示

**Files:** 新增 `agent-service/src/campusflow_agent/web/baidu-map.html`、`baidu-map.js`、`baidu-map.css`、必要共用模块与浏览器逻辑测试；修改 `web/app.js`、必要 CSS。

**Interfaces:** 使用公开配置接口、JSAPI 4.0 和 window.CampusFlowMap 桥接。后端已挂载 `/static`。

- [x] 先写状态暂存、坐标验证、清理及 SDK 失败/重试的失败测试。
- [x] 地图按需异步加载，拖动缩放、起终点标记、道路折线和全路线视野；默认定位当前校园，校园解析失败明确提示。
- [x] 不调用 Geolocation；不使用旧图片或 x/y 折线。超时/无 AK 提供安全错误与重试，保留百度标识和版权信息。
- [x] 更新 Web 对话路线展示使用同一地图页；老历史可显示历史文本摘要，新路线可显示百度地图。不得继续运行旧 SVG 绘制。
- [x] 运行独立 Node 测试、JS 语法检查；不修改 ArkUI 或后端 Python 文件。

## Task 4: Agent、文档、回归与回退

**Files:** `agent.py`、`tools.py`、`tool_presentation.py`、相关测试、配置示例/README、共享累计变更说明、地图接入与回退说明，以及新建本地修改日志。

- [x] 先为百度路线快捷回答、工具摘要与错误处理写失败测试；模型消息中不带完整 polyline；页面所需完整路线仍可取得。
- [x] 更新同步/异步调用边界和来源文案，兼容历史旧 schema，维护学校校区限制。
- [x] 执行前后端完整自动化测试、静态检查、`git diff --check`；运行 HarmonyOS HAP 构建，必要时模拟器/浏览器验收。
- [x] 真实百度 AK 由用户稍后配置；若仍未配置，明确将真实地图瓦片、POI 匹配与校内路线覆盖标为未验证，不编造联调成功。
- [x] 审查所有差异和原有 8 个文件哈希，记录基线并提供只作用于本次地图修改的回退包/步骤；不自动提交或推送。
- [x] 新增完整修改报告，附实际验证、待验收项和建议提交标题。

## Execution Notes

- 用户已明确选择 A 并要求实施，不再重复请求计划批准。
- 当前使用任务分支隔离，不在 main 上实现；沿用现有目录/虚拟环境，保留模拟器与用户已有环境。
- 独立实现按文件所有权并行，接口变化先协调，整合后进行独立审查。
