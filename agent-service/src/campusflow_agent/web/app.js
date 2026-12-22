const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => document.querySelectorAll(selector);

const elements = {
  authView: $("#authView"),
  onboardingView: $("#onboardingView"),
  appView: $("#appView"),
  settingsView: $("#settingsView"),
  authTitle: $("#authTitle"),
  loginForm: $("#loginForm"),
  registerForm: $("#registerForm"),
  setupProgress: $("#setupProgress"),
  setupModelStatus: $("#setupModelStatus"),
  setupKeyHint: $("#setupKeyHint"),
  schoolInput: $("#schoolInput"),
  campusInput: $("#campusInput"),
  semesterInput: $("#semesterInput"),
  timetableFile: $("#timetableFile"),
  timetablePreview: $("#timetablePreview"),
  parseTimetableButton: $("#parseTimetableButton"),
  timetableStatus: $("#timetableStatus"),
  timetableReview: $("#timetableReview"),
  timetableSummary: $("#timetableSummary"),
  timetableTable: $("#timetableTable"),
  setupSubscriptionForm: $("#setupSubscriptionForm"),
  setupSubscriptionUrl: $("#setupSubscriptionUrl"),
  setupSubscriptionButton: $("#setupSubscriptionButton"),
  setupSubscriptionStatus: $("#setupSubscriptionStatus"),
  mapFile: $("#mapFile"),
  mapPreview: $("#mapPreview"),
  parseMapButton: $("#parseMapButton"),
  mapStatus: $("#mapStatus"),
  mapReview: $("#mapReview"),
  campusMapName: $("#campusMapName"),
  placeCount: $("#placeCount"),
  placeCloud: $("#placeCloud"),
  setupBackButton: $("#setupBackButton"),
  setupNextButton: $("#setupNextButton"),
  setupLogoutButton: $("#setupLogoutButton"),
  credentialCard: $("#credentialCard"),
  credentialHint: $("#credentialHint"),
  sessionId: $("#sessionId"),
  chatHeadingTitle: $("#chatHeadingTitle"),
  chatRenameButton: $("#chatRenameButton"),
  sessionRenameDialog: $("#sessionRenameDialog"),
  sessionRenameForm: $("#sessionRenameForm"),
  sessionRenameInput: $("#sessionRenameInput"),
  sessionRenameStatus: $("#sessionRenameStatus"),
  sessionRenameCancel: $("#sessionRenameCancel"),
  newSessionButton: $("#newSessionButton"),
  modelBadge: $("#modelBadge"),
  messages: $("#messages"),
  emptyState: $("#emptyState"),
  composer: $("#composer"),
  messageInput: $("#messageInput"),
  sendButton: $("#sendButton"),
  agentControlButton: $("#agentControlButton"),
  agentControlDialog: $("#agentControlDialog"),
  systemState: $("#systemState"),
  userInitial: $("#userInitial"),
  userName: $("#userName"),
  contextLine: $("#contextLine"),
  logoutButton: $("#logoutButton"),
  settingsLogoutButton: $("#settingsLogoutButton"),
  userChip: $("#userChip"),
  historyButton: $("#historyButton"),
  agentHistoryButton: $("#agentHistoryButton"),
  historyDrawer: $("#historyDrawer"),
  historyCloseButton: $("#historyCloseButton"),
  drawerScrim: $("#drawerScrim"),
  historySearch: $("#historySearch"),
  historyList: $("#historyList"),
  todayGreeting: $("#todayGreeting"),
  todayDate: $("#todayDate"),
  todayCourseCount: $("#todayCourseCount"),
  todayCourseList: $("#todayCourseList"),
  nextCourseTitle: $("#nextCourseTitle"),
  nextCourseMeta: $("#nextCourseMeta"),
  todayPlaceCount: $("#todayPlaceCount"),
  todayHistoryCount: $("#todayHistoryCount"),
  todaySuggestion: $("#todaySuggestion"),
  planList: $("#planList"),
  planGoals: $("#planGoals"),
  planProgress: $("#planProgress"),
  planProgressBar: $("#planProgressBar"),
  planTaskCount: $("#planTaskCount"),
  planDueToday: $("#planDueToday"),
  planCompleted: $("#planCompleted"),
  quickTaskForm: $("#quickTaskForm"),
  quickTaskTitle: $("#quickTaskTitle"),
  quickTaskTime: $("#quickTaskTime"),
  quickTaskReminder: $("#quickTaskReminder"),
  skillSearch: $("#skillSearch"),
  skillCategory: $("#skillCategory"),
  skillInstalledCount: $("#skillInstalledCount"),
  skillEnabledCount: $("#skillEnabledCount"),
  skillGrid: $("#skillGrid"),
  skillAuditList: $("#skillAuditList"),
  skillDrawer: $("#skillDrawer"),
  skillScrim: $("#skillScrim"),
  skillDrawerClose: $("#skillDrawerClose"),
  skillDrawerCategory: $("#skillDrawerCategory"),
  skillDrawerVersion: $("#skillDrawerVersion"),
  skillDrawerSymbol: $("#skillDrawerSymbol"),
  skillDrawerName: $("#skillDrawerName"),
  skillDrawerAuthor: $("#skillDrawerAuthor"),
  skillDrawerDescription: $("#skillDrawerDescription"),
  skillDrawerCapabilities: $("#skillDrawerCapabilities"),
  skillDrawerPermissions: $("#skillDrawerPermissions"),
  skillInstallNote: $("#skillInstallNote"),
  skillInstallButton: $("#skillInstallButton"),
  skillToggleButton: $("#skillToggleButton"),
  skillUpgradeButton: $("#skillUpgradeButton"),
  skillUninstallButton: $("#skillUninstallButton"),
  settingsBackButton: $("#settingsBackButton"),
  settingsInitial: $("#settingsInitial"),
  settingsName: $("#settingsName"),
  settingsEmail: $("#settingsEmail"),
  settingsForm: $("#settingsForm"),
  settingsDisplayName: $("#settingsDisplayName"),
  settingsEmailInput: $("#settingsEmailInput"),
  settingsSchool: $("#settingsSchool"),
  settingsCampus: $("#settingsCampus"),
  settingsSemester: $("#settingsSemester"),
  settingsApiKey: $("#settingsApiKey"),
  settingsKeyState: $("#settingsKeyState"),
  baiduMapSettingsForm: $("#baiduMapSettingsForm"),
  baiduBrowserAk: $("#baiduBrowserAk"),
  baiduServerAk: $("#baiduServerAk"),
  baiduBrowserStatus: $("#baiduBrowserStatus"),
  baiduServerStatus: $("#baiduServerStatus"),
  baiduMapSettingsStatus: $("#baiduMapSettingsStatus"),
  clearBaiduBrowserAk: $("#clearBaiduBrowserAk"),
  clearBaiduServerAk: $("#clearBaiduServerAk"),
  saveBaiduMapSettings: $("#saveBaiduMapSettings"),
  hduHelpConnectionState: $("#hduHelpConnectionState"),
  hduHelpResourceList: $("#hduHelpResourceList"),
  hduHelpPatForm: $("#hduHelpPatForm"),
  hduHelpPatInput: $("#hduHelpPatInput"),
  connectHduHelpButton: $("#connectHduHelpButton"),
  viewHduHelpDataButton: $("#viewHduHelpDataButton"),
  syncHduHelpButton: $("#syncHduHelpButton"),
  disconnectHduHelpButton: $("#disconnectHduHelpButton"),
  hduHelpDataPanel: $("#hduHelpDataPanel"),
  hduHelpDataSummary: $("#hduHelpDataSummary"),
  hduHelpDataSections: $("#hduHelpDataSections"),
  hduHelpPromptList: $("#hduHelpPromptList"),
  adminTabButton: $("#adminTabButton"),
  settingsCourseCount: $("#settingsCourseCount"),
  settingsPlaceCount: $("#settingsPlaceCount"),
  settingsSemesterCard: $("#settingsSemesterCard"),
  settingsCourseList: $("#settingsCourseList"),
  settingsPlaceList: $("#settingsPlaceList"),
  scheduleSubscriptionForm: $("#scheduleSubscriptionForm"),
  scheduleSubscriptionUrl: $("#scheduleSubscriptionUrl"),
  scheduleSubscriptionState: $("#scheduleSubscriptionState"),
  syncSubscriptionButton: $("#syncSubscriptionButton"),
  disconnectSubscriptionButton: $("#disconnectSubscriptionButton"),
  campusPackageName: $("#campusPackageName"),
  campusPackageVersion: $("#campusPackageVersion"),
  campusPackageDescription: $("#campusPackageDescription"),
  campusPackagePlaceCount: $("#campusPackagePlaceCount"),
  campusPackageNoticeCount: $("#campusPackageNoticeCount"),
  campusPackageCorrectionCount: $("#campusPackageCorrectionCount"),
  campusNoticeList: $("#campusNoticeList"),
  campusCorrectionForm: $("#campusCorrectionForm"),
  correctionTargetType: $("#correctionTargetType"),
  correctionTargetId: $("#correctionTargetId"),
  correctionField: $("#correctionField"),
  correctionValue: $("#correctionValue"),
  correctionReason: $("#correctionReason"),
  campusCorrectionList: $("#campusCorrectionList"),
  campusPlaceSelect: $("#campusPlaceSelect"),
  campusPlaceQuery: $("#campusPlaceQuery"),
  campusPlaceSearchForm: $("#campusPlaceSearchForm"),
  campusPlaceSearchButton: $("#campusPlaceSearchButton"),
  campusPlaceSavedSelection: $("#campusPlaceSavedSelection"),
  campusPlaceReselectButton: $("#campusPlaceReselectButton"),
  campusPlaceSelectionStatus: $("#campusPlaceSelectionStatus"),
  campusPlaceCandidates: $("#campusPlaceCandidates"),
  campusPlaceMoreButton: $("#campusPlaceMoreButton"),
  campusPlacePreview: $("#campusPlacePreview"),
  campusPlaceConfirmButton: $("#campusPlaceConfirmButton"),
  editOnboardingButton: $("#editOnboardingButton"),
  adminUserCount: $("#adminUserCount"),
  adminUserRows: $("#adminUserRows"),
  toast: $("#toast"),
};

const state = {
  user: null,
  setupStep: 1,
  timetableImage: "",
  mapImage: "",
  timetable: null,
  campusMap: null,
  sessionId: createSessionId(),
  sending: false,
  settingsContext: null,
  appTab: "today",
  todayView: null,
  sessions: [],
  sessionsRevision: 0,
  historySessions: [],
  historyListRevision: 0,
  historyReturnFocus: null,
  historyReadRevision: 0,
  planning: null,
  taskFilter: "all",
  skills: [],
  selectedSkill: null,
  scheduleSubscriptionUrl: "",
  scheduleSubscription: null,
  campusData: null,
  settingsTab: "profile",
  hduHelp: null,
};

function createSessionId() {
  const id = globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`;
  return `web-${id}`;
}

function desktopOperationId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = [...bytes].map((byte) => byte.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function windowsClient() {
  return document.documentElement.dataset.platform === "windows" ? window.campusFlowDesktop : null;
}

// Production Secure cookies cannot be used on a public HTTP origin. Keep the
// browser's fallback tab-scoped, separate from Electron and cookie-based sites.
function createHttpWebSession() {
  const { protocol, hostname, origin } = location;
  if (document.documentElement.dataset.platform === "windows" || protocol !== "http:" ||
      hostname === "localhost" || hostname === "[::1]" || /^127\.\d+\.\d+\.\d+$/.test(hostname)) return null;

  const key = "campusflow.http.session";
  const valid = value => typeof value === "string" && value.length >= 20 &&
    value.length <= 2048 && /^[A-Za-z0-9._~+/-]+=*$/.test(value);
  let token = "";
  let revision = 0;
  try {
    const saved = sessionStorage.getItem(key);
    if (valid(saved)) token = saved;
    else if (saved !== null) sessionStorage.removeItem(key);
  } catch { /* Storage may be disabled. Keep this page usable in memory. */ }

  function clear() {
    token = "";
    revision++;
    try { sessionStorage.removeItem(key); } catch { /* No accessible storage. */ }
  }

  function save(value) {
    if (!valid(value)) throw new Error("服务未返回有效的登录凭据，请重新登录。");
    clear();
    token = value;
    try { sessionStorage.setItem(key, token); }
    catch { showToast("浏览器未允许保存会话，刷新后需重新登录。", "error"); }
  }

  function prepare(path, options) {
    const url = new URL(path, origin);
    if (url.origin !== origin || !url.pathname.startsWith("/api/v1/")) return null;
    const signingIn = url.pathname === "/api/v1/auth/login" || url.pathname === "/api/v1/auth/register";
    const headers = new Headers(options.headers);
    headers.delete("Authorization");
    if (token && !signingIn) headers.set("Authorization", "Bearer " + token);
    // Capture the logout header before clearing storage, even if the request fails.
    if (url.pathname === "/api/v1/auth/logout") clear();
    const started = revision;
    return {
      options: { ...options, headers, credentials: "omit", mode: "same-origin", redirect: "error", cache: "no-store" },
      check() {
        if (revision !== started) throw new DOMException("登录会话已切换", "AbortError");
      },
      expire() {
        if (!token || signingIn || revision !== started) return;
        clear();
        if (state.user) location.reload();
      },
    };
  }

  return { prepare, save };
}

const httpWebSession = createHttpWebSession();
if (httpWebSession) {
  $("#httpLoginNotice")?.removeAttribute("hidden");
  window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });
}

function responseError(response, payload) {
  try {
    if (!payload) return `请求失败（${response.status}）`;
    const selectionMessage = {
      MAP_PLACE_SELECTION_REQUIRED: "请到设置 → 学习数据 → 校园地点确认，检索并确认起点和终点入口后重新规划。",
      MAP_SELECTION_EXPIRED: "候选已过期，请重新检索并确认地点。",
      MAP_SELECTION_INVALID: "候选已失效，请重新检索并确认地点。",
      HDUHELP_NOT_OPEN: "该项查询暂未开放，请在教务处正式通知后重试。",
      HDUHELP_SERVICE_AUTHORIZATION: "请先在杭电助手的「服务授权」中授权图书馆预约，再重试。",
    }[payload.detail?.code ?? payload.code];
    if (selectionMessage) return selectionMessage;
    if (Array.isArray(payload.detail)) {
      return payload.detail.map((item) => item.msg).join("；");
    }
    if (payload.detail && typeof payload.detail === "object") {
      const conflicts = payload.detail.conflicts?.join("；");
      return conflicts || payload.detail.message || `请求失败（${response.status}）`;
    }
    return payload.detail || `请求失败（${response.status}）`;
  } catch {
    return `请求失败（${response.status}）`;
  }
}

async function api(path, options = {}) {
  const memoryRequest = path === "/api/v1/memories" || options.method === "POST" && path.startsWith("/api/v1/memories/");
  const experiencePanel = memoryRequest ? window.CampusFlowExperiences : null;
  const memoryRequestToken = experiencePanel?.memoryChanging();
  try {
    const request = httpWebSession?.prepare(path, options);
    const response = await fetch(path, request?.options ?? options);
    if (!response.ok) {
      const payload = await response.json().catch(() => null);
      request?.check();
      const error = new Error(responseError(response, payload));
      error.status = response.status;
      if (payload) error.code = payload.detail?.code ?? payload.code;
      if (error.status === 401 && (error.code === "LOGIN_REQUIRED" || path === "/api/v1/me")) request?.expire();
      throw error;
    }
    const result = response.status === 204 ? null : await response.json();
    request?.check();
    return result;
  } finally {
    experiencePanel?.memoryChanged(memoryRequestToken);
  }
}

window.CampusFlowMemoriesClient = {
  api,
  uuid: desktopOperationId,
  context: () => ({
    owner: state.user?.user_id ?? null,
    server: `${globalThis.location.origin}${globalThis.location.pathname}`,
    visible: Boolean(state.user) && !document.hidden && !elements.settingsView.hidden && state.settingsTab === "memories",
  }),
  proposalContext: () => ({
    owner: state.user?.user_id ?? null,
    server: `${globalThis.location.origin}${globalThis.location.pathname}`,
    sessionId: state.sessionId,
    mode: !elements.settingsView.hidden && state.settingsTab === "memories" ? "manager"
      : !elements.appView.hidden && state.appTab === "agent" ? "chat" : "",
    visible: Boolean(state.user) && !document.hidden,
  }),
};

function showToast(message, kind = "info") {
  elements.toast.textContent = message;
  elements.toast.classList.toggle("error", kind === "error");
  elements.toast.classList.add("show");
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => elements.toast.classList.remove("show"), 3000);
}

function showOnly(view) {
  if (view !== "app") {
    closeReplyDetails();
    if (elements.agentControlDialog?.open) elements.agentControlDialog.close();
    if (elements.sessionRenameDialog?.open) elements.sessionRenameDialog.close();
  }
  elements.authView.hidden = view !== "auth";
  elements.onboardingView.hidden = view !== "onboarding";
  elements.appView.hidden = view !== "app";
  elements.settingsView.hidden = view !== "settings";
  if (view !== "app") syncCampusClock();
  document.body.style.overflow = ["app", "settings"].includes(view) ? "hidden" : "auto";
  syncCampusRouteMaps();
  syncCampusPlaceSelection();
  syncBaiduMapSettings();
  window.CampusFlowMemories?.sync();
  window.CampusFlowExperiences?.sync();
  window.CampusFlowMemoryProposals?.sync();
  syncMemoryReceipts();
}

function setButtonBusy(button, busy, label) {
  button.disabled = busy;
  const span = button.querySelector(".action-label") ?? button.querySelector("span");
  if (span) {
    if (!button.dataset.originalLabel) button.dataset.originalLabel = span.textContent;
    span.textContent = busy ? label : button.dataset.originalLabel;
  }
}

function switchAuth(mode) {
  const register = mode === "register";
  elements.loginForm.hidden = register;
  elements.registerForm.hidden = !register;
  elements.authTitle.textContent = register ? "创建账户" : "登录";
  $$('[data-auth-tab]').forEach((button) => {
    button.classList.toggle("active", button.dataset.authTab === mode);
  });
}

async function submitAuth(form, endpoint) {
  const button = form.querySelector("button[type='submit']");
  const body = Object.fromEntries(new FormData(form));
  if (endpoint === "/api/v1/auth/register") {
    const key = typeof body.api_key === "string" ? body.api_key.trim() : "";
    if (key) body.api_key = key;
    else delete body.api_key;
  }
  setButtonBusy(button, true, "正在建立连接…");
  try {
    const payload = await api(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const desktop = document.documentElement.dataset.platform === "windows" ? window.campusFlowDesktop : null;
    if (desktop) {
      const saved = await desktop.session(payload.access_token, Boolean(form.querySelector("#windowsRemember")?.checked));
      if (saved?.message) showToast(saved.message, "error");
    } else httpWebSession?.save(payload.access_token);
    state.user = payload.user;
    if (desktop?.historyUseOwner) await desktop.historyUseOwner(state.user.user_id).catch(() => {});
    if (state.user.onboarding_complete) showApp();
    else showOnboarding();
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setButtonBusy(button, false, "");
  }
}

async function logout() {
  stopMemoryReceipts();
  window.CampusFlowMemories?.suspend();
  window.CampusFlowExperiences?.suspend();
  window.CampusFlowMemoryProposals?.suspend();
  try {
    await api("/api/v1/auth/logout", {
      method: "POST",
      ...(httpWebSession && { keepalive: true, signal: AbortSignal.timeout?.(5000) }),
    });
  } catch {
    // The local UI should still clear its volatile state if the session already expired.
  }
  if (windowsClient()) {
    try {
      if (windowsClient().historyClear) await windowsClient().historyClear().catch(() => {});
      const result = await windowsClient().clear();
      if (result?.message) showToast(result.message, "error");
    }
    catch (error) { showToast(error.message, "error"); return; }
  }
  state.user = null;
  state.settingsContext = null;
  state.planning = null;
  state.timetable = null;
  state.campusMap = null;
  state.timetableImage = "";
  state.mapImage = "";
  state.scheduleSubscriptionUrl = "";
  state.scheduleSubscription = null;
  state.settingsContext = null;
  resetTodayDashboard();
  state.sessions = [];
  state.historySessions = [];
  elements.setupSubscriptionForm.reset();
  elements.scheduleSubscriptionForm.reset();
  elements.settingsApiKey.value = "";
  resetSession(false);
  elements.messageInput.value = "";
  resizeComposer();
  state.appTab = "today";
  elements.loginForm.reset();
  elements.registerForm.reset();
  switchAuth("login");
  showOnly("auth");
  if (window.CampusFlowWorkspace) document.dispatchEvent(new CustomEvent("campusflow:desktop-view", { detail: { tab: "logout", userId: null } }));
}

function showOnboarding() {
  state.setupStep = 1;
  elements.schoolInput.value = state.user?.school ?? elements.schoolInput.value;
  elements.campusInput.value = state.user?.campus ?? elements.campusInput.value;
  elements.semesterInput.value = state.user?.semester ?? elements.semesterInput.value;
  elements.setupKeyHint.textContent = state.user?.api_key_hint
    ? "已配置 DeepSeek Flash"
    : "图片识别需要配置 DeepSeek API Key";
  showOnly("onboarding");
  renderSetupStep();
}

function renderSetupStep() {
  if (elements.setupModelStatus) elements.setupModelStatus.hidden = state.setupStep === 1;
  $$('[data-setup-step]').forEach((panel) => {
    panel.hidden = Number(panel.dataset.setupStep) !== state.setupStep;
  });
  $$('[data-step-indicator]').forEach((indicator) => {
    const step = Number(indicator.dataset.stepIndicator);
    indicator.classList.toggle("active", step === state.setupStep);
    indicator.classList.toggle("done", step < state.setupStep);
  });
  elements.setupProgress.style.width = `${state.setupStep * 33.333}%`;
  elements.setupBackButton.disabled = state.setupStep === 1;
  const labels = {
    1: "继续：导入课表",
    2: "继续：导入地图",
    3: "确认并进入 CampusFlow",
  };
  elements.setupNextButton.querySelector(".action-label").textContent = labels[state.setupStep];
  if (window.CampusFlowWorkspace) window.scrollTo(0, 0);
}

function validateSetupStep() {
  if (state.setupStep === 1) {
    if (!elements.schoolInput.value.trim() || !elements.campusInput.value.trim() || !elements.semesterInput.value.trim()) {
      throw new Error("请完整填写学校、校区和学期。");
    }
  }
  if (state.setupStep === 2 && !state.timetable?.entries?.length) {
    throw new Error(window.CampusFlowWorkspace ? "请先手动添加或导入至少一条课程。" : "请先上传、解析并确认课表。");
  }
  if (state.setupStep === 3 && window.CampusFlowWorkspace && !state.campusMap?.places?.length) {
    const name = $("#windowsManualPlace").value.trim();
    if (name) state.campusMap = { campus_name: elements.campusInput.value.trim(), places: [{ name, category: "其他" }], warnings: [] };
  }
  if (state.setupStep === 3 && !state.campusMap?.places?.length) {
    throw new Error("请先上传并确认校园地图地点。");
  }
}

function addWindowsSetupCourse(event) {
  event.preventDefault();
  if (!window.CampusFlowWorkspace || state.setupStep !== 2) return;
  const form = event.currentTarget;
  const entry = Object.fromEntries(new FormData(form));
  entry.title = entry.title.trim();
  entry.location = entry.location.trim();
  if (!entry.title || entry.start_time >= entry.end_time) { showToast("请检查课程名称和起止时间。", "error"); return; }
  const entries = state.timetable?.entries ?? [];
  if (entries.length >= 500) { showToast("课表最多保存 500 条课程。", "error"); return; }
  if (entries.some(course => course.date === entry.date && course.title === entry.title && course.start_time === entry.start_time && course.end_time === entry.end_time)) {
    showToast("课表草稿已有这条课程。", "error"); return;
  }
  state.timetable = { ...state.timetable, entries: [...entries, entry] };
  renderTimetable();
  form.elements.title.value = "";
  form.elements.title.focus();
  showToast("已加入课表草稿");
}

async function advanceSetup() {
  try {
    validateSetupStep();
    if (state.setupStep < 3) {
      state.setupStep += 1;
      renderSetupStep();
      return;
    }
    await completeOnboarding();
  } catch (error) {
    showToast(error.message, "error");
  }
}

function readImage(file) {
  return new Promise((resolve, reject) => {
    if (!file || !["image/png", "image/jpeg", "image/webp", "image/gif"].includes(file.type)) {
      reject(new Error("请选择 PNG、JPEG、GIF 或 WebP 图片。"));
      return;
    }
    if (file.size > 16 * 1024 * 1024) {
      reject(new Error("图片不得超过 16 MiB。"));
      return;
    }
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("图片读取失败。"));
    reader.readAsDataURL(file);
  });
}

async function handleImageFile(file, kind) {
  try {
    const dataUrl = await readImage(file);
    const preview = kind === "timetable" ? elements.timetablePreview : elements.mapPreview;
    preview.replaceChildren();
    const image = document.createElement("img");
    image.src = dataUrl;
    image.alt = kind === "timetable" ? "待解析课表" : "待解析校园地图";
    preview.append(image);
    if (kind === "timetable") {
      state.timetableImage = dataUrl;
      state.timetable = null;
      elements.parseTimetableButton.disabled = false;
      setParseStatus(elements.timetableStatus, "图片已载入，等待解析", "");
      elements.timetableReview.hidden = true;
    } else {
      state.mapImage = dataUrl;
      state.campusMap = null;
      elements.parseMapButton.disabled = false;
      setParseStatus(elements.mapStatus, "图片已载入，等待解析", "");
      elements.mapReview.hidden = true;
    }
  } catch (error) {
    showToast(error.message, "error");
  }
}

function setParseStatus(element, text, kind) {
  element.textContent = text;
  element.className = `parse-status${kind ? ` ${kind}` : ""}`;
}

async function parseImage(kind) {
  const isTimetable = kind === "timetable";
  const imageData = isTimetable ? state.timetableImage : state.mapImage;
  const button = isTimetable ? elements.parseTimetableButton : elements.parseMapButton;
  const statusElement = isTimetable ? elements.timetableStatus : elements.mapStatus;
  if (!imageData) return;

  setButtonBusy(button, true, "Flash 正在识别…");
  setParseStatus(statusElement, "正在读取图片并生成结构化数据，通常需要 20–60 秒…", "working");
  try {
    const payload = await api(`/api/v1/onboarding/parse-${isTimetable ? "timetable" : "map"}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image_data: imageData }),
    });
    if (isTimetable) {
      state.timetable = payload;
      renderTimetable();
      setParseStatus(statusElement, `识别完成：${payload.entries.length} 条课程，请检查后继续。`, "success");
    } else {
      state.campusMap = payload;
      renderCampusMap();
      setParseStatus(statusElement, `数据包已生成：${payload.places.length} 个地点，请检查后继续。`, "success");
    }
  } catch (error) {
    setParseStatus(statusElement, error.message, "error");
    showToast(error.message, "error");
  } finally {
    setButtonBusy(button, false, "");
    button.disabled = false;
  }
}

