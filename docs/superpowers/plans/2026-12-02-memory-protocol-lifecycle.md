# 六类长期记忆协议与生命周期 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. 按下述检查点执行，用户已授权业务修改与后端测试，不另设审批。

**Goal:** 六类记忆实现版本化候选、服务端生命周期和一致召回。
**Architecture:** 复用 LangMem / SQLite，以 v2 内部协议接收严格类型候选，旧 API 仍返回字符串；增加生命周期模块及增量迁移。
**Tech Stack:** Python、Pydantic、FastAPI、LangChain、LangMem、pytest。
**Spec:** `docs/superpowers/specs/2026-12-02-memory-protocol-lifecycle-design.md`

## Global Constraints

- 保留本地未提交工作；在现有任务分支增量实现，先备份相关文件，不创建提交或推送。
- 现有六类 key；原 API value 为字符串，v2 时长为严格整数；最多8项。
- 90天复核四类偏好，30天复核目标及健康；上海日期边界；证据、确认、读取时间分离。
- pending 不生效，过期不召回；复核不延长明确有效期；沿用事务、版本、幂等、防复活。
- 本轮按用户要求实施业务代码和后端验证，客户端展示仅在需要匹配 API 时增量兼容，设备人工验收不执行。

## Review Focus

- 未提供新期限不得清除旧期限：存储固定时间回归。
- 读取工具不得绕过时效：召回与 query_memories 回归。
- 异步旧证据不得刷新新值：后台时序测试。
- 迁移不得补造本人确认：旧表迁移及重复初始化测试。
- 三条运行路径必须共享召回：普通/兼容/分阶段模型请求边界检查。

## Task 1: 协议与提取（并行单元）

Files: memory_types.py、memory_extractor.py、memory_policy.py；test_memory_protocol.py、test_memory_extractor.py。
Interfaces: 保留 MemoryCandidate 的旧字符串接口，新增 explicit_valid_until: date|None；新增 MemoryExtractionResultV2、键分派严格值类型和 to_candidates()。提取器返回规范化批对象，MemoryService兼容旧测试提取器列表并统一校验。

- [x] 先写严格类型、证据、空结果/失败、超量、期限测试并观察失败。
- [x] 实现模型 schema、提取指令、批适配和期限原文校验；保留服务端确认策略。
- [x] 运行对应测试及 Ruff；交接新接口，不提交。

## Task 2: 生命周期与存储（并行单元）

Files: 新增 memory_lifecycle.py；memory_store.py；test_memory_lifecycle.py。
Interfaces: memory_lifecycle 提供 project_lifecycle(key,status,metadata,now=None) 等统一纯函数；MemoryItem增加可选元数据字段（由Task1负责声明，Task2通过投影构造）；数据库以增量列保存时间和策略。MemoryOperation增加 action=review 与 explicit_valid_until/clear_expiry（由Task1负责声明，Task2负责执行）。

- [x] 先写旧表迁移、固定时钟、复核、期限合并/修改、后台证据时间与幂等回归并观察失败。
- [x] 实现迁移、生命周期计算、所有写入口元数据和版本化复核，保留现有批准/冲突与任务时序。
- [x] 运行所有存储/管理回归；不打开真实数据库，不提交。

## Task 3: 业务集成（主实现者）

Files: memory_service.py、memory_tools.py、agent.py、planning_workflow.py（必要时）；新增 test_memory_context_v2.py。
Interfaces: prompt_context(user_id, message=None)，默认从 CURRENT_MEMORY_TURN 取当前请求，所有路径复用；agent_query增加生命周期说明；agent_manage添加受控review。

- [x] 先写相关/无关、待复核/过期、管理工具、三路径请求回归并观察失败。
- [x] 接入v2批校验、统一相关召回与动态提示段，模型读取不刷新时间；复核须原话支持及准确版本。
- [x] 运行所有记忆、上下文和规划测试，修复集成问题。

## Task 4: 审查、验证与文档

- [x] 独立审查增量代码，对发现的重要问题添加回归后修复。
- [x] 隔离 .env，执行后端离线完整 pytest、改动范围 Ruff、git diff --check。
- [x] 更新共享累计变更说明与本地逐任务修改报告，记录实际数字及未验收内容。
- [x] 汇报结果和风险；不提交、不推送、不进行真实模型调用。

## 执行记录

- 已确认当前在 codex/langmem-long-term-memory 分支，非 main。因实现基于现有未提交记忆代码，保留当前工作区并备份相关文件；不移入不含这些文件的新工作树。
- 本计划为执行记录，未勾选项均未完成。
- 实施裁定：v2提取采用一个批 schema 的 LangMem 结构工具，空批与失败明确区分；旧 fake/管理数据在服务边界适配，不扩大主Agent输出协议。
- 审查修复：普通业务确认不可复核；否定取消期限不可授权；健康同值不续期；期限绑定证据强分句；独立目标期限不串用；一般健康话题不召回个人健康资料。
- 迁移补齐磁盘备份、显式版本和DDL事务；新增固定任务outcome；保留估计历史时间标记。
- 最终后端离线1701 passed、2 deselected（182.68秒）；Web记忆页23 passed，原生控制器/面板脚本19 passed；变更范围Ruff和空白检查通过。真实模型、用户运行数据库、HAP编译和设备交互未执行。
- 对复核授权及旧提案迁移的独立定向复审通过；运行结果和回滚边界见本地 `修改日志/2026-12-02-002-实现六类记忆协议与生命周期.md`。
