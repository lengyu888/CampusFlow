# Planning Context Recovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 修复新聊天周复习规划的上下文超限并提高本机预算。

**Architecture:** 保留现有 runtime 与 staged planning。扩大明确规划表达的识别；为工具执行前上下文失败增加只根据真实回执的收尾；复用运行阶段诊断传递字符计量。

**Tech Stack:** Python、Pydantic、pytest、ArkTS、Node 内置测试。

**Spec:** `docs/superpowers/specs/2026-12-06-planning-context-recovery-design.md`

## Global Constraints

- Asia/Shanghai；滚动七天包含今天；自然周含义不变。
- 仅本机 .env 提高至 48000；其他限制和默认值不变。
- 无正文诊断、无自动确认/重放提案、无真实模型或运行数据库变更。
- 保留现有未提交工作，不创建提交/推送；本次完整修改报告由主代理汇总。

## Review Focus

- 否定、引用、修改、混合周范围不得误触发创建。
- 七天跨月/跨年、上海零点的日期一致。
- 工具批次部分完成后超限，真实提案保留且未执行调用不执行。
- 极小输出预算也不写入提案后再谎报失败或遗漏回执。
- 旧快照无新增诊断字段可继续读取；计量不泄露正文。

### Task 1: 周复习规划路由

**Files:** `planning_workflow.py`, `tests/test_staged_planning.py` 或专用路由测试。
**Interfaces:** `planning_window(message, now=None) -> PlanWindow | None` 不变。

- [x] 写原始推荐语、同义词、日期边界与保守拒绝的失败测试并运行确认失败。
- [x] 最小扩充现有路由，复用 staged 流程。
- [x] 有效/过期课表与提案集成测试通过，不增加无关天气工具。

### Task 2: 预算诊断和可靠收尾

**Files:** `agent.py`, `runtime_read_context.py` 或专用计量 helper, `schemas.py`, `run_service.py` 与相关测试。
**Interfaces:** 复用 `emit("phase", ...)` 及 `RunPhaseDiagnostic` 的向后兼容字段。

- [x] 写工具执行前和批次部分完成后的超限回归，证明当前失败。
- [x] 工具前检查捕获 context 超限，仅根据真实 traces/pending 有限收尾；不将悬空 tool_calls 发送给模型。
- [x] 发出限额、检查点和分项字符数，测试无私密正文且旧快照兼容。
- [x] 跑运行时、提案、上下文、时间/输出预算相关回归。

### Task 3: 客户端提示和运行详情

**Files:** ArkUI `AgentFeedback.ets`、相关模型/解析/详情展示；Web `app.js` 及相关 Node 测试。
**Interfaces:** 诊断可选计量字段由 Task 2 提供，旧数据兼容。

- [x] 去掉 context 超限一概建议新建聊天的提示；保留核对提案的指引。
- [x] 展示非敏感超限检查点和字符计量；已有过期课表提示保持准确。
- [x] 相关行为测试与 ArkTS 静态预检通过。

### Task 4: 配置、集成和验证

**Files:** 本机 `.env`、`.env.example`、README、共享累计说明、本地修改报告。

- [x] 仅将本机上下文设置为 48000 并验证实际加载，不输出其他配置。
- [x] 全套离线 Python、Web 与原生共享逻辑测试、相关 lint 和 `git diff --check`。
- [x] 新鲜独立代码审查，修复实质问题并定向验证。
- [x] 核验原目录基线后只同步任务差异，复核本地工作保留；必要时安全重启后端使配置生效。
- [x] 记录所有实际结果、未执行项、风险回滚和建议提交标题，不提交或推送。

## Execution ledger

- 2026-12-06：用户已批准方案并要求执行，直接推进，无需再次确认设计。
- 2026-12-06：隔离工作区已建立并复制当前未提交源码基线；复用原虚拟环境，显式 PYTHONPATH 指向隔离源码，不安装/升级依赖。

- 完成：路由首轮25失败、补充7失败及审查5失败均已RED→GREEN；超限与兼容3失败、提案保留1失败已RED→GREEN；客户端初轮6失败与尾部零计量2失败已RED→GREEN。
- 完成：最终后端2001/2排除，Web178，原生共享1425/19跳过，Ruff、预检、HAP编译/覆盖安装/启动、服务重启和48000配置校验。
- Ruling: 保留服务端默认24000，仅本机.env及示例48000；按用户要求提高当前部署额度，同时避免改变既有部署的默认预算。
- Ruling: 普通超限保留budget_exceeded状态与真实回执，不以局部收尾冒充完整规划成功；输出不足时不掩盖原context错误。
- Final: 独立审查的两类Important已用失败回归修复；未测试真实模型、业务交互与Android/iOS，留待用户同步课表后验收。