async function previewScheduleSubscription(event) {
  event.preventDefault();
  const url = elements.setupSubscriptionUrl.value.trim();
  if (!url) return;
  setButtonBusy(elements.setupSubscriptionButton, true, "正在读取…");
  elements.setupSubscriptionStatus.textContent = "正在安全读取 HDUHelp iCalendar…";
  elements.setupSubscriptionStatus.className = "working";
  try {
    const payload = await api("/api/v1/schedule-subscriptions/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    state.scheduleSubscriptionUrl = url;
    state.timetable = {
      entries: payload.entries,
      warnings: payload.warnings,
    };
    elements.setupSubscriptionUrl.value = "";
    renderTimetable();
    elements.setupSubscriptionStatus.textContent = `已读取 ${payload.event_count} 条课程，完成首次配置后将加密保存订阅。`;
    elements.setupSubscriptionStatus.className = "success";
    showToast(`已读取 ${payload.calendar_name}`);
  } catch (error) {
    elements.setupSubscriptionStatus.textContent = error.message;
    elements.setupSubscriptionStatus.className = "error";
    showToast(error.message, "error");
  } finally {
    setButtonBusy(elements.setupSubscriptionButton, false, "");
  }
}

function courseInput(entry, field, type = "text") {
  const input = document.createElement("input");
  input.type = type;
  input.value = entry[field] ?? "";
  input.title = field;
  input.addEventListener("change", () => {
    entry[field] = input.value;
  });
  return input;
}

function renderTimetable() {
  elements.timetableTable.replaceChildren();
  const entries = state.timetable?.entries ?? [];
  elements.timetableSummary.textContent = `${entries.length} 条课程记录`;
  elements.timetableReview.hidden = false;
  entries.forEach((entry, index) => {
    const row = document.createElement("div");
    row.className = "course-row";
    row.append(
      courseInput(entry, "date", "date"),
      courseInput(entry, "title"),
      courseInput(entry, "start_time", "time"),
      courseInput(entry, "end_time", "time"),
      courseInput(entry, "location"),
      courseInput(entry, "teacher"),
    );
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "×";
    remove.setAttribute("aria-label", `删除 ${entry.title}`);
    remove.addEventListener("click", () => {
      state.timetable.entries.splice(index, 1);
      renderTimetable();
    });
    row.append(remove);
    elements.timetableTable.append(row);
  });
}

function renderCampusMap() {
  const places = state.campusMap?.places ?? [];
  elements.campusMapName.textContent = state.campusMap?.campus_name || "未命名校区";
  elements.placeCount.textContent = `${places.length} 个地点`;
  elements.placeCloud.replaceChildren();
  elements.mapReview.hidden = false;
  places.forEach((place, index) => {
    const tag = document.createElement("div");
    tag.className = "place-tag";
    const name = document.createElement("span");
    name.textContent = place.name;
    const category = document.createElement("small");
    category.textContent = place.category;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "×";
    remove.setAttribute("aria-label", `删除 ${place.name}`);
    remove.addEventListener("click", () => {
      state.campusMap.places.splice(index, 1);
      renderCampusMap();
    });
    tag.append(name, category, remove);
    elements.placeCloud.append(tag);
  });
}

async function completeOnboarding() {
  setButtonBusy(elements.setupNextButton, true, "正在创建校园空间…");
  try {
    const desktop = Boolean(window.CampusFlowWorkspace);
    const timetable = state.timetable?.entries ?? [];
    const body = {
      school: elements.schoolInput.value.trim(), campus: elements.campusInput.value.trim(), semester: elements.semesterInput.value.trim(),
      timetable, campus_map: state.campusMap,
    };
    if (desktop) {
      const baseline = await api("/api/v1/onboarding");
      body.expected_revision = baseline.revision;
      body.operation_id = desktopOperationId();
    }
    const payload = await api("/api/v1/onboarding", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    state.user = payload.user;
    state.settingsContext = { timetable, campus_map: state.campusMap };
    if (state.scheduleSubscriptionUrl) {
      try {
        const synced = await api("/api/v1/schedule-subscriptions", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: state.scheduleSubscriptionUrl }),
        });
        state.settingsContext = await api("/api/v1/me/context");
        state.scheduleSubscription = synced.status;
        showToast(`订阅已连接，共同步 ${synced.imported_count} 条课程`);
      } catch (error) {
        showToast(`基础资料已保存，但订阅连接失败：${error.message}`, "error");
      } finally {
        state.scheduleSubscriptionUrl = "";
      }
    } else {
      showToast(`已连接 ${payload.timetable_count} 条课程和 ${payload.campus_place_count} 个地点`);
    }
    showApp();
  } finally {
    setButtonBusy(elements.setupNextButton, false, "");
  }
}

async function loadWindowsOfficialCampus() {
  const owner = state.user?.user_id;
  const school = elements.schoolInput.value.trim();
  const campus = elements.campusInput.value.trim();
  try {
    const data = await api(`/api/v1/onboarding/campus-data?${new URLSearchParams({ school, campus })}`);
    if (owner !== state.user?.user_id || elements.onboardingView.hidden || state.setupStep !== 3 ||
        school !== elements.schoolInput.value.trim() || campus !== elements.campusInput.value.trim()) return;
    const places = data.places.map(({ name, category, zone, aliases }) => ({ name, category, zone, aliases }));
    if (!places.length) throw new Error("当前校园资料暂无地点。可填写一个校园地点。");
    state.campusMap = { campus_name: campus, places, warnings: [] };
    renderCampusMap();
    showToast(`已载入 ${places.length} 个校园地点`);
  } catch (error) { if (owner === state.user?.user_id) showToast(error.message, "error"); }
}

function showApp() {
  showOnly("app");
  elements.userName.textContent = state.user.display_name;
  elements.userInitial.textContent = state.user.display_name.slice(0, 1).toUpperCase();
  elements.contextLine.textContent = `已连接：${state.user.school} · ${state.user.campus} · ${state.user.semester}。AI 凭据由账户安全托管。`;
  elements.credentialHint.textContent = state.user.api_key_hint
    ? `已配置 ${state.user.api_key_hint} · 点击管理`
    : "未配置 · 点击管理";
  setSessionId();
  switchAppTab(state.appTab);
}

function switchAppTab(tab) {
  if (tab !== "agent") closeReplyDetails();
  const changed = state.appTab !== tab;
  state.appTab = tab;
  window.CampusFlowMemoryProposals?.sync();
  syncMemoryReceipts();
  syncCampusRouteMaps();
  syncCampusPlaceSelection();
  $$('[data-app-tab]').forEach((button) => {
    const active = button.dataset.appTab === tab;
    button.classList.toggle("active", active);
    if (active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  $$('[data-app-surface]').forEach((surface) => {
    surface.hidden = surface.dataset.appSurface !== tab;
  });
  if (changed && window.CampusFlowWorkspace) $(".app-stage").scrollTop = 0;
  syncCampusClock();
  if (tab === "today") loadTodayDashboard();
  if (tab === "plans" || (tab === "today" && window.CampusFlowWorkspace)) loadPlans();
  if (tab === "skills") loadSkills();
  if (tab === "agent") elements.messageInput.focus();
  if (window.CampusFlowWorkspace) {
    document.dispatchEvent(new CustomEvent("campusflow:desktop-view", { detail: { tab, userId: state.user?.user_id ?? null } }));
  }
}

function fillComposerPrompt(prompt) {
  if (!prompt) return;
  const input = elements.messageInput;
  if (input.value.trim() && input.value !== prompt) {
    showToast("已保留未发送的草稿。清空输入框后可使用快捷问题。");
  } else {
    const inserted = input.value !== prompt;
    input.value = prompt;
    resizeComposer();
    if (inserted && window.CampusFlowWorkspace) {
      playWindowsMotion(input, "assistant-prompt-filled", [{ backgroundColor: "var(--h2-bg)" }, { backgroundColor: "transparent" }], 180);
    }
  }
  input.focus();
}

function openAgentWithPrompt(prompt = "") {
  if (!elements.settingsView.hidden) {
    showApp();
  }
  switchAppTab("agent");
  fillComposerPrompt(prompt);
}

const WEEKDAY_LABELS = ["日", "一", "二", "三", "四", "五", "六"];
const campusDateFormatter = new Intl.DateTimeFormat("zh-CN", {
  timeZone: "Asia/Shanghai", month: "long", day: "numeric", weekday: "long",
});
const campusClockFormatter = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});
const courseDayFormatter = new Intl.DateTimeFormat("zh-CN", {
  timeZone: "UTC", month: "numeric", day: "numeric", weekday: "short",
});

function readCampusClock(now) {
  const parts = Object.fromEntries(campusClockFormatter.formatToParts(now).map(({ type, value }) => [type, value]));
  return {
    date: [parts.year, parts.month, parts.day].join("-"),
    time: [parts.hour, parts.minute].join(":"),
    hour: Number(parts.hour),
  };
}

function dateFromKey(key) {
  return new Date(key + "T00:00:00Z");
}

function clockMinutes(time) {
  const [hours, minutes] = time.split(":").map(Number);
  return hours * 60 + minutes;
}

function upcomingDayLabel(courseDate, campusDate) {
  if (courseDate === campusDate) return "今天";
  const target = dateFromKey(courseDate);
  const dayGap = (target - dateFromKey(campusDate)) / 86400000;
  if (dayGap === 1) return "明天";
  return courseDayFormatter.format(target);
}

// A course keeps one colour everywhere it appears, so the week reads at a glance.
// Colours follow the sorted list of course names, so the first six courses never share one.
function courseHues(timetable) {
  const titles = [...new Set(timetable.map((item) => item.title))].sort((left, right) => left.localeCompare(right, "zh-CN"));
  return new Map(titles.map((title, index) => [title, (index % 6) + 1]));
}

// The header follows the real sky: its palette is the time of day and the sun or moon marks how far the day has run.
function renderTodaySky(minutes) {
  const hero = document.getElementById("todayHero");
  if (!hero) return;
  const period = minutes < 300 ? "night" : minutes < 480 ? "dawn" : minutes < 1020 ? "day" : minutes < 1140 ? "dusk" : "night";
  const progress = period === "night" ? ((minutes + 1440 - 1140) % 1440) / 600 : (minutes - 300) / 840;
  hero.dataset.period = period;
  hero.style.setProperty("--sky-progress", Math.min(1, Math.max(0, progress)).toFixed(3));
}

function renderWeekStrip() {
  const strip = document.getElementById("weekStrip");
  const view = state.todayView;
  if (!strip || !view) return;
  const today = dateFromKey(view.campusDate);
  const monday = new Date(today);
  monday.setUTCDate(today.getUTCDate() - ((today.getUTCDay() + 6) % 7));
  const focusedDate = strip.contains(document.activeElement) ? document.activeElement.dataset.date : undefined;
  strip.replaceChildren();
  for (let index = 0; index < 7; index += 1) {
    const day = new Date(monday);
    day.setUTCDate(monday.getUTCDate() + index);
    const key = day.toISOString().slice(0, 10);
    const count = view.timetable.filter((item) => item.date === key).length;
    const button = document.createElement("button");
    button.type = "button";
    button.className = `week-day${key === view.campusDate ? " today" : ""}`;
    button.dataset.date = key;
    button.setAttribute("aria-pressed", String(key === view.selectedDate));
    button.setAttribute("aria-label", `${day.getUTCMonth() + 1}月${day.getUTCDate()}日 周${WEEKDAY_LABELS[day.getUTCDay()]}，${count} 节课`);
    const weekday = document.createElement("small");
    weekday.textContent = key === view.campusDate ? "今天" : WEEKDAY_LABELS[day.getUTCDay()];
    const number = document.createElement("b");
    number.textContent = day.getUTCDate();
    const dots = document.createElement("i");
    for (let dot = 0; dot < Math.min(count, 4); dot += 1) dots.append(document.createElement("span"));
    button.append(weekday, number, dots);
    button.addEventListener("click", () => {
      state.todayView.selectedDate = key;
      for (const dateButton of strip.querySelectorAll("button")) {
        dateButton.setAttribute("aria-pressed", String(dateButton === button));
      }
      renderDayCourses();
    });
    strip.append(button);
    if (key === focusedDate) button.focus({ preventScroll: true });
  }
}

function renderDayCourses() {
  const view = state.todayView;
  if (!view) return;
  const isToday = view.selectedDate === view.campusDate;
  const selected = dateFromKey(view.selectedDate);
  const courses = view.timetable.filter((item) => item.date === view.selectedDate);
  const listTitle = document.getElementById("todayListTitle");
  if (listTitle) {
    listTitle.textContent = isToday ? "今日课表" : `${selected.getUTCMonth() + 1}月${selected.getUTCDate()}日 周${WEEKDAY_LABELS[selected.getUTCDay()]}`;
  }
  elements.todayCourseCount.textContent = `${courses.length} 节课`;
  elements.todayCourseList.replaceChildren();
  if (!courses.length) {
    const emptyDay = contextListItem(isToday ? "今天没有排课" : "这一天没有排课", "可以留给自习、运动或休息。");
    emptyDay.className = "day-empty";
    elements.todayCourseList.append(emptyDay);
    return;
  }
  const nowLine = () => {
    const line = document.createElement("div");
    line.className = "now-line";
    line.setAttribute("aria-hidden", "true");
    const label = document.createElement("span");
    label.textContent = view.campusTime;
    line.append(label);
    return line;
  };
  let nextMarked = false;
  let nowPlaced = !isToday;
  courses.forEach((course) => {
    const item = document.createElement("article");
    item.innerHTML = `<time>${course.start_time}<small>${course.end_time}</small></time><div class="course-block"><h3></h3><p></p></div>`;
    item.dataset.hue = view.hues.get(course.title) ?? 1;
    item.querySelector("h3").textContent = course.title;
    item.querySelector("p").textContent = `${course.location || "地点待定"}${course.teacher ? ` · ${course.teacher}` : ""}`;
    // On today's list each lesson also says where the day stands: finished, in session, or next.
    let courseState = "later";
    if (isToday) {
      if (course.end_time <= view.campusTime) courseState = "past";
      else if (course.start_time <= view.campusTime) { courseState = "now"; nowPlaced = true; }
      else {
        if (!nowPlaced) { elements.todayCourseList.append(nowLine()); nowPlaced = true; }
        if (!nextMarked) { courseState = "next"; nextMarked = true; }
      }
    }
    item.dataset.state = courseState;
    if (courseState === "now" || courseState === "next") {
      const stateLabel = document.createElement("span");
      stateLabel.className = "course-state";
      stateLabel.textContent = courseState === "now" ? "正在上课" : "下一节";
      item.querySelector("h3").append(stateLabel);
    }
    elements.todayCourseList.append(item);
  });
  if (!nowPlaced) elements.todayCourseList.append(nowLine());
}

function refreshTodayDashboard(now, contextChanged = false) {
  const { date, time, hour } = readCampusClock(now);
  renderTodaySky(clockMinutes(time));
  elements.todayGreeting.textContent = (hour < 11 ? "早上" : hour < 18 ? "下午" : "晚上") + "好，" + state.user.display_name;
  elements.todayDate.textContent = campusDateFormatter.format(now) + " · " + (state.user.campus ?? "校园");

  const view = state.todayView;
  if (!view) return;
  const dateChanged = view.campusDate !== date;
  if (dateChanged) view.selectedDate = date;
  view.campusDate = date;
  view.campusTime = time;
  if (dateChanged || contextChanged) renderWeekStrip();
  if (dateChanged || contextChanged || view.selectedDate === date) renderDayCourses();

  const courses = view.timetable.filter((item) => item.date === date);
  // Timetable is sorted by date and time when it is loaded.
  const next = view.timetable.find((item) => item.date > date || (item.date === date && item.start_time > time));
  const current = courses.find((item) => item.start_time <= time && item.end_time > time);
  const finished = courses.filter((item) => item.end_time <= time).length;
  const brief = document.getElementById("todayBrief");
  if (brief) {
    if (!courses.length) brief.textContent = "今天没有排课，适合安排一段完整的自主学习。";
    else if (current) brief.textContent = `正在上「${current.title}」，${current.end_time} 下课。今天共 ${courses.length} 节课。`;
    else if (next?.date === date && !finished) brief.textContent = `今天 ${courses.length} 节课，第一节 ${next.start_time}「${next.title}」。`;
    else if (next?.date === date) brief.textContent = `今天 ${courses.length} 节课，已上完 ${finished} 节，下一节 ${next.start_time}「${next.title}」。`;
    else brief.textContent = `今天的 ${courses.length} 节课都上完了。`;
  }
  elements.todaySuggestion.textContent = courses.length
    ? "最后一节课后，留 30 分钟整理笔记。"
    : "从最近的课程里选一项重点复习。";
  elements.nextCourseTitle.textContent = next?.title ?? "近期没有课程";
  elements.nextCourseMeta.textContent = next
    ? `${upcomingDayLabel(next.date, date)} ${next.start_time}–${next.end_time} · ${next.location || "地点待定"}`
    : "";
  const countdown = document.getElementById("nextCountdown");
  if (countdown) {
    const gap = next?.date === date ? clockMinutes(next.start_time) - clockMinutes(time) : 0;
    countdown.textContent = gap > 0
      ? `${gap >= 60 ? `${Math.floor(gap / 60)} 小时${gap % 60 ? ` ${gap % 60} 分钟` : ""}` : `${gap} 分钟`}后开始`
      : "";
  }
}

let campusClockTimer;
function syncCampusClock() {
  clearTimeout(campusClockTimer);
  if (!state.user || document.hidden || elements.appView.hidden) return;
  const now = new Date();
  if (state.appTab === "today") refreshTodayDashboard(now);
  else if (windowsPlanVisible()) refreshWindowsPlanStatuses(now);
  else return;
  campusClockTimer = setTimeout(syncCampusClock, 60000 - now.getTime() % 60000);
}

function resetTodayDashboard() {
  state.todayView = null;
  document.getElementById("weekStrip")?.replaceChildren();
  document.getElementById("todayBrief")?.replaceChildren();
  document.getElementById("nextCountdown")?.replaceChildren();
  elements.todayCourseList.replaceChildren();
  elements.todayCourseCount.textContent = "0 节课";
  elements.todayPlaceCount.textContent = "—";
  elements.todayHistoryCount.textContent = "—";
  elements.todaySuggestion.textContent = "正在读取课表…";
  elements.nextCourseTitle.textContent = "正在读取课表…";
  elements.nextCourseMeta.textContent = "";
}

async function loadTodayDashboard() {
  const owner = state.user;
  try {
    const [context] = await Promise.all([
      state.settingsContext ?? api("/api/v1/me/context"),
      refreshSessions(),
    ]);
    if (owner !== state.user) return;
    state.settingsContext = context;
    const timetable = [...(context.timetable ?? [])].sort((left, right) =>
      (left.date + " " + left.start_time).localeCompare(right.date + " " + right.start_time)
    );
    state.todayView = { ...state.todayView, timetable, hues: courseHues(timetable) };
    elements.todayPlaceCount.textContent = context.campus_map?.places?.length ?? 0;
    if (state.appTab === "today" && !elements.appView.hidden) {
      refreshTodayDashboard(new Date(), true);
    }
  } catch (error) {
    if (owner === state.user) showToast(error.message, "error");
  }
}

function desktopReminderKey(owner) {
  return `campusflow.windows.background-reminders.${owner}`;
}

function desktopRemindersEnabled() {
  return Boolean(state.user && localStorage.getItem(desktopReminderKey(state.user.user_id)) === "on");
}

async function syncDesktopReminders(tasks) {
  const desktop = windowsClient();
  if (!desktop?.reminders) return false;
  const now = Date.now();
  const reminders = tasks.filter(task => task.status === "pending" && task.start_at && task.reminder_minutes != null)
    .map(task => ({ id: task.task_id, title: [...task.title].slice(0, 120).join(""), at: Date.parse(task.start_at) - task.reminder_minutes * 60000 }))
    .filter(task => task.at > now && task.at <= now + 366 * 86400000)
    .sort((left, right) => left.at - right.at).slice(0, 100);
  return desktop.reminders(reminders, desktopRemindersEnabled());
}

async function setDesktopReminders(enabled) {
  const owner = state.user?.user_id;
  if (!owner) return false;
  const tasks = enabled ? (await api("/api/v1/planning")).tasks : state.planning?.tasks ?? [];
  if (state.user?.user_id !== owner) return false;
  const key = desktopReminderKey(owner);
  const original = desktopRemindersEnabled();
  localStorage.setItem(key, enabled ? "on" : "off");
  try {
    if (await syncDesktopReminders(tasks)) return true;
  } catch { /* Restore the visible setting if the desktop rejected the change. */ }
  localStorage.setItem(key, original ? "on" : "off");
  return false;
}

let planningLoadVersion = 0;

async function loadPlans(taskChange) {
  const owner = state.user;
  const version = ++planningLoadVersion;
  const todayTasks = window.CampusFlowWorkspace ? $("#windowsTodayTaskList") : null;
  const keepPlanRows = taskChange && windowsPlanVisible();
  if (todayTasks && state.appTab === "today") todayTasks.textContent = "正在读取待办…";
  if (!keepPlanRows) {
    elements.planList.innerHTML = '<div class="plan-empty">正在读取执行计划…</div>';
    elements.planGoals.innerHTML = '<div class="goal-empty">正在载入目标…</div>';
  }
  try {
    const payload = await api("/api/v1/planning");
    if (owner !== state.user || version !== planningLoadVersion) return;
    state.planning = payload;
    elements.planProgress.textContent = `${payload.progress}%`;
    elements.planProgressBar.style.width = `${payload.progress}%`;
    elements.planProgressBar.closest("article")?.style.setProperty("--progress", payload.progress);
    elements.planTaskCount.textContent = payload.total_tasks;
    elements.planDueToday.textContent = payload.due_today;
    elements.planCompleted.textContent = payload.completed_tasks;
    const restoreFocus = keepPlanRows && document.activeElement === windowsPlanCheck(taskChange.taskId);
    renderPlanningTasks();
    if (keepPlanRows && windowsPlanVisible()) {
      const check = windowsPlanCheck(taskChange.taskId);
      if (restoreFocus) focusWindowsPlanTask(taskChange.taskId);
      if (taskChange.completed && check?.closest(".task-item").dataset.planStatus === "completed") {
        playWindowsMotion(check, "plan-complete", [
          { transform: "scale(1)" }, { transform: "scale(1.14)", offset: 0.48 }, { transform: "scale(1)" },
        ], 180);
      }
    }
    renderPlanGoals(payload.plans);
    if (window.CampusFlowWorkspace) renderDesktopTodayTasks(payload.tasks);
    if (windowsClient()) void syncDesktopReminders(payload.tasks).catch(() => {});
    return true;
  } catch (error) {
    if (owner !== state.user || version !== planningLoadVersion) return;
    if (todayTasks) todayTasks.textContent = "待办暂时无法读取。";
    if (!keepPlanRows) {
      elements.planList.innerHTML = '<div class="plan-empty">读取失败，请稍后重试。</div>';
      elements.planGoals.innerHTML = '<div class="goal-empty">目标载入失败</div>';
    }
    showToast(error.message, "error");
    return false;
  }
}

function renderDesktopTodayTasks(tasks) {
  const date = new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Shanghai" });
  const today = date.format(new Date());
  const list = $("#windowsTodayTaskList");
  list.replaceChildren();
  const scheduled = tasks.filter(task => task.status === "pending" && task.start_at && date.format(new Date(task.start_at)) === today)
    .sort((left, right) => Date.parse(left.start_at) - Date.parse(right.start_at));
  if (!scheduled.length) list.textContent = "今天没有待完成的定时任务。";
  for (const task of scheduled) {
    const row = document.createElement("div");
    row.className = "wf-row";
    const title = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = task.title;
    const time = document.createElement("small");
    time.textContent = new Intl.DateTimeFormat("zh-CN", { timeStyle: "short", timeZone: "Asia/Shanghai" }).format(new Date(task.start_at));
    title.append(name, time);
    const complete = document.createElement("button");
    complete.type = "button";
    complete.className = "wf-button";
    complete.textContent = "完成";
    complete.addEventListener("click", () => setTaskCompleted(task, true, complete));
    const actions = document.createElement("div");
    actions.className = "wf-controls";
    actions.append(desktopFocusButton(task), complete);
    row.append(title, actions);
    list.append(row);
  }
}

function desktopFocusButton(task) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "wf-button desktop-task-focus";
  button.textContent = "专注";
  button.addEventListener("click", () => window.CampusFlowWorkspace?.focusTask?.(task.task_id, task.title));
  return button;
}

