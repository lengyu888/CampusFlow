# Agent Memory Management Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 让当前账号的 Agent 可以准确新增、修改、删除长期记忆，并在对话内完成必要确认。

**Architecture:** 前台受控工具与后台 LangMem 复用 MemoryService/MemoryStore；版本、幂等、来源和证据由服务端裁决。待确认变更使用独立记忆契约，不改变计划/待办确认协议。

**Tech Stack:** Python/FastAPI/LangChain/LangMem0.0.30/SQLite；ArkTS；原有 Web/Windows 页面。

**Spec:** `docs/superpowers/specs/2026-11-30-agent-memory-management-design.md`（用户已批准的聊天方案落盘）。

## Global Constraints

- 保留六类 key 和默认关闭；不新增依赖或外部服务。
- 原分支增量修改；不提交、不推送、不启动设备、后端或真实模型。
- 显式遗忘才删除，清空确认；敏感/歧义/隐式手动冲突先确认。
- 既有业务提案和来源会话删除语义不变；审计不留删除正文。

## Review Focus

- 前台修改导致 generation 变化后，后台仍需保存同句未处理偏好。
- 旧会话晚完成、旧任务晚落库不能覆盖最新意图。
- 已提交后取消/断流仍以持久回执为准，禁止声称回滚。
- 界面切账号/服务/会话后不能确认旧账号变更。
- “不再晚上学，改为早上”和“今天临时早上学”必须区分。

## Task 1: 统一记忆变更与确认服务

**Files:** `memory_types.py`, `memory_store.py`, `memory_service.py`, `memory_policy.py`, `memory_api.py`，必要的新 `memory_commands.py`/`memory_intents.py`；相关 `test_memory_*.py`。

**Interfaces:** 以 spec 的 agent_query/agent_manage/agent_resolve/resolve_proposal、snapshot.proposals 和 resolve API 为准。

- [x] 增加失败测试：截图早上纠正、唯一删除/含糊拒绝、清空确认、手动和敏感冲突、版本和跨账号、重复重试、来源删除、旧任务/同轮协调。
- [x] 运行专项并记录预期失败；实现最小持久化迁移和统一服务。
- [x] 运行旧、新记忆专项；确认旧接口兼容及正文擦除。

## Task 2: Agent 工具与执行路径

**Files:** 新 `memory_tools.py`，`tools.py`, `agent.py`, `run_service.py`, `api.py`, `tool_presentation.py`，必要时 `planning_workflow.py`、`context_middleware.py`；运行集成测试。

**Interfaces:** 工具 `query_memories`/`manage_memory`/`resolve_memory_conflict` 调用 Task 1；运行上下文提供可信 user/session/message/turn_id。

- [x] 先写失败测试：工具可用、准确回执、当轮刷新、取消后已提交、流式/兼容/分阶段覆盖。
- [x] 注入可信运行上下文与幂等标识，替换旧禁写提示，收窄计划/待办确认提示。
- [x] 刷新每次模型调用的记忆，不将写工具误作只读；注册认证确认 API。
- [x] 运行相关运行和提案回归。

## Task 3: 原生与 Web 记忆变更卡片

**Files:** MemoryModels/LongTermMemory/LongTermMemoryPanel/CampusFlowApi，AgentPage 与新增变更组件；Web memories.js/css/app.js 等必要接入；客户端测试。

**Interfaces:** Task 1 的 snapshot.proposals 与 resolve API；保留未知结果原操作重试和 scope/generation 保护。

- [x] 先写失败测试：提案校验、接受/保留、409刷新、未知结果重试和切换账号迟到响应。
- [x] 对话内按来源会话显示确认卡；管理页显示所有待确认变更；已有工具摘要展示完成结果。
- [x] 运行原生逻辑、Web 和静态检查。

## Task 4: 综合验证与交付

- [x] 独立审查变更并修复发现的问题；完整后端、Web、原生、桌面相关回归，Ruff/pip/static/ArkTS检查。
- [x] 更新使用说明、共享累计变更和验证 JSON。
- [x] 验证原有无关文件哈希、`git diff --check`；新增本地修改报告并列出真实结果和未执行项。
- [x] 回复使用方式、验证边界、待用户设备验收事项和报告链接。

不执行技能模板里的自动 commit：项目规则和本次用户授权仅覆盖本地修改与验证。
