(() => {
  const client = window.CampusFlowMemoriesClient;
  const byId = id => document.getElementById(id);
  const panel = byId("experiencesPanel");
  if (!client || !panel) return;
  const enabled = byId("experienceEnabled"), reload = byId("experiencesReload");
  const retry = byId("experiencesRetry"), clear = byId("experiencesClear");
  const status = byId("experiencesStatus"), list = byId("experiencesList");
  const observations = byId("experienceObservations"), form = byId("experienceFeedbackForm");
  const fields = byId("experienceFeedbackFields"), sourceInput = byId("experienceSource");
  const feedbackInput = byId("experienceFeedback"), save = byId("experienceSave");
  const endpoint = "/api/v1/experiences";
  const feedbackLabels = {suitable: "合适", too_long: "太长", too_short: "太短", unknown: "未知"};
  const statusLabels = {observing: "观察中", candidate: "待确认", confirmed: "已确认", needs_review: "待核对"};
  const snapshotKeys = ["enabled", "memory_enabled", "revision", "items", "observations", "sources"];
  const itemKeys = ["experience_id", "scope_id", "scope_label", "target_minutes", "sample_count", "suitable_count",
    "too_long_count", "too_short_count", "unknown_count", "day_count", "status", "summary", "updated_at", "expires_at"];
  const sourceKeys = ["record_id", "task_id", "task_title", "record_revision", "task_version", "target_minutes", "ended_at"];
  const observationKeys = ["observation_id", "experience_id", "record_id", "task_id", "task_title", "target_minutes", "feedback", "observed_at"];
  let identity = "", active = false, suspended = false, waiting = false, needsLoad = true;
  let snapshot = null, pending = null, generation = 0, controller = null, draftSource = null;
  const memoryRequests = new Set();
  const ownerKey = context => context.owner ? JSON.stringify([context.owner, context.server]) : "";
  const integer = value => Number.isSafeInteger(value) && value >= 0;
  const text = value => typeof value === "string" && value.trim().length > 0;
  const minutes = value => Number.isSafeInteger(value) && value >= 1 && value <= 1440;
  const time = value => {
    if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(value) || !Number.isFinite(Date.parse(value))) return false;
    const day = new Date(`${value.slice(0, 10)}T00:00:00Z`);
    return Number.isFinite(day.getTime()) && day.toISOString().slice(0, 10) === value.slice(0, 10);
  };
  const keys = (value, expected) => value && typeof value === "object" && !Array.isArray(value) &&
    Object.keys(value).length === expected.length && expected.every(key => Object.hasOwn(value, key));
  const unique = (rows, key) => new Set(rows.map(row => row[key])).size === rows.length;

  function valid(result) {
    if (!keys(result, snapshotKeys) || typeof result.enabled !== "boolean" || typeof result.memory_enabled !== "boolean" ||
      !integer(result.revision) || !Array.isArray(result.items) || !Array.isArray(result.sources) || !Array.isArray(result.observations)) return false;
    if (!result.items.every(item => keys(item, itemKeys) && text(item.experience_id) && text(item.scope_id) && text(item.scope_label) &&
      minutes(item.target_minutes) && ["sample_count", "suitable_count", "too_long_count", "too_short_count", "unknown_count", "day_count"].every(key => integer(item[key])) &&
      item.sample_count === item.suitable_count + item.too_long_count + item.too_short_count + item.unknown_count &&
      item.day_count <= item.sample_count && typeof item.status === "string" && Object.hasOwn(statusLabels, item.status) &&
      text(item.summary) && time(item.updated_at) && time(item.expires_at))) return false;
    if (!result.sources.every(source => keys(source, sourceKeys) && text(source.record_id) && text(source.task_id) && text(source.task_title) &&
      integer(source.record_revision) && source.record_revision > 0 && integer(source.task_version) && source.task_version > 0 &&
      minutes(source.target_minutes) && time(source.ended_at))) return false;
    if (!result.observations.every(observation => keys(observation, observationKeys) && text(observation.observation_id) && text(observation.experience_id) &&
      text(observation.record_id) && text(observation.task_id) && text(observation.task_title) && minutes(observation.target_minutes) &&
      typeof observation.feedback === "string" && Object.hasOwn(feedbackLabels, observation.feedback) && time(observation.observed_at))) return false;
    return unique(result.items, "experience_id") && unique(result.sources, "record_id") && unique(result.observations, "observation_id") &&
      unique(result.observations, "record_id") && result.observations.every(observation => {
        const source = result.sources.find(row => row.record_id === observation.record_id);
        const item = result.items.find(row => row.experience_id === observation.experience_id);
        return item?.target_minutes === observation.target_minutes &&
          (!source || source.task_id === observation.task_id && source.target_minutes === observation.target_minutes);
      });
  }

  function report(message = "", error = false) {
    status.textContent = message;
    status.dataset.error = String(error);
  }

  function node(tag, value, className = "") {
    const element = document.createElement(tag);
    element.textContent = value;
    if (className) element.className = className;
    return element;
  }

  function current(ticket) {
    const context = client.context();
    return active && !suspended && memoryRequests.size === 0 && ticket === generation && context.visible &&
      !panel.closest("[hidden]") && ownerKey(context) === identity;
  }

  function usable() { return current(generation) && !waiting && !pending && snapshot && !needsLoad; }

  function render() {
    const locked = !usable();
    enabled.checked = snapshot?.enabled ?? false;
    enabled.disabled = locked || !snapshot?.memory_enabled && !snapshot?.enabled;
    clear.disabled = locked;
    reload.disabled = !current(generation) || waiting;
    retry.hidden = !pending;
    retry.disabled = !current(generation) || waiting || needsLoad;
    fields.disabled = locked || !snapshot?.enabled || !snapshot?.memory_enabled || !snapshot?.sources.length;
    save.disabled = fields.disabled;
    for (const button of list.querySelectorAll("button")) button.disabled = locked ||
      button.dataset.experienceAction === "confirm" && (!snapshot?.enabled || !snapshot?.memory_enabled);
    for (const button of observations.querySelectorAll("button")) {
      button.disabled = locked || button.dataset.experienceAction === "correct" &&
        (!snapshot?.enabled || !snapshot?.memory_enabled || !snapshot?.sources.some(row => row.record_id === button.dataset.recordId));
    }
    panel.setAttribute("aria-busy", String(waiting || memoryRequests.size > 0));
  }

  const sameSource = (left, right) => Boolean(left && right &&
    sourceKeys.every(key => left[key] === right[key]));

  function sourceOptions() {
    const selected = snapshot?.sources.find(source => source.record_id === draftSource?.record_id);
    const preserved = sameSource(draftSource, selected);
    const placeholder = node("option", "请选择专注记录");
    placeholder.value = "";
    sourceInput.replaceChildren(placeholder);
    for (const source of snapshot?.sources ?? []) {
      const observation = snapshot.observations.find(row => row.record_id === source.record_id);
      const option = node("option", `${source.task_title} · ${source.target_minutes} 分钟 · ${source.ended_at}${observation ? ` · 已反馈：${feedbackLabels[observation.feedback]}` : ""}`);
      option.value = source.record_id;
      sourceInput.append(option);
    }
    sourceInput.value = preserved ? selected.record_id : "";
    if (!preserved) { draftSource = null; feedbackInput.value = ""; }
    byId("experienceSourceHint").textContent = !snapshot ? "请读取当前经验。"
      : !snapshot.memory_enabled ? "请先开启长期记忆，才能积累和使用规划经验。"
        : !snapshot.enabled ? "开启经验积累后，新结束的专注记录才可作为来源；历史记录不会自动回填。"
          : snapshot.sources.length ? "选择实际结束的记录并明确反馈；再次提交同一记录会修正原反馈，不会增加独立任务数。"
            : "暂无符合条件的已结束记录。请在开启经验积累后结束新的专注记录；历史记录不会自动回填，旧反馈来源发生变化后也可能撤出。";
  }

  function actionButton(action, label, values) {
    const button = node("button", label, "line-button");
    button.type = "button";
    button.dataset.experienceAction = action;
    if (values.record_id) button.dataset.recordId = values.record_id;
    button.addEventListener("click", () => {
      if (!usable() || button.disabled) return;
      if (action === "correct") {
        const source = snapshot.sources.find(row => row.record_id === values.record_id);
        if (!source || !snapshot.enabled || !snapshot.memory_enabled) return;
        sourceInput.value = source.record_id;
        draftSource = {...source};
        feedbackInput.value = "";
        feedbackInput.focus();
        report("请选择修正后的反馈；保存将替换这条记录的原反馈。");
        return;
      }
      if (action === "delete" && !window.confirm("删除这条规划经验及其反馈证据？相关规划将不再使用它。")) return;
      if (action === "delete_feedback" && !window.confirm("移除这条反馈证据？相关经验会重新核对或撤出规划上下文。")) return;
      start(action, values);
    });
    return button;
  }

  function renderData() {
    list.replaceChildren(); observations.replaceChildren();
    sourceOptions();
    if (!snapshot) return;
    if (!snapshot.items.length) list.append(node("p", "暂无规划经验。明确反馈会先积累为观察，达到条件后等待你确认。"));
    for (const item of snapshot.items) {
      const card = document.createElement("article");
      card.className = "memory-item";
      const heading = node("div", "", "memory-item-header");
      heading.append(node("strong", `${item.scope_label} · ${item.target_minutes} 分钟`), node("span", statusLabels[item.status], "memory-badge"));
      card.append(heading, node("p", `${item.sample_count} 个独立任务 · ${item.day_count} 天 · 合适 ${item.suitable_count} · 太长 ${item.too_long_count} · 太短 ${item.too_short_count} · 未知 ${item.unknown_count}`, "experience-counts"),
        node("p", item.summary, "experience-summary"), node("p", `更新：${item.updated_at} · 到期：${item.expires_at}`));
      const evidence = node("ul", "", "experience-evidence");
      for (const observation of snapshot.observations.filter(row => row.experience_id === item.experience_id)) {
        evidence.append(node("li", `${observation.task_title} · ${observation.target_minutes} 分钟 · ${feedbackLabels[observation.feedback]} · ${observation.observed_at}`));
      }
      if (evidence.children.length) card.append(evidence);
      const controls = node("div", "", "memories-controls");
      if (["candidate", "needs_review"].includes(item.status)) controls.append(actionButton("confirm", "确认当前证据", {experience_id: item.experience_id}));
      controls.append(actionButton("delete", "删除经验", {experience_id: item.experience_id}));
      card.append(controls); list.append(card);
    }
    if (!snapshot.observations.length) observations.append(node("p", "暂无反馈证据。未知反馈会单独保留，不视为失败。"));
    for (const observation of snapshot.observations) {
      const card = node("article", "", "memory-item");
      card.append(node("strong", observation.task_title), node("p", `${observation.target_minutes} 分钟 · ${feedbackLabels[observation.feedback]} · ${observation.observed_at}`, "experience-summary"));
      const controls = node("div", "", "memories-controls");
      controls.append(actionButton("correct", "修正反馈", {record_id: observation.record_id}),
        actionButton("delete_feedback", "移除证据", {observation_id: observation.observation_id}));
      card.append(controls); observations.append(card);
    }
  }

  function invalidate() {
    generation += 1;
    controller?.abort(); controller = null;
    waiting = false; active = false; needsLoad = true;
    snapshot = null;
    renderData(); render();
  }

  function reset(nextIdentity) {
    memoryRequests.clear();
    invalidate(); identity = nextIdentity; pending = null;
    sourceInput.value = ""; feedbackInput.value = "";
    report(); render();
  }

  function requestScope() {
    const requestController = new AbortController();
    controller = requestController;
    const timeout = setTimeout(() => requestController.abort(), 10000);
    return {signal: requestController.signal, clear: () => clearTimeout(timeout)};
  }

  async function load(message = "") {
    if (!current(generation) || waiting) return;
    const ticket = generation, request = requestScope();
    waiting = true; needsLoad = true;
    report("正在读取规划经验…"); render();
    try {
      const result = await client.api(endpoint, {cache: "no-store", signal: request.signal});
      if (!current(ticket)) return;
      if (!valid(result)) throw new Error("Invalid experience snapshot");
      snapshot = result; needsLoad = false;
      renderData(); report(message || (pending ? "已刷新当前经验；请核对上次操作，核对使用原操作 ID。" : "规划经验已刷新。"));
    } catch {
      if (current(ticket)) {
        snapshot = null; renderData();
        report("读取失败，请检查连接后刷新经验。", true);
      }
    } finally {
      request.clear();
      if (current(ticket)) { waiting = false; controller = null; render(); }
    }
  }

  function reflected(result, operation) {
    const body = JSON.parse(operation.payload);
    if (body.action === "settings") return result.enabled === body.enabled;
    if (body.action === "feedback") return result.observations.some(row => row.record_id === body.record_id && row.feedback === body.feedback);
    if (body.action === "delete_feedback") return !result.observations.some(row => row.observation_id === body.observation_id);
    if (body.action === "clear") return !result.items.length && !result.observations.length;
    if (body.action === "delete") return !result.items.some(row => row.experience_id === body.experience_id);
    return result.items.some(row => row.experience_id === body.experience_id && row.status === "confirmed");
  }

  async function write() {
    if (!pending || waiting || !current(generation) || needsLoad) return;
    const ticket = generation, operation = pending, request = requestScope();
    let conflict = false;
    waiting = true; report("正在核对规划经验操作…"); render();
    try {
      const result = await client.api(`${endpoint}/operations`, {method: "POST", headers: {"Content-Type": "application/json"}, body: operation.payload, signal: request.signal});
      if (!current(ticket)) return;
      if (!valid(result) || result.revision <= operation.baseRevision) throw new Error("Invalid experience receipt");
      snapshot = result; pending = null; needsLoad = false;
      const applied = reflected(result, operation);
      if (applied && operation.action === "feedback") feedbackInput.value = "";
      renderData();
      const messages = {settings: result.enabled ? "经验积累已开启。" : "经验积累已关闭。", feedback: "反馈已记录。", delete_feedback: "反馈证据已移除。", confirm: "已确认当前证据。", delete: "规划经验已删除。", clear: "规划经验及反馈证据已清空。"};
      report(applied ? messages[operation.action] : "已显示服务器当前经验。其他位置可能随后修正或清除了证据，请核对当前内容。");
    } catch (error) {
      if (!current(ticket)) return;
      if (error.status === 409) {
        pending = null; needsLoad = true; conflict = true;
        report("来源或经验已变化，正在刷新。请核对后重新选择并反馈。", true);
      } else if (error.status >= 400 && error.status < 500 && ![408, 429].includes(error.status)) {
        pending = null;
        report("操作被拒绝，未记录此次修改。请检查登录状态或刷新后重试。", true);
      } else report("暂时无法确认操作结果。请恢复连接后核对上次经验操作；核对会使用同一请求。", true);
    } finally {
      request.clear();
      if (current(ticket)) {
        waiting = false; controller = null; render();
        if (conflict) void load("已刷新来源和经验。请核对当前记录后重新反馈。");
      }
    }
  }

  function start(action, values = {}) {
    if (!usable()) return;
    if ((action === "settings" && values.enabled || ["feedback", "confirm"].includes(action)) &&
      !snapshot.memory_enabled) return;
    if (["feedback", "confirm"].includes(action) && !snapshot.enabled) return;
    const body = {operation_id: client.uuid(), base_revision: snapshot.revision, action, ...values};
    pending = {payload: JSON.stringify(body), baseRevision: snapshot.revision, action};
    void write();
  }

  function sync() {
    const context = client.context(), nextIdentity = ownerKey(context);
    if (suspended && nextIdentity === identity) return;
    suspended = false;
    if (nextIdentity !== identity) reset(nextIdentity);
    if (!nextIdentity || !context.visible || panel.closest("[hidden]") || memoryRequests.size > 0) {
      if (active) invalidate();
      return;
    }
    if (!active) { active = true; render(); void load(); }
  }

  form.addEventListener("submit", event => {
    event.preventDefault();
    if (!usable() || !snapshot.enabled || !snapshot.memory_enabled) return;
    const source = snapshot.sources.find(row => row.record_id === sourceInput.value);
    const feedback = feedbackInput.value;
    if (!sameSource(draftSource, source) || !Object.hasOwn(feedbackLabels, feedback)) { report("请选择当前可用的专注记录，并明确选择反馈。", true); return; }
    start("feedback", {record_id: source.record_id, expected_record_revision: source.record_revision, expected_task_version: source.task_version, feedback});
  });
  sourceInput.addEventListener("change", () => {
    const source = snapshot?.sources.find(row => row.record_id === sourceInput.value);
    if (!sameSource(draftSource, source)) feedbackInput.value = "";
    draftSource = source ? {...source} : null;
  });
  enabled.addEventListener("change", () => { const value = enabled.checked; start("settings", {enabled: value}); render(); });
  clear.addEventListener("click", () => {
    if (usable() && window.confirm("清空全部规划经验和反馈证据？此操作仅清空经验，经验积累开关保持当前状态。")) start("clear");
  });
  reload.addEventListener("click", () => void load());
  retry.addEventListener("click", () => void write());
  document.addEventListener("visibilitychange", sync);
  window.addEventListener("pagehide", invalidate);
  window.addEventListener("pageshow", sync);
  window.CampusFlowExperiences = {
    sync, refresh: () => void load(),
    suspend: () => { reset(ownerKey(client.context())); suspended = true; },
    memoryChanging: () => {
      const nextIdentity = ownerKey(client.context());
      if (nextIdentity !== identity) reset(nextIdentity);
      const token = {};
      memoryRequests.add(token);
      invalidate(); report("正在核对长期记忆，请稍后核对经验。");
      return token;
    },
    memoryChanged: token => { memoryRequests.delete(token); sync(); },
  };
  renderData(); render(); sync();
})();