function taskTimeLabel(task, campusLocal = false) {
  if (!task.start_at) return "暂未安排时间";
  const start = new Date(campusLocal ? windowsPlanDate(task.start_at) : task.start_at);
  const timeZone = campusLocal ? "Asia/Shanghai" : undefined;
  const day = start.toLocaleDateString("zh-CN", { month: "numeric", day: "numeric", weekday: "short", timeZone });
  const time = start.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", timeZone });
  const reminder = task.reminder_minutes != null ? ` · 提前 ${task.reminder_minutes} 分钟提醒` : "";
  return `${day} ${time}${reminder}`;
}

const windowsPlanStatusLabels = {
  active: "进行中", due: "今日到期", completed: "已完成", overdue: "已逾期", upcoming: "待开始", "no-date": "未安排",
};
const windowsPlanTaskSaves = new Set();

function windowsPlanVisible() {
  return window.CampusFlowWorkspace && state.appTab === "plans" && !elements.appView.hidden;
}

function windowsPlanDate(value) {
  // The service interprets legacy timestamps without an offset as campus-local.
  return Date.parse(/[zZ]$|[+-]\d{2}:\d{2}$/.test(value) ? value : value + "+08:00");
}

function windowsPlanStatus(task, now, today) {
  if (task.status === "completed") return "completed";
  const start = windowsPlanDate(task.start_at ?? "");
  if (!Number.isFinite(start)) return "no-date";
  const end = task.end_at ? windowsPlanDate(task.end_at) : start;
  if (end < now) return "overdue";
  if (start <= now && now < end) return "active";
  return readCampusClock(new Date(start)).date === today ? "due" : "upcoming";
}

function updateWindowsPlanStatus(row, task, now, today) {
  const status = windowsPlanStatus(task, now, today);
  if (row.dataset.planStatus === status) return;
  row.dataset.planStatus = status;
  row.querySelector(".plan-task-status").textContent = windowsPlanStatusLabels[status];
}

function refreshWindowsPlanStatuses(now) {
  const today = readCampusClock(now).date;
  const tasks = new Map((state.planning?.tasks ?? []).map(task => [task.task_id, task]));
  for (const row of elements.planList.querySelectorAll("[data-plan-task-id]")) {
    const task = tasks.get(row.dataset.planTaskId);
    if (task) updateWindowsPlanStatus(row, task, now, today);
  }
}

function windowsPlanCheck(taskId) {
  return elements.planList.querySelector(`[data-plan-task-id="${CSS.escape(taskId)}"] .task-check`);
}

function focusWindowsPlanTask(taskId) {
  if (windowsPlanVisible()) (windowsPlanCheck(taskId) ?? $(".task-filters button.active"))?.focus();
}

function playWindowsMotion(target, id, frames, duration) {
  if (!target.animate || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  target.getAnimations().find(animation => animation.id === id)?.cancel();
  target.animate(frames, { id, duration, easing: "ease-out" });
}

function renderPlanningTasks() {
  const tasks = state.planning?.tasks ?? [];
  const filtered = tasks.filter((task) => state.taskFilter === "all" || task.status === state.taskFilter);
  const desktop = window.CampusFlowWorkspace;
  const now = desktop ? new Date() : null;
  const today = desktop ? readCampusClock(now).date : "";
  elements.planList.replaceChildren();
  if (!filtered.length) {
    elements.planList.innerHTML = '<div class="plan-empty"><b>当前筛选下没有待办</b><span>可以快速添加，或让 Agent 根据目标生成完整计划。</span></div>';
    return;
  }
  filtered.forEach((task) => {
    const item = document.createElement("article");
    item.className = `task-item ${task.status}`;
    const check = document.createElement("button");
    check.type = "button";
    check.className = "task-check";
    check.setAttribute("aria-label", task.status === "completed" ? "恢复待办" : "完成待办");
    check.textContent = task.status === "completed" ? "✓" : "";
    check.addEventListener("click", () => setTaskCompleted(task, task.status !== "completed", check));
    const content = document.createElement("div");
    const title = document.createElement("b");
    title.textContent = task.title;
    const meta = document.createElement("span");
    meta.textContent = `${taskTimeLabel(task, Boolean(desktop))}${task.location ? ` · ${task.location}` : ""}`;
    content.append(title, meta);
    if (desktop) {
      const badge = document.createElement("span");
      badge.className = "plan-task-status";
      meta.before(badge);
      item.dataset.planTaskId = task.task_id;
      if (!task.start_at && task.status !== "completed") meta.textContent = task.location ?? "";
      if (!meta.textContent) meta.remove();
      if (state.user && windowsPlanTaskSaves.has(taskStatusKey(state.user.user_id, task.task_id))) {
        check.setAttribute("aria-disabled", "true");
      }
    }
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "task-remove";
    remove.textContent = "删除";
    remove.addEventListener("click", () => removeTask(task, remove));
    if (desktop && task.status === "pending") {
      const actions = document.createElement("div");
      actions.className = "desktop-task-actions";
      actions.append(desktopFocusButton(task), remove);
      item.append(check, content, actions);
    } else {
      item.append(check, content, remove);
    }
    if (desktop) updateWindowsPlanStatus(item, task, now, today);
    elements.planList.append(item);
  });
}

function renderPlanGoals(plans) {
  elements.planGoals.replaceChildren();
  if (!plans.length) {
    elements.planGoals.innerHTML = '<div class="goal-empty"><b>还没有长期目标</b><span>让 Agent 创建包含里程碑和时间块的计划。</span></div>';
    return;
  }
  plans.forEach((plan) => {
    const card = document.createElement("article");
    card.className = "goal-card";
    const heading = document.createElement("div");
    const title = document.createElement("b");
    title.textContent = plan.title;
    const progress = document.createElement("strong");
    progress.textContent = `${plan.progress}%`;
    heading.append(title, progress);
    const summary = document.createElement("p");
    summary.textContent = plan.summary || `${plan.completed_count}/${plan.task_count} 个执行项已完成`;
    const bar = document.createElement("i");
    const fill = document.createElement("span");
    fill.style.width = `${plan.progress}%`;
    bar.append(fill);
    const milestones = document.createElement("ul");
    plan.milestones.forEach((milestone) => {
      const row = document.createElement("li");
      row.textContent = `${milestone.completed_count === milestone.task_count && milestone.task_count ? "✓" : "○"} ${milestone.title}`;
      milestones.append(row);
    });
    card.append(heading, summary, bar, milestones);
    elements.planGoals.append(card);
  });
}

function taskStatusKey(owner, taskId) {
  return `campusflow.task-status:${encodeURIComponent(owner)}:${encodeURIComponent(taskId)}`;
}

function taskStatusOwner(intent) {
  return state.user?.user_id === intent.owner;
}

function taskStatusRecord(owner, task, completed) {
  const key = taskStatusKey(owner, task.task_id);
  const existing = localStorage.getItem(key);
  if (existing) {
    const intent = JSON.parse(existing);
    if (intent.owner !== owner || intent.task_id !== task.task_id || !intent.request?.operation_id) {
      throw new Error("本地状态操作记录无法核对，请勿重复操作。");
    }
    return { intent, existing: true };
  }
  if (!Number.isSafeInteger(task.task_version) || task.task_version < 1) {
    throw new Error("未取得最新任务版本，请刷新规划后再操作。");
  }
  if (!completed && !task.completion_operation_id) {
    throw new Error("此任务未保留可核验的完成回执，无法安全恢复。");
  }
  const uuid = globalThis.crypto?.randomUUID?.bind(globalThis.crypto) ?? window.CampusFlowWorkspace?.uuid;
  if (!uuid) throw new Error("当前浏览器不支持安全操作标识，请升级浏览器。");
  const request = { operation_id: uuid(), kind: completed ? "complete" : "restore",
    expected_revision: task.task_version };
  if (!completed) request.source_operation_id = task.completion_operation_id;
  const intent = { owner, task_id: task.task_id, request };
  // Persist only identifiers, before HTTP. A lost response must never create a new intent.
  localStorage.setItem(key, JSON.stringify(intent));
  return { intent, existing: false };
}

function dismissTaskStatusDialog(taskId, fromWindowsPlan) {
  const dialog = document.querySelector("#taskStatusDialog");
  const restoreFocus = fromWindowsPlan && dialog?.contains(document.activeElement);
  dialog?.remove();
  if (restoreFocus) focusWindowsPlanTask(taskId);
}

async function taskStatusResult(intent, operation, fromWindowsPlan = false) {
  if (!taskStatusOwner(intent)) return;
  if (operation.operation_id !== intent.request.operation_id || operation.task_id !== intent.task_id ||
      operation.user_id !== intent.owner || operation.kind !== intent.request.kind ||
      operation.expected_revision !== intent.request.expected_revision ||
      (operation.source_operation_id ?? null) !== (intent.request.source_operation_id ?? null)) {
    throw new Error("状态回执与原操作不一致，未显示成功，请保留操作标识核对。");
  }
  if (operation.state === "applied") {
    const expected = intent.request.kind === "complete" ? "completed" : "pending";
    if (operation.receipt?.operation_id !== operation.operation_id ||
        operation.receipt?.task_id !== intent.task_id || operation.receipt?.after_status !== expected) {
      throw new Error("操作回执缺少完成凭据，尚未核实结果。");
    }
    localStorage.removeItem(taskStatusKey(intent.owner, intent.task_id));
    dismissTaskStatusDialog(intent.task_id, fromWindowsPlan);
    const title = expected === "completed" ? "待办已完成" : "待办已恢复";
    const taskChange = fromWindowsPlan ? { taskId: intent.task_id, completed: expected === "completed" } : undefined;
    const refreshed = await loadPlans(taskChange);
    if (taskStatusOwner(intent)) showToast(fromWindowsPlan && refreshed === false ? `${title}，列表暂未刷新。` : title);
    return;
  }
  if (operation.state === "cancelled") {
    localStorage.removeItem(taskStatusKey(intent.owner, intent.task_id));
    dismissTaskStatusDialog(intent.task_id, fromWindowsPlan);
    showToast("恢复预览已取消，任务保持原状态。");
    return;
  }
  if (operation.state !== "pending" || intent.request.kind !== "restore" || !operation.preview ||
      operation.preview.task?.task_id !== intent.task_id) {
    throw new Error("无法读取本次恢复预览，请查询原操作回执。");
  }
  renderTaskStatusDialog(intent, operation, "", fromWindowsPlan);
}

function renderTaskStatusDialog(intent, operation = null, failure = "", fromWindowsPlan = false) {
  if (!taskStatusOwner(intent)) return;
  document.querySelector("#taskStatusDialog")?.remove();
  const dialog = document.createElement("dialog");
  dialog.id = "taskStatusDialog";
  dialog.className = "action-card";
  dialog.setAttribute("aria-labelledby", "taskStatusTitle");
  Object.assign(dialog.style, { width: "min(30rem, calc(100vw - 2rem))", maxHeight: "80dvh",
    overflowY: "auto", padding: "1.5rem", borderRadius: "1.25rem", boxSizing: "border-box",
    background: "var(--cf-surface, white)", color: "var(--cf-ink, #29352f)" });
  const title = document.createElement("h2"); title.id = "taskStatusTitle";
  title.textContent = operation ? "核对恢复待办" : "操作结果未核实";
  const identity = document.createElement("p");
  identity.textContent = `操作标识：${intent.request.operation_id}`;
  Object.assign(identity.style, { overflowWrap: "anywhere", color: "var(--cf-muted, #626e65)", fontSize: "12px" });
  dialog.append(title, identity);
  const addLine = text => { const line = document.createElement("p"); line.textContent = text;
    Object.assign(line.style, { color: "var(--cf-ink, #29352f)", fontSize: "14px", lineHeight: "1.6" }); dialog.append(line); };
  const controls = document.createElement("div"); controls.className = "action-buttons";
  const button = (label, action) => {
    const element = document.createElement("button"); element.type = "button"; element.textContent = label;
    Object.assign(element.style, { minHeight: "44px", fontSize: "14px", color: "white",
      background: "var(--cf-accent, #416454)" });
    element.addEventListener("click", async () => {
      if (!taskStatusOwner(intent)) { dialog.remove(); return; }
      controls.querySelectorAll("button").forEach(item => { item.disabled = true; });
      try { await taskStatusResult(intent, await action(), fromWindowsPlan); }
      catch (error) { renderTaskStatusDialog(intent, null, error.message, fromWindowsPlan); }
    });
    controls.append(element); return element;
  };
  if (operation) {
    const preview = operation.preview, review = preview.course_review;
    addLine(preview.task.title);
    addLine(`${taskTimeLabel(preview.task)}${preview.task.location ? ` · ${preview.task.location}` : ""}`);
    addLine("已完成 → 未完成。仅改变完成状态，不会重建任务、自动改期或补发过去的提醒。");
    for (const warning of preview.warnings ?? []) addLine(warning);
    for (const conflict of preview.conflicts ?? []) addLine(`阻止恢复：${conflict}`);
    for (const overlap of review?.overlaps ?? []) {
      addLine(`课程重叠：${overlap.course?.title ?? "课程"} · ${overlap.overlap_start_at} 至 ${overlap.overlap_end_at}`);
    }
    let acknowledgement = null;
    const blocked = !review || !["none", "accepted", "needs_review", "unchecked"].includes(review.state) ||
      (preview.conflicts ?? []).length > 0;
    if (blocked) addLine("当前存在冲突或未完成的课程核对，请先处理，不能直接恢复。");
    const confirm = button("确认恢复为未完成", () => api(
      `/api/v1/task-status-operations/${encodeURIComponent(intent.request.operation_id)}/confirm`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ acknowledgements: acknowledgement?.checked ? [{
          candidate_id: review.candidate_id, review_digest: review.review_digest,
        }] : [] }),
      }));
    confirm.dataset.taskStatusConfirm = "";
    if (review?.requires_acknowledgement) {
      const label = document.createElement("label"); acknowledgement = document.createElement("input");
      acknowledgement.type = "checkbox"; acknowledgement.dataset.taskStatusAck = "";
      label.append(acknowledgement, document.createTextNode("我已核对以上课程重叠，同意按当前原时间恢复。"));
      dialog.append(label);
      acknowledgement.addEventListener("change", () => { confirm.disabled = blocked || !acknowledgement.checked; });
    }
    confirm.disabled = blocked || Boolean(review?.requires_acknowledgement);
    button("取消恢复", () => api(`/api/v1/task-status-operations/${encodeURIComponent(intent.request.operation_id)}/cancel`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: "{}",
    }));
  } else {
    addLine(failure || "网络响应未能核实。请查询原回执，不要重复创建操作。");
    addLine("只会查询同一个操作标识；未取得有效回执不会显示操作成功。");
  }
  button("查询原操作回执", () => api(`/api/v1/task-status-operations/${encodeURIComponent(intent.request.operation_id)}`));
  const close = document.createElement("button"); close.type = "button"; close.textContent = "暂时关闭";
  Object.assign(close.style, { minHeight: "44px", fontSize: "14px", color: "var(--cf-ink, #29352f)",
    background: "var(--cf-surface-soft, #f1f2eb)" });
  close.addEventListener("click", () => {
    if (fromWindowsPlan) dialog.close();
    else dialog.remove();
  }); controls.append(close);
  if (fromWindowsPlan) {
    dialog.addEventListener("close", () => {
      dialog.remove();
      focusWindowsPlanTask(intent.task_id);
    });
  }
  dialog.append(controls); document.body.append(dialog); dialog.showModal();
}

async function setTaskCompleted(task, completed, button) {
  const owner = state.user?.user_id;
  const fromWindowsPlan = Boolean(owner && windowsPlanVisible() && elements.planList.contains(button));
  const saveKey = fromWindowsPlan ? taskStatusKey(owner, task.task_id) : null;
  if (saveKey) {
    if (windowsPlanTaskSaves.has(saveKey)) return;
    windowsPlanTaskSaves.add(saveKey);
    button.setAttribute("aria-disabled", "true");
  } else {
    button.disabled = true;
  }
  let intent;
  try {
    if (!owner) throw new Error("请先登录后再操作。");
    const record = taskStatusRecord(owner, task, completed); intent = record.intent;
    let operation;
    try {
      operation = record.existing
        ? await api(`/api/v1/task-status-operations/${encodeURIComponent(intent.request.operation_id)}`)
        : await api(`/api/v1/tasks/${encodeURIComponent(task.task_id)}/status-operations`, {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(intent.request),
        });
    } catch (error) {
      // A definitive rejected creation has no committed operation. Transport failures remain unresolved.
      if (!record.existing && error.status >= 400 && error.status < 500 && ![408, 429].includes(error.status)) {
        localStorage.removeItem(taskStatusKey(owner, task.task_id)); intent = null;
      }
      throw error;
    }
    await taskStatusResult(intent, operation, fromWindowsPlan);
  } catch (error) {
    if (intent) renderTaskStatusDialog(intent, null, error.message, fromWindowsPlan);
    else showToast(error.message, "error");
  } finally {
    if (saveKey) {
      windowsPlanTaskSaves.delete(saveKey);
      button.removeAttribute("aria-disabled");
      if (state.user?.user_id === owner) windowsPlanCheck(task.task_id)?.removeAttribute("aria-disabled");
    } else {
      button.disabled = false;
    }
  }
}

async function removeTask(task, button) {
  button.disabled = true;
  try {
    await api(`/api/v1/tasks/${encodeURIComponent(task.task_id)}`, { method: "DELETE" });
    await loadPlans();
    showToast("待办已删除");
  } catch (error) {
    button.disabled = false;
    showToast(error.message, "error");
  }
}

async function createQuickTask(event) {
  event.preventDefault();
  const title = elements.quickTaskTitle.value.trim();
  if (!title) return;
  const button = elements.quickTaskForm.querySelector('button[type="submit"]');
  button.disabled = true;
  try {
    const time = elements.quickTaskTime.value;
    await api("/api/v1/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title,
        start_at: time || null,
        end_at: null,
        reminder_minutes: elements.quickTaskReminder.value ? Number(elements.quickTaskReminder.value) : null,
      }),
    });
    elements.quickTaskForm.reset();
    await loadPlans();
    showToast("待办已添加");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    button.disabled = false;
  }
}

function skillSymbol(skill) {
  const symbols = {
    "timetable-planner": "课",
    "campus-navigator": "图",
    "ddl-guardian": "时",
    "study-reviewer": "复",
  };
  return symbols[skill.skill_id] ?? "CF";
}

function filteredSkills() {
  const query = elements.skillSearch.value.trim().toLowerCase();
  const category = elements.skillCategory.value;
  return state.skills.filter((skill) => {
    const haystack = [skill.name, skill.description, ...skill.capabilities].join(" ").toLowerCase();
    return (!query || haystack.includes(query)) && (!category || skill.category === category);
  });
}

function renderSkillLibrary() {
  const desktop = window.CampusFlowWorkspace;
  elements.skillInstalledCount.textContent = state.skills.filter((skill) => skill.installed).length;
  elements.skillEnabledCount.textContent = state.skills.filter((skill) => skill.enabled).length;
  elements.skillGrid.replaceChildren();
  const skills = filteredSkills();
  if (!skills.length) {
    elements.skillGrid.innerHTML = '<div class="skill-library-empty"><b>未找到匹配的能力</b><span>试试其他关键词或分类。</span></div>';
    return;
  }
  skills.forEach((skill) => {
    const card = document.createElement("article");
    card.className = `skill-card${skill.installed ? " installed" : ""}${skill.enabled ? " enabled" : ""}`;
    card.dataset.category = skill.category ?? "";
    const top = document.createElement("div");
    top.className = "skill-card-top";
    const category = document.createElement("span");
    category.textContent = skill.category;
    const version = document.createElement("small");
    version.textContent = `v${skill.version}`;
    top.append(category, version);
    const identity = document.createElement("div");
    identity.className = "skill-card-identity";
    const symbol = document.createElement("i");
    symbol.textContent = skillSymbol(skill);
    const title = document.createElement("h2");
    title.textContent = skill.name;
    identity.append(symbol, title);
    const description = document.createElement("p");
    description.textContent = skill.description;
    const footer = document.createElement("div");
    footer.className = "skill-card-footer";
    const statusLabel = document.createElement("b");
    statusLabel.textContent = skill.enabled ? "已启用" : skill.installed ? "已停用" : "未安装";
    if (desktop) {
      statusLabel.dataset.skillStatus = skill.enabled ? "enabled" : skill.installed ? "disabled" : "available";
      const tags = document.createElement("div");
      tags.className = "skill-status-tags";
      tags.append(statusLabel);
      if (skill.installed && skill.update_available) {
        const update = document.createElement("span");
        update.dataset.skillStatus = "update";
        update.textContent = "可更新";
        tags.append(update);
      }
      footer.append(tags);
    } else {
      footer.append(statusLabel);
    }
    const open = document.createElement("button");
    open.type = "button";
    open.textContent = skill.installed ? "管理" : "查看详情";
    open.addEventListener("click", () => openSkillDrawer(skill.skill_id));
    footer.append(open);
    card.append(top, identity, description, footer);
    elements.skillGrid.append(card);
  });
}

const skillActionLabels = {
  install: "安装并授权",
  enable: "启用",
  disable: "停用",
  upgrade: "升级版本",
  uninstall: "卸载",
  run: "Agent 调用",
};

async function loadSkillAudit() {
  try {
    const entries = await api("/api/v1/skills/audit");
    elements.skillAuditList.replaceChildren();
    if (!entries.length) {
      elements.skillAuditList.innerHTML = '<div class="skill-library-empty">暂无活动</div>';
      return;
    }
    entries.slice(0, 8).forEach((entry) => {
      const item = document.createElement("article");
      const mark = document.createElement("i");
      mark.textContent = entry.action === "run" ? "↗" : "✓";
      const content = document.createElement("div");
      const title = document.createElement("b");
      title.textContent = `${skillActionLabels[entry.action] ?? entry.action} · ${entry.skill_name}`;
      const meta = document.createElement("span");
      meta.textContent = new Date(entry.created_at).toLocaleString("zh-CN", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
      content.append(title, meta);
      item.append(mark, content);
      elements.skillAuditList.append(item);
    });
  } catch (error) {
    elements.skillAuditList.innerHTML = '<div class="skill-library-empty">活动记录读取失败</div>';
    showToast(error.message, "error");
  }
}

async function loadSkills() {
  elements.skillGrid.innerHTML = '<div class="skill-library-empty">正在读取能力…</div>';
  try {
    state.skills = await api("/api/v1/skills");
    renderSkillLibrary();
    await loadSkillAudit();
  } catch (error) {
    elements.skillGrid.innerHTML = '<div class="skill-library-empty"><b>暂时无法读取能力</b><span>请稍后重试。</span></div>';
    showToast(error.message, "error");
  }
}

function updateSkillInstallReady() {
  const checkboxes = [...elements.skillDrawerPermissions.querySelectorAll('input[type="checkbox"]')];
  const ready = checkboxes.length > 0 && checkboxes.every((checkbox) => checkbox.checked);
  elements.skillInstallButton.disabled = !ready;
  elements.skillInstallNote.textContent = ready ? "权限已确认，可以安全安装" : "请确认全部权限后安装";
  elements.skillInstallNote.classList.toggle("ready", ready);
}

function renderSkillDrawer(skill) {
  state.selectedSkill = skill;
  elements.skillDrawerCategory.textContent = skill.category;
  elements.skillDrawerVersion.textContent = `版本 ${skill.version}`;
  elements.skillDrawerSymbol.textContent = skillSymbol(skill);
  elements.skillDrawerName.textContent = skill.name;
  elements.skillDrawerAuthor.textContent = `${skill.author} · 已验证发布者`;
  elements.skillDrawerDescription.textContent = skill.description;
  elements.skillDrawerCapabilities.replaceChildren();
  skill.capabilities.forEach((capability) => {
    const item = document.createElement("span");
    item.textContent = capability;
    elements.skillDrawerCapabilities.append(item);
  });
  elements.skillDrawerPermissions.replaceChildren();
  skill.permissions.forEach((permission) => {
    const label = document.createElement("label");
    label.className = `skill-permission ${permission.access}`;
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.value = permission.code;
    checkbox.checked = skill.installed;
    checkbox.disabled = skill.installed;
    checkbox.addEventListener("change", updateSkillInstallReady);
    const content = document.createElement("span");
    const heading = document.createElement("b");
    heading.textContent = permission.label;
    const detail = document.createElement("small");
    detail.textContent = permission.description;
    const access = document.createElement("i");
    access.textContent = permission.access === "write" ? "提案写入" : "只读";
    content.append(heading, detail);
    label.append(checkbox, content, access);
    elements.skillDrawerPermissions.append(label);
  });
  elements.skillInstallButton.hidden = skill.installed;
  elements.skillToggleButton.hidden = !skill.installed;
  elements.skillUninstallButton.hidden = !skill.installed;
  elements.skillUpgradeButton.hidden = !skill.update_available;
  elements.skillToggleButton.textContent = skill.enabled ? "停用 Skill" : "重新启用";
  elements.skillInstallNote.hidden = skill.installed;
  if (!skill.installed) updateSkillInstallReady();
}

async function openSkillDrawer(skillId) {
  try {
    const skill = await api(`/api/v1/skills/${encodeURIComponent(skillId)}`);
    renderSkillDrawer(skill);
    elements.skillDrawer.hidden = false;
    elements.skillScrim.hidden = false;
    requestAnimationFrame(() => elements.skillDrawer.classList.add("open"));
  } catch (error) {
    showToast(error.message, "error");
  }
}

function closeSkillDrawer() {
  elements.skillDrawer.classList.remove("open");
  elements.skillDrawer.hidden = true;
  elements.skillScrim.hidden = true;
  state.selectedSkill = null;
}

async function refreshSelectedSkill(message) {
  const skillId = state.selectedSkill.skill_id;
  state.skills = await api("/api/v1/skills");
  renderSkillLibrary();
  renderSkillDrawer(await api(`/api/v1/skills/${encodeURIComponent(skillId)}`));
  await loadSkillAudit();
  showToast(message);
}

async function installSelectedSkill() {
  const skill = state.selectedSkill;
  if (!skill) return;
  const accepted = [...elements.skillDrawerPermissions.querySelectorAll('input[type="checkbox"]:checked')]
    .map((checkbox) => checkbox.value);
  elements.skillInstallButton.disabled = true;
  try {
    await api(`/api/v1/skills/${encodeURIComponent(skill.skill_id)}/install`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ accepted_permissions: accepted }),
    });
    await refreshSelectedSkill(`${skill.name} 已安装并启用`);
  } catch (error) {
    updateSkillInstallReady();
    showToast(error.message, "error");
  }
}

