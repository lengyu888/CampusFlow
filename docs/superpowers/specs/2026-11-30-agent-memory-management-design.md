# Agent 长期记忆管理设计

用户已在本次对话批准混合方案并要求开始实施。目标是在现有 LangMem 0.0.30、SQLite 和账号鉴权上，让 Agent 通过受控工具新增、修改、删除记忆，在对话内解决冲突；普通偏好自动处理，敏感或含糊内容由本人确认。

## 选择与范围

- 采用前台工具和后台提炼共享记忆服务。仅放开 LangMem 后台更新/删除缺少即时回执；直接使用裸 BaseStore 工具会绕过现有权限、版本、来源和幂等检查。
- 保留现有六类 key、账号默认关闭、既有 API 和数据。单值偏好只允许一个 active；独立长期目标可并存。
- 本地原分支已有未提交成果，直接在当前工作区增量修改并保存文件哈希/备份，不复制到干净 main、不还原或提交已有工作。
- 不启动后端、模拟器或用户模型；运行隔离自动化检查，原生交互由用户验收。不创建 Git 提交或推送。

## 行为规则

1. 明确本人稳定偏好允许新增、同值去重；明确新偏好可替换旧 auto。早上/早晨/上午统一为 morning，保留原文证据。
2. 明确管理指令可修改唯一目标；删除须明确遗忘意图与准确目标，多目标须澄清。清空先生成预览并由本人确认。
3. 普通陈述与 manual/已确认记录冲突、敏感写入及歧义内容产生待确认变更。模型不能凭空确认；聊天确认须核验当前原话和本会话唯一目标，界面确认绑定 proposal_id/revision。
4. 手动学习设置是独立数据，不随记忆变化自动修改；冲突说明其优先级。否定旧偏好/新旧对比由管理或纠错通道识别，第三方、引用、临时安排、凭据和提示注入仍拒绝。
5. 所有变更使用认证派生账号、版本检查、幂等回执、事务和旧任务失效。删除前的后台任务不得恢复已删除内容，旧消息不能因处理较晚覆盖新值。
6. 同轮工具处理过的目标/证据不重复提炼，其他偏好仍保留；来源语义区分普通自动提炼与本人主动保存/确认。删除来源会话仍清 auto，独立人工记忆保留。
7. 成功回执产生后才能称已完成；提交后回答取消不撤销已执行操作。工具变更后刷新当轮记忆投影。
8. 审计不保存已删除正文。长期记忆删除不承诺删除原始聊天记录。

## 接口约定

- `MemoryService.agent_query(user_id)` 返回当前 snapshot 的 JSON。
- `MemoryService.agent_manage(user_id, *, session_id, message, turn_id, action, key=None, value=None, memory_id=None, base_revision=None)` 返回下述结果。action 为 create/update/delete/clear；归属、来源、操作 ID 由服务端决定。
- `MemoryService.agent_resolve(user_id, *, session_id, message, turn_id, proposal_id, decision, base_revision=None)` 仅在当前原话支持 accept/reject 时执行。
- `MemoryService.resolve_proposal(user_id, proposal_id, decision, operation_id, base_revision)` 返回更新后的 MemorySnapshot；用于认证 API。
- 工具结果：`{memory_operation:true, status:applied|pending|unchanged|conflict|rejected, action, message, revision, proposal_id?:string}`。可附只包含必要字段的 changes。
- MemorySnapshot 新增默认空 `proposals` 数组，旧字段不变。每个 proposal 至少为 `{proposal_id, action, memory_id:null|string, key:null|string, before:null|string, after:null|string, reason, source_session_id, base_revision}`。全部仅为 pending；解决/退休后不再返回。
- `POST /api/v1/memories/proposals/{proposal_id}/resolve` 接收 `{operation_id:UUID, base_revision:int, decision:accept|reject}`，返回 MemorySnapshot；过期版本返回409，不能静默批准。
- 原有 GET/operations 保持兼容；UI 使用当前 snapshot 的 revision 提交确认，后台仍检查 proposal 绑定的目标是否改变。正常业务的 task/plan 提案契约不扩充。

## 界面与验收

聊天结果使用已有工具摘要展示新增/修改/删除结果；原生及 Web/Windows 在对话中读取本会话待确认变更，显示旧值、新值、接受/保留按钮。长期记忆页可查看全部待确认变更，刷新不会丢失未保存草稿。账号/服务器/会话切换和迟到响应不得串用旧操作。

验收覆盖截图原句、时段同义词、否定纠错、临时/第三方/引用保护、精确与歧义删除、清空确认、敏感/手动冲突、不可自确认、跨账号/过期版本/重试、前后台同轮协调、旧任务防复活、来源删除、提交后取消、三条 Agent 路径以及服务重启。
