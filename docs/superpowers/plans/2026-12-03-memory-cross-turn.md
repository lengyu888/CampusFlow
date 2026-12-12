# MEM-GAP-02 跨轮上下文与证据链实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. 用户已批准聊天方案并要求实施；保留当前工作区，不提交或推送。

**Goal:** 后台理解同会话内明确的跨轮长期采纳，并可追溯原文、角色、当前认可和期限。

**Architecture:** 从服务端执行前历史构造最多3个完整问答回合及当前用户消息、总8000字符的冻结快照。单轮V2保持兼容；跨轮采用独立V3提取结果，证据引用必须在冻结快照中核对。前后台共用准入，SQLite同事务复核、存储最小证据链并清理任务上下文。

**Tech Stack:** 现有Python/Pydantic/LangMem/SQLite/pytest，不增加依赖或独立模型判定器。

**Spec:** 本聊天已确认的MEM-GAP-02修改方案；`docs/project-documents/memory-improvement-backlog.md`。

## Global Constraints

- 六类记忆和对外资料API保持不变；历史只来自同账号、同会话的服务端冻结内容。
- 上下文仅含可见用户/助手正文，不含工具结果、系统指令或思考；当前助手新回答不作本轮依据。
- 必须有当前用户明确长期采纳，拒绝、反问、临时接受、多对象含糊指代及无新认可不能更新记忆。
- 助手只可提出唯一可核对的标量提议；目标/健康的值必须逐字来自用户原文，健康继续强制确认。
- 历史期限和限制不能被泛泛认可删除；不支持的相对期限仍保守拒绝。
- 保留generation、turn_seq、handled、lease、旧任务防复活和手动冲突；删除/关闭等边界之后不从旧窗口重新提取。
- 所有完成、失败终止、退役和删除路径清除新增上下文；确认成为独立记录后清理不再需要的会话证据。
- 保留用户已有未提交文件；不调用真实模型，不提交、推送或创建PR。

## Shared Interfaces

新增 `memory_conversation.py`（协议与证据准入子任务独占）：

- `MemoryConversation`：严格冻结模型，version=1、user_id/session_id/turn_id/generation、current_ref='current'、context_revision、messages（含ref/role/text/created_at）。
- `build_conversation(user_id, session_id, turn_id, generation, current_message, history, *, evidenced_at, max_pairs=3, max_chars=8000, after=None) -> MemoryConversation | None`；history为服务端HistoryMessage序列；after是可信失效边界时间；超预算/不安全边界不截造内容、不跨断点。
- `has_contextual_intent(message: str) -> bool`：安全的明确长期采纳/指代，普通“好的”、拒绝、临时、反问不算。
- `MemoryExtractionResultV3`：schema_version=3，items最多8；每项有六类key及严格typed value、assertion/acceptance引用（message_ref+quote）、context_refs最多2、explicit_valid_until。
- `contextual_candidates(context, result) -> list[tuple[MemoryCandidate, str]]`：MemoryCandidate.evidence使用当前用户连续认可原文；str为V3该候选的proof_json。
- `contextual_write(context, key, value) -> tuple[MemoryCandidate, str] | None`：前台从冻结片段中枚举并验证唯一依据，不根据工具参数制造内容。
- `validated_chain(context_json: str, proof_json: str, candidate: MemoryCandidate) -> str | None`：重新核对快照、引用、角色、当前采纳、值、期限与强制确认，返回只含必要原文引用/真实角色/时间/来源的证据链JSON。调用者另核对快照user/session/turn/generation/message与事务内身份一致。

修改 `memory_store.py` 和 `MemoryJob`（存储子任务独占）：

- `MemoryJob.context_json: str | None = None`。
- SQLite增量字段：memory_jobs.context_json、memory_items.evidence_chain_json、memory_state.context_after；新迁移版本单独记为memory_context=1，六类long_term_memory=2不变。
- `context_floor(user_id) -> str | None`；`_bump`更新可信context_after，阻止新窗口重读删除/编辑等边界前历史。
- `enqueue_inner(..., generation, *, context_json=None)`、`complete_job(..., outcome=None, context_proofs=None)`；proofs键为(key,value)元组，值为proof_json。
- `agent_change(..., context_json=None, context_proof=None)`用于服务端已验证跨轮写入；再校验身份及proof，不能由证明提升explicit_save/explicit_update权限。
- 写入证据链必须在同事务内重验，不能信任模型自带角色/批准；cross candidate同样使用当前turn的evidenced_at和已有handled/newer保护。
- 所有任务正文清理位置同步清理context_json；普通重写或确认独立后清除旧evidence_chain_json。

root独占修改service/extractor/runtime/API/config及集成测试：

- `MemoryService.prepare_context_inner(user_id, turn_id, session_id, message, history, context_revision=None)`：prepare_turn后，在原事务内把冻结快照存入memory_run_context新增字段；失败/结束删除准备记录。
- `prepare_context(...)`：独立事务包装，供旧Chat和直接Agent入口使用。
- `finish_run_inner`读取本轮准备快照；同轮前台变更时仅按当前turn更新过的generation重绑定，其他旧turn不能重绑定；与成功历史同事务入队。
- `LangMemExtractor.extract(..., context=None)`：有跨轮意图才使用V3和结构化资料，单轮仍使用V2。保持超时/请求/重试限制。
- 三条入口把执行前冻结历史传入prepare_context；工具执行共用该快照，普通V2写入保持原逻辑。