async function toggleSelectedSkill() {
  const skill = state.selectedSkill;
  if (!skill) return;
  elements.skillToggleButton.disabled = true;
  try {
    await api(`/api/v1/skills/${encodeURIComponent(skill.skill_id)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled: !skill.enabled }),
    });
    await refreshSelectedSkill(skill.enabled ? `${skill.name} 已停用` : `${skill.name} 已启用`);
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    elements.skillToggleButton.disabled = false;
  }
}

async function upgradeSelectedSkill() {
  const skill = state.selectedSkill;
  if (!skill) return;
  try {
    await api(`/api/v1/skills/${encodeURIComponent(skill.skill_id)}/upgrade`, { method: "POST" });
    await refreshSelectedSkill(`${skill.name} 已升级到最新版本`);
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function uninstallSelectedSkill() {
  const skill = state.selectedSkill;
  if (!skill || !globalThis.confirm(`确定卸载“${skill.name}”吗？历史审计记录会保留。`)) return;
  try {
    await api(`/api/v1/skills/${encodeURIComponent(skill.skill_id)}`, { method: "DELETE" });
    closeSkillDrawer();
    await loadSkills();
    showToast(`${skill.name} 已卸载`);
  } catch (error) {
    showToast(error.message, "error");
  }
}

function selectedModel() {
  return $('input[name="model"]:checked').value;
}

function modelLabel(model = selectedModel()) {
  return model === "deepseek-flash" ? "FLASH" : "V4 PRO";
}

function setSessionId() {
  syncMemoryReceipts();
  window.CampusFlowMemoryProposals?.sync();
  elements.sessionId.textContent = state.sessionId;
  elements.sessionId.title = state.sessionId;
  renderActiveSessionTitle();
}

function renderActiveSessionTitle() {
  if (!window.CampusFlowWorkspace) return;
  const session = state.sessions.find(item => item.session_id === state.sessionId);
  const title = session?.title || "新会话";
  elements.chatHeadingTitle.textContent = title;
  elements.chatHeadingTitle.title = title;
  elements.chatRenameButton.hidden = !session || session.status === "pending";
}

function setServiceState(online, label) {
  elements.systemState.classList.toggle("online", online);
  elements.systemState.classList.toggle("offline", !online);
  elements.systemState.lastElementChild.textContent = label;
}

// Same markup as the initial state in index.html; shown again for every new conversation.
const CHAT_EMPTY_STATE = '<div class="empty-state chat-empty-state" id="emptyState"><span class="brand-mark" aria-hidden="true"></span><h3>今天想安排点什么？</h3><p>可以问课表、校园地点，或请助手帮你做计划。</p><div class="starter-grid"><button type="button" data-starter="请结合我的课表，为今天生成一份可执行的学习安排。"><b>安排今天</b><span>按课表空档排好学习时间</span></button><button type="button" data-starter="查询校园地图中有哪些教学楼和图书馆，并推荐一个适合自习的地点。"><b>找自习地点</b><span>从校园地图里挑一个合适的</span></button><button type="button" data-starter="为我创建一个两小时的复习事务，先生成待确认提案。"><b>新建复习待办</b><span>先生成提案，确认后写入</span></button><button type="button" data-starter="请结合我的课表，为本周制定一份学习计划，包含里程碑、时间块和提醒，只安排从现在开始的空档，先生成待确认提案。"><b>拆解本周目标</b><span>里程碑、时间块和提醒</span></button></div></div>';

function clearEmptyState() {
  elements.emptyState?.remove();
}

function scrollMessages() {
  elements.messages.scrollTop = elements.messages.scrollHeight;
}

function appendMessage(role, content, options = {}) {
  clearEmptyState();
  const article = document.createElement("article");
  article.className = `message ${role}${options.loading ? " loading" : ""}`;
  const meta = document.createElement("div");
  meta.className = "meta";
  meta.setAttribute("role", "img");
  setChatIcon(meta, role === "user" ? "user" : "assistant", role === "user" ? "你" : "助手");
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  if (options.loading) {
    const typing = document.createElement("span");
    typing.className = "typing";
    for (let index = 0; index < 3; index += 1) typing.append(document.createElement("span"));
    bubble.append(typing);
  } else if (role === "assistant" && window.CampusFlowMarkdown) {
    window.CampusFlowMarkdown.render(bubble, content);
  } else {
    bubble.textContent = content;
  }
  article.append(meta, bubble);
  if (role === "assistant" && content && window.CampusFlowWorkspace && "speechSynthesis" in window) {
    const speak = document.createElement("button");
    speak.type = "button";
    speak.className = "chat-small-button windows-speak";
    let current;
    const setReading = (utterance) => {
      current = utterance;
      setChatIcon(speak, current ? "stop" : "speaker", current ? "停止朗读" : "朗读");
    };
    setReading(null);
    speak.addEventListener("click", () => {
      const stopping = Boolean(current);
      setReading(null);
      window.speechSynthesis.cancel();
      if (stopping) return;
      const utterance = new SpeechSynthesisUtterance(bubble.innerText.slice(0, 12000));
      utterance.lang = "zh-CN";
      setReading(utterance);
      utterance.onend = () => { if (current === utterance) setReading(null); };
      utterance.onerror = (event) => {
        if (current !== utterance) return;
        setReading(null);
        if (!["canceled", "interrupted"].includes(event.error)) showToast("当前设备无法朗读。", "error");
      };
      window.speechSynthesis.speak(utterance);
    });
    article.append(speak);
  }
  elements.messages.append(article);
  scrollMessages();
  return article;
}

const chatGlyphs = {
  assistant: "M10 3c.8 5.1 2.9 7.2 8 8-5.1.8-7.2 2.9-8 8-.8-5.1-2.9-7.2-8-8 5.1-.8 7.2-2.9 8-8Z M19 2v5m-2.5-2.5h5 M18 16v6m-3-3h6",
  user: "M16 7.5a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM4.5 21v-1.5C4.5 13 19.5 13 19.5 19.5V21",
  edit: "m15 5 4 4M4 20l4.8-1L21 6.8a1.5 1.5 0 0 0 0-2.1L19.3 3a1.5 1.5 0 0 0-2.1 0L5 15.2 4 20Z",
  runs: "M3 6h6m-6 6h4m-4 6h6M13 5l9 7-9 7Z",
  history: "M3 4v6h6M3.4 10a9 9 0 1 1 1.3 7M12 7v5l3.5 2",
  settings: "M3 7h3m6 0h9M3 17h9m6 0h3M12 7a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM18 17a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
  speaker: "M3 9h4l5-4v14l-5-4H3ZM16 9a4.5 4.5 0 0 1 0 6M19 5.5a9 9 0 0 1 0 13",
  stop: "M6 5h12a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z",
  tools: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM11 11h1v5m-1.5 0h3M12 7.4v.2",
  mic: "M8.5 6a3.5 3.5 0 0 1 7 0v5a3.5 3.5 0 0 1-7 0ZM5 11a7 7 0 0 0 14 0M12 18v4",
  send: "M12 20V4m-7 7 7-7 7 7",
  route: "M4 20 10.5 14 17 20l-5-17Z",
};

function setChatIcon(control, kind, label) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  const path = document.createElementNS(ns, "path");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  path.setAttribute("d", chatGlyphs[kind]);
  svg.append(path);
  control.dataset.chatIcon = kind;
  control.title = label;
  control.setAttribute("aria-label", label);
  const text = document.createElement("span");
  text.className = "chat-icon-label";
  text.textContent = label;
  control.replaceChildren(svg, text);
}

function campusRouteMapAllowed() {
  const normalize = (value) => String(value ?? "").toLowerCase().replace(/\s/g, "");
  return ["杭州电子科技大学", "杭电", "hdu"].includes(normalize(state.user?.school)) &&
    ["下沙", "下沙校区", "xiasha"].includes(normalize(state.user?.campus));
}

const campusMapDocument = "/static/baidu-map.html?v=3&managed=1";
const campusRouteMaps = new Map();
const campusMapBindings = new WeakMap();
let campusMapOwner = {key: "", request: null};

function clearCampusMapConfig(owner) {
  owner.request?.controller.abort();
  owner.request = null;
}

function currentCampusMapOwner() {
  const key = state.user?.user_id
    ? JSON.stringify([globalThis.location.origin, globalThis.location.pathname, state.user.user_id]) : "";
  if (campusMapOwner.key !== key) {
    clearCampusMapConfig(campusMapOwner);
    campusMapOwner = {key, request: null};
  }
  return campusMapOwner;
}

async function fetchCampusMapConfig(owner, request) {
  const options = {cache: "no-store", signal: request.controller.signal};
  let value;
  try {
    value = await api("/api/v1/me/baidu-maps/config", options);
  } catch (error) {
    if (error.status !== 404 || currentCampusMapOwner() !== owner || owner.request !== request) throw error;
    value = await api("/api/v1/maps/baidu/config", options);
  }
  if (typeof value?.configured !== "boolean" || typeof value.route_configured !== "boolean" ||
    typeof value.campus_query !== "string" || typeof value.city !== "string" ||
    (value.configured && (typeof value.browser_ak !== "string" || !value.browser_ak.trim()))) {
    throw new Error("invalid-campus-map-config");
  }
  return {configured: value.configured, browser_ak: value.configured ? value.browser_ak : "",
    route_configured: value.route_configured, campus_query: value.campus_query, city: value.city};
}

function campusMapConfigRequest(owner) {
  if (owner.request) return owner.request;
  const request = {controller: new AbortController(), promise: null};
  owner.request = request;
  request.promise = fetchCampusMapConfig(owner, request).catch(error => {
    if (owner.request === request) owner.request = null;
    throw error;
  });
  return request;
}

function campusMapBridge(frame) {
  try {
    const child = frame.contentWindow;
    const expected = new URL(campusMapDocument, globalThis.location.origin).href;
    return child?.location.href === expected ? child.CampusFlowMap : null;
  } catch {
    return null;
  }
}

function clearManagedCampusMap(frame) {
  try { campusMapBridge(frame)?.clear(); } catch { /* A detached frame has no active map. */ }
  campusMapBindings.get(frame)?.feedback?.remove();
  campusMapBindings.delete(frame);
  frame.remove();
}

function campusMapLoadFailed(frame, binding, retry) {
  if (binding.feedback) return;
  const feedback = document.createElement("p");
  feedback.className = "campus-route-summary";
  feedback.setAttribute("role", "status");
  feedback.textContent = "暂时无法加载地图配置。";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "line-button";
  button.textContent = "重试加载地图";
  button.addEventListener("click", retry);
  feedback.append(" ", button);
  binding.feedback = feedback;
  frame.hidden = true;
  frame.after(feedback);
}

function setManagedCampusMapState(frame, canActivate, mapState) {
  const bridge = campusMapBridge(frame);
  const owner = currentCampusMapOwner();
  if (!owner.key || !canActivate() || typeof bridge?.setConfig !== "function") return;
  const request = campusMapConfigRequest(owner);
  const binding = campusMapBindings.get(frame) ?? {feedback: null};
  if (binding.bridge === bridge && binding.request === request) {
    if (binding.ready) bridge.setState(mapState);
    return;
  }
  Object.assign(binding, {bridge, request, ready: false});
  campusMapBindings.set(frame, binding);
  const current = () => frame.isConnected && currentCampusMapOwner() === owner && canActivate() &&
    campusMapBindings.get(frame) === binding && binding.request === request && campusMapBridge(frame) === bridge;
  void (async () => {
    try {
      const config = await request.promise;
      if (!current() || owner.request !== request) return;
      bridge.setConfig(config);
      bridge.setState(mapState);
      binding.ready = true;
      binding.feedback?.remove();
      binding.feedback = null;
      frame.hidden = false;
    } catch {
      if (current()) campusMapLoadFailed(frame, binding, () => setManagedCampusMapState(frame, canActivate, mapState));
    } finally {
      if (binding.request === request && !binding.ready) binding.request = null;
    }
  })();
}

function syncCampusRouteMaps() {
  const owner = currentCampusMapOwner();
  for (const [frame, entry] of campusRouteMaps) {
    try {
      if (!frame.isConnected || entry.owner !== owner || !campusRouteMapAllowed()) {
        clearManagedCampusMap(frame);
        campusRouteMaps.delete(frame);
        continue;
      }
      const active = () => !document.hidden && !elements.appView.hidden && state.appTab === "agent" &&
        campusRouteMaps.get(frame) === entry && campusRouteMapAllowed();
      if (active()) setManagedCampusMapState(frame, active, {active: true,
        route: entry.route, origin: entry.route.origin, destination: entry.route.destination});
      else campusMapBridge(frame)?.setState({active: false, route: null, origin: null, destination: null});
    } catch {
      // The iframe is fixed to our same-origin static page; an unavailable bridge can retry on load.
    }
  }
}

function clearCampusRouteMaps() {
  for (const frame of campusRouteMaps.keys()) clearManagedCampusMap(frame);
  campusRouteMaps.clear();
}

document.addEventListener("visibilitychange", syncCampusRouteMaps);
window.addEventListener("pagehide", () => {
  clearCampusMapConfig(currentCampusMapOwner());
  clearCampusRouteMaps();
});

function createManagedCampusMap(title) {
  const frame = document.createElement("iframe");
  frame.className = "campus-baidu-map";
  frame.title = title;
  frame.src = campusMapDocument;
  frame.setAttribute("allow", "geolocation 'none'");
  frame.referrerPolicy = "strict-origin-when-cross-origin";
  return frame;
}

function buildCampusRouteMap(route) {
  const frame = createManagedCampusMap("百度校园步行路线地图");
  frame.loading = "lazy";
  // The renderer needs geometry and endpoint identifiers, not account selection or evidence records.
  const point = value => ({lat: value?.lat, lng: value?.lng});
  const endpoint = place => ({place_id: place.place_id, location: point(place.location)});
  campusRouteMaps.set(frame, {owner: currentCampusMapOwner(), route: {
    provider: route.provider,
    coordinate_system: route.coordinate_system,
    origin: endpoint(route.origin),
    destination: endpoint(route.destination),
    polyline: Array.isArray(route.polyline) ? route.polyline.map(point) : [],
  }});
  frame.addEventListener("load", syncCampusRouteMaps);
  return frame;
}

function rebuildCampusRouteMaps(owner) {
  for (const [frame, entry] of [...campusRouteMaps]) {
    if (frame.isConnected && entry.owner === owner && campusRouteMapAllowed()) {
      frame.before(buildCampusRouteMap(entry.route));
    }
    clearManagedCampusMap(frame);
    campusRouteMaps.delete(frame);
  }
}

function campusPlaceDisplayName(place) {
  // The campus reference list keeps the familiar campus name as its first alias.
  const shortName = Array.isArray(place.aliases) ? place.aliases[0] : undefined;
  return typeof shortName === "string" && shortName.trim() ? shortName : place.name;
}

function renderCampusRoute(route, context = null, container = elements.messages) {
  if (context && (context.owner !== state.user?.user_id || context.sessionId !== state.sessionId)) return;
  if (!route?.origin || !route.destination) return;
  const realRoute = route.provider === "baidu" && route.coordinate_system === "bd09ll";
  clearEmptyState();
  const card = document.createElement("article");
  card.className = "campus-route-card";

  const head = document.createElement("div");
  head.className = "campus-route-head";
  const titleWrap = document.createElement("div");
  const eyebrow = document.createElement("span");
  eyebrow.textContent = realRoute ? "BAIDU MAP / 步行路线" : "CAMPUS ROUTE / 历史摘要";
  const title = document.createElement("h3");
  const originName = realRoute ? campusPlaceDisplayName(route.origin) : route.origin.name;
  const destinationName = realRoute ? campusPlaceDisplayName(route.destination) : route.destination.name;
  title.textContent = `${originName} → ${destinationName}`;
  titleWrap.append(eyebrow, title);
  const mode = document.createElement("b");
  mode.textContent = "步行";
  head.append(titleWrap, mode);

  const metrics = document.createElement("div");
  metrics.className = "campus-route-metrics";
  const openNow = route.destination.open_now;
  const openingStatus = typeof openNow === "boolean" ? (openNow ? "开放记录" : "关闭记录") : "状态未知";
  [
    [`${route.total_minutes}`, "分钟"],
    [`${realRoute ? route.distance_meters ?? "—" : route.estimated_distance_meters ?? "—"}`, realRoute ? "米 / 百度预计" : "米 / 历史估算"],
    [openingStatus, route.destination.open_hours || "开放时间未提供"],
  ].forEach(([value, label]) => {
    const item = document.createElement("div");
    const strong = document.createElement("strong");
    strong.textContent = value;
    const span = document.createElement("span");
    span.textContent = label;
    item.append(strong, span);
    metrics.append(item);
  });

  const map = document.createElement("div");
  map.className = "campus-route-map";
  if (realRoute && campusRouteMapAllowed()) map.append(buildCampusRouteMap(route));
  else {
    const summary = document.createElement("p");
    summary.className = "campus-route-summary";
    summary.textContent = realRoute ? "当前账号学校或校区不支持此校园地图。" : "历史路线仅保留文本摘要，请重新规划以获取百度步行路线。";
    map.append(summary);
  }

  const steps = document.createElement("ol");
  steps.className = "campus-route-steps";
  (route.steps ?? []).forEach((step) => {
    const item = document.createElement("li");
    const number = document.createElement("i");
    number.textContent = String(step.index).padStart(2, "0");
    const copy = document.createElement("span");
    copy.textContent = step.instruction;
    const minutes = document.createElement("b");
    minutes.textContent = `${step.minutes} min`;
    item.append(number, copy, minutes);
    steps.append(item);
  });

  const note = document.createElement("p");
  note.className = "campus-route-note";
  note.textContent = realRoute ? `百度地图预计步行路线，实际通行以现场情况为准。${route.note ?? ""}` : route.note ?? "历史路线数据";
  card.append(head, metrics, map, steps, note);
  container.append(card);
  if (container === elements.messages) scrollMessages();
}

const replyToolStates = new Map([
  ["success", "已完成"], ["empty", "暂无结果"], ["error", "查询失败"],
  ["unavailable", "暂不可用"], ["pending", "待确认"], ["unverified", "未核验"], ["demo", "演示数据"],
]);
const replyEvidenceStates = new Map([
  ["fresh", "记录有效"], ["stale", "已过期"], ["unverified", "未核验"],
  ["reviewed", "已核对"], ["missing", "暂无数据"], ["error", "读取失败"], ["demo", "演示数据"],
]);
const replyEvidenceTimeFormat = new Intl.DateTimeFormat("zh-CN", {
  dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Shanghai",
});
let openReplyDetails = null;

function isCurrentReplyContext(context) {
  return context.owner === state.user?.user_id && context.sessionId === state.sessionId;
}

function closeReplyDetails() {
  if (openReplyDetails?.open) openReplyDetails.close();
}

function replyEvidenceTimestamp(value) {
  if (typeof value !== "string" || !/^(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$/.test(value)) return NaN;
  const date = value.slice(0, 10);
  const day = new Date(`${date}T00:00:00Z`);
  if (!Number.isFinite(day.valueOf()) || day.toISOString().slice(0, 10) !== date || value.slice(11, 13) === "24") return NaN;
  return Date.parse(value);
}

function reviewedReplyReference(evidence) {
  const url = evidence?.url;
  if (evidence?.kind !== "reference" || evidence.status !== "unverified" ||
      evidence.updated_at !== null || evidence.expires_at !== null ||
      !/^knowledge:hdu-[a-z0-9-]{1,80}$/.test(evidence.source_id)) return false;
  const fromAttachment = /^\d{4}-\d{2}-\d{2} 核对的本地 (PDF 附件：[^\r\n]+\.pdf|DOCX 附件：[^\r\n]+\.docx)；原文分节：/.test(evidence.note);
  if (url === null) return fromAttachment;
  if (typeof url !== "string" || url.length > 1000 ||
      !/^https:\/\/(tsg|nicin|xxgk|jwc|computer)\.hdu\.edu\.cn(?:\/[^\s\\?#@]*)?$/.test(url)) return false;
  // The saved freshness flag is independent of the catalogue review.
  return fromAttachment || /^\d{4}-\d{2}-\d{2} 核对的官方静态页面；原文分节：/.test(evidence.note);
}

function replyEvidenceStatus(evidence, updated, expires, now) {
  if (evidence.kind === "demo") return "demo";
  if (reviewedReplyReference(evidence)) return "reviewed";
  if (evidence.status !== "fresh") return replyEvidenceStates.has(evidence.status) ? evidence.status : "unverified";
  if (!Number.isFinite(updated) || updated > now + 300000) return "unverified";
  if (evidence.expires_at != null && (!Number.isFinite(expires) || expires <= updated)) return "unverified";
  return expires <= now ? "stale" : "fresh";
}

function buildReplyTool(display) {
  const verified = typeof display?.label === "string" && display.label.trim() &&
    typeof display.summary === "string" && display.summary.trim() && replyToolStates.has(display.state);
  const item = document.createElement("li");
  const heading = document.createElement("div");
  heading.className = "reply-tool-heading";
  const name = document.createElement("h3");
  name.textContent = verified ? display.label : "工具调用";
  const status = document.createElement("span");
  let displayState = verified ? display.state : "unverified";
  if (displayState === "unverified" && verified && display.label === "官方参考资料" &&
      Array.isArray(display.evidence) && display.evidence.length > 0 && display.evidence.every(reviewedReplyReference)) {
    displayState = "success";
  }
  status.textContent = replyToolStates.get(displayState);
  status.dataset.replyState = displayState;
  heading.append(name, status);
  const summary = document.createElement("p");
  summary.textContent = verified ? display.summary : "服务未提供可核验的工具摘要。";
  item.append(heading, summary);
  if (verified && Array.isArray(display.evidence)) {
    const sources = document.createElement("ul");
    sources.className = "reply-tool-sources";
    sources.setAttribute("aria-label", "数据来源");
    for (const evidence of display.evidence) {
      if (typeof evidence?.label !== "string" || !evidence.label.trim()) continue;
      const source = document.createElement("li");
      const label = document.createElement("strong");
      label.textContent = evidence.label;
      const details = document.createElement("span");
      const updated = replyEvidenceTimestamp(evidence.updated_at);
      const expires = replyEvidenceTimestamp(evidence.expires_at);
      const evidenceState = replyEvidenceStatus(evidence, updated, expires, Date.now());
      const freshness = document.createElement("span");
      freshness.dataset.replyState = evidenceState;
      freshness.textContent = replyEvidenceStates.get(evidenceState);
      details.append(freshness);
      if (Number.isFinite(updated)) details.append(` · 记录于 ${replyEvidenceTimeFormat.format(updated)}（上海）`);
      source.append(label, details);
      if (typeof evidence.note === "string" && evidence.note.trim()) {
        const note = document.createElement("p");
        note.textContent = evidence.note;
        source.append(note);
      }
      sources.append(source);
    }
    if (sources.childElementCount) item.append(sources);
  }
  return item;
}

function appendReplyDetails(message, context, tools, routes = []) {
  if (!Array.isArray(tools) || !tools.length) return;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "chat-small-button reply-details-button";
  button.setAttribute("aria-haspopup", "dialog");
  const title = routes.length ? "步行路线与来源" : "工具与来源";
  setChatIcon(button, "tools", `${title} · ${tools.length} 项`);
  button.dataset.count = String(tools.length);
  button.addEventListener("click", () => {
    if (!message.isConnected || !isCurrentReplyContext(context) || openReplyDetails?.open) return;
    const dialog = document.createElement("dialog");
    dialog.className = "chat-dialog";
    dialog.setAttribute("aria-label", title);
    const header = document.createElement("div");
    header.className = "chat-dialog-heading";
    const heading = document.createElement("h2");
    heading.textContent = title;
    const close = document.createElement("button");
    close.type = "button";
    close.className = "chat-small-button";
    close.textContent = "关闭";
    close.autofocus = true;
    close.addEventListener("click", closeReplyDetails);
    header.append(heading, close);
    const content = document.createElement("div");
    content.className = "chat-dialog-content";
    const list = document.createElement("ol");
    list.className = "reply-tool-list";
    list.append(...tools.map(buildReplyTool));
    dialog.append(header, content);
    document.body.append(dialog);
    for (const route of routes) renderCampusRoute(route, context, content);
    content.append(list);
    openReplyDetails = dialog;
    dialog.addEventListener("close", () => {
      dialog.remove();
      for (const frame of dialog.querySelectorAll("iframe.campus-baidu-map")) {
        clearManagedCampusMap(frame);
        campusRouteMaps.delete(frame);
      }
      if (openReplyDetails === dialog) openReplyDetails = null;
      if (button.isConnected && isCurrentReplyContext(context)) button.focus();
    }, {once: true});
    dialog.showModal();
    if (window.CampusFlowWorkspace) {
      playWindowsMotion(list, "assistant-tool-details", [{ opacity: 0.8 }, { opacity: 1 }], 150);
    }
  });
  message.append(button);
}

function actionDescription(action) {
  const lines = [];
  if (action.kind === "plan") {
    const milestones = action.payload?.milestones ?? [];
    const taskCount = milestones.reduce((total, milestone) => total + (milestone.tasks?.length ?? 0), 0);
    lines.push(`${milestones.length} 个里程碑 · ${taskCount} 个执行项`);
    if (action.payload?.target_date) lines.push(`目标日期：${action.payload.target_date}`);
  }
  if (action.start_at) lines.push(`开始：${new Date(action.start_at).toLocaleString("zh-CN")}`);
  if (action.end_at) lines.push(`结束：${new Date(action.end_at).toLocaleString("zh-CN")}`);
  if (action.reminder_minutes != null) lines.push(`提醒：提前 ${action.reminder_minutes} 分钟`);
  if (action.reason) lines.push(`原因：${action.reason}`);
  if (action.conflicts?.length) lines.push(`⚠ ${action.conflicts.join("；")}`);
  return lines.join("\n") || "确认后写入演示事务存储。";
}

function renderPendingAction(action, message) {
  const card = document.createElement("section");
  card.className = "action-card";
  const label = document.createElement("div");
  label.className = "action-label";
  label.textContent = action.kind === "plan" ? "待确认计划" : "待确认操作";
  const title = document.createElement("h3");
  title.textContent = action.title;
  const description = document.createElement("p");
  description.textContent = actionDescription(action);
  description.style.color = "var(--cf-muted, #626e65)";
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "确认执行此操作";
  Object.assign(button.style, { minHeight: "44px", fontSize: "14px", color: "white",
    background: "var(--cf-accent, #416454)" });
  card.append(label, title, description);
  const acknowledgements = [];
  if (window.CampusFlowWorkspace) {
    button.className = "wf-button primary";
    button.removeAttribute("style");
    for (const warning of action.warnings ?? []) {
      const hint = document.createElement("p");
      hint.textContent = warning;
      card.append(hint);
    }
    for (const review of action.course_reviews ?? []) {
      if (!review.requires_acknowledgement) continue;
      const field = document.createElement("label");
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      field.append(checkbox, document.createTextNode(` 核对并同意课内安排${review.overlaps?.length ? `（${review.overlaps.map(item => item.course.title).join("、")}）` : ""}`));
      card.append(field);
      acknowledgements.push({ checkbox, candidate_id: review.candidate_id, review_digest: review.review_digest });
    }
    const blocked = action.status !== "pending" || action.contract_version < 2 ||
      Boolean(action.conflicts?.length || action.course_reviews?.some(review => review.state === "blocked"));
    const sync = () => { button.disabled = blocked || acknowledgements.some(item => !item.checkbox.checked); };
    acknowledgements.forEach(item => item.checkbox.addEventListener("change", sync));
    sync();
    addDesktopCoursePermissions(action, message, card, button, label);
  }
  button.addEventListener("click", () => confirmAction(action.proposal_id, card, button, label,
    acknowledgements.map(({ candidate_id, review_digest }) => ({ candidate_id, review_digest }))));
  card.append(button);
  message.querySelector(".bubble").append(card);
}

function addDesktopCoursePermissions(action, message, card, confirmButton, label) {
  const possible = (action.course_reviews ?? []).filter(review => review.overlaps?.length);
  if (action.status !== "pending" || action.course_policy_version !== 1 || !possible.length) return;
  const area = document.createElement("details");
  area.className = "wf-details desktop-course-permissions";
  const summary = document.createElement("summary");
  summary.textContent = "调整课内安排许可";
  const fields = document.createElement("fieldset");
  const legend = document.createElement("legend");
  legend.textContent = "只会生成替代预览";
  fields.append(legend);
  const candidates = [action.payload?.task, ...(action.payload?.milestones ?? []).flatMap(milestone => milestone.tasks ?? [])];
  const controls = possible.map(review => {
    const field = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.checked = review.allow_during_course;
    const title = candidates.find(task => task?.candidate_id === review.candidate_id)?.title ?? action.title;
    field.append(input, document.createTextNode(` 允许「${title}」与${review.overlaps.map(item => item.course.title).join("、")}重叠`));
    fields.append(field);
    return { review, input };
  });
  const update = document.createElement("button");
  update.type = "button";
  update.className = "wf-button";
  update.textContent = "生成替代预览";
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  area.append(summary, fields, update, status);
  card.append(area);
  let pending;
  update.addEventListener("click", async () => {
    if (update.disabled || card.dataset.confirming === "true" || card.classList.contains("confirmed") || !card.isConnected) return;
    pending ??= controls.filter(({ review, input }) => input.checked !== review.allow_during_course)
      .map(({ review, input }) => ({ candidate_id: review.candidate_id, allow_during_course: input.checked }));
    if (!pending.length) { pending = null; status.textContent = "先选择要修改的许可。"; return; }
    const context = { owner: state.user?.user_id, sessionId: state.sessionId };
    fields.disabled = true;
    update.disabled = true;
    confirmButton.disabled = true;
    status.textContent = "正在生成预览…";
    try {
      const replacement = await api(`/api/v1/actions/${encodeURIComponent(action.proposal_id)}/course-permissions`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ choices: pending }), signal: AbortSignal.timeout(12000),
      });
      if (!card.isConnected || !isCurrentReplyContext(context)) return;
      if (replacement.status !== "pending" || !replacement.proposal_id || replacement.proposal_id === action.proposal_id ||
          !pending.every(choice => replacement.course_reviews?.some(review => review.candidate_id === choice.candidate_id &&
            review.allow_during_course === choice.allow_during_course))) throw new Error("Invalid replacement preview");
      label.textContent = "已替换";
      confirmButton.hidden = true;
      status.textContent = "已生成替代预览。请核对后确认。";
      renderPendingAction(replacement, message);
    } catch (error) {
      if (!card.isConnected || !isCurrentReplyContext(context)) return;
      status.textContent = error.status && error.status < 500
        ? error.message : "尚未核实结果。可用原来的选择核对。";
      update.textContent = "核对原许可设置";
      update.disabled = false;
    }
  });
}

async function confirmAction(proposalId, card, button, label, acknowledgements = []) {
  button.disabled = true;
  card.dataset.confirming = "true";
  button.textContent = "正在确认…";
  try {
    const options = { method: "POST" };
    if (window.CampusFlowWorkspace) {
      options.headers = { "Content-Type": "application/json" };
      options.body = JSON.stringify({ course_acknowledgements: acknowledgements });
    }
    const payload = await api(`/api/v1/actions/${encodeURIComponent(proposalId)}/confirm`, options);
    if (window.CampusFlowWorkspace && (payload.action?.status !== "confirmed" || !payload.receipt)) throw new Error("尚未取得保存回执，请打开运行记录核对。");
    card.classList.add("confirmed");
    label.textContent = "已写入";
    button.textContent = "已确认";
    showToast(payload.message || "操作已确认");
    await loadPlans();
  } catch (error) {
    button.disabled = false;
    button.textContent = "重新确认";
    showToast(error.message, "error");
  } finally {
    delete card.dataset.confirming;
  }
}

function upsertSession(session) {
  state.sessionsRevision++;
  const index = state.sessions.findIndex((item) => item.session_id === session.session_id);
  if (index >= 0) {
    state.sessions[index] = { ...state.sessions[index], ...session };
  } else {
    state.sessions = [session, ...state.sessions];
  }
  syncSessionSummary();
  if (!elements.historyDrawer.hidden && !elements.historySearch.value.trim()) {
    showHistorySessions(state.sessions);
  }
}

function syncSessionSummary() {
  elements.todayHistoryCount.textContent = state.sessions.length;
  renderActiveSessionTitle();
}

async function readSessions(query = "") {
  const owner = state.user;
  const revision = query ? null : ++state.sessionsRevision;
  const suffix = query ? `?query=${encodeURIComponent(query)}` : "";
  const sessions = await api(`/api/v1/sessions${suffix}`);
  if (!Array.isArray(sessions)) throw new Error("会话列表暂时无法读取。");
  if (owner !== state.user) return null;
  if (!query) {
    if (revision !== state.sessionsRevision) return null;
    state.sessions = sessions;
    syncSessionSummary();
  }
  return sessions;
}

async function refreshSessions() {
  try {
    const sessions = await readSessions();
    if (sessions && !elements.historyDrawer.hidden && !elements.historySearch.value.trim()) showHistorySessions(sessions);
  } catch {
    // 保留本地占位会话，避免进行中的对话从历史目录里消失。
  }
}

const desktopRunLabels = {
  queued: "等待开始", running: "正在处理", succeeded: "已完成", failed: "未完成",
  cancelled: "已取消", budget_exceeded: "已达到本轮预算", interrupted: "已中断", timed_out: "已超时",
};

// Memory writes can finish after the chat. Query their receipt independently;
// none of these recovery paths repeat the chat or a memory mutation.
const memoryReceiptViews = new Set();
const memoryReceiptCache = new Map();
let memoryReceiptPageActive = true;

function authoritativeMemoryReceipt(key, incoming) {
  const previous = memoryReceiptCache.get(key);
  if (previous && (incoming.turn_id !== previous.turn_id || incoming.revision < previous.revision ||
      previous.state !== "processing" && incoming.state === "processing")) return previous;
  memoryReceiptCache.set(key, incoming);
  return incoming;
}

function validMemoryTurnReceipt(value) {
  return value && typeof value === "object" && !Array.isArray(value) && typeof value.turn_id === "string" && value.turn_id.length > 0 &&
    ["processing", "completed", "blocked", "failed", "unavailable"].includes(value.state) &&
    Number.isSafeInteger(value.revision) && value.revision >= 0 && typeof value.updated_at === "string" && Number.isFinite(Date.parse(value.updated_at)) &&
    Array.isArray(value.outcomes) && value.outcomes.every(item => item && typeof item === "object" &&
      (item.key === null || typeof item.key === "string") && ["applied", "unchanged", "pending", "blocked", "failed"].includes(item.state) &&
      typeof item.reason_code === "string" && item.reason_code.length > 0 && (item.attempt === undefined || typeof item.attempt === "boolean") &&
      (item.action === undefined || ["create", "update", "delete", "clear", "review", "resolve", "extract"].includes(item.action)) &&
      (item.memory_id === undefined || item.memory_id === null || typeof item.memory_id === "string") &&
      (item.proposal_id === undefined || item.proposal_id === null || typeof item.proposal_id === "string"));
}

function memoryReceiptSummary(receipt) {
  const labels = {unchanged: "无变化", pending: "待确认", blocked: "已阻断", failed: "未写入"};
  const facts = receipt.outcomes.filter(item => !item.attempt);
  const applied = new Map();
  for (const item of facts.filter(item => item.state === "applied")) {
    const label = ["create", "update", "extract"].includes(item.action) ? "已写入" :
      ({delete: "已删除", clear: "已清空", review: "已复核"}[item.action] || "已处理");
    applied.set(label, (applied.get(label) || 0) + 1);
  }
  const parts = [...applied].map(([label, count]) => `${label} ${count} 项`).concat(Object.entries(labels).flatMap(([state, label]) => {
    const count = facts.filter(item => item.state === state).length;
    return count ? [`${label} ${count} 项`] : [];
  }));
  const attempts = receipt.outcomes.filter(item => item.attempt && ["blocked", "failed"].includes(item.state)).length;
  if (attempts) parts.push(`另有 ${attempts} 次写入尝试未被接受`);
  const reasons = {VALUE_NOT_SUPPORTED: "候选改写不受对话原文支持", MEMORY_DISABLED: "长期记忆已关闭", SOURCE_DELETED: "来源会话已删除",
    REVISION_CONFLICT: "记忆版本已变化", STALE_TURN: "较新的目标或操作已生效", EXTRACTION_FAILED: "后台核验未完成",
    RELATED_GOAL_REVIEW: "相关目标需要核对", EXPIRY_NOT_SUPPORTED: "期限不受原文支持", SUPERSEDED: "已被较新操作替代",
    SOURCE_UNSAFE: "来源不符合保存条件", POLICY_BLOCKED: "本次内容不允许保存", CONFIRMATION_REJECTED: "已保留原记忆"};
  const explained = new Set();
  for (const item of receipt.outcomes) if (reasons[item.reason_code]) explained.add(reasons[item.reason_code]);
  parts.push(...explained);
  const hasApplied = facts.some(item => item.state === "applied");
  const phase = hasApplied && ["blocked", "failed"].includes(receipt.state) ? "已结束" :
    {processing: "处理中", completed: "已结束", blocked: "已阻断", failed: "处理失败", unavailable: "暂不可查询"}[receipt.state];
  return `本轮长期记忆：${phase}${parts.length ? `；${parts.join("；")}` : receipt.state === "completed" ? "，没有新增记忆" : ""}。`;
}

function memoryReceiptCurrent(view) {
  return memoryReceiptPageActive && view.host.isConnected && view.context.owner === state.user?.user_id &&
    view.server === `${location.origin}${location.pathname}` && !document.hidden && (view.dialog ? view.dialog.open :
      view.context.sessionId === state.sessionId && !elements.appView.hidden && state.appTab === "agent");
}

function pauseMemoryReceipt(view) {
  if (view.timer !== null) clearTimeout(view.timer);
  if (view.deadline !== null) clearTimeout(view.deadline);
  view.timer = null; view.deadline = null;
  view.controller?.abort(); view.controller = null; view.ticket++;
  view.startedAt = 0; view.reads = 0;
  view.query.disabled = true;
}

function stopMemoryReceipts() { for (const view of memoryReceiptViews) pauseMemoryReceipt(view); }

function syncMemoryReceipts() {
  const owner = state.user?.user_id, server = `${location.origin}${location.pathname}`;
  for (const key of memoryReceiptCache.keys()) {
    const [cachedOwner, cachedServer] = JSON.parse(key);
    if (cachedOwner !== owner || cachedServer !== server) memoryReceiptCache.delete(key);
  }
  for (const view of memoryReceiptViews) {
    if (view.context.owner !== owner || view.server !== server) {
      pauseMemoryReceipt(view); view.host.remove(); memoryReceiptViews.delete(view); continue;
    }
    if (!view.host.isConnected) { pauseMemoryReceipt(view); memoryReceiptViews.delete(view); continue; }
    if (!memoryReceiptCurrent(view)) { pauseMemoryReceipt(view); continue; }
    view.query.disabled = Boolean(view.controller);
    if (view.receipt.state === "processing" && view.timer === null && !view.controller && !view.exhausted) scheduleMemoryReceipt(view);
  }
}

function scheduleMemoryReceipt(view) {
  if (!memoryReceiptCurrent(view) || view.exhausted || view.receipt.state !== "processing") return;
  if (!view.startedAt) {
    view.startedAt = Date.now();
    view.deadline = setTimeout(() => {
      pauseMemoryReceipt(view); view.exhausted = true;
      if (memoryReceiptCurrent(view)) { view.query.disabled = false; view.status.textContent = "本轮长期记忆仍在处理中，自动查询已暂停，可查询原运行的结果。"; }
    }, 15000);
  }
  view.timer = setTimeout(() => { view.timer = null; void queryMemoryReceipt(view); }, 750);
}

async function queryMemoryReceipt(view, explicit = false) {
  if (!memoryReceiptCurrent(view) || view.controller) return;
  if (!explicit && (view.reads >= 20 || Date.now() - view.startedAt >= 15000)) return;
  const ticket = ++view.ticket, controller = new AbortController();
  view.controller = controller; view.query.disabled = true;
  if (!explicit) view.reads++;
  const timeout = setTimeout(() => controller.abort(), explicit ? 10000 : Math.max(1, Math.min(5000, 15000 - (Date.now() - view.startedAt))));
  try {
    const result = await api(`/api/v1/agent-runs/${encodeURIComponent(view.runId)}/memory`, {cache: "no-store", signal: controller.signal});
    if (!memoryReceiptCurrent(view) || ticket !== view.ticket) return;
    if (!validMemoryTurnReceipt(result) || result.turn_id !== view.receipt.turn_id || result.revision < view.receipt.revision) throw new Error("Invalid memory receipt");
    view.receipt = authoritativeMemoryReceipt(view.key, result); view.status.textContent = memoryReceiptSummary(view.receipt);
    if (view.receipt.state !== "processing") { view.exhausted = true; window.CampusFlowMemoryProposals?.refresh(); }
    else if (view.reads >= 20 || Date.now() - view.startedAt >= 15000 || explicit && view.exhausted) {
      view.exhausted = true; view.status.textContent += " 仍在处理中，可稍后查询原运行的结果。";
    }
  } catch {
    if (memoryReceiptCurrent(view) && ticket === view.ticket) {
      view.exhausted = true; view.status.textContent = "本轮长期记忆结果尚未核对，请查询原运行；聊天结果仍保留。";
    }
  } finally {
    clearTimeout(timeout);
    if (ticket === view.ticket) {
      view.controller = null; view.query.disabled = !memoryReceiptCurrent(view);
      if (view.exhausted || view.receipt.state !== "processing") {
        if (view.deadline !== null) clearTimeout(view.deadline); view.deadline = null;
      } else scheduleMemoryReceipt(view);
    }
  }
}

function appendMemoryReceipt(snapshot, context, reply, dialog = null) {
  if (!validMemoryTurnReceipt(snapshot.memory_receipt) || !reply || ["queued", "running"].includes(snapshot.status)) return;
  const host = document.createElement("section"); host.className = "chat-memory-receipt"; host.dataset.memoryReceipt = snapshot.run_id;
  const server = `${location.origin}${location.pathname}`, key = JSON.stringify([context.owner, server, snapshot.run_id]);
  const receipt = authoritativeMemoryReceipt(key, snapshot.memory_receipt);
  const status = document.createElement("p"); status.setAttribute("role", "status"); status.textContent = memoryReceiptSummary(receipt);
  const query = document.createElement("button"); query.type = "button"; query.className = "line-button";
  query.dataset.memoryReceiptQuery = "true"; query.textContent = "查询本轮记忆结果";
  host.append(status, query); (reply.querySelector(".bubble") || reply).append(host);
  const view = {host, status, query, runId: snapshot.run_id, context: {...context}, server, key,
    receipt, reads: 0, startedAt: 0, timer: null, deadline: null, controller: null, ticket: 0, exhausted: false, dialog};
  query.addEventListener("click", () => { if (memoryReceiptCurrent(view)) void queryMemoryReceipt(view, true); });
  memoryReceiptViews.add(view); syncMemoryReceipts();
}

document.addEventListener("visibilitychange", syncMemoryReceipts);
window.addEventListener("pagehide", () => { memoryReceiptPageActive = false; stopMemoryReceipts(); });
window.addEventListener("pageshow", () => { memoryReceiptPageActive = true; syncMemoryReceipts(); });
$("#windowsRunsDialog")?.addEventListener("close", syncMemoryReceipts);

function desktopRunFailureMessage(snapshot) {
  if (snapshot.error_code !== "RUN_CONTEXT_LIMIT") return snapshot.error_message || "";
  const count = Array.isArray(snapshot.prepared_actions) ? snapshot.prepared_actions.length : 0;
  const reason = "本轮资料与工具处理内容达到容量上限。";
  return reason + (count
    ? "已保留 " + count + " 份待确认提案，请先核对已有提案。"
    : "本轮未生成提案，请分步安排或缩小日期范围后重试。");
}

function runDiagnosticSummary(diagnostics) {
  if (!Array.isArray(diagnostics)) return "";
  const phases = { refreshing: "更新资料", reading: "读取资料", planning: "分析", proposal: "生成提案", finished: "运行结束" };
  const checkpoints = { before_model: "模型请求前", before_tools: "工具批次前", before_tool: "工具调用前", context_limit: "容量检查" };
  const counter = value => typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
  for (let index = diagnostics.length - 1; index >= 0; index--) {
    const item = diagnostics[index];
    if (!item || typeof item !== "object" || Array.isArray(item) || !Object.hasOwn(phases, item.phase) ||
        !counter(item.context_chars) || item.context_chars === 0) continue;
    const parts = [phases[item.phase]];
    if (Object.hasOwn(checkpoints, item.checkpoint)) parts.push(checkpoints[item.checkpoint]);
    const limit = counter(item.limit_chars) && item.limit_chars > 0 ? ` / ${item.limit_chars}` : "";
    parts.push(`上下文 ${item.context_chars}${limit} 字`);
    for (const [key, label] of [["system_chars", "系统"], ["schema_chars", "工具定义"], ["history_chars", "历史"],
      ["data_chars", "资料"], ["tool_result_chars", "其中工具结果"], ["argument_chars", "参数"], ["reasoning_chars", "推理"]]) {
      if (counter(item[key]) && item[key] > 0) parts.push(`${label} ${item[key]}`);
    }
    if (counter(item.before_context_chars) && item.before_context_chars > 0 && counter(item.after_context_chars)) {
      parts.push(`处理前后 ${item.before_context_chars} → ${item.after_context_chars} 字`);
    }
    return parts.join(" · ");
  }
  return "";
}

async function startDesktopRun(request, context, loading) {
  const runId = desktopOperationId();
  const label = loading.querySelector(".bubble");
  const controls = document.createElement("div");
  controls.className = "wf-controls";
  const status = document.createElement("span");
  status.setAttribute("role", "status");
  status.textContent = "正在提交…";
  const stop = document.createElement("button");
  stop.className = "wf-button";
  stop.type = "button";
  stop.textContent = "停止运行";
  stop.disabled = true;
  stop.addEventListener("click", async () => {
    stop.disabled = true;
    try { await api(`/api/v1/agent-runs/${runId}/cancel`, { method: "POST" }); }
    catch (error) { if (isCurrentReplyContext(context)) showToast(error.message, "error"); stop.disabled = false; }
  });
  controls.append(status, stop);
  label.replaceChildren(controls);
  let snapshot;
  const sessionPath = `/api/v1/sessions/${encodeURIComponent(context.sessionId)}/context`;
  let sessionContext;
  try { sessionContext = await api(sessionPath); }
  catch (error) { if (error.status !== 404) throw error; }
  if (!isCurrentReplyContext(context)) return null;
  if (sessionContext?.active_run) throw new Error("这条会话还有运行中的任务，请先在运行记录中核对。");
  const mode = sessionContext ? { session_mode: "continue", expected_context_revision: sessionContext.context_revision } : { session_mode: "new" };
  try {
    snapshot = await api("/api/v1/agent-runs", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...request, ...mode, run_id: runId }),
    });
  } catch (error) {
    if (error.status && error.status < 500) throw error;
    snapshot = await api(`/api/v1/agent-runs/${runId}`);
  }
  stop.disabled = false;
  while (["queued", "running"].includes(snapshot.status)) {
    if (!isCurrentReplyContext(context)) return null;
    status.textContent = desktopRunLabels[snapshot.status];
    await new Promise(resolve => setTimeout(resolve, 900));
    snapshot = await api(`/api/v1/agent-runs/${runId}`);
  }
  return snapshot;
}

function renderDesktopRun(snapshot, context) {
  if (!isCurrentReplyContext(context)) return;
  if (snapshot.status === "succeeded" && snapshot.result) {
    const reply = renderChatResponse(snapshot.result, context);
    appendMemoryReceipt(snapshot, context, reply);
    return;
  }
  window.CampusFlowMemoryProposals?.refresh();
  const status = desktopRunLabels[snapshot.status] || "运行未完成";
  const failure = desktopRunFailureMessage(snapshot);
  const reply = appendMessage("assistant", snapshot.partial_answer || failure || status);
  appendMemoryReceipt(snapshot, context, reply);
  const detail = document.createElement("p");
  detail.className = "wf-alert";
  detail.textContent = failure ? `${status} · ${failure}` : status;
  reply.querySelector(".bubble").append(detail);
  const diagnostics = runDiagnosticSummary(snapshot.diagnostics);
  if (diagnostics) {
    const metrics = document.createElement("p");
    metrics.className = "run-diagnostics";
    metrics.textContent = diagnostics;
    reply.querySelector(".bubble").append(metrics);
  }
  if (!Array.isArray(snapshot.prepared_actions)) return;
  snapshot.prepared_actions.forEach(async (action) => {
    try {
      const current = await api(`/api/v1/actions/${encodeURIComponent(action.proposal_id)}`);
      if (current.status === "pending" && reply.isConnected && isCurrentReplyContext(context)) renderPendingAction(current, reply);
    } catch { /* Missing action state cannot be confirmed from a cached run. */ }
  });
}

async function openDesktopRuns() {
  const owner = state.user?.user_id;
  if (!owner) return;
  const dialog = $("#windowsRunsDialog");
  const list = $("#windowsRunList");
  list.textContent = "正在读取运行记录…";
  dialog.showModal();
  try {
    const snapshots = await api("/api/v1/agent-runs?limit=20");
    if (!dialog.open || owner !== state.user?.user_id) return;
    list.replaceChildren();
    if (!snapshots.length) list.textContent = "暂无运行记录。";
    snapshots.forEach((item) => {
      const row = document.createElement("div");
      row.className = "wf-row";
      const copy = document.createElement("div");
      const title = document.createElement("strong");
      const detail = document.createElement("small");
      title.textContent = item.message.slice(0, 64);
      detail.textContent = [desktopRunLabels[item.status] || "运行未完成", runDiagnosticSummary(item.diagnostics)].filter(Boolean).join(" · ");
      copy.append(title, detail);
      const open = document.createElement("button");
      open.type = "button";
      open.className = "wf-button";
      open.textContent = "查看";
      open.addEventListener("click", async () => {
        open.disabled = true;
        try {
          const latest = await api(`/api/v1/agent-runs/${item.run_id}`);
          if (!dialog.open || owner !== state.user?.user_id) return;
          if (latest.status === "succeeded") {
            dialog.close();
            await openSession(item.session_id);
            if (owner === state.user?.user_id && state.sessionId === item.session_id) {
              appendMemoryReceipt(latest, {owner, sessionId: item.session_id}, elements.messages.querySelector("article.message.assistant:last-child"));
            }
          } else {
            detail.textContent = [desktopRunLabels[latest.status], latest.partial_answer, desktopRunFailureMessage(latest),
              runDiagnosticSummary(latest.diagnostics)].filter(Boolean).join(" · ");
            copy.querySelector("[data-memory-receipt]")?.remove();
            appendMemoryReceipt(latest, {owner, sessionId: item.session_id}, copy, dialog);
          }
        } catch (error) { if (dialog.open) showToast(error.message, "error"); }
        finally { open.disabled = false; }
      });
      row.append(copy, open);
      list.append(row);
      appendMemoryReceipt(item, {owner, sessionId: item.session_id}, copy, dialog);
    });
  } catch (error) { if (dialog.open && owner === state.user?.user_id) list.textContent = error.message; }
}

async function sendMessage(message) {
  if (!message || state.sending) return;
  const routeContext = {owner: state.user?.user_id, sessionId: state.sessionId,
    school: state.user?.school, campus: state.user?.campus};
  state.sending = true;
  elements.sendButton.disabled = true;
  elements.messageInput.disabled = true;
  appendMessage("user", message);
  // 提问后立即写入本地会话目录：模型思考期间打开历史也能看到本次对话。
  const pendingAt = new Date().toISOString();
  const previousSession = state.sessions.find(item => item.session_id === routeContext.sessionId);
  upsertSession({
    session_id: state.sessionId,
    title: previousSession?.title || message.slice(0, 18),
    model_name: selectedModel(),
    last_message: message,
    message_count: (previousSession?.message_count ?? 0) + 1,
    created_at: previousSession?.created_at ?? pendingAt,
    updated_at: pendingAt,
    status: previousSession?.status ?? (previousSession ? "active" : "pending"),
  });
  const loading = appendMessage("assistant", "", { loading: true });
  let remember = false;
  let memoryResultRendered = false;
  try {
    const request = { session_id: routeContext.sessionId, model: selectedModel(), message };
    const desktop = Boolean(window.CampusFlowWorkspace);
    const payload = desktop ? await startDesktopRun(request, routeContext, loading) : await api("/api/v1/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    });
    loading.remove();
    if (!payload || !isCurrentReplyContext(routeContext)) return;
    if (desktop) {
      renderDesktopRun(payload, routeContext);
      remember = payload.status === "succeeded";
    } else renderChatResponse(payload, routeContext);
    memoryResultRendered = true;
    setServiceState(true, "Agent 服务在线");
  } catch (error) {
    loading.remove();
    if (!isCurrentReplyContext(routeContext)) return;
    appendMessage("assistant", `本次任务未完成：${error.message}`);
    showToast(error.message, "error");
  } finally {
    // 以服务端状态覆盖占位会话；此处该会话应已被标记为完成。
    if (state.user?.user_id === routeContext.owner) {
      await refreshSessions();
      if (remember && windowsClient()) void rememberDesktopSession(routeContext.sessionId, routeContext.owner);
    }
    state.sending = false;
    elements.sendButton.disabled = false;
    elements.messageInput.disabled = false;
    if (isCurrentReplyContext(routeContext)) elements.messageInput.value = "";
    resizeComposer();
    if (isCurrentReplyContext(routeContext) && state.appTab === "agent") elements.messageInput.focus();
    if (!memoryResultRendered && isCurrentReplyContext(routeContext)) window.CampusFlowMemoryProposals?.refresh();
  }
}

function renderChatResponse(payload, context) {
  if (!context || isCurrentReplyContext(context)) window.CampusFlowMemoryProposals?.refresh();
  const response = appendMessage("assistant", payload.message);
  payload.pending_actions?.forEach((action) => renderPendingAction(action, response));
  const traces = Array.isArray(payload.tool_traces) ? payload.tool_traces : [];
  const routes = traces.filter((trace) => trace?.tool_name === "plan_campus_route" && trace.result?.origin && trace.result.destination)
    .map((trace) => trace.result);
  appendReplyDetails(response, context, traces.map((trace) => trace?.display), routes);
  const walk = traces.findLast(trace => trace?.tool_name === "plan_campus_route");
  if (walk && context && isCurrentReplyContext(context) &&
      context.school === state.user?.school && context.campus === state.user?.campus) {
    const open = window.CampusFlowWorkspace?.offerAgentRoute?.(walk.status === "success" ? walk.result : null);
    if (open) {
      const view = document.createElement("button");
      view.type = "button";
      view.className = "chat-small-button view-walk";
      setChatIcon(view, "route", "查看路线");
      view.addEventListener("click", () => { if (response.isConnected && isCurrentReplyContext(context)) open(); });
      response.append(view);
    }
  }
  scrollMessages();
  return response;
}

function resizeComposer() {
  elements.messageInput.style.height = "auto";
  elements.messageInput.style.height = `${Math.min(elements.messageInput.scrollHeight, 140)}px`;
}

function resetSession(notify = true) {
  window.CampusFlowWorkspace?.clearAgentRoute?.();
  closeReplyDetails();
  clearCampusRouteMaps();
  state.sessionId = createSessionId();
  syncCampusPlaceSelection();
  setSessionId();
  elements.messages.innerHTML = CHAT_EMPTY_STATE;
  elements.emptyState = $("#emptyState");
  closeHistory(false);
  switchAppTab("agent");
  if (notify) showToast("已创建独立会话");
}

function openHistory() {
  if (!elements.historyDrawer.hidden) return;
  state.historyReturnFocus = document.activeElement;
  elements.historyDrawer.hidden = false;
  elements.drawerScrim.hidden = false;
  elements.historySearch.value = "";
  if (state.sessions.length) showHistorySessions(state.sessions);
  else elements.historyList.innerHTML = '<div class="history-empty">正在载入会话…</div>';
  loadHistory();
  elements.historySearch.focus();
}

function closeHistory(restoreFocus = true) {
  state.historyReadRevision++;
  state.historyListRevision++;
  clearTimeout(elements.historySearch.searchTimer);
  const wasOpen = !elements.historyDrawer.hidden;
  elements.historyDrawer.hidden = true;
  elements.drawerScrim.hidden = true;
  if (wasOpen && restoreFocus && state.historyReturnFocus?.isConnected) state.historyReturnFocus.focus();
  state.historyReturnFocus = null;
}

function sessionTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.valueOf())) return "";
  const today = new Date();
  if (date.toDateString() === today.toDateString()) {
    return date.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" });
  }
  return date.toLocaleDateString("zh-CN", { month: "numeric", day: "numeric" });
}

function showHistorySessions(sessions) {
  state.historySessions = sessions;
  renderHistorySessions(sessions);
}

function renderHistorySessions(sessions) {
  elements.historyList.replaceChildren();
  if (!sessions.length) {
    elements.historyList.innerHTML = elements.historySearch.value.trim()
      ? '<div class="history-empty">没有找到匹配的会话。</div>'
      : '<div class="history-empty">还没有历史会话。发送第一条消息后会保存在这里。</div>';
    return;
  }
  sessions.forEach((session) => {
    const card = document.createElement("article");
    card.className = `history-card${session.session_id === state.sessionId ? " active" : ""}`;
    const open = document.createElement("button");
    open.type = "button";
    open.className = "history-open";
    if (session.session_id === state.sessionId) open.setAttribute("aria-current", "true");
    const heading = document.createElement("span");
    const title = document.createElement("b");
    const time = document.createElement("time");
    title.textContent = session.title || "未命名会话";
    title.title = title.textContent;
    if (session.updated_at) time.dateTime = session.updated_at;
    time.textContent = sessionTime(session.updated_at);
    heading.append(title, time);
    const preview = document.createElement("p");
    preview.textContent = session.last_message;
    const meta = document.createElement("small");
    const pendingLabel = session.status === "pending" ? " · 思考中…" : "";
    meta.textContent = `${session.message_count} 条消息 · ${session.model_name === "deepseek-flash" ? "FLASH" : "V4 PRO"}${pendingLabel}`;
    open.append(heading, preview, meta);
    open.addEventListener("click", () => openSession(session.session_id));
    const rename = document.createElement("button");
    rename.type = "button";
    rename.className = "history-rename";
    rename.textContent = "改名";
    rename.disabled = session.status === "pending";
    card.append(open);
    if (window.CampusFlowWorkspace) {
      rename.addEventListener("click", () => openSessionRename(session));
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "history-remove";
      remove.textContent = "删除";
      remove.addEventListener("click", async () => {
        if (!window.confirm(`删除会话「${session.title}」？`)) return;
        const owner = state.user?.user_id;
        remove.disabled = true;
        try {
          await api(`/api/v1/sessions/${encodeURIComponent(session.session_id)}`, { method: "DELETE" });
          if (owner !== state.user?.user_id) return;
          state.sessionsRevision++;
          state.sessions = state.sessions.filter(item => item.session_id !== session.session_id);
          syncSessionSummary();
          await windowsClient()?.historyDelete?.(owner, session.session_id).catch(() => {});
          if (owner !== state.user?.user_id) return;
          if (state.sessionId === session.session_id) resetSession(false);
          await loadHistory(elements.historySearch.value.trim());
          showToast("会话已删除");
        } catch (error) { if (owner === state.user?.user_id) showToast(error.message, "error"); }
        finally { remove.disabled = false; }
      });
      const more = document.createElement("button");
      more.type = "button";
      more.className = "history-more";
      more.textContent = "⋯";
      more.setAttribute("aria-label", "会话操作");
      more.setAttribute("aria-expanded", "false");
      const actions = document.createElement("div");
      actions.className = "history-actions";
      actions.hidden = true;
      actions.append(rename, remove);
      more.addEventListener("click", () => {
        const show = actions.hidden;
        closeHistoryActions();
        actions.hidden = !show;
        more.setAttribute("aria-expanded", String(show));
      });
      card.append(more, actions);
    } else {
      rename.addEventListener("click", () => showRenameSession(session, card));
      card.append(rename);
    }
    elements.historyList.append(card);
  });
}

function closeHistoryActions() {
  const more = elements.historyList.querySelector('.history-more[aria-expanded="true"]');
  if (!more) return null;
  more.setAttribute("aria-expanded", "false");
  more.nextElementSibling.hidden = true;
  return more;
}

async function loadHistory(query = "") {
  const owner = state.user;
  const revision = ++state.historyListRevision;
  const current = () => owner === state.user && revision === state.historyListRevision &&
    !elements.historyDrawer.hidden && query === elements.historySearch.value.trim();
  if (!current()) return;
  try {
    const sessions = await readSessions(query);
    if (sessions && current()) showHistorySessions(sessions);
  } catch (error) {
    if (current()) {
      elements.historyList.innerHTML = '<div class="history-empty">会话读取失败，请关闭后重试。</div>';
      showToast(error.message, "error");
    }
  }
}

async function openSession(sessionId) {
  const context = {owner: state.user?.user_id, sessionId};
  const revision = ++state.historyReadRevision;
  try {
    const history = await api(`/api/v1/sessions/${encodeURIComponent(sessionId)}/history`);
    if (context.owner !== state.user?.user_id || revision !== state.historyReadRevision) return;
    closeReplyDetails();
    const known = state.sessions.find(item => item.session_id === sessionId);
    const session = known ?? state.historySessions?.find(item => item.session_id === sessionId);
    if (window.CampusFlowWorkspace) void rememberDesktopSession(sessionId, context.owner, history, session?.title);
    if (state.sessionId !== sessionId) window.CampusFlowWorkspace?.clearAgentRoute?.();
    state.sessionId = sessionId;
    syncCampusPlaceSelection();
    if (session?.model_name) {
      const modelInput = $(`input[name="model"][value="${session.model_name}"]`);
      if (modelInput) modelInput.checked = true;
      elements.modelBadge.textContent = modelLabel(session.model_name);
    }
    clearCampusRouteMaps();
    elements.messages.replaceChildren();
    for (const message of history) {
      const article = appendMessage(message.role, message.content);
      if (message.role === "assistant") appendReplyDetails(article, context, message.tools);
    }
    scrollMessages();
    closeHistory(false);
    if (window.CampusFlowWorkspace && session && !known) upsertSession(session);
    setSessionId();
    if (window.CampusFlowWorkspace && !session) void refreshSessions();
    switchAppTab("agent");
    showToast(`已恢复 ${history.length} 条消息`);
  } catch (error) {
    if (context.owner === state.user?.user_id && revision === state.historyReadRevision) {
      showToast(error.message, "error");
    }
  }
}

async function rememberDesktopSession(sessionId, owner, existing, title) {
  const desktop = windowsClient();
  if (!desktop?.historySave || !owner || state.user?.user_id !== owner) return;
  try {
    const history = existing ?? await api(`/api/v1/sessions/${encodeURIComponent(sessionId)}/history`);
    if (!history.length || state.user?.user_id !== owner) return;
    const savedTitle = state.sessions.find(item => item.session_id === sessionId)?.title;
    const displayTitle = savedTitle || title || history.find(message => message.role === "user")?.content.slice(0, 48) || "会话";
    await desktop.historySave(owner, { sessionId, title: displayTitle, messages: history });
  } catch { /* Online history stays available when local caching fails. */ }
}

async function showDesktopOfflineHistory() {
  const desktop = windowsClient();
  const dialog = $("#windowsOfflineDialog");
  const list = $("#windowsOfflineList");
  const messages = $("#windowsOfflineMessages");
  messages.replaceChildren();
  list.textContent = "正在读取本机历史…";
  dialog.showModal();
  try {
    const cached = await desktop.historyList();
    if (!dialog.open) return;
    list.replaceChildren();
    if (!cached?.sessions?.length) list.textContent = "这台电脑暂无已保存的会话。";
    cached?.sessions.forEach((item) => {
      const button = document.createElement("button");
      button.className = "wf-button";
      button.type = "button";
      button.textContent = item.title;
      button.addEventListener("click", async () => {
        try {
          const entry = await desktop.historyGet(cached.owner, item.sessionId);
          if (!dialog.open) return;
          messages.replaceChildren();
          for (const message of entry?.messages ?? []) {
            const article = document.createElement("article");
            article.className = "wf-card";
            const header = document.createElement("strong");
            const body = document.createElement("div");
            header.textContent = message.role === "user" ? "你" : "助手";
            if (message.role === "assistant" && window.CampusFlowMarkdown) window.CampusFlowMarkdown.render(body, message.content);
            else body.textContent = message.content;
            article.append(header, body);
            if (message.tools?.length) {
              const details = document.createElement("details");
              const title = document.createElement("summary");
              title.textContent = "工具与来源";
              details.append(title, ...message.tools.map(buildReplyTool));
              article.append(details);
            }
            messages.append(article);
          }
        } catch (error) { if (dialog.open) showToast(error.message, "error"); }
      });
      list.append(button);
    });
  } catch (error) { if (dialog.open) list.textContent = error.message; }
}

function showRenameSession(session, card) {
  const form = document.createElement("form");
  form.className = "history-rename-form";
  const input = document.createElement("input");
  input.maxLength = 80;
  input.value = session.title;
  input.setAttribute("aria-label", "新的会话名称");
  const save = document.createElement("button");
  save.type = "submit";
  save.textContent = "保存";
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.textContent = "取消";
  cancel.addEventListener("click", () => renderHistorySessions(state.historySessions));
  form.append(input, save, cancel);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const title = input.value.trim();
    if (!title) {
      showToast("请输入会话名称。", "error");
      return;
    }
    save.disabled = true;
    try {
      if (title !== session.title) await renameSession(session, title);
      if (card.isConnected) renderHistorySessions(state.historySessions);
    } catch (error) {
      if (card.isConnected) showToast(error.message, "error");
    } finally {
      save.disabled = false;
    }
  });
  card.replaceChildren(form);
  input.focus();
  input.select();
}

async function renameSession(session, title) {
  const owner = state.user;
  const saved = await api(`/api/v1/sessions/${encodeURIComponent(session.session_id)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  });
  if (owner !== state.user) return;
  if (saved?.session_id !== session.session_id || typeof saved.title !== "string" || !saved.title.trim()) {
    throw new Error("未取得更新后的会话名称，请刷新历史后核对。");
  }
  upsertSession(saved);
  if (!elements.historyDrawer.hidden && elements.historySearch.value.trim()) {
    void loadHistory(elements.historySearch.value.trim());
  }
  if (window.CampusFlowWorkspace) void rememberDesktopSession(saved.session_id, owner?.user_id, undefined, saved.title);
  if (saved.title === title) showToast("会话名称已更新");
  else showToast("服务器调整了标题。更新后端后可保留完整名称。", "error");
}

let sessionRenameTarget = null;

function openSessionRename(session) {
  if (!session || session.status === "pending" || elements.sessionRenameDialog.open || !state.user) return;
  sessionRenameTarget = { session, owner: state.user };
  elements.sessionRenameInput.value = session.title;
  elements.sessionRenameStatus.textContent = "";
  elements.sessionRenameDialog.showModal();
  elements.sessionRenameInput.focus();
  elements.sessionRenameInput.select();
}

async function submitSessionRename(event) {
  event.preventDefault();
  const target = sessionRenameTarget;
  const form = elements.sessionRenameForm;
  const save = form.querySelector('button[type="submit"]');
  if (!target || state.user !== target.owner || save.disabled) return;
  const title = elements.sessionRenameInput.value.trim();
  if (!title) {
    elements.sessionRenameStatus.textContent = "请输入会话名称。";
    elements.sessionRenameInput.focus();
    return;
  }
  if (title === target.session.title) {
    elements.sessionRenameDialog.close();
    return;
  }
  form.setAttribute("aria-busy", "true");
  save.disabled = true;
  elements.sessionRenameInput.readOnly = true;
  elements.sessionRenameCancel.disabled = true;
  elements.sessionRenameStatus.textContent = "";
  try {
    await renameSession(target.session, title);
    if (sessionRenameTarget !== target || !elements.sessionRenameDialog.open) return;
    elements.sessionRenameDialog.close();
    if (!elements.historyDrawer.hidden) elements.historySearch.focus();
  } catch (error) {
    if (sessionRenameTarget !== target || !elements.sessionRenameDialog.open) return;
    elements.sessionRenameStatus.textContent = error.message || "暂时无法保存，请重试。";
  } finally {
    form.removeAttribute("aria-busy");
    save.disabled = false;
    elements.sessionRenameInput.readOnly = false;
    elements.sessionRenameCancel.disabled = false;
  }
}

function fillSettingsProfile() {
  const user = state.user;
  elements.settingsInitial.textContent = user.display_name.slice(0, 1).toUpperCase();
  elements.settingsName.textContent = user.display_name;
  elements.settingsEmail.textContent = user.email;
  elements.settingsDisplayName.value = user.display_name;
  elements.settingsEmailInput.value = user.email;
  elements.settingsSchool.value = user.school ?? "";
  elements.settingsCampus.value = user.campus ?? "";
  elements.settingsSemester.value = user.semester ?? "";
  elements.settingsApiKey.value = "";
  elements.settingsKeyState.textContent = user.api_key_configured
    ? `已安全连接 ${user.api_key_hint ?? ""}`
    : "尚未配置";
  elements.adminTabButton.hidden = user.role !== "admin";
}

let baiduMapSettingsView = null;
let baiduMapSettingsSave = null;

function baiduMapKeySources(payload) {
  const readSource = value => {
    if (value?.configured === false && value.source === "none") return "none";
    if (value?.configured === true && ["account", "server"].includes(value.source)) return value.source;
    throw new Error("invalid-baidu-map-key-status");
  };
  return {browser: readSource(payload?.browser), server: readSource(payload?.server)};
}

function renderBaiduMapSettings(view, message = "") {
  const busy = !!view && baiduMapSettingsSave?.owner === view.owner;
  const sources = view?.sources;
  const labels = {account: "正在使用个人配置", server: "正在使用服务器配置", none: "尚未配置"};
  elements.baiduBrowserStatus.textContent = labels[sources?.browser] ?? "";
  elements.baiduServerStatus.textContent = labels[sources?.server] ?? "";
  elements.clearBaiduBrowserAk.hidden = sources?.browser !== "account";
  elements.clearBaiduServerAk.hidden = sources?.server !== "account";
  elements.baiduBrowserAk.disabled = elements.baiduServerAk.disabled = busy || !sources;
  elements.clearBaiduBrowserAk.disabled = elements.clearBaiduServerAk.disabled = busy || !sources;
  setButtonBusy(elements.saveBaiduMapSettings, busy, "正在保存…");
  elements.saveBaiduMapSettings.disabled = busy || !sources;
  elements.baiduMapSettingsStatus.textContent = message;
}

function clearBaiduMapSettingsView() {
  baiduMapSettingsView?.controller.abort();
  baiduMapSettingsView = null;
  elements.baiduMapSettingsForm.reset();
  renderBaiduMapSettings(null);
}

async function loadBaiduMapSettings(view) {
  const pending = baiduMapSettingsSave;
  if (pending?.owner === view.owner) await pending.promise.catch(() => {});
  if (baiduMapSettingsView !== view || currentCampusMapOwner() !== view.owner) return;
  try {
    const result = await api("/api/v1/me/baidu-maps", {cache: "no-store", signal: view.controller.signal});
    if (baiduMapSettingsView !== view || currentCampusMapOwner() !== view.owner) return;
    view.sources = baiduMapKeySources(result);
    renderBaiduMapSettings(view);
  } catch (error) {
    if (baiduMapSettingsView !== view || currentCampusMapOwner() !== view.owner) return;
    renderBaiduMapSettings(view, error.status === 404 ? "此服务器暂不支持个人地图配置。" :
      "暂时无法读取地图配置，请重新打开个人配置后重试。");
  }
}

function syncBaiduMapSettings() {
  const owner = state.user?.user_id && !document.hidden && !elements.settingsView.hidden && state.settingsTab === "profile"
    ? currentCampusMapOwner() : null;
  if ((baiduMapSettingsView?.owner ?? null) === owner) return;
  clearBaiduMapSettingsView();
  if (!owner) return;
  const view = {owner, controller: new AbortController(), sources: null};
  baiduMapSettingsView = view;
  renderBaiduMapSettings(view, "正在读取地图配置…");
  void loadBaiduMapSettings(view);
}

async function updateBaiduMapSettings(payload) {
  const view = baiduMapSettingsView;
  const owner = currentCampusMapOwner();
  if (!view?.sources || view.owner !== owner || baiduMapSettingsSave?.owner === owner) return;
  if (!Object.keys(payload).length) {
    renderBaiduMapSettings(view, "请输入要更新的 AK。");
    return;
  }
  elements.baiduMapSettingsForm.reset();
  const operation = {owner, promise: api("/api/v1/me/baidu-maps", {
    method: "PUT", headers: {"Content-Type": "application/json"}, cache: "no-store", body: JSON.stringify(payload),
  })};
  baiduMapSettingsSave = operation;
  renderBaiduMapSettings(view, "正在保存地图配置…");
  let sources;
  let message;
  try {
    const result = await operation.promise;
    if (baiduMapSettingsSave !== operation || currentCampusMapOwner() !== owner) return;
    clearCampusMapConfig(owner);
    clearCampusPlaceCandidates();
    updateCampusPlaceControls();
    rebuildCampusRouteMaps(owner);
    sources = baiduMapKeySources(result);
    message = "地图配置已更新。";
  } catch {
    message = "地图配置保存失败，请重试。";
  } finally {
    if (baiduMapSettingsSave === operation) baiduMapSettingsSave = null;
    if (baiduMapSettingsView?.owner === owner && currentCampusMapOwner() === owner) {
      if (sources) baiduMapSettingsView.sources = sources;
      renderBaiduMapSettings(baiduMapSettingsView, message);
    }
  }
}

document.addEventListener("visibilitychange", syncBaiduMapSettings);
window.addEventListener("pagehide", clearBaiduMapSettingsView);

function switchSettingsTab(tab) {
  if (window.CampusFlowWorkspace && tab !== state.settingsTab) elements.settingsView.scrollTop = 0;
  state.settingsTab = tab;
  $$('[data-settings-tab]').forEach((button) => {
    button.classList.toggle("active", button.dataset.settingsTab === tab);
  });
  $$('[data-settings-panel]').forEach((panel) => {
    panel.hidden = panel.dataset.settingsPanel !== tab;
  });
  syncCampusPlaceSelection();
  syncBaiduMapSettings();
  window.CampusFlowMemories?.sync();
  window.CampusFlowExperiences?.sync();
  window.CampusFlowMemoryProposals?.sync();
  if (tab === "data") loadSettingsContext();
  if (tab === "admin") loadAdminUsers();
}

function openSettings(tab = "profile") {
  window.CampusFlowTheme?.refreshControls();
  fillSettingsProfile();
  switchSettingsTab(tab);
  showOnly("settings");
  if (window.CampusFlowWorkspace) elements.settingsView.scrollTop = 0;
}

function initializeWorkspace() {
  const dialog = $("#desktopCommandDialog");
  if (!dialog) return;
  const trigger = $("#desktopCommandTrigger");
  const query = $("#desktopCommandQuery");
  const empty = $("#desktopCommandEmpty");
  const commands = [...dialog.querySelectorAll("[data-desktop-destination]")];

  function filterCommands() {
    const search = query.value.trim().toLowerCase();
    commands.forEach((button) => {
      button.hidden = !`${button.textContent} ${button.dataset.searchTerms}`.toLowerCase().includes(search);
    });
    empty.hidden = commands.some((button) => !button.hidden);
  }

  function openCommands() {
    if (elements.appView.hidden || !elements.historyDrawer.hidden || !elements.skillDrawer.hidden ||
        $("dialog[open]")) return;
    query.value = "";
    filterCommands();
    dialog.showModal();
    query.focus();
  }

  function navigate(destination) {
    if (dialog.open) dialog.close();
    if (destination === "campus-data") openSettings("data");
    else if (destination === "settings") openSettings();
    else if (destination === "history") openHistory();
    else if (elements.appView.hidden) { state.appTab = destination; showApp(); }
    else switchAppTab(destination);
  }

  trigger.addEventListener("click", openCommands);
  $("#workspaceMore").addEventListener("click", openCommands);
  query.addEventListener("input", filterCommands);
  query.addEventListener("keydown", (event) => {
    if (event.isComposing || !["Enter", "ArrowDown"].includes(event.key)) return;
    const first = commands.find((button) => !button.hidden);
    if (!first) return;
    event.preventDefault();
    if (event.key === "Enter") first.click();
    else first.focus();
  });
  document.addEventListener("keydown", (event) => {
    if (elements.appView.hidden || event.isComposing ||
        !(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== "k") return;
    event.preventDefault();
    openCommands();
  });
  $$('[data-desktop-destination]').forEach((button) => {
    button.addEventListener("click", () => navigate(button.dataset.desktopDestination));
  });
  for (const [id, kind, label] of [
    ["chatRenameButton", "edit", "修改会话名称"], ["windowsRecentRuns", "runs", "运行记录"],
    ["agentHistoryButton", "history", "历史会话"], ["agentControlButton", "settings", "助手设置"],
    ["sendButton", "send", "发送"],
  ]) setChatIcon(document.getElementById(id), kind, label);
  window.CampusFlowWorkspace = {
    setChatIcon,
    api, toast: showToast, open: navigate, user: () => state.user, uuid: desktopOperationId,
    playMotion: playWindowsMotion, courseHues,
    campusPlaceError: campusPlaceFailureMessage,
    focusTasks: () => state.planning?.tasks ?? [],
    completeFocusTask: async (taskId, button) => {
      const owner = state.user?.user_id;
      if (!owner) return;
      try {
        const current = await api("/api/v1/planning");
        const task = current.tasks.find(item => item.task_id === taskId && item.status === "pending");
        if (state.user?.user_id === owner && task) await setTaskCompleted(task, true, button);
      } catch (error) {
        if (state.user?.user_id === owner) showToast(error.message || "无法刷新待办，请恢复连接后重试。", "error");
      }
    },
    reminders: windowsClient() ? { enabled: desktopRemindersEnabled, set: setDesktopReminders } : null,
  };
  windowsClient()?.onReminder?.((title) => { if (state.user) showToast(`待办提醒 · ${title}`); });
}

function contextListItem(primary, secondary) {
  const item = document.createElement("article");
  const title = document.createElement("b");
  const detail = document.createElement("span");
  title.textContent = primary;
  detail.textContent = secondary;
  item.append(title);
  if (secondary) item.append(detail);
  return item;
}

function renderScheduleSubscriptionStatus(status) {
  state.scheduleSubscription = status;
  elements.syncSubscriptionButton.hidden = !status.configured;
  elements.disconnectSubscriptionButton.hidden = !status.configured;
  if (!status.configured) {
    elements.scheduleSubscriptionState.textContent = "从 HDUHelp 同步课程，链接加密保存。";
    return;
  }
  const syncedAt = status.last_synced_at
    ? new Date(status.last_synced_at).toLocaleString("zh-CN", {
        month: "numeric",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "尚未同步";
  elements.scheduleSubscriptionState.textContent = `已安全连接 ${status.source_host} · ${status.event_count} 条课程 · 最近同步 ${syncedAt}`;
}

const hduHelpResourceLabels = {
  identity: "账户身份",
  person: "本人学籍",
  grades: "成绩 / GPA",
  exams: "考试安排",
  card_balance: "校园卡余额",
  library_bookings: "图书馆预约",
  library_attendance: "图书馆到馆",
  library_reading: "图书馆借阅",
  library_seat_reservations: "图书馆座位",
  sunrun_overview: "阳光长跑",
  sunrun_group: "长跑分组",
  sunrun_detail: "长跑记录",
  subscriptions: "校园提醒订阅",
};

function renderHduHelpStatus(status) {
  state.hduHelp = status;
  const connected = Boolean(status.configured);
  const expired = status.connection_state === "auth_invalid";
  elements.connectHduHelpButton.hidden = connected && !expired;
  elements.hduHelpPatForm.hidden = connected && !expired;
  elements.viewHduHelpDataButton.hidden = !connected;
  elements.syncHduHelpButton.hidden = !connected || expired;
  elements.disconnectHduHelpButton.hidden = !connected;
  elements.hduHelpResourceList.replaceChildren();
  if (!connected) {
    elements.hduHelpDataPanel.hidden = true;
    elements.hduHelpConnectionState.textContent = "填写个人访问令牌即可同步；令牌仅加密保存，不会提交杭电密码。";
    ["学籍", "成绩 / GPA", "考试", "校园卡", "图书馆预约"].forEach((label) => {
      const chip = document.createElement("span");
      chip.textContent = label;
      elements.hduHelpResourceList.append(chip);
    });
    return;
  }
  const syncedAt = status.last_synced_at
    ? new Date(status.last_synced_at).toLocaleString("zh-CN", {
        month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit",
      })
    : "尚未同步";
  const identity = status.external_name ? ` · ${status.external_name}` : "";
  const credential = status.auth_mode === "pat"
    ? `个人令牌 ${status.token_hint ?? "已配置"}`
    : "官方 OAuth";
  elements.hduHelpConnectionState.textContent =
    `${credential}${identity} · ${expired ? "授权已失效 · " : ""}最近成功同步 ${syncedAt}`;
  const resources = status.resources?.length ? status.resources : Object.keys(hduHelpResourceLabels);
  resources.forEach((resource) => {
    const chip = document.createElement("span");
    chip.textContent = hduHelpResourceLabels[resource] ?? resource;
    chip.classList.toggle("ready", status.resources?.includes(resource));
    elements.hduHelpResourceList.append(chip);
  });
  if (status.last_error) {
    const chip = document.createElement("span");
    chip.className = "warning";
    chip.textContent = expired ? "请重新连接" : "部分数据待重试";
    elements.hduHelpResourceList.append(chip);
  }
}

let hduHelpResourceRefreshing = false;

function appendHduHelpDataStatus(card, resource, dataStatus) {
  if (!dataStatus) return;
  const note = document.createElement("p");
  const updated = dataStatus.updated_at
    ? ` · 最近获取 ${new Date(dataStatus.updated_at).toLocaleString("zh-CN", {
        timeZone: "Asia/Shanghai", month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit",
      })}`
    : "";
  note.textContent = `${dataStatus.message}${updated}`;
  card.append(note);
  if (!["retry", "connect"].includes(dataStatus.action)) return;
  const action = document.createElement("button");
  action.type = "button";
  action.textContent = dataStatus.action === "connect" ? "更新授权"
    : dataStatus.issue ? "重试此项" : "刷新此项";
  action.addEventListener("click", async () => {
    if (dataStatus.action === "connect") {
      elements.hduHelpPatForm.hidden = false;
      elements.connectHduHelpButton.hidden = false;
      elements.hduHelpPatInput.focus();
      return;
    }
    if (hduHelpResourceRefreshing || elements.syncHduHelpButton.disabled) return;
    const owner = state.user;
    const connection = state.hduHelp;
    hduHelpResourceRefreshing = true;
    action.disabled = true;
    try {
      const data = await api(`/api/v1/hduhelp/resources/${encodeURIComponent(resource)}/refresh`, {
        method: "POST",
      });
      if (state.user === owner && state.hduHelp === connection) renderHduHelpData(data);
    } catch (error) {
      if (state.user === owner) showToast(error.message, "error");
    } finally {
      hduHelpResourceRefreshing = false;
      action.disabled = false;
    }
  });
  card.append(action);
}

function renderHduHelpData(payload) {
  if (payload.status) renderHduHelpStatus(payload.status);
  const sections = payload.sections ?? [];
  const resourceStatuses = payload.resource_statuses ?? {};
  const prompts = payload.suggested_prompts ?? [];
  elements.hduHelpDataSummary.textContent = sections.length
    ? `已整理 ${sections.length} 个信息分区，请按各项状态查看。`
    : "暂无可展示的数据，请查看各项状态。";
  elements.hduHelpDataSections.replaceChildren();
  sections.forEach((section) => {
    const card = document.createElement("article");
    card.className = "hduhelp-data-section";
    const header = document.createElement("div");
    const copy = document.createElement("div");
    const title = document.createElement("h4");
    const summary = document.createElement("p");
    const ready = document.createElement("span");
    title.textContent = section.title;
    summary.textContent = section.summary;
    ready.textContent = resourceStatuses[section.resource] ? "" : "已同步";
    copy.append(title, summary);
    header.append(copy, ready);
    const itemList = document.createElement("dl");
    (section.items ?? []).forEach((item) => {
      const label = document.createElement("dt");
      const value = document.createElement("dd");
      label.textContent = item.label;
      value.textContent = item.value;
      value.classList.toggle("emphasis", Boolean(item.emphasis));
      itemList.append(label, value);
    });
    card.append(header, itemList);
    appendHduHelpDataStatus(card, section.resource, resourceStatuses[section.resource]);
    elements.hduHelpDataSections.append(card);
  });
  if (payload.status?.configured) {
    const shown = new Set(sections.map((section) => section.resource));
    Object.entries(resourceStatuses).forEach(([resource, dataStatus]) => {
      if (shown.has(resource)) return;
      const card = document.createElement("article");
      card.className = "hduhelp-data-section";
      const title = document.createElement("h4");
      title.textContent = hduHelpResourceLabels[resource] ?? resource;
      card.append(title);
      appendHduHelpDataStatus(card, resource, dataStatus);
      elements.hduHelpDataSections.append(card);
    });
  }
  elements.hduHelpPromptList.replaceChildren();
  prompts.forEach((suggestion) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = `${suggestion.title}  ↗`;
    button.addEventListener("click", () => openAgentWithPrompt(suggestion.prompt));
    elements.hduHelpPromptList.append(button);
  });
}

async function loadHduHelpData() {
  const owner = state.user;
  const opening = elements.hduHelpDataPanel.hidden;
  if (!opening) {
    elements.hduHelpDataPanel.hidden = true;
    elements.viewHduHelpDataButton.textContent = "查看校园档案";
    return;
  }
  elements.hduHelpDataPanel.hidden = false;
  elements.viewHduHelpDataButton.textContent = "收起校园档案";
  elements.hduHelpDataSummary.textContent = "正在整理已同步的数据…";
  try {
    const data = await api("/api/v1/hduhelp/data");
    if (state.user === owner && !elements.hduHelpDataPanel.hidden) renderHduHelpData(data);
  } catch (error) {
    if (state.user !== owner || elements.hduHelpDataPanel.hidden) return;
    elements.hduHelpDataSummary.textContent = error.message;
    showToast(error.message, "error");
  }
}

async function loadHduHelpStatus() {
  const owner = state.user;
  try {
    const status = await api("/api/v1/hduhelp/status");
    if (state.user === owner) renderHduHelpStatus(status);
  } catch (error) {
    if (state.user === owner) showToast(error.message, "error");
  }
}

async function connectHduHelp() {
  setButtonBusy(elements.connectHduHelpButton, true, "正在创建授权…");
  try {
    const payload = await api("/api/v1/hduhelp/connect", { method: "POST" });
    globalThis.location.assign(payload.authorize_url);
  } catch (error) {
    showToast(error.message, "error");
    setButtonBusy(elements.connectHduHelpButton, false, "");
  }
}

async function connectHduHelpPat(event) {
  event.preventDefault();
  const pat = elements.hduHelpPatInput.value.trim();
  if (!pat) return;
  const owner = state.user;
  const button = elements.hduHelpPatForm.querySelector('button[type="submit"]');
  setButtonBusy(button, true, "正在验证…");
  try {
    const payload = await api("/api/v1/hduhelp/pat", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pat }),
    });
    if (state.user !== owner) return;
    elements.hduHelpPatInput.value = "";
    renderHduHelpStatus(payload.status);
    if (!elements.hduHelpDataPanel.hidden) {
      const data = await api("/api/v1/hduhelp/data");
      if (state.user !== owner) return;
      renderHduHelpData(data);
    }
    const failed = Object.keys(payload.errors ?? {}).length;
    showToast(failed
      ? `令牌已连接，${payload.synced_resources.length} 类数据成功，${failed} 类待处理`
      : `令牌已连接并同步 ${payload.synced_resources.length} 类数据`);
  } catch (error) {
    if (state.user === owner) showToast(error.message, "error");
  } finally {
    if (state.user === owner) elements.hduHelpPatInput.value = "";
    setButtonBusy(button, false, "");
  }
}

