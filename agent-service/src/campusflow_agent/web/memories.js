(() => {
  const client = window.CampusFlowMemoriesClient;
  const panel = document.getElementById("memoriesPanel");
  if (!client || !panel) return;
  const byId = id => document.getElementById(id);
  const form = byId("memoryForm");
  const fields = byId("memoryDraftFields");
  const keyInput = byId("memoryKey");
  const status = byId("memoriesStatus");
  const list = byId("memoriesList");
  const enabled = byId("memoryEnabled");
  const reload = byId("memoriesReload");
  const retry = byId("memoriesRetry");
  const clear = byId("memoriesClear");
  const save = byId("memorySave");
  const cancel = byId("memoryCancel");
  const endpoint = "/api/v1/memories";
  const labels = {
    session_minutes: "单次学习时长", daily_minutes: "每日学习时长", preferred_period: "学习时段",
    response_style: "回复风格", long_term_goal: "长期目标", health: "健康相关",
  };
  const options = {
    preferred_period: {morning: "上午", afternoon: "下午", evening: "晚上"},
    response_style: {concise: "简洁", detailed: "详细", examples_first: "先举例"},
  };
  let identity = "";
  let active = false;
  let suspended = false;
  let snapshot = null;
  let pending = null;
  let waiting = false;
  let needsLoad = true;
  let generation = 0;
  let controller = null;
  let editingId = null;
  let draftVersion = 0;

  const ownerKey = context => context.owner ? JSON.stringify([context.owner, context.server]) : "";
  const numeric = key => key === "session_minutes" || key === "daily_minutes";
  const optionalTime = value => value === undefined || value === null ||
    typeof value === "string" && /^\d{4}-\d{2}-\d{2}T/.test(value) && Number.isFinite(Date.parse(value));
  const validValue = (key, value) => Object.hasOwn(labels, key) && typeof value === "string" && (numeric(key)
    ? value === value.trim() && /^[1-9][0-9]{0,3}$/.test(value) && Number(value) <= 1440
    : options[key] ? Object.hasOwn(options[key], value)
      : value.trim().length > 0 && Array.from(value).length <= 240);

  function valid(result) {
    return result && typeof result.enabled === "boolean" && Number.isSafeInteger(result.revision) && result.revision >= 0 &&
      Array.isArray(result.items) && result.items.every(item => typeof item.memory_id === "string" && !!item.memory_id &&
        validValue(item.key, item.value) && ["active", "pending"].includes(item.status) &&
        typeof item.source_excerpt === "string" && (item.source_session_id === null || typeof item.source_session_id === "string") &&
        ["auto", "manual"].includes(item.origin) && typeof item.updated_at === "string" &&
        (item.approval_status === undefined || ["accepted", "pending"].includes(item.approval_status)) &&
        (item.lifecycle_status === undefined || ["active", "needs_review", "expired"].includes(item.lifecycle_status)) &&
        optionalTime(item.review_at) && optionalTime(item.expires_at));
  }

  function report(message = "", error = false) {
    status.textContent = message;
    status.dataset.error = String(error);
  }

  function valueField(value = "") {
    const key = keyInput.value;
    const input = document.createElement(options[key] ? "select" : numeric(key) ? "input" : "textarea");
    input.id = "memoryValue";
    input.name = "value";
    input.required = true;
    if (options[key]) {
      for (const [code, label] of Object.entries(options[key])) {
        const option = document.createElement("option");
        option.value = code;
        option.textContent = label;
        input.append(option);
      }
    } else if (numeric(key)) {
      input.type = "number";
      input.min = "1";
      input.max = "1440";
      input.step = "1";
    } else {
      input.maxLength = 240;
      input.rows = 3;
    }
    if (value !== "") input.value = String(value);
    byId("memoryValueField").replaceChildren(input);
    byId("memoryValueHint").textContent = numeric(key) ? "请填写 1–1440 分钟的整数。"
      : key === "health" ? "最多 240 字。手动保存表示你确认助手可以使用这项信息。"
        : options[key] ? "选择适合你的偏好。" : "最多 240 字，请填写希望长期保留的目标。";
  }

  function resetDraft() {
    form.reset();
    editingId = null;
    draftVersion += 1;
    valueField();
    byId("memoryFormTitle").textContent = "新增记忆";
    cancel.hidden = true;
  }

  function current(ticket) {
    const context = client.context();
    return active && !suspended && ticket === generation && context.visible && ownerKey(context) === identity;
  }

  function invalidate() {
    generation += 1;
    controller?.abort();
    controller = null;
    waiting = false;
    active = false;
    needsLoad = true;
    report(pending ? "上次操作的结果尚未核对，返回后可继续核对。" : "");
    render();
  }

  function reset(nextIdentity) {
    invalidate();
    identity = nextIdentity;
    snapshot = null;
    pending = null;
    list.replaceChildren();
    resetDraft();
    report();
    render();
  }

  function render() {
    const locked = !active || waiting || Boolean(pending) || !snapshot || needsLoad;
    enabled.checked = snapshot?.enabled ?? false;
    enabled.disabled = locked;
    clear.disabled = locked;
    reload.disabled = !active || waiting;
    retry.hidden = !pending;
    retry.disabled = !active || waiting;
    fields.disabled = !active || !snapshot || needsLoad;
    save.disabled = locked;
    for (const button of list.querySelectorAll("button")) button.disabled = locked;
    panel.setAttribute("aria-busy", String(waiting));
  }

  function renderList() {
    list.replaceChildren();
    if (!snapshot) return;
    if (editingId && !snapshot.items.some(item => item.memory_id === editingId)) {
      editingId = null;
      byId("memoryFormTitle").textContent = "新增记忆";
      cancel.hidden = true;
    }
    if (!snapshot.items.length) {
      const empty = document.createElement("p");
      empty.textContent = "暂无记忆。你可以手动添加，或开启后在对话中逐步积累。";
      list.append(empty);
      return;
    }
    for (const item of snapshot.items) {
      const card = document.createElement("article");
      card.className = "memory-item";
      const heading = document.createElement("div");
      heading.className = "memory-item-header";
      const title = document.createElement("strong");
      title.textContent = labels[item.key];
      const badge = document.createElement("span");
      badge.className = "memory-badge";
      badge.dataset.pending = String(item.status === "pending");
      badge.textContent = item.status === "pending" || item.approval_status === "pending" ? "待确认"
        : item.lifecycle_status === "needs_review" ? "待复核" : item.lifecycle_status === "expired" ? "已过期"
          : item.lifecycle_status === "active" ? "当前有效" : "已保存（时效未核对）";
      heading.append(title, badge);
      const value = document.createElement("div");
      value.className = "memory-value";
      value.textContent = numeric(item.key) ? `${item.value} 分钟` : options[item.key]?.[item.value] ?? item.value;
      const source = document.createElement("p");
      source.className = "memory-source";
      source.textContent = item.origin === "manual" ? "来源：手动保存" : `对话原文：${item.source_excerpt}`;
      const controls = document.createElement("div");
      controls.className = "memories-controls";
      for (const [action, label] of [["confirm", "确认记住"], ["review", "确认仍然有效"], ["edit", "编辑"], ["delete", "删除"]]) {
        if (action === "confirm" && item.status !== "pending") continue;
        if (action === "review" && !(item.status === "active" && item.approval_status === "accepted" && item.lifecycle_status === "needs_review")) continue;
        const button = document.createElement("button");
        button.type = "button";
        button.className = "line-button";
        button.dataset.memoryAction = action;
        button.textContent = label;
        button.addEventListener("click", () => {
          if (!current(generation) || waiting || pending || needsLoad) return;
          if (action === "edit") {
            editingId = item.memory_id;
            draftVersion += 1;
            keyInput.value = item.key;
            valueField(item.value);
            byId("memoryFormTitle").textContent = "编辑记忆";
            cancel.hidden = false;
            byId("memoryValue").focus();
          } else if (action !== "delete" || window.confirm("删除这条记忆？删除后助手将不再使用它。")) {
            start(action, {memory_id: item.memory_id});
          }
        });
        controls.append(button);
      }
      card.append(heading, value, source);
      if (item.lifecycle_status === "expired") {
        const notice = document.createElement("p");
        notice.textContent = "已停止用于回答或规划；需要重新明确适用范围，复核不会自动续期。";
        card.append(notice);
      }
      card.append(controls);
      list.append(card);
    }
  }

  function beginRequest() {
    const requestController = new AbortController();
    controller = requestController;
    const timeout = setTimeout(() => requestController.abort(), 10000);
    return {signal: requestController.signal, clear: () => clearTimeout(timeout)};
  }

  function reflectsOperation(result, operation) {
    const body = JSON.parse(operation.payload);
    if (body.action === "settings") return result.enabled === body.enabled;
    if (body.action === "clear") return result.items.length === 0;
    if (body.action === "delete") return !result.items.some(item => item.memory_id === body.memory_id);
    if (body.action === "review") return result.items.some(item => item.memory_id === body.memory_id &&
      item.status === "active" && item.approval_status === "accepted" && item.lifecycle_status === "active");
    return result.items.some(item => item.status === "active" && (body.action === "confirm"
      ? item.memory_id === body.memory_id
      : item.origin === "manual" && (!body.memory_id || item.memory_id === body.memory_id) && item.key === body.key && item.value === body.value));
  }

  async function load(message = "") {
    if (!current(generation) || waiting) return;
    const ticket = generation;
    const request = beginRequest();
    waiting = true;
    report("正在读取记忆…");
    render();
    try {
      const result = await client.api(endpoint, {cache: "no-store", signal: request.signal});
      if (!current(ticket)) return;
      if (!valid(result)) throw new Error("Invalid memory snapshot");
      snapshot = result;
      needsLoad = false;
      renderList();
      report(message || (pending ? "已刷新当前记忆，请核对上次操作的结果。" : "记忆已刷新。"));
    } catch {
      if (current(ticket)) report("读取失败，请检查连接后重试。", true);
    } finally {
      request.clear();
      if (current(ticket)) { waiting = false; controller = null; render(); }
    }
  }

  async function write() {
    if (!pending || waiting || !current(generation)) return;
    const ticket = generation;
    const operation = pending;
    const request = beginRequest();
    let conflict = false;
    waiting = true;
    report("正在核对操作结果…");
    render();
    try {
      const result = await client.api(`${endpoint}/operations`, {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: operation.payload, signal: request.signal,
      });
      if (!current(ticket)) return;
      if (!valid(result) || result.revision <= operation.baseRevision) throw new Error("Invalid memory receipt");
      snapshot = result;
      pending = null;
      needsLoad = false;
      renderList();
      window.CampusFlowMemoryProposals?.refresh();
      const reflected = reflectsOperation(result, operation);
      const newerDraft = draftVersion !== operation.draftVersion;
      if (reflected && operation.action === "save" && !newerDraft) resetDraft();
      const messages = {save: "记忆已保存。", confirm: "已确认这条记忆。", review: "已复核这条记忆。", delete: "记忆已删除。",
        clear: "记忆已清空。", settings: result.enabled ? "长期记忆已开启。" : "长期记忆已关闭。"};
      report(!reflected ? "已显示服务器当前记忆。其他位置可能随后修改了内容，请核对；你的输入仍保留。"
        : messages[operation.action] + (operation.action === "save" && newerDraft ? "新的输入仍保留，尚未保存。" : ""));
    } catch (error) {
      if (!current(ticket)) return;
      if (error.status === 409) {
        pending = null;
        needsLoad = true;
        conflict = true;
        report("记忆已在其他位置更新，正在刷新；你的输入会保留。", true);
      } else if (error.status >= 400 && error.status < 500 && ![408, 429].includes(error.status)) {
        pending = null;
        report("操作未保存，请检查登录状态和输入后重试。", true);
      } else {
        report("暂时无法确认结果。请恢复连接后核对上次操作；新的输入会保留。", true);
      }
    } finally {
      request.clear();
      if (current(ticket)) {
        waiting = false;
        controller = null;
        render();
        if (conflict) void load("已刷新其他位置的修改。你的输入仍保留，请核对后重新保存。");
      }
    }
  }

  function start(action, values = {}) {
    if (!current(generation) || waiting || pending || !snapshot || needsLoad) return;
    const body = {operation_id: client.uuid(), base_revision: snapshot.revision, action, ...values};
    pending = {payload: JSON.stringify(body), action, baseRevision: snapshot.revision, draftVersion};
    void write();
  }

  function sync() {
    const context = client.context();
    const nextIdentity = ownerKey(context);
    if (suspended && nextIdentity === identity) return;
    suspended = false;
    if (nextIdentity !== identity) reset(nextIdentity);
    if (!nextIdentity || !context.visible) {
      if (active) invalidate();
      return;
    }
    if (!active) {
      active = true;
      render();
      void load();
    }
  }

  keyInput.addEventListener("change", () => { draftVersion += 1; valueField(); });
  form.addEventListener("input", () => { draftVersion += 1; });
  form.addEventListener("submit", event => {
    event.preventDefault();
    if (!current(generation) || waiting || pending || needsLoad || !snapshot) return;
    const key = keyInput.value;
    const field = byId("memoryValue");
    const value = field.value.trim();
    if (!validValue(key, value)) {
      report(numeric(key) ? "请填写 1–1440 分钟的整数。" : "请填写有效内容，文字最多 240 字。", true);
      return;
    }
    start("save", {...(editingId ? {memory_id: editingId} : {}), key, value});
  });
  cancel.addEventListener("click", resetDraft);
  enabled.addEventListener("change", () => start("settings", {enabled: enabled.checked}));
  clear.addEventListener("click", () => {
    if (current(generation) && !clear.disabled && window.confirm("清空全部已保存和待确认的记忆？长期记忆开关将保持当前状态。")) start("clear");
  });
  reload.addEventListener("click", () => void load());
  retry.addEventListener("click", () => void write());
  document.addEventListener("visibilitychange", sync);
  window.addEventListener("pagehide", invalidate);
  window.addEventListener("pageshow", sync);
  window.CampusFlowMemories = {sync, refresh: () => void load(), suspend: () => { reset(ownerKey(client.context())); suspended = true; }};
  resetDraft();
  render();
  sync();
})();
