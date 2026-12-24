(() => {
  "use strict";
  const app = window.CampusFlowWorkspace;
  const list = document.getElementById("countdownList");
  if (!app || !list) return;

  const endpoint = "/api/v1/toolkit/countdowns";
  const categories = new Map([["exam", "考试"], ["deadline", "截止"], ["event", "活动"], ["holiday", "假期"]]);
  const byId = id => document.getElementById(id);
  const preview = byId("todayCountdown");
  const status = byId("countdownStatus");
  const refresh = byId("countdownRefresh");
  const exams = byId("countdownExams");
  const examStatus = byId("countdownExamStatus");
  const sync = byId("countdownSync");
  const add = byId("countdownAdd");
  const dialog = byId("countdownDialog");
  const form = byId("countdownForm");
  const fields = form.querySelector("fieldset");
  const save = byId("countdownSave");
  const cancel = byId("countdownCancel");
  const error = byId("countdownError");
  const confirm = byId("countdownConfirm");
  const filters = [...document.querySelectorAll("[data-cd-filter]")];
  let owner, tab, read, editor, rollover;
  let items = [];
  let revision = 0;
  let busy = false;
  let loadFailed = false;
  let filter = "all";

  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  };
  function button(label, fn, cls = "line-button") {
    const node = el("button", cls, label);
    node.type = "button";
    node.addEventListener("click", fn);
    return node;
  }
  const today = () => new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit",
  }).format(new Date());
  const label = days => days === 0 ? "就是今天" : days > 0 ? "还有 " + days + " 天" : "已过 " + -days + " 天";
  const valid = item => item && typeof item.countdown_id === "string" && item.countdown_id &&
    typeof item.title === "string" && /^\d{4}-\d{2}-\d{2}$/.test(item.target_date) &&
    categories.has(item.category) && typeof item.note === "string" &&
    (item.source === undefined || (item.source === "hduhelp" && item.category === "exam" &&
      [item.exam_time, item.classroom, item.seat].every(v => typeof v === "string"))) &&
    Number.isSafeInteger(item.days_left) && typeof item.pinned === "boolean";
  const active = () => owner && (tab === "today" || tab === "countdowns");
  const current = ticket => ticket === revision && owner && owner === app.user()?.user_id;

  function showPreview(message = "") {
    preview.hidden = false;
    const next = items.find(item => item.days_left >= 0);
    const open = button("倒数日", () => app.open("countdowns"), "cd-link");
    open.append(el("span", "", "查看全部 ›"));
    preview.replaceChildren(open);
    if (message || !next) {
      preview.append(message ? el("p", "cd-hint", message) :
        button("＋ 添加重要日期", () => { app.open("countdowns"); edit(); }, "cd-quick"));
      return;
    }
    const summary = el("div", "cd-preview");
    const copy = el("div", "cd-copy");
    copy.append(el("strong", "", next.title), el("span", "", next.target_date + " · " + (next.exam_time || categories.get(next.category))));
    summary.append(copy, el("strong", "cd-days", label(next.days_left)));
    preview.append(summary);
  }

  function row(item) {
    const card = el("article", "cd-entry");
    card.dataset.id = item.countdown_id;
    card.dataset.category = item.category;
    const [, month, day] = item.target_date.split("-");
    const calendar = el("time", "cd-date");
    calendar.dateTime = item.target_date;
    calendar.setAttribute("aria-hidden", "true");
    calendar.append(el("span", "", Number(month) + " 月"), el("strong", "", day));
    const copy = el("div", "cd-copy");
    const title = el("h2", "", item.title);
    const meta = el("span", "cd-meta", categories.get(item.category) + " · " + item.target_date);
    if (item.pinned) meta.append(el("b", "", "置顶"));
    copy.append(title, meta);
    const days = el("strong", item.days_left < 0 ? "cd-days past" : "cd-days", label(item.days_left));
    if (item.source === "hduhelp") {
      card.classList.add("cd-exam");
      title.append(el("span", "cd-badge", "HDUHelp"));
      meta.append(el("strong", "", item.exam_time || "时间待定"));
      const room = item.classroom || "考场待定";
      copy.append(el("p", "", room + (item.seat ? " · 座位 " + item.seat : "")));
      card.append(calendar, copy, days);
      return card;
    }
    if (item.note) copy.append(el("p", "", item.note));
    const actions = el("div", "cd-actions");
    const pin = button(item.pinned ? "取消置顶" : "置顶", () => write("PATCH", item, { pinned: !item.pinned }));
    pin.dataset.pin = "";
    const change = button("编辑", () => edit(item));
    const remove = button("删除", () => edit(item, true), "line-button danger");
    for (const action of [pin, change, remove]) {
      action.setAttribute("aria-label", action.textContent + "「" + item.title + "」");
      actions.append(action);
    }
    card.append(calendar, copy, days, actions);
    return card;
  }

  function render() {
    showPreview();
    filters.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.cdFilter === filter)));
    const matches = items.filter(i => filter === "all" ||
      (filter === "exam" ? i.category === "exam" : filter === "past" ? i.days_left < 0 : i.days_left >= 0));
    status.textContent = matches.length ? matches.length + " 项 · 按北京时间计算" : "";
    list.replaceChildren(...matches.map(row));
    if (!matches.length) {
      const empty = el("div", "cd-empty");
      empty.append(el("h2", "", filter === "exam" ? "暂无考试倒数日" : items.length ? "这段时间没有倒数日" : "还没有倒数日"),
        el("p", "", items.length ? "换个筛选条件看看。" : "记下下一场考试、答辩或假期，最近的日期会出现在「今日」。"));
      if (items.length) empty.append(button("查看全部", () => { filter = "all"; render(); }));
      list.append(empty);
    }
  }

  // A suspended tab can miss midnight. Re-read server day offsets on return.
  function schedule() {
    clearTimeout(rollover);
    if (!active()) return;
    const midnight = Date.parse(today() + "T00:00:00+08:00") + 86400000;
    rollover = setTimeout(() => load(), Math.max(1000, midnight - Date.now() + 500));
  }

  function showExamStatus(message = "", canSync = false) {
    exams.hidden = !message;
    examStatus.textContent = message;
    sync.hidden = !canSync;
  }

  async function load(syncExams = false) {
    if (!active() || busy || document.hidden) return;
    read?.abort();
    const request = new AbortController();
    read = request;
    const timeout = setTimeout(() => request.abort(), 12000);
    const ticket = ++revision;
    refresh.disabled = sync.disabled = true;
    status.textContent = syncExams ? "正在同步考试安排…" : "正在读取倒数日…";
    try {
      const path = endpoint + (syncExams ? "/refresh-exams" : "?include_exams=true");
      const result = await app.api(path, {
        method: syncExams ? "POST" : "GET", cache: "no-store", signal: request.signal,
      });
      if (!current(ticket)) return;
      const legacy = Array.isArray(result);
      const entries = legacy ? result : result.items;
      if (!Array.isArray(entries) || !entries.every(valid)) throw new Error();
      if (legacy) showExamStatus();
      else showExamStatus(result.exam_message, result.can_refresh_exams === true);
      items = entries; // Already ordered by pin, calendar date and exam time.
      loadFailed = false;
      render();
      return ticket;
    } catch (failure) {
      if (!current(ticket)) return;
      if (syncExams && ![401, 403].includes(failure.status)) {
        showExamStatus("同步失败，仍显示上次读取的安排。请稍后重试。", true);
        render();
        return;
      }
      showExamStatus();
      loadFailed = true;
      const hint = failure.status === 404 ? "当前服务尚未支持倒数日" : "暂时无法读取倒数日";
      items = [];
      list.replaceChildren(button("重试", () => load(), "wf-button"));
      status.textContent = hint;
      showPreview(hint);
    } finally {
      clearTimeout(timeout);
      if (current(ticket)) {
        refresh.disabled = sync.disabled = false;
        filters.forEach(b => { b.disabled = loadFailed; });
        schedule();
      }
    }
  }

  function edit(item = null, deleting = false) {
    if (!owner || busy || dialog.open) return;
    editor = { item, deleting };
    fields.hidden = deleting;
    confirm.hidden = !deleting;
    confirm.textContent = deleting ? "确定删除「" + item.title + "」？删除后无法恢复。" : "";
    byId("countdownHeading").textContent = deleting ? "删除倒数日" : item ? "编辑倒数日" : "新增倒数日";
    save.textContent = deleting ? "确认删除" : "保存";
    save.classList.toggle("danger", deleting);
    error.textContent = "";
    const f = form.elements;
    f.namedItem("title").value = item?.title ?? "";
    f.target_date.value = item?.target_date ?? today();
    f.category.value = item?.category ?? "event";
    f.note.value = item?.note ?? "";
    f.pinned.checked = item?.pinned ?? false;
    dialog.showModal();
    (deleting ? cancel : f.namedItem("title")).focus();
  }

  function lock(value) {
    busy = value;
    for (const control of [save, cancel, fields, refresh, sync, add, ...filters, ...list.querySelectorAll("button")]) {
      control.disabled = value || (loadFailed && filters.includes(control));
    }
  }

  async function write(method, item, body) {
    if (busy || owner !== app.user()?.user_id || !owner) return;
    const ticket = ++revision;
    read?.abort();
    lock(true);
    error.textContent = "";
    try {
      const path = item ? endpoint + "/" + encodeURIComponent(item.countdown_id) : endpoint;
      const result = await app.api(path, {
        method, signal: AbortSignal.timeout(12000),
        ...(body && { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
      });
      if (!current(ticket)) return;
      if (method !== "DELETE" && (!valid(result) || (item && result.countdown_id !== item.countdown_id))) {
        throw new Error("保存结果无法确认，请刷新后核对。");
      }
      const inDialog = dialog.open;
      if (inDialog) dialog.close();
      if (inDialog && method !== "DELETE") filter = "all";
      app.toast(method === "DELETE" ? "倒数日已删除" : "倒数日已保存");
      lock(false);
      const loaded = await load();
      if (!current(loaded) || tab !== "countdowns" || dialog.open) return;
      const target = [...list.children].find(card => card.dataset.id === result?.countdown_id);
      (target?.querySelector("[data-pin]") ?? add).focus();
    } catch (failure) {
      if (!current(ticket)) return;
      const message = failure.status === 404 ? "服务未更新或记录已删除，请刷新核对。" :
        failure.status ? failure.message : "未能确认保存结果，请先刷新核对。";
      if (dialog.open) error.textContent = message;
      else status.textContent = message;
    } finally {
      if (current(ticket)) lock(false);
    }
  }

  form.addEventListener("submit", event => {
    event.preventDefault();
    if (!editor || busy) return;
    const { item, deleting } = editor;
    if (deleting) return void write("DELETE", item);
    const f = form.elements;
    const title = f.namedItem("title").value.replace(/[\s\u001c-\u001f\u0085]+/gu, " ").trim();
    const note = f.note.value.trim();
    if (!title) error.textContent = "请填写名称。";
    else if ([...title].length > 60) error.textContent = "名称最多 60 个字。";
    else if ([...note].length > 200) error.textContent = "备注最多 200 个字。";
    else if (!f.target_date.value || !f.target_date.validity.valid) error.textContent = "请填写有效日期。";
    else void write(item ? "PATCH" : "POST", item, {
      title, target_date: f.target_date.value, category: f.category.value, note, pinned: f.pinned.checked,
    });
  });
  dialog.addEventListener("cancel", event => { if (busy) event.preventDefault(); });
  dialog.addEventListener("close", () => {
    if (dialog.open) return;
    editor = null;
    form.reset();
  });
  cancel.addEventListener("click", () => dialog.close());
  add.addEventListener("click", () => edit());
  refresh.addEventListener("click", () => load());
  sync.addEventListener("click", () => load(true));
  filters.forEach(b => b.addEventListener("click", () => { filter = b.dataset.cdFilter; render(); }));
  document.addEventListener("campusflow:desktop-view", event => {
    const { userId, tab: next } = event.detail;
    if (owner !== userId) {
      revision++;
      read?.abort();
      owner = userId;
      loadFailed = false;
      items = [];
      filter = "all";
      if (dialog.open) dialog.close();
      lock(false);
      status.textContent = "";
      showExamStatus();
      list.replaceChildren();
      preview.replaceChildren();
      preview.hidden = true;
    }
    tab = next;
    if (active()) void load();
    else clearTimeout(rollover);
  });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && !dialog.open) void load(); });
})();