async function syncHduHelp() {
  if (hduHelpResourceRefreshing) return;
  const owner = state.user;
  elements.syncHduHelpButton.disabled = true;
  try {
    const payload = await api("/api/v1/hduhelp/sync", { method: "POST" });
    if (state.user !== owner) return;
    renderHduHelpStatus(payload.status);
    if (!elements.hduHelpDataPanel.hidden) {
      const data = await api("/api/v1/hduhelp/data");
      if (state.user !== owner) return;
      renderHduHelpData(data);
    }
    const failed = Object.keys(payload.errors ?? {}).length;
    showToast(failed ? `已同步 ${payload.synced_resources.length} 类数据，${failed} 类待重试` : `已同步 ${payload.synced_resources.length} 类校园数据`);
  } catch (error) {
    if (state.user !== owner) return;
    showToast(error.message, "error");
    await loadHduHelpStatus();
    if (state.user === owner && !elements.hduHelpDataPanel.hidden) {
      try {
        const data = await api("/api/v1/hduhelp/data");
        if (state.user === owner) renderHduHelpData(data);
      } catch {
        // Keep the existing results while the server is unreachable.
      }
    }
  } finally {
    elements.syncHduHelpButton.disabled = false;
  }
}

async function disconnectHduHelp() {
  if (!globalThis.confirm("确定断开 HDUHelp 吗？已同步的学籍、成绩和校园生活缓存也会删除。")) return;
  elements.disconnectHduHelpButton.disabled = true;
  try {
    await api("/api/v1/hduhelp/connection", { method: "DELETE" });
    renderHduHelpStatus({ configured: false, resources: [] });
    elements.viewHduHelpDataButton.textContent = "查看校园档案";
    elements.hduHelpDataSections.replaceChildren();
    elements.hduHelpPromptList.replaceChildren();
    showToast("HDUHelp 已断开，本地同步数据已删除");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    elements.disconnectHduHelpButton.disabled = false;
  }
}

