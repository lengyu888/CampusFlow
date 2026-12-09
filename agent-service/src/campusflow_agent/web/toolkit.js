/* Study toolkit pages: 倒数日, 习惯, 成绩, plus the two compact cards on 今日.
   Data lives on the CampusFlow account (see /api/v1/toolkit), so every client shows the same records. */
(() => {
  "use strict";
  const app = window.CampusFlowApp || window.CampusFlowWindows;
  if (!app) return;

  const roots = {
    countdown: document.getElementById("countdownRoot"),
    habits: document.getElementById("habitsRoot"),
    grades: document.getElementById("gradesRoot"),
  };
  const todayCountdown = document.getElementById("todayCountdownCard");
  const todayHabits = document.getElementById("todayHabitsCard");
  if (!roots.countdown || !roots.habits || !roots.grades) return;

  const json = (method, body) => ({ method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const dayKey = new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Shanghai" });
  const longDate = new Intl.DateTimeFormat("zh-CN", { month: "long", day: "numeric", weekday: "short", timeZone: "UTC" });
  const fullDate = new Intl.DateTimeFormat("zh-CN", { year: "numeric", month: "long", day: "numeric", weekday: "short", timeZone: "UTC" });
  const asDate = (value) => new Date(`${value}T00:00:00Z`);
  const CATEGORIES = { exam: "考试", deadline: "截止", event: "日程", holiday: "假期" };
  const SCALES = { five: "5 分制（(分数−50)/10）", standard4: "标准 4 分制", pku4: "北大 4 分制" };
  const HUES = [1, 2, 3, 4, 5, 6];

  let owner = null;
  let activeTab = "";
  let epoch = 0;
  const data = { countdowns: null, habits: null, grades: null };
  let scale = localStorage.getItem("campusflow.gpa-scale") || "five";
  if (!SCALES[scale]) scale = "five";
  let semesterFilter = "";
  const editing = { countdown: null, habit: null, grade: null };
  const formOpen = { countdown: false, habit: false, grade: false };
  const rootFor = { countdown: "countdown", habit: "habits", grade: "grades" };

  function showForm(kind) {
    const root = roots[rootFor[kind]];
    root.closest(".app-stage")?.scrollTo({ top: 0, behavior: "smooth" });
    root.querySelector(".tk-form input:not([type=checkbox])")?.focus({ preventScroll: true });
  }

  // The page's single primary action: open the form, or close it again.
  function addButton(kind, label, rerender) {
    const open = Boolean(formOpen[kind] || editing[kind]);
    return h("button", {
      class: `tk-button${open ? "" : " primary"}`, type: "button", "aria-expanded": String(open),
      onclick: () => {
        formOpen[kind] = !open;
        if (open) editing[kind] = null;
        rerender();
        if (!open) showForm(kind);
      },
    }, open ? "收起" : label);
  }

  function edit(kind, item, rerender) {
    editing[kind] = item;
    rerender();
    showForm(kind);
  }

  function h(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (value === false || value == null) continue;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else if (value === true) node.setAttribute(key, "");
      else node.setAttribute(key, value);
    }
    for (const child of children.flat()) {
      if (child == null || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  function checkIcon() {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", "m6 12.5 4 4 8-9");
    svg.append(path);
    return svg;
  }

  const current = (ticket) => ticket === epoch && owner === app.user()?.user_id;

  async function request(path, options) {
    const ticket = epoch;
    const result = await app.api(path, options);
    if (!current(ticket)) throw Object.assign(new Error("stale"), { stale: true });
    return result;
  }

  function fail(error) {
    if (error?.stale) return;
    app.toast(error?.message || "操作没有完成，请稍后重试。", "error");
  }

  function header(title, lead, action) {
    return h("header", { class: "tk-head" },
      h("div", {}, h("h1", { text: title }), h("p", { text: lead })),
      action || null);
  }

  function busy(button, on) {
    if (!button) return;
    button.disabled = on;
    button.setAttribute("aria-busy", String(on));
  }

  function daysPhrase(days) {
    if (days === 0) return { number: "今天", unit: "" , label: "就是今天" };
    if (days > 0) return { number: String(days), unit: "天", label: "还有" };
    return { number: String(-days), unit: "天", label: "已过" };
  }

  /* ------------------------------------------------------------ countdowns */

  async function loadCountdowns() {
    try {
      data.countdowns = await request("/api/v1/toolkit/countdowns");
      renderCountdowns();
      renderTodayCountdown();
    } catch (error) { fail(error); }
  }

  function countdownForm() {
    const item = editing.countdown;
    const form = h("form", { class: "tk-form", "aria-label": item ? "编辑倒数日" : "新建倒数日" },
      h("label", { class: "tk-field tk-grow" }, "名称",
        h("input", { name: "title", maxlength: "60", required: true, placeholder: "例如：英语四级", value: item?.title ?? "" })),
      h("label", { class: "tk-field" }, "日期",
        h("input", { name: "target_date", type: "date", required: true, value: item?.target_date ?? dayKey.format(new Date()) })),
      h("label", { class: "tk-field" }, "类型",
        h("select", { name: "category" }, Object.entries(CATEGORIES).map(([value, label]) =>
          h("option", { value, selected: (item?.category ?? "exam") === value }, label)))),
      h("label", { class: "tk-field tk-grow" }, "备注（可选）",
        h("input", { name: "note", maxlength: "200", placeholder: "地点、科目或提醒", value: item?.note ?? "" })),
      h("label", { class: "tk-check" }, h("input", { name: "pinned", type: "checkbox", checked: Boolean(item?.pinned) }), "置顶"),
      h("div", { class: "tk-form-actions" },
        item ? h("button", { class: "tk-button", type: "button", onclick: () => { editing.countdown = null; renderCountdowns(); } }, "取消") : null,
        h("button", { class: "tk-button primary", type: "submit" }, item ? "保存修改" : "添加")));
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const values = Object.fromEntries(new FormData(form));
      const body = { title: values.title.trim(), target_date: values.target_date, category: values.category,
        note: values.note.trim(), pinned: form.elements.pinned.checked };
      const submit = form.querySelector('[type="submit"]');
      busy(submit, true);
      try {
        if (item) await request(`/api/v1/toolkit/countdowns/${encodeURIComponent(item.countdown_id)}`, json("PATCH", body));
        else await request("/api/v1/toolkit/countdowns", json("POST", body));
        editing.countdown = null;
        formOpen.countdown = false;
        app.toast(item ? "已保存倒数日" : `已添加「${body.title}」`);
        await loadCountdowns();
      } catch (error) { fail(error); busy(submit, false); }
    });
    return form;
  }

  function countdownRow(item) {
    const phrase = daysPhrase(item.days_left);
    const row = h("article", { class: `tk-cd-row${item.days_left < 0 ? " is-past" : ""}`, "data-category": item.category },
      h("div", { class: "tk-cd-days", "aria-hidden": "true" }, h("b", { text: phrase.number }), phrase.unit ? h("small", { text: phrase.unit }) : null),
      h("div", { class: "tk-cd-main" },
        h("strong", { text: item.title }),
        h("span", {}, `${phrase.label}${phrase.unit ? ` ${phrase.number} ${phrase.unit}` : ""}，${fullDate.format(asDate(item.target_date))}`),
        item.note ? h("small", { text: item.note }) : null),
      h("span", { class: "tk-tag", "data-category": item.category, text: CATEGORIES[item.category] }),
      h("div", { class: "tk-row-actions" },
        h("button", { class: "tk-icon-button", type: "button", "aria-pressed": String(item.pinned), title: item.pinned ? "取消置顶" : "置顶",
          "aria-label": `${item.pinned ? "取消置顶" : "置顶"}「${item.title}」`, onclick: (event) => togglePinned(item, event.currentTarget) },
        h("span", { "aria-hidden": "true", text: item.pinned ? "★" : "☆" })),
        h("button", { class: "tk-text-button", type: "button", onclick: () => edit("countdown", item, renderCountdowns) }, "编辑"),
        h("button", { class: "tk-text-button danger", type: "button", onclick: (event) => removeCountdown(item, event.currentTarget) }, "删除")));
    return row;
  }

  function renderCountdowns() {
    const root = roots.countdown;
    const items = data.countdowns;
    if (!items) {
      root.replaceChildren(header("倒数日", "把考试、截止日和假期放在眼前。"), h("p", { class: "tk-loading", text: "正在读取…" }));
      return;
    }
    root.replaceChildren(header("倒数日", "把考试、截止日和假期放在眼前。", items.length ? addButton("countdown", "新建倒数日", renderCountdowns) : null));
    if (!items.length || formOpen.countdown || editing.countdown) {
      root.append(h("section", { class: "tk-card tk-form-card" }, h("h2", { class: "tk-card-title", text: editing.countdown ? "编辑倒数日" : "新建倒数日" }), countdownForm()));
    }
    const upcoming = items.filter((item) => item.days_left >= 0);
    const hero = items.find((item) => item.pinned && item.days_left >= 0) || upcoming[0];
    if (hero) {
      const phrase = daysPhrase(hero.days_left);
      root.append(h("section", { class: "tk-hero tk-cd-hero", "data-category": hero.category, "aria-label": "最近的倒数日" },
        h("div", { class: "tk-hero-copy" },
          h("span", { class: "tk-tag", "data-category": hero.category, text: CATEGORIES[hero.category] }),
          h("h2", { text: hero.title }),
          h("p", { text: fullDate.format(asDate(hero.target_date)) + (hero.note ? `，${hero.note}` : "") })),
        h("div", { class: "tk-hero-figure" }, h("small", { text: phrase.label }), h("b", { text: phrase.number }), phrase.unit ? h("span", { text: phrase.unit }) : null)));
    }
    const list = h("section", { class: "tk-card" }, h("div", { class: "tk-card-head" }, h("h2", { class: "tk-card-title", text: "全部" }), h("small", { text: `${items.length} 个` })));
    if (items.length) {
      list.append(h("div", { class: "tk-list" }, items.map(countdownRow)));
      root.append(list);
    } else root.append(h("p", { class: "tk-empty", text: "添加一场考试或一个截止日，最近的一个会显示在今日页。" }));
  }

  async function togglePinned(item, button) {
    busy(button, true);
    try {
      await request(`/api/v1/toolkit/countdowns/${encodeURIComponent(item.countdown_id)}`, json("PATCH", { pinned: !item.pinned }));
      await loadCountdowns();
    } catch (error) { fail(error); busy(button, false); }
  }

  async function removeCountdown(item, button) {
    if (!window.confirm(`删除倒数日「${item.title}」？`)) return;
    busy(button, true);
    try {
      await request(`/api/v1/toolkit/countdowns/${encodeURIComponent(item.countdown_id)}`, { method: "DELETE" });
      if (editing.countdown?.countdown_id === item.countdown_id) editing.countdown = null;
      app.toast("已删除倒数日");
      await loadCountdowns();
    } catch (error) { fail(error); busy(button, false); }
  }

  function renderTodayCountdown() {
    if (!todayCountdown) return;
    const item = (data.countdowns || []).find((entry) => entry.pinned && entry.days_left >= 0)
      || (data.countdowns || []).find((entry) => entry.days_left >= 0);
    todayCountdown.hidden = !item;
    if (!item) { todayCountdown.replaceChildren(); return; }
    const phrase = daysPhrase(item.days_left);
    todayCountdown.dataset.category = item.category;
    todayCountdown.replaceChildren(
      h("span", { class: "tk-mini-label", text: "倒数日" }),
      h("div", { class: "tk-mini-cd" },
        h("div", {}, h("strong", { text: item.title }), h("small", { text: longDate.format(asDate(item.target_date)) })),
        h("p", { class: "tk-mini-figure" }, h("small", { text: phrase.label }), h("b", { text: phrase.number }), phrase.unit ? h("span", { text: phrase.unit }) : null)));
  }

  /* ---------------------------------------------------------------- habits */

  async function loadHabits() {
    try {
      data.habits = await request("/api/v1/toolkit/habits");
      renderHabits();
      renderTodayHabits();
    } catch (error) { fail(error); }
  }

  function replaceHabit(next) {
    if (!data.habits) return;
    data.habits.habits = data.habits.habits.map((habit) => habit.habit_id === next.habit_id ? next : habit);
  }

  async function setCheckin(habit, day, done, button) {
    busy(button, true);
    try {
      const next = await request(`/api/v1/toolkit/habits/${encodeURIComponent(habit.habit_id)}/checkins/${day}`, json("PUT", { done }));
      replaceHabit(next);
      renderHabits();
      renderTodayHabits();
      if (done && day === data.habits.today && next.streak > 1) app.toast(`「${next.title}」已连续 ${next.streak} 天`);
    } catch (error) { fail(error); busy(button, false); }
  }

  function habitForm() {
    const item = editing.habit;
    let hue = item?.hue ?? 1;
    const swatches = h("div", { class: "tk-swatches", role: "radiogroup", "aria-label": "颜色" },
      HUES.map((value) => h("button", { type: "button", role: "radio", "data-hue": value, "aria-checked": String(value === hue), "aria-label": `颜色 ${value}`,
        onclick: (event) => {
          hue = value;
          swatches.querySelectorAll("button").forEach((node) => node.setAttribute("aria-checked", String(node === event.currentTarget)));
        } })));
    const form = h("form", { class: "tk-form", "aria-label": item ? "编辑习惯" : "新建习惯" },
      h("label", { class: "tk-field tk-grow" }, "习惯",
        h("input", { name: "title", maxlength: "40", required: true, placeholder: "例如：背 30 个单词", value: item?.title ?? "" })),
      h("label", { class: "tk-field" }, "每周目标",
        h("select", { name: "weekly_target" }, [7, 6, 5, 4, 3, 2, 1].map((value) =>
          h("option", { value, selected: (item?.weekly_target ?? 7) === value }, value === 7 ? "每天" : `每周 ${value} 次`)))),
      h("div", { class: "tk-field" }, h("span", { text: "颜色" }), swatches),
      h("div", { class: "tk-form-actions" },
        item ? h("button", { class: "tk-button", type: "button", onclick: () => { editing.habit = null; renderHabits(); } }, "取消") : null,
        h("button", { class: "tk-button primary", type: "submit" }, item ? "保存修改" : "添加")));
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const body = { title: form.elements.title.value.trim(), weekly_target: Number(form.elements.weekly_target.value), hue };
      const submit = form.querySelector('[type="submit"]');
      busy(submit, true);
      try {
        if (item) await request(`/api/v1/toolkit/habits/${encodeURIComponent(item.habit_id)}`, json("PATCH", body));
        else await request("/api/v1/toolkit/habits", json("POST", body));
        editing.habit = null;
        formOpen.habit = false;
        app.toast(item ? "已保存习惯" : `已添加「${body.title}」`);
        await loadHabits();
      } catch (error) { fail(error); busy(submit, false); }
    });
    return form;
  }

  function habitGrid(habit, board) {
    const done = new Set(habit.recent);
    // Five calendar weeks, Monday first, ending with the current week (future days stay inert).
    const todayDate = asDate(board.today);
    const start = new Date(todayDate.getTime() - (((todayDate.getUTCDay() + 6) % 7) + 28) * 86400000);
    const cells = ["一", "二", "三", "四", "五", "六", "日"].map((label) => h("span", { class: "tk-cell-head", "aria-hidden": "true", text: label }));
    for (let index = 0; index < 35; index += 1) {
      const date = new Date(start.getTime() + index * 86400000);
      const key = date.toISOString().slice(0, 10);
      if (key > board.today) { cells.push(h("span", { class: "tk-cell is-future", "aria-hidden": "true" })); continue; }
      const checked = done.has(key);
      const today = key === board.today;
      cells.push(h("button", {
        class: `tk-cell${checked ? " is-done" : ""}${today ? " is-today" : ""}`, type: "button",
        "aria-pressed": String(checked), "aria-label": `${longDate.format(date)}${checked ? "已打卡，点按取消" : "未打卡，点按补记"}`,
        title: longDate.format(date), onclick: (event) => setCheckin(habit, key, !checked, event.currentTarget),
      }));
    }
    return h("div", { class: "tk-grid", "data-hue": habit.hue, role: "group", "aria-label": `${habit.title}最近五周` }, cells);
  }

  function habitCard(habit, board) {
    const weekRatio = Math.min(1, habit.week_done / habit.weekly_target);
    return h("article", { class: `tk-habit${habit.done_today ? " is-done" : ""}`, "data-hue": habit.hue },
      h("div", { class: "tk-habit-top" },
        h("button", { class: "tk-check-button", type: "button", "aria-pressed": String(habit.done_today),
          "aria-label": habit.done_today ? `取消今天的「${habit.title}」打卡` : `完成今天的「${habit.title}」`,
          onclick: (event) => setCheckin(habit, board.today, !habit.done_today, event.currentTarget) },
        checkIcon()),
        h("div", { class: "tk-habit-title" }, h("strong", { text: habit.title }),
          h("small", { text: habit.weekly_target === 7 ? "每天" : `每周 ${habit.weekly_target} 次` })),
        h("div", { class: "tk-habit-streak" }, h("b", { text: habit.streak }), h("small", { text: "天连续" }))),
      h("div", { class: "tk-habit-week" },
        h("span", {}, `本周 ${habit.week_done}/${habit.weekly_target}`),
        h("i", { "aria-hidden": "true" }, h("b", { style: `width:${Math.round(weekRatio * 100)}%` })),
        h("span", {}, `最长 ${habit.best_streak} 天 · 累计 ${habit.total_done} 次`)),
      habitGrid(habit, board),
      h("div", { class: "tk-row-actions" },
        h("button", { class: "tk-text-button", type: "button", onclick: () => edit("habit", habit, renderHabits) }, "编辑"),
        h("button", { class: "tk-text-button danger", type: "button", onclick: (event) => removeHabit(habit, event.currentTarget) }, "删除")));
  }

  function renderHabits() {
    const root = roots.habits;
    const board = data.habits;
    if (!board) {
      root.replaceChildren(header("习惯", "每天点一下，让小事连成一条线。"), h("p", { class: "tk-loading", text: "正在读取…" }));
      return;
    }
    const { habits } = board;
    root.replaceChildren(header("习惯", "每天点一下，让小事连成一条线。", habits.length ? addButton("habit", "新建习惯", renderHabits) : null));
    if (!habits.length || formOpen.habit || editing.habit) {
      root.append(h("section", { class: "tk-card tk-form-card" }, h("h2", { class: "tk-card-title", text: editing.habit ? "编辑习惯" : "新建习惯" }), habitForm()));
    }
    const done = habits.filter((habit) => habit.done_today).length;
    if (habits.length) {
      root.append(h("section", { class: "tk-hero tk-habit-hero", "aria-label": "今日进度" },
        h("div", { class: "tk-hero-copy" }, h("h2", { text: done === habits.length ? "今天的习惯都完成了" : "今天还差一点" }),
          h("p", { text: `${longDate.format(asDate(board.today))}，点按方块可补记最近 35 天。` })),
        h("div", { class: "tk-hero-figure" }, h("b", { text: done }), h("span", { text: `/ ${habits.length}` }))));
    }
    if (habits.length) root.append(h("div", { class: "tk-habit-list" }, habits.map((habit) => habitCard(habit, board))));
    else root.append(h("p", { class: "tk-empty", text: "从一件每天五分钟就能完成的小事开始。" }));
  }

  async function removeHabit(habit, button) {
    if (!window.confirm(`删除习惯「${habit.title}」及全部打卡记录？`)) return;
    busy(button, true);
    try {
      await request(`/api/v1/toolkit/habits/${encodeURIComponent(habit.habit_id)}`, { method: "DELETE" });
      if (editing.habit?.habit_id === habit.habit_id) editing.habit = null;
      app.toast("已删除习惯");
      await loadHabits();
    } catch (error) { fail(error); busy(button, false); }
  }

  function renderTodayHabits() {
    if (!todayHabits) return;
    const board = data.habits;
    todayHabits.hidden = !board?.habits.length;
    if (!board?.habits.length) { todayHabits.replaceChildren(); return; }
    const done = board.habits.filter((habit) => habit.done_today).length;
    todayHabits.replaceChildren(
      h("div", { class: "tk-mini-head" }, h("span", { class: "tk-mini-label", text: "今日习惯" }), h("small", { text: `${done}/${board.habits.length}` })),
      h("div", { class: "tk-mini-habits" }, board.habits.map((habit) => h("button", {
        type: "button", class: "tk-chip", "data-hue": habit.hue, "aria-pressed": String(habit.done_today),
        onclick: (event) => setCheckin(habit, board.today, !habit.done_today, event.currentTarget),
      }, h("i", { "aria-hidden": "true" }), habit.title))));
  }

  /* ---------------------------------------------------------------- grades */

  async function loadGrades() {
    try {
      data.grades = await request(`/api/v1/toolkit/grades?scale=${scale}`);
      renderGrades();
    } catch (error) { fail(error); }
  }

  const fixed = (value, digits = 2) => value == null ? "—" : Number(value).toFixed(digits);
  const maxPoint = () => scale === "five" ? 5 : 4;

  function gradeForm(semesters) {
    const item = editing.grade;
    const defaultSemester = item?.semester || semesterFilter || semesters[0] || app.user()?.semester || "";
    const form = h("form", { class: "tk-form", "aria-label": item ? "编辑成绩" : "添加成绩" },
      h("label", { class: "tk-field tk-grow" }, "课程",
        h("input", { name: "title", maxlength: "60", required: true, placeholder: "例如：高等数学 A1", value: item?.title ?? "" })),
      h("label", { class: "tk-field" }, "学期",
        h("input", { name: "semester", maxlength: "40", required: true, list: "tkSemesterList", placeholder: "2026-2027 第一学期", value: defaultSemester })),
      h("datalist", { id: "tkSemesterList" }, semesters.map((value) => h("option", { value }))),
      h("label", { class: "tk-field tk-narrow" }, "学分",
        h("input", { name: "credit", type: "number", min: "0.5", max: "30", step: "0.5", required: true, value: item?.credit ?? "" })),
      h("label", { class: "tk-field tk-narrow" }, "成绩",
        h("input", { name: "score", type: "number", min: "0", max: "100", step: "0.1", required: true, placeholder: "0–100", value: item?.score ?? "" })),
      h("label", { class: "tk-field" }, "等级制换算",
        h("select", { name: "level", onchange: (event) => { if (event.target.value) form.elements.score.value = event.target.value; } },
          h("option", { value: "" }, "直接填分数"),
          [["95", "优秀 = 95"], ["85", "良好 = 85"], ["75", "中等 = 75"], ["65", "及格 = 65"], ["0", "不及格 = 0"]].map(([value, label]) => h("option", { value }, label)))),
      h("label", { class: "tk-check" }, h("input", { name: "counted", type: "checkbox", checked: item ? item.counted : true }), "计入 GPA"),
      h("div", { class: "tk-form-actions" },
        item ? h("button", { class: "tk-button", type: "button", onclick: () => { editing.grade = null; renderGrades(); } }, "取消") : null,
        h("button", { class: "tk-button primary", type: "submit" }, item ? "保存修改" : "添加")));
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const body = { title: form.elements.title.value.trim(), semester: form.elements.semester.value.trim(),
        credit: Number(form.elements.credit.value), score: Number(form.elements.score.value), counted: form.elements.counted.checked };
      const submit = form.querySelector('[type="submit"]');
      busy(submit, true);
      try {
        if (item) await request(`/api/v1/toolkit/grades/${encodeURIComponent(item.grade_id)}?scale=${scale}`, json("PATCH", body));
        else await request(`/api/v1/toolkit/grades?scale=${scale}`, json("POST", body));
        editing.grade = null;
        app.toast(item ? "已保存成绩" : `已添加「${body.title}」`);
        await loadGrades();
        roots.grades.querySelector('input[name="title"]')?.focus();
      } catch (error) { fail(error); busy(submit, false); }
    });
    return form;
  }

  function targetCalculator(overall) {
    const output = h("p", { class: "tk-target-result", role: "status", "aria-live": "polite" });
    const form = h("form", { class: "tk-form tk-target", "aria-label": "目标绩点测算" },
      h("label", { class: "tk-field tk-narrow" }, "目标 GPA", h("input", { name: "target", type: "number", min: "0", max: String(maxPoint()), step: "0.01", placeholder: scale === "five" ? "例如 3.8" : "例如 3.5" })),
      h("label", { class: "tk-field tk-narrow" }, "剩余学分", h("input", { name: "credits", type: "number", min: "0.5", max: "300", step: "0.5", placeholder: "例如 40" })),
      output);
    const update = () => {
      const target = Number(form.elements.target.value);
      const remaining = Number(form.elements.credits.value);
      if (!form.elements.target.value || !remaining) { output.textContent = "填写目标和剩余学分，测算后续每门课需要的平均绩点。"; return; }
      const earned = (overall.gpa ?? 0) * overall.credits;
      const needed = (target * (overall.credits + remaining) - earned) / remaining;
      if (needed > maxPoint()) output.textContent = `后续平均需要 ${needed.toFixed(2)}，超过满分 ${maxPoint()}，目标暂时无法达到。`;
      else if (needed <= 0) output.textContent = "已经达到目标，保持就好。";
      else output.textContent = `后续课程平均需要 ${needed.toFixed(2)} 绩点${scale === "five" ? `（约 ${Math.min(100, needed * 10 + 50).toFixed(0)} 分）` : ""}。`;
    };
    form.addEventListener("input", update);
    form.addEventListener("submit", (event) => event.preventDefault());
    update();
    return form;
  }

  function renderGrades() {
    const root = roots.grades;
    const book = data.grades;
    const scaleSelect = h("label", { class: "tk-field tk-inline" }, "算法",
      h("select", { onchange: (event) => { scale = event.target.value; localStorage.setItem("campusflow.gpa-scale", scale); void loadGrades(); } },
        Object.entries(SCALES).map(([value, label]) => h("option", { value, selected: value === scale }, label))));
    if (!book) {
      root.replaceChildren(header("成绩", "按学分加权计算 GPA，只计算你手动录入的课程。", scaleSelect), h("p", { class: "tk-loading", text: "正在读取…" }));
      return;
    }
    root.replaceChildren(header("成绩", "按学分加权计算 GPA，只计算你手动录入的课程。",
      h("div", { class: "tk-head-actions" }, scaleSelect, book.courses.length ? addButton("grade", "添加成绩", renderGrades) : null)));
    if (!book.courses.length || formOpen.grade || editing.grade) {
      root.append(h("section", { class: "tk-card tk-form-card" }, h("h2", { class: "tk-card-title", text: editing.grade ? "编辑成绩" : "添加成绩" }), gradeForm(book.semesters.map((item) => item.semester))));
    }
    const semesters = book.semesters.map((item) => item.semester);
    if (semesterFilter && !semesters.includes(semesterFilter)) semesterFilter = "";
    const scope = semesterFilter ? book.semesters.find((item) => item.semester === semesterFilter) : book.overall;
    if (book.courses.length) root.append(h("section", { class: "tk-hero tk-gpa-hero", "aria-label": "绩点概览" },
      h("div", { class: "tk-hero-figure" }, h("small", { text: semesterFilter ? `${semesterFilter} GPA` : "总 GPA" }), h("b", { text: fixed(scope.gpa) }), h("span", { text: `/ ${maxPoint()}` })),
      h("dl", { class: "tk-stats" },
        h("div", {}, h("dt", { text: "加权均分" }), h("dd", { text: fixed(scope.average, 1) })),
        h("div", {}, h("dt", { text: "计入学分" }), h("dd", { text: fixed(scope.credits, 1) })),
        h("div", {}, h("dt", { text: "课程" }), h("dd", { text: scope.courses })))));
    if (semesters.length > 1) {
      root.append(h("div", { class: "tk-segments", role: "tablist", "aria-label": "按学期查看" },
        [["", "全部"], ...semesters.map((value) => [value, value])].map(([value, label]) => h("button", {
          type: "button", role: "tab", "aria-selected": String(semesterFilter === value),
          onclick: () => { semesterFilter = value; renderGrades(); },
        }, label))));
    }
    const courses = book.courses.filter((course) => !semesterFilter || course.semester === semesterFilter);
    const table = h("section", { class: "tk-card" }, h("div", { class: "tk-card-head" }, h("h2", { class: "tk-card-title", text: "课程" }), h("small", { text: `${courses.length} 门` })));
    if (!courses.length) table.append(h("p", { class: "tk-empty", text: "录入一门课程的学分和分数，GPA 会马上算出来。" }));
    else {
      table.append(h("div", { class: "tk-table-wrap" }, h("table", { class: "tk-table" },
        h("thead", {}, h("tr", {}, ["课程", "学期", "学分", "成绩", "绩点", ""].map((label) => h("th", { scope: "col", text: label })))),
        h("tbody", {}, courses.map((course) => h("tr", { class: course.counted ? "" : "is-muted" },
          h("th", { scope: "row" }, course.title, course.counted ? null : h("small", { text: "不计入" })),
          h("td", { text: course.semester }),
          h("td", { class: "num", text: fixed(course.credit, 1) }),
          h("td", { class: `num${course.score < 60 ? " is-fail" : ""}`, text: fixed(course.score, 1).replace(/\.0$/, "") }),
          h("td", { class: "num", text: fixed(course.grade_point, 2) }),
          h("td", { class: "tk-row-actions" },
            h("button", { class: "tk-text-button", type: "button", onclick: () => edit("grade", course, renderGrades) }, "编辑"),
            h("button", { class: "tk-text-button danger", type: "button", onclick: (event) => removeGrade(course, event.currentTarget) }, "删除"))))))));
    }
    root.append(table);
    root.append(h("section", { class: "tk-card" }, h("h2", { class: "tk-card-title", text: "目标测算" }), targetCalculator(book.overall)));
  }

  async function removeGrade(course, button) {
    if (!window.confirm(`删除「${course.title}」的成绩？`)) return;
    busy(button, true);
    try {
      await request(`/api/v1/toolkit/grades/${encodeURIComponent(course.grade_id)}`, { method: "DELETE" });
      if (editing.grade?.grade_id === course.grade_id) editing.grade = null;
      app.toast("已删除成绩");
      await loadGrades();
    } catch (error) { fail(error); busy(button, false); }
  }

  /* ------------------------------------------------------------- lifecycle */

  function reset(nextOwner) {
    owner = nextOwner;
    epoch += 1;
    data.countdowns = data.habits = data.grades = null;
    editing.countdown = editing.habit = editing.grade = null;
    formOpen.countdown = formOpen.habit = formOpen.grade = false;
    semesterFilter = "";
    for (const root of Object.values(roots)) root.replaceChildren();
    if (todayCountdown) { todayCountdown.hidden = true; todayCountdown.replaceChildren(); }
    if (todayHabits) { todayHabits.hidden = true; todayHabits.replaceChildren(); }
  }

  document.addEventListener("campusflow:desktop-view", (event) => {
    const { tab, userId } = event.detail || {};
    if (tab === "logout" || !userId) { reset(null); activeTab = ""; return; }
    if (userId !== owner) reset(userId);
    activeTab = tab;
    if (tab === "countdown") { renderCountdowns(); void loadCountdowns(); }
    else if (tab === "habits") { renderHabits(); void loadHabits(); }
    else if (tab === "grades") { renderGrades(); void loadGrades(); }
    else if (tab === "today") { void loadCountdowns(); void loadHabits(); }
  });

  // Keep the date-sensitive numbers honest when the page stays open across midnight.
  let lastDay = dayKey.format(new Date());
  document.addEventListener("visibilitychange", () => {
    if (document.hidden || !owner) return;
    const day = dayKey.format(new Date());
    if (day === lastDay) return;
    lastDay = day;
    if (activeTab === "today" || activeTab === "countdown") void loadCountdowns();
    if (activeTab === "today" || activeTab === "habits") void loadHabits();
  });
})();
