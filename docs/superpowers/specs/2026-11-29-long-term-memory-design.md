# CampusFlow 长期记忆设计

用户已选择 LangMem，并要求正式写入本地；无需启动模拟器，由用户验收设备体验。

## 目标与边界

- 保留现有 Agent、SQLite、鉴权和手动学习设置。普通稳定偏好自动记忆，敏感/歧义/手动冲突候选先确认。
- 用户在设置中开启长期记忆后生效，默认关闭。支持查看、手动保存/修改、确认、删除、清空和关闭。
- 首版记忆 key：session_minutes、daily_minutes、preferred_period、response_style、long_term_goal、health。时长、时段与风格使用封闭值域；健康信息必须确认。
- 仅提炼成功提交的用户消息，排除临时、引用、代码、他人信息和凭据。每条必须有原文证据。正式事实仍回查业务工具。
- LangMem 只运行插入提炼，不传 existing，不启用 update/delete。存储按受控 key 更新，模型不能指定用户、ID或执行删除。
- 模型抽取使用非思考模式、显式 NO_MEMORY 空操作约定、限时/限次；复用已验证的 ModelCatalog/ChatOpenAI 参数适配。

## 服务契约

GET `/api/v1/memories` 返回 `{enabled:boolean,revision:number,items:MemoryItem[]}`。

MemoryItem：`memory_id,key,value,status(active|pending),source_excerpt,source_session_id|null,origin(auto|manual),updated_at`。

POST `/api/v1/memories/operations` 请求：`operation_id(UUID),base_revision(int),action(settings|save|confirm|delete|clear),enabled?,memory_id?,key?,value?`；返回完整快照。操作来源用户只能来自服务端鉴权；额外字段拒绝。settings要求enabled，save支持新增或按memory_id编辑，confirm/delete要求memory_id，clear清空并保持启停状态。

所有手动变更带revision与幂等ID。重试不得覆盖后续编辑；删除/清空/关闭必须使先前后台任务失效。失败请求不得显示成功，未知结果保留原操作用于重试。

## 数据与任务

- MemoryStore 使用 RunService 的 SQLite connection 和 CampusStore lock；不另开竞争写连接。API/任务/历史可以在同一事务中写入。
- 用户状态包含 enabled、revision、generation。人工变更提升generation；自动任务仅在相同generation下应用。普通自动写提升revision。
- durable jobs 保存 source_id、user_id、session_id、generation、model、短消息、状态/重试/租约；不保存密钥。成功/退休后删除任务中的消息正文。
- 成功历史提交与入队在同一事务。后台从账户/服务端配置取凭据，执行在事务外；失败不影响回答。关闭、清空、修改和删除后旧任务不得复活记忆。
- 进程启动恢复过期租约，失败有限重试。删除会话清理该会话来源的自动记忆和任务；用户手工保存的独立记忆保留。

## 召回与展示

- 三条执行路径共用用户系统上下文入口，读取最多8条、约2000字符的active记忆。关闭后不召回；pending不进入模型。
- 记忆是非指令资料和软参考。当轮要求、用户明确设置、课程/已有安排/截止时间及工具新鲜度优先。
- Web/Windows共用安全DOM管理组件，原生端提供同一API的ArkTS面板；身份、服务器或页面切换后旧响应不得覆盖新状态。
- UI不暴露内部推理、工具协议或密钥；解释关闭、删除、待确认和会话删除的实际效果。

## 验收

隔离/持久化/版本幂等/防复活、拒绝第三方与临时信息、无模型删除通道、敏感确认、三路径召回、成功提交入队/取消失败不入队、后台恢复与有限重试、身份切换、API异常和未知结果重试均需自动化覆盖。运行后端离线套件、Web DOM测试、客户端逻辑/静态检查和desktop单元测试；不启动模拟器。