async function loadScheduleSubscriptionStatus() {
  try {
    renderScheduleSubscriptionStatus(await api("/api/v1/schedule-subscriptions"));
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function saveScheduleSubscription(event) {
  event.preventDefault();
  const url = elements.scheduleSubscriptionUrl.value.trim();
  if (!url) return;
  const button = elements.scheduleSubscriptionForm.querySelector('button[type="submit"]');
  setButtonBusy(button, true, "正在连接…");
  try {
    const payload = await api("/api/v1/schedule-subscriptions", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    elements.scheduleSubscriptionForm.reset();
    renderScheduleSubscriptionStatus(payload.status);
    await loadSettingsContext(true, false);
    showToast(`课表订阅已连接，共同步 ${payload.imported_count} 条课程`);
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setButtonBusy(button, false, "");
  }
}

async function syncScheduleSubscription() {
  elements.syncSubscriptionButton.disabled = true;
  try {
    const payload = await api("/api/v1/schedule-subscriptions/sync", { method: "POST" });
    renderScheduleSubscriptionStatus(payload.status);
    await loadSettingsContext(true, false);
    showToast(`同步完成，已更新 ${payload.imported_count} 条课程`);
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    elements.syncSubscriptionButton.disabled = false;
  }
}

async function disconnectScheduleSubscription() {
  if (!globalThis.confirm("确定断开课表订阅吗？已导入的课程会保留。")) return;
  elements.disconnectSubscriptionButton.disabled = true;
  try {
    await api("/api/v1/schedule-subscriptions", { method: "DELETE" });
    renderScheduleSubscriptionStatus({ configured: false });
    showToast("课表订阅已断开，当前课程数据已保留");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    elements.disconnectSubscriptionButton.disabled = false;
  }
}

function correctionStatusLabel(status) {
  return { pending: "待审核", accepted: "已采纳", rejected: "未采纳" }[status] ?? status;
}

// Candidate credentials stay in this page's memory and never enter a map bridge or storage.
const campusPlaceSelection = {version: 0, ownerKey: null, packageKey: null, controller: null,
  candidates: [], selected: null, page: -1, hasMore: false, expiresAt: 0, query: "",
  busy: false, saving: false, frame: null};
let campusDataRequestVersion = 0;

function campusPlaceOwnerKey() {
  return JSON.stringify([state.user?.user_id, state.sessionId, state.user?.school,
    state.user?.campus, globalThis.location.origin, globalThis.location.pathname]);
}

function campusPlacePackageKey() {
  return JSON.stringify([state.campusData?.package?.package_id, state.campusData?.package?.version]);
}

function campusPlacePanelActive() {
  return !!state.user && !document.hidden && !elements.settingsView.hidden && state.settingsTab === "data";
}

function clearCampusPlacePreview() {
  const current = campusPlaceSelection;
  if (current.frame) clearManagedCampusMap(current.frame);
  current.frame = null;
  elements.campusPlacePreview.replaceChildren();
  current.selected = null;
  elements.campusPlaceConfirmButton.disabled = true;
}

function clearCampusPlaceCandidates() {
  const current = campusPlaceSelection;
  current.version++;
  current.controller?.abort();
  current.controller = null;
  current.candidates = [];
  current.page = -1;
  current.hasMore = false;
  current.expiresAt = 0;
  current.busy = false;
  current.saving = false;
  clearCampusPlacePreview();
  elements.campusPlaceCandidates.replaceChildren();
  elements.campusPlaceMoreButton.hidden = true;
  elements.campusPlaceSelectionStatus.textContent = "请选择地点后检索候选。";
}

function syncCampusPlaceSelection() {
  const current = campusPlaceSelection;
  const ownerKey = campusPlaceOwnerKey();
  const packageKey = campusPlacePackageKey();
  if (current.ownerKey !== null && current.ownerKey !== ownerKey) {
    clearCampusPlaceCandidates();
    campusDataRequestVersion++;
    state.campusData = null;
    elements.campusPlaceSelect.replaceChildren();
    elements.campusPlaceQuery.value = "";
    elements.campusPlaceSavedSelection.textContent = "";
  }
  if (current.packageKey !== null && current.packageKey !== packageKey) {
    clearCampusPlaceCandidates();
    campusDataRequestVersion++;
  }
  current.ownerKey = ownerKey;
  current.packageKey = campusPlacePackageKey();
  if (!campusPlacePanelActive() || !campusRouteMapAllowed()) {
    clearCampusPlaceCandidates();
    campusDataRequestVersion++;
  }
  updateCampusPlaceControls();
}

function campusPlacePointValid(point) {
  return point && typeof point.lat === "number" && typeof point.lng === "number" &&
    Number.isFinite(point.lat) && Number.isFinite(point.lng) && Math.abs(point.lat) <= 90 && Math.abs(point.lng) <= 180;
}

function updateCampusPlaceControls() {
  const current = campusPlaceSelection;
  const place = state.campusData?.places?.find(item => item.place_id === elements.campusPlaceSelect.value);
  const allowed = campusRouteMapAllowed() && !!place && campusPlacePanelActive();
  elements.campusPlaceSearchButton.disabled = !allowed || current.busy || current.saving;
  elements.campusPlaceMoreButton.hidden = !current.hasMore;
  elements.campusPlaceMoreButton.disabled = !allowed || current.busy || current.saving;
  elements.campusPlaceConfirmButton.disabled = !allowed || !current.selected || current.busy || current.saving;
  elements.campusPlaceReselectButton.hidden = !place?.selection;
  elements.campusPlaceReselectButton.disabled = !allowed || current.busy || current.saving;
  elements.campusPlaceSavedSelection.textContent = place?.selection
    ? `已确认：${place.selection.name} · ${place.selection.address || "地址未提供"}`
    : place?.location ? "此地点已有维护者配置的入口，可直接规划；也可检索并确认自己的入口。" : "尚未确认入口，请检索候选后选择并确认。";
  if (!campusRouteMapAllowed()) elements.campusPlaceSelectionStatus.textContent = "当前学校或校区暂不支持校园地点确认。";
}

function renderCampusPlaceSelection() {
  const selectedId = elements.campusPlaceSelect.value;
  syncCampusPlaceSelection();
  elements.campusPlaceSelect.replaceChildren();
  for (const place of state.campusData?.places ?? []) {
    const option = document.createElement("option");
    option.value = place.place_id;
    option.textContent = `${campusPlaceDisplayName(place)}${place.selection ? " · 已确认" : ""}`;
    elements.campusPlaceSelect.append(option);
  }
  if ([...elements.campusPlaceSelect.options].some(option => option.value === selectedId)) {
    elements.campusPlaceSelect.value = selectedId;
  }
  updateCampusPlaceControls();
}

function campusPlaceTicketCurrent(ticket) {
  return ticket.version === campusPlaceSelection.version && ticket.ownerKey === campusPlaceOwnerKey() &&
    ticket.packageKey === campusPlacePackageKey() && ticket.placeId === elements.campusPlaceSelect.value &&
    ticket.query === elements.campusPlaceQuery.value.trim() && campusPlacePanelActive() && campusRouteMapAllowed();
}

function campusPlaceFailureMessage(error, saving = false) {
  // Never display provider URLs, credentials, or arbitrary upstream error text in this panel.
  if (error.status === 401) return "登录已失效，请重新登录后检索候选。";
  if (["候选已过期，请重新检索并确认地点。", "候选已失效，请重新检索并确认地点。"].includes(error.message)) return error.message;
  if (error.status === 503) return "校园地点服务暂不可用，请联系维护者完善配置后重试。";
  return saving ? "入口确认未完成，请重新检索候选后重试。" : "候选检索未完成，请检查网络后重新检索。";
}

function renderCampusPlaceCandidates() {
  const current = campusPlaceSelection;
  elements.campusPlaceCandidates.replaceChildren();
  for (const candidate of current.candidates) {
    const card = document.createElement("article");
    const name = document.createElement("b");
    const address = document.createElement("p");
    const preview = document.createElement("button");
    name.textContent = candidate.name;
    address.textContent = candidate.address || "地址未提供，请结合地图确认入口。";
    preview.type = "button";
    preview.className = "line-button";
    preview.dataset.campusPlacePreview = "";
    preview.textContent = "在地图预览";
    preview.setAttribute("aria-pressed", String(current.selected === candidate));
    preview.disabled = current.busy || current.saving;
    preview.addEventListener("click", () => previewCampusPlace(candidate));
    card.append(name, address, preview);
    elements.campusPlaceCandidates.append(card);
  }
  updateCampusPlaceControls();
}

function previewCampusPlace(candidate) {
  syncCampusPlaceSelection();
  const current = campusPlaceSelection;
  if (!campusPlacePanelActive() || !current.candidates.includes(candidate) || current.busy || current.saving) return;
  if (Date.now() >= current.expiresAt) {
    clearCampusPlaceCandidates();
    elements.campusPlaceSelectionStatus.textContent = "候选已过期，请重新检索并确认地点。";
    return;
  }
  clearCampusPlacePreview();
  current.selected = candidate;
  const frame = createManagedCampusMap("校园候选入口地图预览");
  current.frame = frame;
  const version = current.version;
  const owner = currentCampusMapOwner();
  frame.addEventListener("load", () => {
    const active = () => current.frame === frame && current.version === version && currentCampusMapOwner() === owner &&
      campusPlacePanelActive() && campusRouteMapAllowed();
    if (!active()) return;
    // The shared renderer receives only public marker data, never the candidate or auth object.
    const origin = {place_id: elements.campusPlaceSelect.value, name: candidate.name,
      location: {lat: candidate.location.lat, lng: candidate.location.lng}};
    setManagedCampusMapState(frame, active, {active: true, route: null, origin, destination: null});
  });
  elements.campusPlacePreview.append(frame);
  elements.campusPlaceSelectionStatus.textContent = `正在预览：${candidate.name} · ${candidate.address || "地址未提供"}。请核对地图后点击“确认此地点”。`;
  renderCampusPlaceCandidates();
}

async function searchCampusPlaceCandidates(more = false) {
  syncCampusPlaceSelection();
  const current = campusPlaceSelection;
  if (!campusPlacePanelActive() || !campusRouteMapAllowed() || !state.campusData || current.busy || current.saving) return;
  const placeId = elements.campusPlaceSelect.value;
  if (!state.campusData.places.some(place => place.place_id === placeId)) return;
  const page = more ? current.page + 1 : 0;
  if (page > 4 || (more && !current.hasMore)) return;
  const previous = more ? [...current.candidates] : [];
  const previousExpiry = current.expiresAt;
  const query = elements.campusPlaceQuery.value.trim();
  clearCampusPlaceCandidates();
  current.candidates = previous;
  current.query = query;
  current.busy = true;
  current.controller = new AbortController();
  const ticket = {version: current.version, ownerKey: campusPlaceOwnerKey(), packageKey: campusPlacePackageKey(), placeId, query};
  const params = new URLSearchParams({page: String(page)});
  if (query) params.set("query", query);
  renderCampusPlaceCandidates();
  elements.campusPlaceSelectionStatus.textContent = "正在检索当前校区的候选入口…";
  try {
    const result = await api(`/api/v1/campus-data/places/${encodeURIComponent(placeId)}/candidates?${params}`, {
      signal: current.controller.signal, cache: "no-store",
    });
    if (!campusPlaceTicketCurrent(ticket)) return;
    if (result.place_id !== placeId || result.page !== page || !Array.isArray(result.candidates) ||
      !Number.isFinite(Date.parse(result.expires_at))) throw new Error("invalid-candidates");
    const candidates = result.candidates.filter(candidate => typeof candidate.name === "string" &&
      typeof candidate.selection_token === "string" && !!candidate.selection_token && campusPlacePointValid(candidate.location));
    current.candidates = [...previous, ...candidates];
    current.page = page;
    current.hasMore = result.has_more === true && page < 4;
    current.expiresAt = previous.length ? Math.min(previousExpiry, Date.parse(result.expires_at)) : Date.parse(result.expires_at);
    current.busy = false;
    renderCampusPlaceCandidates();
    elements.campusPlaceSelectionStatus.textContent = candidates.length
      ? `已展示 ${current.candidates.length} 个候选，请逐一预览后确认。${current.hasMore ? "可加载更多候选。" : ""}${result.truncated ? "检索已达上限，可缩小检索词重新查询。" : ""}`
      : `本页没有合法校园候选。${current.hasMore ? "可加载更多候选，或修改检索词。" : "请修改检索词后重新检索。"}`;
  } catch (error) {
    if (!campusPlaceTicketCurrent(ticket)) return;
    clearCampusPlaceCandidates();
    elements.campusPlaceSelectionStatus.textContent = campusPlaceFailureMessage(error);
    updateCampusPlaceControls();
  }
}

async function confirmCampusPlaceSelection() {
  syncCampusPlaceSelection();
  const current = campusPlaceSelection;
  const candidate = current.selected;
  if (!candidate || current.busy || current.saving || !campusPlacePanelActive()) return;
  if (Date.now() >= current.expiresAt) {
    clearCampusPlaceCandidates();
    elements.campusPlaceSelectionStatus.textContent = "候选已过期，请重新检索并确认地点。";
    updateCampusPlaceControls();
    return;
  }
  const ticket = {version: current.version, ownerKey: campusPlaceOwnerKey(), packageKey: campusPlacePackageKey(),
    placeId: elements.campusPlaceSelect.value, query: elements.campusPlaceQuery.value.trim()};
  current.saving = true;
  current.controller = new AbortController();
  renderCampusPlaceCandidates();
  elements.campusPlaceSelectionStatus.textContent = "正在保存当前账号的入口选择…";
  let saved = false;
  try {
    const result = await api(`/api/v1/campus-data/places/${encodeURIComponent(ticket.placeId)}/selection`, {
      method: "PUT", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({selection_token: candidate.selection_token}), signal: current.controller.signal, cache: "no-store",
    });
    if (!campusPlaceTicketCurrent(ticket)) return;
    if (result.place_id !== ticket.placeId || !campusPlacePointValid(result.location)) throw new Error("invalid-selection");
    saved = true;
    const snapshot = await api("/api/v1/campus-data", {signal: current.controller.signal, cache: "no-store"});
    if (!campusPlaceTicketCurrent(ticket)) return;
    clearCampusPlaceCandidates();
    clearCampusRouteMaps();
    renderCampusData(snapshot);
    elements.campusPlaceSelectionStatus.textContent = "入口已保存到当前账号，之后规划路线时会复用。需要更换时可重新选择。";
  } catch (error) {
    if (!campusPlaceTicketCurrent(ticket)) return;
    clearCampusPlaceCandidates();
    elements.campusPlaceSelectionStatus.textContent = saved
      ? "入口已保存，但资料刷新未完成。请重新打开学习数据确认最新入口。" : campusPlaceFailureMessage(error, true);
    updateCampusPlaceControls();
  }
}

document.addEventListener("visibilitychange", syncCampusPlaceSelection);
window.addEventListener("pagehide", () => { clearCampusPlaceCandidates(); campusDataRequestVersion++; });

function renderCampusData(payload) {
  syncCampusPlaceSelection();
  state.campusData = payload;
  const dataPackage = payload.package;
  elements.campusPackageName.textContent = `${dataPackage.school} · ${dataPackage.campus}`;
  elements.campusPackageVersion.textContent = `v${dataPackage.version}`;
  elements.campusPackageDescription.textContent = dataPackage.description;
  elements.campusPackagePlaceCount.textContent = dataPackage.place_count;
  elements.campusPackageNoticeCount.textContent = dataPackage.notice_count;
  elements.campusPackageCorrectionCount.textContent = payload.corrections.length;

  elements.campusNoticeList.replaceChildren();
  payload.notices.slice(0, 3).forEach((notice) => {
    const item = document.createElement("article");
    const meta = document.createElement("span");
    const title = document.createElement("b");
    const detail = document.createElement("p");
    meta.textContent = notice.category;
    title.textContent = notice.title;
    detail.textContent = notice.content;
    item.append(meta, title, detail);
    elements.campusNoticeList.append(item);
  });
  if (!payload.notices.length) {
    elements.campusNoticeList.append(contextListItem("暂无校园通知", "数据包当前没有有效通知"));
  }

  elements.campusCorrectionList.replaceChildren();
  payload.corrections.slice(0, 4).forEach((correction) => {
    const item = document.createElement("article");
    const copy = document.createElement("div");
    const title = document.createElement("b");
    const detail = document.createElement("span");
    const badge = document.createElement("i");
    title.textContent = `${correction.target_id} · ${correction.field}`;
    detail.textContent = correction.suggested_value;
    badge.textContent = correctionStatusLabel(correction.status);
    copy.append(title, detail);
    item.append(copy, badge);
    elements.campusCorrectionList.append(item);
  });
  renderCampusPlaceSelection();
}

async function loadCampusData() {
  const ownerKey = campusPlaceOwnerKey();
  const version = ++campusDataRequestVersion;
  try {
    const payload = await api("/api/v1/campus-data", {cache: "no-store"});
    if (version !== campusDataRequestVersion || ownerKey !== campusPlaceOwnerKey() || !campusPlacePanelActive()) return;
    renderCampusData(payload);
  } catch (error) {
    if (version !== campusDataRequestVersion || ownerKey !== campusPlaceOwnerKey() || !campusPlacePanelActive()) return;
    elements.campusPackageName.textContent = "校园数据包加载失败";
    showToast(error.message, "error");
  }
}

async function submitCampusCorrection(event) {
  event.preventDefault();
  const button = elements.campusCorrectionForm.querySelector('button[type="submit"]');
  setButtonBusy(button, true, "正在提交…");
  try {
    await api("/api/v1/campus-data/corrections", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        target_type: elements.correctionTargetType.value,
        target_id: elements.correctionTargetId.value.trim(),
        field: elements.correctionField.value.trim(),
        suggested_value: elements.correctionValue.value.trim(),
        reason: elements.correctionReason.value.trim(),
      }),
    });
    elements.campusCorrectionForm.reset();
    await loadCampusData();
    showToast("纠错建议已提交，审核前不会影响其他用户");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setButtonBusy(button, false, "");
  }
}

