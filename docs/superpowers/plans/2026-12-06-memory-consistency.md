# Memory Consistency Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修复长期记忆写入、回复状态与重复目标不一致。
**Architecture:** 基于现有 turn/jobs/operation receipts 增加按候选真实结果，前后台共享事实规范和保存保护；独立本轮回执持续可查询，客户端不重放写入。
**Tech Stack:** Python/Pydantic/SQLite/pytest，ArkTS及Web/Node。
**Spec:** `docs/superpowers/specs/2026-12-06-memory-consistency-design.md`

## Global Constraints

- 保留既有自动记忆、确认边界、生命周期、来源与用户数据；不在生产库执行合并。
- 不调用真实模型；不改变48000字符及其他预算；不升级依赖，不提交推送。
- 所有结果 owner/turn scoped，同事务保存真实结果；已有租约/generation/较新版本保护继续生效。

## Shared Interfaces

- `canonical_goal_value(value: str, evidence: str) -> str`，`goal_relation(left: str, right: str) -> Literal['same','possible','different']`：纯函数，不引入未在证据中的内容，不丢失更具体约束。
- `MemoryWriteOutcome`: `key`可空，`state=applied|unchanged|pending|blocked|failed`，固定`reason_code`，可空`memory_id/proposal_id`，`attempt: bool=False`。
- `MemoryTurnReceipt`: `turn_id`，`state=processing|completed|blocked|failed|unavailable`，`revision`，`outcomes`，`updated_at`。不包含模型推理/原始参数正文。
- `RunSnapshot.memory_receipt: MemoryTurnReceipt | None = None`。`GET /api/v1/agent-runs/{run_id}/memory` 返回本轮回执，沿用原运行拥有者检查；旧/不适用运行可返回unavailable。
- `GET /api/v1/memories/goal-merges` 返回 `{revision,groups:[{memory_ids,items,canonical_value,can_merge,reason_code}]}`；`POST` 同路径接收 `{operation_id,base_revision,memory_ids,keep_memory_id}`，返回 MemorySnapshot。仅用户显式确认完全同义、生命周期/期限一致的组；不确定组只查看。

## Review Focus

- 一个失败尝试不能永久吞掉同条事实的合法候选；一条事实成功不能屏蔽其他事实。
- job accepted但实际无改动不得显示新增成功。
- 待确认目标/旧任务/关闭和删除保护不能被新去重和回执绕过。
- 原聊天终态不阻断记忆结果查询，账号/会话切换不得迟到覆盖或重发。
- 目标包含年份、院校、不同期限时不误合并；生产数据不自动删除。

### Task 1: 目标身份与核对预览

- [x] 先写原始两句、重复确认和更具体目标负例测试，观察RED。
- [x] 新建纯目标规范模块，仅安全确认复述归一；预览/显式合并独立模块与权限路由，旧数据不自动变更。
- [x] 验证权限、版本、幂等、来源/期限保留及用户确认后才合并。

### Task 2: 写入协调与真实回执

- [x] 复现前台拒绝后后台写入、同轮重复、accepted但未改动的失败测试。
- [x] 在store现有事务中记录候选真实结果；service区分拒绝原因、协调后台结果、纯记忆回复使用权威说明。
- [x] 新增可选快照回执和owner scoped读取接口；兼容旧记录，删除/关闭/清空保护不回退。
- [x] 原始两句、多事实、pending与迟到任务专项通过。

### Task 3: 两端状态与预览

- [x] 写处理中至完成、切换/离开/重启、旧快照与未知结果不重发的失败测试。
- [x] 对终态聊天中的记忆单独受限轮询，展示服务器回执；疑似重复仅核对，可安全合并组经明确点击确认。
- [x] ArkUI/Web相关逻辑与静态检查通过。

### Task 4: 集成与回归

- [x] 全套离线后端、Web、原生共享逻辑与相关lint；独立审查及必要修复。
- [x] 核验原目录基线，限任务差异同步；HAP编译、本机服务生效和数据库升级前备份验证完成。
- [x] 2026-12-07后续安装：HAP保留数据覆盖安装、应用启动、保留数据冷启动修复残留端口、自动恢复登录及后端读取验证完成；真实模型交互未执行。
- [x] README、共享累计说明、本地修改报告记录真实结果、未执行项和风险回滚。

## Ledger

- 已获用户执行授权；直接按已同意方案推进，不另行要求审批。
- 已创建隔离worktree并复制111份当前变更文件；732个Git可见文件哈希已保存。
- 记忆基线：464 passed，16.65秒；1条既有Trustcall导入弃用警告。
- 最终完整后端：2061 passed、2 deselected，206.28秒；原目录记忆专项524 passed，11.17秒。真实模型integration未执行。
- 完整Web194 passed；系统Node24.22.3原生共享逻辑1438 passed、19 skipped；120源码/22配置预检通过。
- 独立审查发现确认轮缺少回执、混合解释/鼓励回复被覆盖两处问题，已修复并复审；49项定向及六种确认接受/拒绝场景通过。
- 首轮全套暴露新增全局提示词挤占4000字符最低上下文，已中断；详细规则移至记忆工具文档，21项旧上下文回归恢复通过，再次完整回归全部通过。agent.py没有本任务改动。
- 原目录732份基线同步前全部未变；通过逐文件白名单、哈希校验、原文件备份同步，仅本任务代码和文档发生变化。
- HAP BUILD SUCCESSFUL，43秒474毫秒；18164520字节，未签名。当前HDC没有目标，未安装、未执行真实模型/设备交互。
- 本机8000后端启动前无活动运行/记忆任务，启动后health200，新增路由存在；memory_consistency=1升级前备份及升级后原有3条记忆/0条提案哈希一致，.env及48000额度未变。
- 未自动合并、删除生产记忆；未升级依赖、提交、推送或PR。证据与备份位于原目录output/memory-consistency-20261206/。
