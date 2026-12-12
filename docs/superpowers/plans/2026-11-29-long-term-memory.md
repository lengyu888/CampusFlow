# Long-term Memory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 给现有CampusFlow增加可控、可纠正、可遗忘的LangMem长期记忆。

**Architecture:** SQLite记忆与可靠后台任务共用RunService事务；LangMem只返回受控新增候选；统一上下文入口召回；Web/Windows及ArkTS使用相同管理API。

**Tech Stack:** Python/FastAPI/SQLite/LangMem0.0.30/Trustcall0.0.39、原生JavaScript、ArkTS。

**Spec:** `docs/superpowers/specs/2026-11-29-long-term-memory-design.md`

## Global Constraints

- 保留已有本地文档、计划、演示素材；不提交、不推送、不操作模拟器。
- 明确来源/有限值域/普通自动与敏感确认；模型无正式删除权限。
- 当前LangChain1.4.4、LangGraph1.2.14、checkpoint4.2.0保持兼容；新增依赖使用已验证版本。
- 先写有意义的失败测试，再实现；根代理统一验证、共享摘要及独立修改日志。

## Review Focus

- 他人描述不能覆盖或删除已有用户偏好。
- 清空、关闭、手动编辑及会话删除后，旧后台任务和旧操作不得复活内容。
- 登录/服务器切换和迟到响应不得跨账号展示或修改。
- 成功历史与后台任务原子提交，取消/失败不入队。
- 模型错误、无密钥、超时和不合格候选不影响正常聊天。

## Tasks

### 1. Durable store and authenticated API

Files: memory_types.py、memory_store.py、memory_api.py及对应测试。

- [x] 先测持久化/owner/revision/幂等/退休任务，再实现。
- [x] 实现设计中的GET快照和POST操作契约、事务内入队、租约认领和结果应用。
- [x] 运行新后端测试；不得修改根代理负责的api.py/run_service.py。

### 2. Candidate policy, extraction and runtime integration

Files: memory_policy.py、memory_extractor.py、memory_service.py、agent.py、run_service.py、api.py、config.py、pyproject.toml、测试。

- [x] 测试引用/临时/敏感/凭据/不合法值与误删反例。
- [x] 用固定依赖、非思考模式和插入专用LangMem提炼。
- [x] 同事务成功消息入队、后台恢复和统一有限召回；覆盖兼容chat与流式运行/分阶段规划。

### 3. Web / Windows management

Files: web/memories.js、web/memories.css、web/index.html、web/app.js、Web DOM tests。

- [x] 实现启停、保存、修改、确认、删除、清空与失败/未知结果重试。
- [x] 测试账号切换、迟到响应、文字安全和幂等重试。

### 4. ArkTS management

Files: 独立记忆类型/API/控制器/面板，ProfilePage挂载，脚本测试。

- [x] 实现相同API契约和生命周期防护，遵循现有ArkTS可编译模式。
- [x] 跑客户端逻辑与静态检查，不开模拟器。

### 5. Review, validation and records

- [x] 独立审查安全与实际接入，修复实质问题。
- [x] 跑相关检查及完整离线套件；记录真实结果及待用户验收事项。
- [x] 更新README、共享累计摘要、新增修改日志并提供链接。

执行方式：用户已明确要求正式实施，采用并行子任务，不再次等待计划确认。仅本地修改和验证。