## Review Focus

- 伪造引用/角色、同文重复、选择旧提议、多个候选的代词歧义。
- 当前认可不授权健康生效、手工覆盖、删除、清空、复核或取消期限。
- 完整语境中的临时、期限、引用和否定不能被短quote洗白。
- 历史窗口不能跨删除/关闭边界复活旧事实，重试不能偷偷更新上下文。
- 前台与后台同轮去重，当前助手自述不作为用户证据，失败不遗留敏感上下文。

## Task 1: 冻结协议与可追溯准入

**Files:** 新增memory_conversation.py、tests/test_memory_conversation.py。

- [x] 先建立失败测试，覆盖窗口、角色、长期采纳、单值/多值、用户自由文本、期限及引用洗白。
- [x] 实现Shared Interfaces，运行测试与Ruff。

## Task 2: 存储、迁移和清理

**Files:** 修改memory_store.py、MemoryJob；新增tests/test_memory_context_store.py。

- [x] 先建立失败测试，覆盖增量迁移、任务快照重试、删除/关闭/清空、链重验、同轮与旧任务。
- [x] 实现Shared Interfaces，沿用真实SQLite并运行相关既有存储/生命周期回归。

## Task 3: 三入口、模型与前后台接入

**Files:** 修改memory_service.py、memory_extractor.py、memory_tools.py、run_service.py、api.py、config.py；必要时agent.py；新增集成回归。

- [x] 先复现当前“对，之后都这么安排”没有上下文，验证现有V2契约保持兼容。
- [x] 接入成功提交事务、准备快照、上下文意图门控、V3模型解析、前后台统一准入。
- [x] 验证前台优先、失败回滚、重启重试、输出预算与真实SDK离线解析。

## Task 4: 审查与交付

- [x] 基于修改前本地副本独立审查，针对重要发现先复现再修复。
- [x] 完整后端离线pytest、相关Ruff、git diff --check及新增行空白检查。
- [x] 更新使用说明、缺陷清单和共享累计说明；新增Asia/Shanghai本地修改报告。
- [x] 明确真实模型效果/成本及设备验收未执行，不创建Git提交。

## 执行记录

- 当前分支codex/langmem-long-term-memory，保留用户已有未提交实现并在原工作区增量修改。
- 修改前14个潜在目标已复制至仓库外临时目录，便于差异审查和逐文件回滚。
- 任务1与任务2仅共享上述接口，文件所有权互不重叠；root在接口交付后整合，不同时改同一文件。
- Task1最初25项模块缺失失败后实现；对抗检查逐项RED→GREEN，独立审查修复后协议文件共56项通过。context_revision只覆盖不可变内容，支持同轮generation重绑。
- Task2最初12项SQLite行为失败后实现；39项新增存储回归及既有管理/生命周期检查通过。root补充proof必须由job上下文决定和前台期限变更确认，两项预期失败后修复，存储专项增至42项。
- Task3最初10项prepare_context缺失失败；实际Run/直接调用、HTTP、准备快照清理、独立入口来源校验和运行中清空竞态均先观察失败再修复。集成文件共23项；新增3项真实LangMem/SDK离线V3解析与重试检查。
- 独立审查发现9类Important：非明确采纳、当前改口、历史范围、自由文本子串、proof可绕过、多余正文留存、前后台期限冲突差异、独立Python入口历史来源、清空期间迟到历史的时间戳。均建立复现并修正，无Critical或Minor遗留项。
- 首版仅采纳最近完整交换中的唯一事实；多对象、旧方案选择、相对期限和复杂条件从严拒绝。模型context_refs本版必须为空，由服务端自行核对必要限制；链只存必要原文scope。
- 运行中清空复现涉及历史层：追加修改session_service.py、store.py和agent.py的可信输入开始时间传递，修复前内存/磁盘Run及HTTP三项均会复活上午偏好，修复后通过；该增量仍属于MEM-GAP-02的来源边界。
- 升级已有v2用户时只在首次迁移建立context_after，因此迁移前历史不直接用于新跨轮采纳；旧资料、V2任务和对外API兼容。未主动启动服务、未直接操作用户运行数据库。
- 协议/存储/跨轮集成及会话测试合计148项通过，相关Ruff通过。最终完整离线pytest：1903 passed、2 deselected、1条既有依赖警告（421.34秒）；V3 SDK最后单独复验3 passed（3.29秒）。本次新增124项回归。
- 原文保留检查、SDK结构解析和固定提取结果不能代表真实模型理解质量；实际语义效果、额外token/延迟/成本未评测。未主动启动服务、未操作真实模型或设备，未提交、推送或创建PR。
- 本地报告：`修改日志/2026-12-03-003-实现长期记忆跨轮上下文与证据链.md`。所有本次文件相对修改前副本审查，并检查新增行空白。