async function loadSettingsContext(force = false, loadSubscription = true) {
  if (!state.settingsContext || force) {
    try {
      state.settingsContext = await api("/api/v1/me/context");
    } catch (error) {
      showToast(error.message, "error");
      return;
    }
  }
  const courses = state.settingsContext.timetable ?? [];
  const places = state.settingsContext.campus_map?.places ?? [];
  elements.settingsCourseCount.textContent = courses.length;
  elements.settingsPlaceCount.textContent = places.length;
  elements.settingsSemesterCard.textContent = state.user.semester ?? "未设置";
  elements.settingsCourseList.replaceChildren();
  elements.settingsPlaceList.replaceChildren();
  courses.slice(0, 8).forEach((course) => {
    elements.settingsCourseList.append(contextListItem(
      course.title,
      `${course.date} · ${course.start_time}–${course.end_time} · ${course.location || "地点待定"}`,
    ));
  });
  places.slice(0, 10).forEach((place) => {
    elements.settingsPlaceList.append(contextListItem(
      place.name,
      `${place.category || "其他"}${place.zone ? ` · ${place.zone}` : ""}`,
    ));
  });
  if (!courses.length) elements.settingsCourseList.append(contextListItem("暂无课表", "请重新配置学习数据"));
  if (!places.length) elements.settingsPlaceList.append(contextListItem("暂无地点", "请重新配置校园地图"));
  const requests = [loadCampusData(), loadHduHelpStatus()];
  if (loadSubscription) requests.push(loadScheduleSubscriptionStatus());
  await Promise.all(requests);
}

