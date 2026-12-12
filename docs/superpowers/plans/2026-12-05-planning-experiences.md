# 独立规划经验层 Implementation Plan

> **For agentic workers:** Use test-driven development and independent task review. This task is already authorized by the user; do not stop for another implementation approval.

**Goal:** 将当前账号多个执行事件的明确反馈整合为可确认、可追溯和可撤回的学习块时长经验。

**Architecture:** 六类个人资料与 V2/V3 协议不变。新增 SQLite 经验观察、聚合条目、证据关联及幂等操作；服务端从实际任务与已结束专注记录绑定证据，按最近30天、至少三个独立任务和两个上海自然日形成候选。第一期只描述同一计划/里程碑、同一目标时长的反馈分布，不推断学习质量或因果，不自动比较不可比时长组。没有计划的任务只在其自身范围聚合。

**Tech Stack:** Existing Python/FastAPI/Pydantic/SQLite, Web JavaScript, ArkUI-X. No new dependencies or model calls.

**Spec:** 用户在本聊天中已确认的 MEM-GAP-03 七项方案；背景见 `docs/project-documents/memory-improvement-backlog.md:105`。

## Global Constraints

- 保留所有已有本地修改，不提交、推送或创建 PR。
- 经验积累默认关闭，受个人长期记忆总开关和服务端记忆总开关控制；开启后不自动回填旧专注记录。
- 普通关闭只暂停积累和使用，保留已保存经验及来源依赖供管理；清空/删除才擦除。重新开启不补录暂停期间未反馈的专注记录。
- 反馈绑定真实已结束专注记录及当前任务版本；未知不算失败，待办不算失败。重复会话和同一任务的多个专注片段不增加独立任务数。
- 用户确认只确认当前证据版本，永不解除来源依赖。证据修正、删除和过期使已确认经验重新待核对或撤出上下文。
- 只作为当前相关规划的建议，不能写六类偏好、学习设置、任务或日程。
- 长期目标同义整合暂不实施：尚无真实重复样本，不自动修改现有目标。
- 本地日志必须记录实际文件、验证、风险及回滚，不声称真实模型或真机通过。

## Wire contract

- `GET /api/v1/experiences`: `{enabled, memory_enabled, revision, items, observations, sources}`。
- `POST /api/v1/experiences/operations`: strict owner-bound request with UUID `operation_id`, integer `base_revision`, action `settings|feedback|delete_feedback|confirm|delete|clear`.
- `settings`: `enabled: boolean`.
- `feedback`: `record_id`, `expected_record_revision`, `expected_task_version`, `feedback: suitable|too_long|too_short|unknown`; optional `session_id` only when owned and live.
- `delete_feedback`: `observation_id`; `confirm|delete`: `experience_id`.
- Item fields: `experience_id, scope_id, scope_label, target_minutes, sample_count, suitable_count, too_long_count, too_short_count, unknown_count, day_count, status, summary, updated_at, expires_at`.
- Item status: `observing|candidate|confirmed|needs_review`; insufficient/expired items never enter planner context.
- Source fields: `record_id, task_id, task_title, record_revision, task_version, target_minutes, ended_at`.
- Observation fields: `observation_id, experience_id, record_id, task_id, task_title, target_minutes, feedback, observed_at`.
- All operations return the current snapshot; errors fixed public `{code, detail}`, 401 unauthenticated, 409 stale version/revision, 404 missing/wrong owner. Retry same operation must not duplicate a vote or replay erased text.

## Review Focus

- Cross-account and forged task/record/session identity never supply evidence.
- Corrections, restore, deletion and source-version changes retract prior confirmation.
- Clear/disable and concurrent requests cannot resurrect old evidence.
- Repeated focus records for one task do not satisfy the three-task threshold.
- Web/native late replies after account/server/panel changes never replace current state.

## Task 1: Evidence and aggregation backend

- [x] Write/run failing behavior tests for source ownership/version, thresholds, deduplication, evidence lifecycle and clear/disable.
- [x] Implement `experience_types.py`, `experience_store.py`, `experience_service.py`, `experience_context.py` and minimal memory/source lifecycle integration.
- [x] Service interface: `ExperienceService(memory_store, focus_service, *, clock=None)`, `snapshot(user_id)`, `operate(user_id, request)`, `context(user_id, message)`.
- [x] Keep aggregation synchronous and bounded within a SQLite transaction; no new background job means no independent stale job channel.
- [x] Run focused backend tests, Ruff and independent review.

## Task 2: Authenticated routes and planner integration

- [x] Add failing API and runtime tests.
- [x] Register owner-bound routes with server-level feature gating and no-store responses.
- [x] Attach experience service to existing memory coordinator; append only bounded confirmed relevant experience context to memory projection.
- [x] Run authentication, feature gating, context and existing memory regressions.

## Task 3: Web controls

- [x] Add behavior tests before implementation.
- [x] Add independent experience panel inside memory settings: switch, eligible source selector, feedback/correction/removal, evidence list, confirmation/deletion.
- [x] Preserve account/server visibility guards, revision conflicts and explicit retry semantics; never render source strings as HTML.
- [x] Run Node tests and syntax checks.

## Task 4: ArkUI-X controls

- [x] Add models, API methods, controller and reusable panel alongside existing memory manager.
- [x] Verify account/server/panel changes, late requests, uncertain operations and correction flows using existing Node transpilation harness.
- [x] Run native utility/API contract scripts; actual device build only if installed tooling supports it.

## Task 5: Verification, documentation and local change report

- [x] Review final implementation independently, resolve material findings.
- [x] Run complete offline backend suite and relevant Web/native suites; `git diff --check`.
- [x] Update memory documentation, backlog and cumulative shared changelog with exact scope and unverified items.
- [x] Create a new Shanghai-time numbered report in ignored `修改日志/`; no git commit/push.

## Execution decisions

- 2026-12-05: Continue in current dirty task branch `codex/langmem-long-term-memory`; creating a clean worktree would omit the approved uncommitted memory baseline. No changes to unrelated files.
- User approved the proposal and explicitly requested code changes; do not introduce another plan approval gate.
- 2026-12-05: `enabled` 表示独立开关的保存值，`memory_enabled` 表示个人和服务端总开关是否允许使用；保存条目在暂停时仍可查看/删除。未知反馈不帮助达到候选门槛。
