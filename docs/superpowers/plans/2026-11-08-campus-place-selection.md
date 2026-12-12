# 校园候选地点确认 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement task-by-task. Do not commit or push without the user's request.

**Goal:** 按桌面 `列表.md` 替换 17 个地点名称，并提供候选检索、地图预览、确认保存、后续复用的完整流程。

**Architecture:** 沿用 FastAPI/BaiduMapsService 与 ArkUI-X/同源 H5。确认结果按账号、校园数据包版本、地点 ID 持久化，使用服务端签发的短期候选凭证确认。Agent 复用已确认入口，未确认时指引到导航页面。

**Tech Stack:** Python/httpx/SQLite、ArkUI-X/ArkWeb、JavaScript、现有 Agent 工具。

**Spec:** 用户已在本聊天确认“搜索候选→展示名称/地址/地图位置→选择→保存 UID 与 BD-09 坐标→算路”，并授权按 `C:/Users/ASUS/Desktop/列表.md` 替换旧名称。

## Global Constraints

- 在现有 `codex/baidu-campus-map` 工作目录继续，任务前源码快照在系统 TEMP `CampusFlow-place-selection-20261108/before.zip`，保留已有所有修改。
- 保留 17 个地点 ID，新增名称严格按用户 Markdown，保留旧名称和常用简称供课程和聊天匹配。版本更新为 `2026.11.8`。
- 使用当前账号保存选择，不修改其他账号或全局 `.env`。不自动选中多个候选中的首项，不把候选凭证交给模型或公开地图。
- 真实百度查询沿用 5 秒单请求/15 秒整次默认预算，搜索每页 20 项、允许 page 0..4，翻页由用户触发，结果必须在有效校园范围。
- 当前两个 AK 由 `.env` 加载，任何日志/报告不输出实际 AK、令牌或含 AK 的 URL。
- 未经用户确认的候选不得持久化。凭证绑定账号、地点 ID、包版本和具体候选，短期过期后重新检索。

## Shared Interfaces

- `CampusPlaceSelection`: `{place_id, name, address, baidu_uid, location:{lat,lng}, confirmed_at}`。
- `CampusDataPlace.selection?: CampusPlaceSelection|null`。快照/地点列表按登录用户填充 selection，已保存选择同步填充现有 location/baidu_uid。全局显式入口配置可继续复用。
- `CampusPlaceCandidate`: `{name,address,baidu_uid,location:{lat,lng},selection_token}`。
- `CampusPlaceCandidates`: `{place_id,query,page,page_size,total,has_more,truncated,candidates:CampusPlaceCandidate[],expires_at}`。
- 登录且支持校区的 `GET /api/v1/campus-data/places/{place_id}/candidates?page=0&query=...`，query 可省略，默认使用新名称检索，不重复拼接学校全名。
- `PUT /api/v1/campus-data/places/{place_id}/selection`，JSON `{selection_token:string}`，返回 `CampusPlaceSelection`。只接受服务端签发的候选，响应 no-store。
- 新错误 `MAP_PLACE_SELECTION_REQUIRED`、`MAP_SELECTION_EXPIRED`、`MAP_SELECTION_INVALID` 使用固定安全文案。未确认入口时，公开路线接口/Agent 不自动保存，提示进入导航页面确认。
- `CampusStore.plan_campus_route(...,user_id: str|None=None,deadline=...)`，API/Agent 传当前 user_id，历史纯离线入口兼容。
- 前端地图预览继续用已有 origin/destination.location。选择候选仅预览，点击“确认此地点”才 PUT 保存。确认后重读当前用户快照，保留起终点。
- H5 校园定位先筛选精确校园名/城市再判断唯一性，搜索总数大于一页不直接判失败。后端候选返回本页合法结果及翻页信息，不以模糊检索总数直接报歧义。

## Review Focus

- 同名/多入口、跨校区、旧名/新全称/简称，必须可区分并保持原课程入口。
- 候选凭证篡改、跨用户/地点/版本重放和过期；确认仅影响当前账号。
- 页面切账号/服务/校区、换点、翻页、隐藏时的迟到响应不得恢复旧候选或路线。
- 重新确认入口后缓存不得继续返回旧入口几何；进程重启保留有效选择。
- 空页但有下一页、网络失败/超时、未配置 AK、没有合法候选，均有明确提示与重试。

## Tasks

### Task 1 后端候选和保存

**Files:** `baidu_maps.py`、`schemas.py`、`campus_data.py`、`store.py`、`api.py`、必要单独候选服务模块及后端专项测试。

- [x] 先失败测试覆盖分页、合法校园候选、确认凭证与隔离、持久化、缓存变更、未确认拒绝。
- [x] 替换 17 个名称并维护兼容别名，新增登录 API 和持久化，沿用线程/预算边界。
- [x] 运行专项测试与 Ruff，报告真实结果，不修改 Agent 工具和前端文件。

### Task 2 原生候选选择

**Files:** 原生 ApiModels、CampusFlowApi、RoutePage、必要小辅助与专项 Node 测试。

- [x] 候选卡片展示名称/地址，支持查询、更多、地图预览、显式确认和重新选择。
- [x] 保存选择后刷新快照，保护账号/页面/起终点/请求竞态，未确认时先完成选择。
- [x] 先失败回归，专项通过后进行原生构建，不修改后端和 H5。

### Task 3 Web 和校园定位

**Files:** `web/app.js`、相关 HTML/CSS、`baidu-map.js`、Web Node 测试。

- [x] Web 校园资料页提供与原生相同的候选确认能力及预览，登录态和隐藏清理复用现有规则。
- [x] 修复校园定位先筛选再判断唯一性，未确认地点给出可执行指引。
- [x] 先失败回归并运行 Web 测试与语法检查，不修改 Python 和原生。

### Task 4 Agent 与整合

**Files:** `agent.py`、`tools.py`、`route_presentation.py`、`tool_presentation.py`、相关测试和接入文档/累计说明。

- [x] Agent 使用当前账号确认入口；待确认返回固定提示，无模型自动确认副作用。
- [x] 完整离线回归、静态检查、HAP 构建，少量真实百度/浏览器确认功能验收。
- [x] 独立审查，修复发现项，建立本次增量回退包并临时副本演练。
- [x] 创建 `修改日志/` 独立报告，列全部实际改动、验证、未验收项和建议提交标题。