function adminStatus(text, kind) {
  const badge = document.createElement("span");
  badge.className = `table-badge ${kind}`;
  badge.textContent = text;
  return badge;
}

async function loadAdminUsers() {
  elements.adminUserRows.innerHTML = '<tr><td colspan="6" class="table-loading">正在读取账户目录…</td></tr>';
  try {
    const users = await api("/api/v1/admin/users");
    elements.adminUserCount.textContent = users.length;
    elements.adminUserRows.replaceChildren();
    users.forEach((user) => {
      const row = document.createElement("tr");
      const identity = document.createElement("td");
      identity.append(contextListItem(user.display_name, user.email));
      const role = document.createElement("td");
      role.append(adminStatus(user.role === "admin" ? "管理员" : "用户", user.role));
      const campus = document.createElement("td");
      campus.textContent = [user.school, user.campus].filter(Boolean).join(" · ") || "未配置";
      const data = document.createElement("td");
      data.textContent = `${user.timetable_count} 课 / ${user.campus_place_count} 地点`;
      const credential = document.createElement("td");
      credential.append(adminStatus(user.api_key_configured ? "已配置" : "未配置", user.api_key_configured ? "ready" : "empty"));
      const created = document.createElement("td");
      created.textContent = new Date(user.created_at).toLocaleDateString("zh-CN");
      row.append(identity, role, campus, data, credential, created);
      elements.adminUserRows.append(row);
    });
  } catch (error) {
    elements.adminUserRows.innerHTML = '<tr><td colspan="6" class="table-loading">加载失败</td></tr>';
    showToast(error.message, "error");
  }
}

async function saveSettings(event) {
  event.preventDefault();
  const button = elements.settingsForm.querySelector("button[type='submit']");
  const payload = {
    display_name: elements.settingsDisplayName.value.trim(),
    school: elements.settingsSchool.value.trim() || null,
    campus: elements.settingsCampus.value.trim() || null,
    semester: elements.settingsSemester.value.trim() || null,
  };
  const newApiKey = elements.settingsApiKey.value.trim();
  if (newApiKey) payload.api_key = newApiKey;
  setButtonBusy(button, true, "正在加密保存…");
  try {
    state.user = await api("/api/v1/me/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    syncCampusPlaceSelection();
    syncCampusRouteMaps();
    fillSettingsProfile();
    showToast("账户配置已更新");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    setButtonBusy(button, false, "");
  }
}

async function editLearningData() {
  await loadSettingsContext(true);
  state.timetable = state.settingsContext?.timetable?.length
    ? { entries: structuredClone(state.settingsContext.timetable) }
    : null;
  state.campusMap = state.settingsContext?.campus_map?.places?.length
    ? structuredClone(state.settingsContext.campus_map)
    : null;
  if (state.timetable) renderTimetable();
  if (state.campusMap) renderCampusMap();
  showOnboarding();
}

async function checkHealth() {
  try {
    const payload = await api("/health");
    setServiceState(true, `服务在线 · ${payload.supported_models?.length ?? 0} 个模型`);
  } catch {
    setServiceState(false, "服务连接失败");
  }
}

async function initialize() {
  initializeWorkspace();
  // Deferred modules subscribe to the initial view before a cached login can open it.
  if (document.readyState !== "complete") {
    await new Promise(resolve => document.addEventListener("DOMContentLoaded", resolve, { once: true }));
  }
  checkHealth();
  const hduHelpResult = new URLSearchParams(globalThis.location.search).get("hduhelp");
  if (hduHelpResult) {
    globalThis.history.replaceState({}, "", globalThis.location.pathname);
    setTimeout(() => showToast(
      hduHelpResult === "connected" ? "HDUHelp 授权成功，可在学习数据中开始同步" : "HDUHelp 授权未完成，请重试",
      hduHelpResult === "connected" ? "info" : "error",
    ), 100);
  }
  try {
    state.user = await api("/api/v1/me", windowsClient() ? { signal: AbortSignal.timeout(7000) } : undefined);
    if (windowsClient()?.historyUseOwner) await windowsClient().historyUseOwner(state.user.user_id).catch(() => {});
    if (state.user.onboarding_complete) showApp();
    else showOnboarding();
  } catch (error) {
    if (windowsClient() && error.status === 401) await windowsClient().clear().catch(() => {});
    showOnly("auth");
    switchAuth("login");
    const desktop = windowsClient();
    if (desktop?.historyList) {
      const cached = await desktop.historyList().catch(() => null);
      $("#windowsOfflineEntry").hidden = !cached?.sessions?.length;
    }
  }
}

$$('[data-auth-tab]').forEach((button) => button.addEventListener("click", () => switchAuth(button.dataset.authTab)));
elements.loginForm.addEventListener("submit", (event) => { event.preventDefault(); submitAuth(elements.loginForm, "/api/v1/auth/login"); });
elements.registerForm.addEventListener("submit", (event) => { event.preventDefault(); submitAuth(elements.registerForm, "/api/v1/auth/register"); });
elements.setupLogoutButton.addEventListener("click", logout);
elements.logoutButton.addEventListener("click", logout);
elements.settingsLogoutButton.addEventListener("click", logout);
document.addEventListener("visibilitychange", syncCampusClock);
elements.userChip.addEventListener("click", () => openSettings());
elements.credentialCard.addEventListener("click", () => openSettings());
elements.settingsBackButton.addEventListener("click", showApp);
elements.historyButton.addEventListener("click", openHistory);
elements.agentHistoryButton.addEventListener("click", openHistory);
$("#windowsRecentRuns")?.addEventListener("click", openDesktopRuns);
$("#windowsOfflineEntry")?.addEventListener("click", showDesktopOfflineHistory);
elements.agentControlButton.addEventListener("click", () => elements.agentControlDialog.showModal());
elements.historyCloseButton.addEventListener("click", () => closeHistory());
elements.drawerScrim.addEventListener("click", () => closeHistory());
elements.historyDrawer.addEventListener("keydown", event => {
  if (event.key !== "Escape" || !window.CampusFlowWorkspace) return;
  event.preventDefault();
  const menu = closeHistoryActions();
  if (menu) menu.focus();
  else closeHistory();
});
elements.historySearch.addEventListener("input", () => {
  clearTimeout(elements.historySearch.searchTimer);
  elements.historySearch.searchTimer = setTimeout(() => loadHistory(elements.historySearch.value.trim()), 180);
});
elements.chatRenameButton?.addEventListener("click", () => {
  openSessionRename(state.sessions.find(item => item.session_id === state.sessionId));
});
elements.sessionRenameForm?.addEventListener("submit", submitSessionRename);
elements.sessionRenameCancel?.addEventListener("click", () => elements.sessionRenameDialog.close());
elements.sessionRenameDialog?.addEventListener("close", () => {
  if (!elements.sessionRenameDialog.open) sessionRenameTarget = null;
});
elements.sessionRenameDialog?.addEventListener("cancel", event => {
  if (elements.sessionRenameForm.getAttribute("aria-busy") === "true") event.preventDefault();
});
elements.settingsForm.addEventListener("submit", saveSettings);
elements.baiduMapSettingsForm.addEventListener("submit", event => {
  event.preventDefault();
  const browserAk = elements.baiduBrowserAk.value.trim();
  const serverAk = elements.baiduServerAk.value.trim();
  const payload = {};
  if (browserAk) payload.browser_ak = browserAk;
  if (serverAk) payload.server_ak = serverAk;
  void updateBaiduMapSettings(payload);
});
elements.clearBaiduBrowserAk.addEventListener("click", () => {
  if (baiduMapSettingsView?.sources?.browser === "account") void updateBaiduMapSettings({browser_ak: null});
});
elements.clearBaiduServerAk.addEventListener("click", () => {
  if (baiduMapSettingsView?.sources?.server === "account") void updateBaiduMapSettings({server_ak: null});
});
elements.hduHelpPatForm.addEventListener("submit", connectHduHelpPat);
elements.connectHduHelpButton.addEventListener("click", connectHduHelp);
elements.viewHduHelpDataButton.addEventListener("click", loadHduHelpData);
elements.syncHduHelpButton.addEventListener("click", syncHduHelp);
elements.disconnectHduHelpButton.addEventListener("click", disconnectHduHelp);
elements.setupSubscriptionForm.addEventListener("submit", previewScheduleSubscription);
elements.scheduleSubscriptionForm.addEventListener("submit", saveScheduleSubscription);
elements.syncSubscriptionButton.addEventListener("click", syncScheduleSubscription);
elements.disconnectSubscriptionButton.addEventListener("click", disconnectScheduleSubscription);
elements.campusCorrectionForm.addEventListener("submit", submitCampusCorrection);
elements.campusPlaceSearchForm.addEventListener("submit", event => {event.preventDefault(); void searchCampusPlaceCandidates();});
elements.campusPlaceMoreButton.addEventListener("click", () => {void searchCampusPlaceCandidates(true);});
elements.campusPlaceReselectButton.addEventListener("click", () => {void searchCampusPlaceCandidates();});
elements.campusPlaceConfirmButton.addEventListener("click", () => {void confirmCampusPlaceSelection();});
elements.campusPlaceSelect.addEventListener("change", () => {
  clearCampusPlaceCandidates();
  elements.campusPlaceQuery.value = "";
  updateCampusPlaceControls();
});
elements.campusPlaceQuery.addEventListener("input", () => {clearCampusPlaceCandidates(); updateCampusPlaceControls();});
elements.quickTaskForm.addEventListener("submit", createQuickTask);
elements.skillSearch.addEventListener("input", () => {
  clearTimeout(elements.skillSearch.searchTimer);
  elements.skillSearch.searchTimer = setTimeout(renderSkillLibrary, 120);
});
elements.skillCategory.addEventListener("change", () => {
  renderSkillLibrary();
  if (window.CampusFlowWorkspace) {
    playWindowsMotion(elements.skillGrid, "skills-category-filter", [{ opacity: 0.8 }, { opacity: 1 }], 140);
  }
});
elements.skillDrawerClose.addEventListener("click", closeSkillDrawer);
elements.skillScrim.addEventListener("click", closeSkillDrawer);
elements.skillInstallButton.addEventListener("click", installSelectedSkill);
elements.skillToggleButton.addEventListener("click", toggleSelectedSkill);
elements.skillUpgradeButton.addEventListener("click", upgradeSelectedSkill);
elements.skillUninstallButton.addEventListener("click", uninstallSelectedSkill);
$$('[data-task-filter]').forEach((button) => button.addEventListener("click", () => {
  const changed = state.taskFilter !== button.dataset.taskFilter;
  state.taskFilter = button.dataset.taskFilter;
  $$('[data-task-filter]').forEach((item) => item.classList.toggle("active", item === button));
  renderPlanningTasks();
  if (changed && windowsPlanVisible()) {
    playWindowsMotion(elements.planList, "plan-filter", [{ opacity: 0.72 }, { opacity: 1 }], 140);
  }
}));
elements.editOnboardingButton.addEventListener("click", editLearningData);
$$('[data-settings-tab]').forEach((button) => button.addEventListener("click", () => switchSettingsTab(button.dataset.settingsTab)));
elements.setupBackButton.addEventListener("click", () => { if (state.setupStep > 1) { state.setupStep -= 1; renderSetupStep(); } });
elements.setupNextButton.addEventListener("click", advanceSetup);
$("#windowsOfficialCampus")?.addEventListener("click", loadWindowsOfficialCampus);
$("#windowsSetupCourse")?.addEventListener("submit", addWindowsSetupCourse);
elements.timetableFile.addEventListener("change", () => handleImageFile(elements.timetableFile.files[0], "timetable"));
elements.mapFile.addEventListener("change", () => handleImageFile(elements.mapFile.files[0], "map"));
elements.parseTimetableButton.addEventListener("click", () => parseImage("timetable"));
elements.parseMapButton.addEventListener("click", () => parseImage("map"));
elements.composer.addEventListener("submit", (event) => { event.preventDefault(); sendMessage(elements.messageInput.value.trim()); });
elements.messageInput.addEventListener("input", resizeComposer);
elements.messageInput.addEventListener("keydown", (event) => {
  if (!event.isComposing && event.key === "Enter" && !event.shiftKey) { event.preventDefault(); elements.composer.requestSubmit(); }
});
$$('input[name="model"]').forEach((radio) => radio.addEventListener("change", () => {
  elements.modelBadge.textContent = modelLabel();
  showToast(`已切换至 ${modelLabel()}`);
}));
$$('[data-prompt]:not([data-open-agent])').forEach((button) => button.addEventListener("click", () => {
  if (elements.agentControlDialog.open) elements.agentControlDialog.close();
  fillComposerPrompt(button.dataset.prompt);
}));
elements.messages.addEventListener("click", (event) => {
  const starter = event.target.closest("[data-starter]");
  if (!starter) return;
  fillComposerPrompt(starter.dataset.starter);
});
$$('[data-route-origin][data-route-destination]').forEach((button) => button.addEventListener("click", () => {
  if (elements.agentControlDialog.open) elements.agentControlDialog.close();
  sendMessage(`从${button.dataset.routeOrigin}到${button.dataset.routeDestination}怎么走？请生成地图路线图。`);
}));
elements.newSessionButton.addEventListener("click", resetSession);
$$('[data-app-tab]').forEach((button) => button.addEventListener("click", () => switchAppTab(button.dataset.appTab)));
$$('[data-app-action="settings"]').forEach((button) => button.addEventListener("click", () => openSettings()));
$$('[data-open-agent]').forEach((button) => button.addEventListener("click", () => openAgentWithPrompt(button.dataset.prompt)));

initialize();
