(() => {
  const client = window.CampusFlowMemoriesClient;
  const hosts = {manager: document.getElementById("memoryProposals"), chat: document.getElementById("chatMemoryProposals")};
  if (!client?.proposalContext || !hosts.manager || !hosts.chat) return;
  const endpoint = "/api/v1/memories";
  const labels = {session_minutes: "单次学习时长", daily_minutes: "每日学习时长", preferred_period: "学习时段",
    response_style: "回复风格", long_term_goal: "长期目标", health: "健康相关"};
  const values = {preferred_period: {morning: "上午", afternoon: "下午", evening: "晚上"},
    response_style: {concise: "简洁", detailed: "详细", examples_first: "先举例"}};
  const actions = {create: "新增记忆", update: "修改记忆", delete: "删除记忆", clear: "清空全部记忆"};
  const unresolved = new Map();
  let identity = "", scope = "", mode = "", active = false, suspended = false;
  let generation = 0, controller = null, snapshot = null, pending = null, waiting = false;
  let refreshQueued = false, queuedMessage = "";
  let message = "", failed = false;
  const ownerKey = context => context.owner ? JSON.stringify([context.owner, context.server]) : "";
  const scopeKey = context => ownerKey(context) && context.mode
    ? JSON.stringify([ownerKey(context), context.mode, context.sessionId]) : "";
  const nullableText = value => value === null || typeof value === "string";

  function validValue(key, value) {
    if (typeof value !== "string") return false;
    if (["session_minutes", "daily_minutes"].includes(key)) return /^[1-9][0-9]{0,3}$/.test(value) && Number(value) <= 1440;
    if (values[key]) return Object.hasOwn(values[key], value);
    return value.trim().length > 0 && Array.from(value).length <= 240;
  }

  function validChange(item) {
    if (item.action === "clear") return item.key === null && item.memory_id === null && item.after === null;
    if (typeof item.key !== "string" || !Object.hasOwn(labels, item.key)) return false;
    if (item.action === "create") return item.memory_id === null && item.before === null && validValue(item.key, item.after);
    if (typeof item.memory_id !== "string" || !item.memory_id) return false;
    return validValue(item.key, item.before) && (item.action === "delete" ? item.after === null : validValue(item.key, item.after));
  }

  function valid(result) {
    const proposals = result?.proposals ?? [];
    return result && typeof result.enabled === "boolean" && Number.isSafeInteger(result.revision) && result.revision >= 0 &&
      Array.isArray(result.items) && (result.proposals === undefined || Array.isArray(result.proposals)) &&
      proposals.every(item => item && typeof item.proposal_id === "string" && Boolean(item.proposal_id) &&
        typeof item.action === "string" && Object.hasOwn(actions, item.action) && nullableText(item.memory_id) &&
        (item.key === null || typeof item.key === "string" && Object.hasOwn(labels, item.key)) && nullableText(item.before) && nullableText(item.after) &&
        typeof item.reason === "string" && typeof item.source_session_id === "string" &&
        Number.isSafeInteger(item.base_revision) && item.base_revision >= 0 && validChange(item)) &&
      new Set(proposals.map(item => item.proposal_id)).size === proposals.length;
  }

  function current(ticket) {
    const context = client.proposalContext();
    return active && !suspended && ticket === generation && context.visible && scopeKey(context) === scope;
  }

  function visibleProposals() {
    const context = client.proposalContext();
    return (snapshot?.proposals ?? []).filter(item => mode === "manager" || item.source_session_id === context.sessionId);
  }

  function valueText(item, value) {
    if (value === null) return "无";
    if (["session_minutes", "daily_minutes"].includes(item.key)) return `${value} 分钟`;
    return values[item.key]?.[value] ?? value;
  }

  function preview(item) {
    return `${actions[item.action]}${item.key ? ` · ${labels[item.key]}` : ""}\n当前：${valueText(item, item.before)}\n变更后：${valueText(item, item.after)}\n原因：${item.reason}`;
  }

  function report(text, error = false) { message = text; failed = error; }

  function render() {
    for (const [name, host] of Object.entries(hosts)) {
      host.replaceChildren();
      host.hidden = !active || name !== mode;
    }
    if (!active || !hosts[mode]) return;
    const host = hosts[mode];
    const proposals = visibleProposals();
    host.hidden = mode === "chat" && !proposals.length && !pending && !failed;
    host.setAttribute("aria-busy", String(waiting));
    const heading = document.createElement(mode === "chat" ? "h3" : "h2");
    heading.textContent = "待确认的记忆变更";
    const status = document.createElement("p");
    status.className = "memory-proposal-status";
    status.dataset.error = String(failed);
    status.setAttribute("role", "status");
    status.textContent = message || (!proposals.length ? "暂无待确认变更。" : "接受后才会修改记忆；保留现有记忆会忽略这次变更。");
    host.append(heading, status);
    const ticket = generation;
    for (const item of proposals) {
      const card = document.createElement("article");
      card.className = "memory-item memory-proposal";
      card.dataset.memoryProposalId = item.proposal_id;
      const text = document.createElement("p");
      text.className = "memory-proposal-preview";
      text.textContent = preview(item);
      const controls = document.createElement("div");
      controls.className = "memories-controls";
      for (const [decision, label] of [["accept", "接受变更"], ["reject", "保留现有记忆"]]) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "line-button";
        button.dataset.memoryDecision = decision;
        button.textContent = label;
        button.disabled = waiting || Boolean(pending) || !snapshot;
        button.addEventListener("click", () => {
          if (button.isConnected && current(ticket)) void decide(item.proposal_id, decision);
        });
        controls.append(button);
      }
      card.append(text, controls);
      host.append(card);
    }
    const controls = document.createElement("div");
    controls.className = "memories-controls";
    const reload = document.createElement("button");
    reload.type = "button";
    reload.className = "line-button";
    reload.textContent = "刷新待确认变更";
    reload.disabled = waiting;
    reload.addEventListener("click", () => { if (reload.isConnected && current(ticket)) void refresh(); });
    controls.append(reload);
    if (pending) {
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "line-button";
      retry.dataset.memoryProposalRetry = "";
      retry.textContent = "核对上次确认结果";
      retry.disabled = waiting;
      retry.addEventListener("click", () => { if (retry.isConnected && current(ticket)) void retryPending(); });
      controls.append(retry);
    }
    host.append(controls);
  }

  async function request(path, options = {}) {
    const requestController = new AbortController();
    controller = requestController;
    const timeout = setTimeout(() => requestController.abort(), 10000);
    try { return await client.api(path, {...options, signal: requestController.signal}); }
    finally {
      clearTimeout(timeout);
      if (controller === requestController) controller = null;
    }
  }

  async function read(ticket) {
    const result = await request(endpoint, {cache: "no-store"});
    if (!current(ticket)) return false;
    if (!valid(result)) throw new Error("Invalid memory proposals");
    snapshot = {...result, proposals: result.proposals ?? []};
    return true;
  }

  async function refresh(text = "") {
    if (!current(generation)) return;
    if (waiting) { refreshQueued = true; queuedMessage = text; return; }
    const ticket = generation;
    waiting = true;
    report("正在读取待确认变更…");
    render();
    try {
      if (await read(ticket)) report(text || (pending ? "已刷新当前记忆，请核对上次确认结果。" : ""));
    } catch {
      if (current(ticket)) { snapshot = null; report("读取失败，请检查连接后刷新。", true); }
    } finally {
      finish(ticket);
    }
  }

  function clearPending() { pending = null; unresolved.delete(scope); }

  function finish(ticket, conflict = false) {
    if (!current(ticket)) return;
    waiting = false;
    render();
    if (conflict || refreshQueued) {
      const text = conflict ? "记忆已在其他位置更新，请核对最新内容后重新确认。" : queuedMessage;
      refreshQueued = false;
      queuedMessage = "";
      void refresh(text);
    }
  }

  async function send(operation, ticket) {
    try {
      const result = await request(operation.path, {method: "POST", headers: {"Content-Type": "application/json"}, body: operation.payload});
      if (!current(ticket)) return false;
      if (!valid(result) || result.revision <= operation.baseRevision ||
        (result.proposals ?? []).some(item => item.proposal_id === operation.proposalId)) throw new Error("Invalid proposal receipt");
      snapshot = {...result, proposals: result.proposals ?? []};
      clearPending();
      report(operation.decision === "accept" ? "已接受这次记忆变更。" : "已保留现有记忆。");
      window.CampusFlowMemories?.refresh();
    } catch (error) {
      if (!current(ticket)) return false;
      if (error.status === 409) {
        clearPending();
        snapshot = null;
        return true;
      }
      if (error.status >= 400 && error.status < 500 && ![408, 429].includes(error.status)) {
        clearPending();
        snapshot = null;
        report("确认未完成，请检查登录状态后刷新。", true);
      } else report("暂时无法确认结果。恢复连接后核对上次确认结果。", true);
    }
    return false;
  }

  async function decide(proposalId, decision) {
    if (!current(generation) || waiting || pending || !snapshot) return;
    const ticket = generation;
    let conflict = false;
    waiting = true;
    report("正在核对最新变更…");
    render();
    try {
      if (!await read(ticket)) return;
      const item = visibleProposals().find(entry => entry.proposal_id === proposalId);
      if (!item) { report("这次变更已被处理，已刷新当前记忆。"); return; }
      const confirmed = window.confirm(`${decision === "accept" ? "接受以下记忆变更？" : "保留现有记忆并忽略以下变更？"}\n\n${preview(item)}`);
      if (!current(ticket)) return;
      if (!confirmed) { report("已取消本次确认。"); return; }
      const body = {operation_id: client.uuid(), base_revision: snapshot.revision, decision};
      pending = {path: `${endpoint}/proposals/${encodeURIComponent(proposalId)}/resolve`, payload: JSON.stringify(body),
        proposalId, decision, baseRevision: snapshot.revision};
      unresolved.set(scope, pending);
      conflict = await send(pending, ticket);
    } catch {
      if (current(ticket)) { snapshot = null; report("读取失败，请检查连接后刷新；此次尚未确认。", true); }
    } finally {
      finish(ticket, conflict);
    }
  }

  async function retryPending() {
    if (!pending || waiting || !current(generation)) return;
    const ticket = generation;
    waiting = true;
    report("正在核对上次确认结果…");
    render();
    const conflict = await send(pending, ticket);
    finish(ticket, conflict);
  }

  function invalidate() {
    generation += 1;
    controller?.abort();
    controller = null;
    waiting = false;
    refreshQueued = false;
    queuedMessage = "";
    active = false;
    snapshot = null;
    render();
  }

  function sync() {
    const context = client.proposalContext();
    const nextIdentity = ownerKey(context), nextScope = scopeKey(context);
    if (suspended && identity === nextIdentity) return;
    suspended = false;
    if (nextIdentity !== identity) { unresolved.clear(); identity = nextIdentity; }
    if (nextScope !== scope) {
      invalidate();
      scope = nextScope;
      mode = context.mode;
      pending = unresolved.get(scope) ?? null;
      report("");
    }
    if (!nextIdentity || !nextScope || !context.visible) { if (active) invalidate(); return; }
    if (!active) { active = true; render(); void refresh(); }
  }

  document.addEventListener("visibilitychange", sync);
  window.addEventListener("pagehide", invalidate);
  window.addEventListener("pageshow", sync);
  window.CampusFlowMemoryProposals = {sync, refresh, suspend: () => {
    invalidate(); unresolved.clear(); pending = null; report(""); suspended = true;
  }};
  sync();
})();
