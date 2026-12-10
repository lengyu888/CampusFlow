import SwiftUI

/// 对应鸿蒙端 AgentPage.ets：模型选择、多轮会话（agent-runs 轮询）、工具进度、计划提案确认与历史会话。
struct AssistantView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p

    @State private var vm = AssistantViewModel()
    @State private var historyOpen = false
    @State private var profileOpen = false
    @FocusState private var inputFocused: Bool

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                ScrollViewReader { proxy in
                    ScrollView {
                        LazyVStack(alignment: .leading, spacing: 14) {
                            if vm.messages.isEmpty && vm.run == nil {
                                AssistantEmptyState(modelReady: vm.modelReady, onPick: send)
                                if !vm.modelReady && !vm.models.isEmpty {
                                    KeySetupCard { profileOpen = true }
                                } else if !vm.planningSkillEnabled {
                                    Banner(kind: .info, text: "还没有启用可管理计划的 Skill：助手现在只能回答问题，不能生成待办或计划提案。可在「校园 → 能力管理」安装「课表规划师」。",
                                           actionTitle: "去启用") { model.tab = .campus }
                                }
                            }
                            ForEach(vm.messages) { message in
                                MessageBubble(message: message, vm: vm)
                                    .id(message.id)
                            }
                            if let run = vm.run, !run.isTerminal {
                                RunProgressView(run: run) { Task { await vm.cancel(model: model) } }
                                    .id("run")
                            }
                            if !vm.error.isEmpty {
                                Banner(kind: .error, text: vm.error, actionTitle: vm.needsKey ? "去设置" : nil) {
                                    profileOpen = true
                                }
                            }
                            Color.clear.frame(height: 1).id("bottom")
                        }
                        .padding(.horizontal, p.pageInset).padding(.vertical, 12)
                    }
                    .scrollDismissesKeyboard(.interactively)
                    .onChange(of: vm.scrollToken) { _, _ in
                        withAnimation(model.animation) { proxy.scrollTo("bottom", anchor: .bottom) }
                    }
                }
                composer
            }
            .background(p.canvas.ignoresSafeArea())
            .navigationTitle(vm.sessionTitle)
            .navigationBarTitleDisplayMode(.inline)
            .toolbarBackground(p.canvas, for: .navigationBar)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button { historyOpen = true } label: { Image(systemName: "clock.arrow.circlepath") }
                        .accessibilityLabel("历史会话")
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button { vm.newSession() } label: { Image(systemName: "square.and.pencil") }
                        .disabled(vm.busy).accessibilityLabel("新对话")
                }
            }
            .sheet(isPresented: $historyOpen) {
                SessionHistorySheet { id in Task { await vm.open(sessionId: id, model: model) } }
            }
            .sheet(isPresented: $profileOpen, onDismiss: { Task { await vm.loadModels(model: model) } }) { ProfileView() }
            .task { await vm.bootstrap(model: model) }
            .task(id: model.tab) { if model.tab == .assistant { await vm.loadSkills(model: model) } }
            .onAppear { consumePendingPrompt() }
            .onChange(of: model.pendingPrompt) { _, _ in consumePendingPrompt() }
        }
    }

    private var modelMenu: some View {
        Menu {
            ForEach(vm.models) { entry in
                Button {
                    vm.selectedModel = entry.id
                } label: {
                    if entry.id == vm.selectedModel { Label(entry.label, systemImage: "checkmark") } else { Text(entry.label) }
                }
                .disabled(!entry.available)
            }
        } label: {
            HStack(spacing: 5) {
                Circle().fill(vm.modelReady ? p.success : p.warning).frame(width: 7, height: 7)
                Text(vm.selectedLabel).font(.caption.weight(.medium)).foregroundStyle(p.ink)
                Image(systemName: "chevron.up.chevron.down").font(.system(size: 9, weight: .bold)).foregroundStyle(p.secondary)
            }
            .padding(.horizontal, 10).frame(minHeight: 28)
            .background(p.surface, in: Capsule())
            .overlay(Capsule().stroke(p.line, lineWidth: 1))
        }
        .accessibilityLabel("切换模型，当前 \(vm.selectedLabel)")
    }

    private var composer: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 8) {
                modelMenu
                if !vm.modelReady && !vm.models.isEmpty {
                    Text(vm.models.first { $0.id == vm.selectedModel }?.unavailableReason ?? "模型暂不可用")
                        .font(.caption).foregroundStyle(p.warning).lineLimit(1)
                }
            }
            HStack(alignment: .bottom, spacing: 10) {
                TextField("问问行简，或让它安排计划…", text: $vm.input, axis: .vertical)
                    .focused($inputFocused)
                    .lineLimit(1...5)
                    .padding(.horizontal, 14).padding(.vertical, 11)
                    .background(p.surface, in: RoundedRectangle(cornerRadius: 22, style: .continuous))
                    .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).stroke(p.line, lineWidth: 1))
                Button {
                    if vm.busy { Task { await vm.cancel(model: model) } } else { send(vm.input) }
                } label: {
                    Image(systemName: vm.busy ? "stop.fill" : "arrow.up")
                        .font(.system(size: 17, weight: .bold)).foregroundStyle(p.onAccent)
                        .frame(width: 42, height: 42)
                        .background(canSend || vm.busy ? p.accent : p.outline.opacity(0.4), in: Circle())
                }
                .disabled(!canSend && !vm.busy)
                .accessibilityLabel(vm.busy ? "停止生成" : "发送")
            }
        }
        .padding(.horizontal, p.pageInset).padding(.top, 8).padding(.bottom, 8)
        .background(p.canvas.opacity(0.96))
    }

    private var canSend: Bool { !vm.busy && !vm.input.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }

    private func send(_ text: String) {
        let message = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !message.isEmpty, !vm.busy else { return }
        vm.input = ""
        inputFocused = false
        Task { await vm.send(message, model: model) }
    }

    private func consumePendingPrompt() {
        guard let prompt = model.pendingPrompt else { return }
        model.pendingPrompt = nil
        vm.input = prompt
        inputFocused = true
    }
}

// MARK: - ViewModel

struct ChatMessage: Identifiable, Hashable {
    var id = UUID()
    var role: String
    var content: String
    var tools: [ToolDisplaySummary] = []
    var actions: [PendingAction] = []
}

@MainActor
@Observable
final class AssistantViewModel {
    var messages: [ChatMessage] = []
    var input = ""
    var run: RunSnapshot?
    var busy = false
    var error = ""
    var needsKey = false
    var models: [ModelEntry] = []
    var selectedModel = UserDefaults.standard.string(forKey: "selectedModel") ?? "deepseek-v4-pro" {
        didSet { UserDefaults.standard.set(selectedModel, forKey: "selectedModel") }
    }
    /// 是否启用了可写入计划的官方 Skill；未启用时助手只能回答，不能生成提案。
    var planningSkillEnabled = true
    var sessionId = AssistantViewModel.makeSessionId()
    var sessionTitle = "新对话"
    var isNewSession = true
    var scrollToken = 0
    var actionBusy: Set<String> = []
    private var bootstrapped = false

    static func makeSessionId() -> String { "ios-" + UUID().uuidString.lowercased() }

    var modelReady: Bool { models.first { $0.id == selectedModel }?.available ?? false }
    var selectedLabel: String { models.first { $0.id == selectedModel }?.label ?? selectedModel }

    func bootstrap(model: AppModel) async {
        await loadModels(model: model)
        guard !bootstrapped else { return }
        bootstrapped = true
    }

    func loadModels(model: AppModel) async {
        if let catalog = try? await model.api.models() {
            models = catalog.models
            if !models.contains(where: { $0.id == selectedModel && $0.available }) {
                selectedModel = models.first { $0.id == catalog.defaultModel && $0.available }?.id ?? catalog.defaultModel
            }
        }
    }

    func loadSkills(model: AppModel) async {
        if let skills = try? await model.api.skills() {
            planningSkillEnabled = skills.contains { $0.installed && $0.enabled && $0.permissions.contains { $0.access == "write" } }
        }
    }

    func newSession() {
        messages = []; run = nil; error = ""; needsKey = false
        sessionId = Self.makeSessionId(); sessionTitle = "新对话"; isNewSession = true
    }

    func open(sessionId id: String, model: AppModel) async {
        do {
            let context = try await model.api.sessionContext(id)
            sessionId = id
            sessionTitle = context.summary.title
            isNewSession = false
            selectedModel = context.summary.modelName
            messages = context.messages.map { ChatMessage(role: $0.role, content: $0.content, tools: $0.tools ?? []) }
            error = ""
            run = nil
            if let active = context.activeRun, !active.isTerminal { run = active; await poll(active.runId, model: model) }
            scrollToken += 1
        } catch { self.error = model.handle(error) }
    }

    func send(_ text: String, model: AppModel) async {
        error = ""; needsKey = false
        messages.append(ChatMessage(role: "user", content: text))
        if isNewSession { sessionTitle = String(text.prefix(18)) }
        scrollToken += 1
        busy = true
        defer { busy = false; scrollToken += 1 }
        do {
            let snapshot = try await model.api.startRun(runId: UUID().uuidString.lowercased(), sessionId: sessionId,
                                                        model: selectedModel, message: text, newSession: isNewSession)
            isNewSession = false
            run = snapshot
            await poll(snapshot.runId, model: model)
        } catch let e as APIError {
            needsKey = e.needsModelKey
            error = e.needsModelKey ? "还没有配置 DeepSeek API Key。点右上角头像 → 个人设置中填写后即可对话。" : model.handle(e)
            await loadModels(model: model)
        } catch { self.error = model.handle(error) }
    }

    private func poll(_ runId: String, model: AppModel) async {
        var failures = 0
        while !Task.isCancelled {
            try? await Task.sleep(for: .milliseconds(700))
            do {
                let snapshot = try await model.api.run(runId)
                failures = 0
                let grew = snapshot.partialAnswer.count != (run?.partialAnswer.count ?? 0)
                run = snapshot
                if grew { scrollToken += 1 }
                if snapshot.isTerminal { finish(snapshot, model: model); return }
            } catch {
                failures += 1
                if failures >= 5 { self.error = "与服务的连接中断，可稍后在历史会话中查看结果。"; run = nil; return }
            }
        }
    }

    private func finish(_ snapshot: RunSnapshot, model: AppModel) {
        defer { run = nil }
        if let result = snapshot.result {
            let tools = result.toolTraces.compactMap(\.display)
            messages.append(ChatMessage(role: "assistant", content: result.message, tools: tools, actions: result.pendingActions))
            if !result.pendingActions.isEmpty || result.toolTraces.contains(where: { $0.toolName.contains("task") || $0.toolName.contains("plan") }) {
                model.planningRevision += 1
            }
        } else if snapshot.status == "cancelled" {
            if !snapshot.partialAnswer.isEmpty { messages.append(ChatMessage(role: "assistant", content: snapshot.partialAnswer + "\n\n*（已停止生成）*")) }
        } else {
            error = snapshot.errorMessage ?? "这次运行未能完成（\(snapshot.status)），请稍后重试。"
            if !snapshot.partialAnswer.isEmpty { messages.append(ChatMessage(role: "assistant", content: snapshot.partialAnswer)) }
        }
    }

    func cancel(model: AppModel) async {
        guard let id = run?.runId else { return }
        _ = try? await model.api.cancelRun(id)
    }

    func decide(_ action: PendingAction, confirm: Bool, in messageId: UUID, model: AppModel) async {
        actionBusy.insert(action.proposalId)
        defer { actionBusy.remove(action.proposalId) }
        do {
            let response = confirm ? try await model.api.confirmAction(action) : try await model.api.cancelAction(action.proposalId)
            if let mi = messages.firstIndex(where: { $0.id == messageId }),
               let ai = messages[mi].actions.firstIndex(where: { $0.proposalId == action.proposalId }) {
                messages[mi].actions[ai] = response.action
            }
            if confirm { model.planningRevision += 1 }
        } catch { self.error = model.handle(error) }
    }
}

// MARK: - 子视图

/// 欢迎页的示例问题随时段变化：白天关心今天的空档，晚上转向复盘今天、准备明天。
enum AssistantPrompts {
    static func suggestions(at date: Date) -> [(String, String)] {
        if CFDate.isEvening(date) {
            return [
                ("moon.stars", "明天有哪些课？帮我安排今晚的复习"),
                ("checklist", "今天还有哪些待办没完成？帮我挪到明天"),
                ("target", "帮我制定这周的高数复习计划"),
                ("mappin.and.ellipse", "明早第一节课在哪？从宿舍过去多久")
            ]
        }
        return [
            ("calendar.badge.clock", "今天还有哪些课？帮我看看空档"),
            ("target", "帮我制定这周的高数复习计划"),
            ("mappin.and.ellipse", "图书馆几点开门？从宿舍过去多久"),
            ("checklist", "把“周五前交实验报告”加到待办")
        ]
    }
}

struct AssistantEmptyState: View {
    @Environment(\.palette) private var p
    var modelReady: Bool
    var onPick: (String) -> Void

    private var prompts: [(String, String)] { AssistantPrompts.suggestions(at: Date()) }

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            VStack(alignment: .leading, spacing: 10) {
                BrandMark(size: 48)
                Text("有什么要安排的？").font(.system(size: 26, weight: .bold)).foregroundStyle(p.ink)
                Text("行简会结合你确认过的课表、待办和校园资料作答；创建或修改计划前，都会先给出提案等你确认。")
                    .font(.subheadline).foregroundStyle(p.secondary)
            }
            .padding(.top, 24)
            VStack(spacing: 10) {
                ForEach(prompts, id: \.1) { item in
                    Button { onPick(item.1) } label: {
                        HStack(spacing: 12) {
                            IconBadge(symbol: item.0, size: 30)
                            Text(item.1).font(.subheadline).foregroundStyle(p.ink).multilineTextAlignment(.leading)
                            Spacer()
                            Image(systemName: "arrow.up.left").font(.caption).foregroundStyle(p.outline)
                        }
                        .padding(12)
                        .background(p.surface, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                    }
                    .buttonStyle(.plain)
                    .disabled(!modelReady)
                    .opacity(modelReady ? 1 : 0.6)
                }
            }
        }
    }
}

struct KeySetupCard: View {
    @Environment(\.palette) private var p
    var action: () -> Void
    var body: some View {
        HStack(spacing: 12) {
            IconBadge(symbol: "key.fill", tint: p.warning, size: 38)
            VStack(alignment: .leading, spacing: 3) {
                Text("先配置 DeepSeek API Key").font(.subheadline.weight(.semibold)).foregroundStyle(p.ink)
                Text("Key 由后端加密保存；没有 Key 仍可使用课表、待办与回看。").font(.caption).foregroundStyle(p.secondary)
            }
            Spacer(minLength: 4)
            Button("去填写", action: action).buttonStyle(SoftButtonStyle(tint: p.warning))
        }
        .padding(14)
        .background(p.warningSoft, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }
}

struct MessageBubble: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    var message: ChatMessage
    var vm: AssistantViewModel

    var body: some View {
        if message.role == "user" {
            HStack {
                Spacer(minLength: 48)
                Text(message.content).font(.body).foregroundStyle(p.onAccent)
                    .padding(.horizontal, 14).padding(.vertical, 10)
                    .background(p.accent, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
                    .textSelection(.enabled)
            }
        } else {
            VStack(alignment: .leading, spacing: 10) {
                if !message.tools.isEmpty { ToolSummaryList(tools: message.tools) }
                MarkdownText(source: message.content)
                    .padding(14)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(p.surface, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
                ForEach(message.actions) { action in
                    ProposalCard(action: action, busy: vm.actionBusy.contains(action.proposalId)) { confirm in
                        Task { await vm.decide(action, confirm: confirm, in: message.id, model: model) }
                    }
                }
            }
        }
    }
}

struct ToolSummaryList: View {
    @Environment(\.palette) private var p
    var tools: [ToolDisplaySummary]
    @State private var expanded = false
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Button { withAnimation { expanded.toggle() } } label: {
                HStack(spacing: 6) {
                    Image(systemName: "wrench.and.screwdriver").font(.caption)
                    Text("查阅了 \(tools.count) 项资料").font(.caption.weight(.medium))
                    Image(systemName: expanded ? "chevron.up" : "chevron.down").font(.system(size: 9, weight: .bold))
                }
                .foregroundStyle(p.secondary)
            }
            if expanded {
                ForEach(tools, id: \.self) { tool in
                    HStack(alignment: .top, spacing: 6) {
                        Image(systemName: tool.state == "success" ? "checkmark.circle.fill" : tool.state == "error" ? "xmark.circle.fill" : "circle.dashed")
                            .font(.caption).foregroundStyle(tool.state == "success" ? p.success : tool.state == "error" ? p.danger : p.outline)
                        VStack(alignment: .leading, spacing: 1) {
                            Text(tool.label).font(.caption.weight(.semibold)).foregroundStyle(p.ink)
                            Text(tool.summary).font(.caption).foregroundStyle(p.secondary).lineLimit(3)
                        }
                    }
                }
            }
        }
        .padding(.horizontal, 4)
    }
}

struct RunProgressView: View {
    @Environment(\.palette) private var p
    var run: RunSnapshot
    var onCancel: () -> Void

    private var phaseText: String {
        switch run.phase {
        case "refreshing": "正在同步校园资料…"
        case "reading": "正在读取课表与待办…"
        case "planning": "正在规划…"
        case "proposal": "正在整理计划提案…"
        default: run.status == "queued" ? "排队中…" : "正在思考…"
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                ProgressView().controlSize(.small)
                Text(phaseText).font(.subheadline.weight(.medium)).foregroundStyle(p.secondary)
                Spacer()
                Button("停止", action: onCancel).font(.caption.weight(.semibold)).foregroundStyle(p.danger)
            }
            ForEach(run.toolProgress, id: \.callId) { tool in
                HStack(spacing: 6) {
                    Image(systemName: tool.state == "running" ? "circle.dotted" : tool.state == "success" ? "checkmark.circle.fill" : "xmark.circle.fill")
                        .foregroundStyle(tool.state == "success" ? p.success : tool.state == "error" ? p.danger : p.accent)
                        .symbolEffect(.pulse, isActive: tool.state == "running")
                    Text(tool.label).font(.caption).foregroundStyle(p.ink)
                    if !tool.summary.isEmpty { Text(tool.summary).font(.caption).foregroundStyle(p.secondary).lineLimit(1) }
                }
            }
            if !run.partialAnswer.isEmpty {
                MarkdownText(source: run.partialAnswer)
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(p.surface, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
    }
}

/// 计划提案卡：对应 PlanningActionPanel，确认前展示时间、冲突与课程重叠。
struct ProposalCard: View {
    @Environment(\.palette) private var p
    var action: PendingAction
    var busy: Bool
    var onDecide: (Bool) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                IconBadge(symbol: action.kind == "plan" ? "target" : "checklist", tint: action.action == "delete" ? p.danger : p.accent, size: 28)
                Text("提案 · \(action.verb)").font(.caption.weight(.semibold)).foregroundStyle(p.secondary)
                Spacer()
                statusPill
            }
            Text(action.title).font(.headline).foregroundStyle(p.ink)
            if let start = CFDate.parse(action.startAt) {
                Label(CFDate.relative(start) + (CFDate.parse(action.endAt).map { "–" + CFDate.time($0) } ?? ""), systemImage: "clock")
                    .font(.subheadline).foregroundStyle(p.secondary)
            }
            if let reason = action.reason, !reason.isEmpty { Text(reason).font(.subheadline).foregroundStyle(p.secondary) }
            let notes = action.conflicts + (action.warnings ?? []) +
                (action.courseReviews ?? []).flatMap { $0.overlaps.map { "与课程「\($0.course.title)」时间重叠" } }
            ForEach(notes, id: \.self) { note in
                Label(note, systemImage: "exclamationmark.triangle.fill").font(.caption).foregroundStyle(p.warning)
            }
            if action.status == "pending" {
                HStack(spacing: 10) {
                    Button("取消") { onDecide(false) }.buttonStyle(SoftButtonStyle(tint: p.secondary))
                    Button { onDecide(true) } label: {
                        HStack { if busy { ProgressView().tint(p.onAccent) }; Text("确认\(action.verb)") }
                    }
                    .buttonStyle(PrimaryButtonStyle(tint: action.action == "delete" ? p.danger : nil))
                }
                .disabled(busy)
            }
        }
        .padding(14)
        .background(p.surface, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 18, style: .continuous).stroke(p.accent.opacity(action.status == "pending" ? 0.35 : 0), lineWidth: 1.5))
    }

    @ViewBuilder private var statusPill: some View {
        switch action.status {
        case "confirmed": Pill(text: "已确认", tint: p.success)
        case "cancelled": Pill(text: "已取消", tint: p.outline)
        default: Pill(text: "待确认", tint: p.accent)
        }
    }
}

/// 历史会话搜索规则，与鸿蒙端 HistoryFilter.ets 一致：不区分大小写，多个词需同时出现在标题或最后一条消息里，最长 40 字。
enum HistoryFilter {
    static let maxQuery = 40

    static func terms(_ query: String) -> [String] {
        String(query.trimmingCharacters(in: .whitespacesAndNewlines).prefix(maxQuery))
            .lowercased().split(whereSeparator: \.isWhitespace).map(String.init)
    }

    static func matches(_ session: SessionSummary, terms: [String]) -> Bool {
        guard !terms.isEmpty else { return true }
        let haystack = (session.title + "\n" + session.lastMessage).lowercased()
        return terms.allSatisfy { haystack.contains($0) }
    }
}

struct SessionHistorySheet: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p
    var onOpen: (String) -> Void

    @State private var sessions: [SessionSummary] = []
    @State private var query = ""
    @State private var loading = true
    @State private var error = ""
    @State private var renaming: SessionSummary?
    @State private var newTitle = ""
    @State private var starringId: String?
    @State private var pendingDelete: SessionSummary?
    @State private var toast = ""

    private var filtered: [SessionSummary] {
        let terms = HistoryFilter.terms(query)
        return sessions.filter { HistoryFilter.matches($0, terms: terms) }
    }
    private var starred: [SessionSummary] { filtered.filter(\.isStarred) }
    private var others: [SessionSummary] { filtered.filter { !$0.isStarred } }
    private var searching: Bool { !HistoryFilter.terms(query).isEmpty }

    var body: some View {
        NavigationStack {
            List {
                if !error.isEmpty {
                    Banner(kind: .error, text: error).listRowBackground(Color.clear).listRowInsets(EdgeInsets())
                }
                if !loading && filtered.isEmpty {
                    if searching {
                        ContentUnavailableView {
                            Label("没有找到“\(query.trimmingCharacters(in: .whitespaces))”", systemImage: "magnifyingglass")
                        } description: {
                            Text("换个关键词，或按标题、最后一条消息里的词搜索。")
                        } actions: {
                            Button("清除搜索") { query = "" }
                        }
                    } else {
                        ContentUnavailableView("还没有历史会话", systemImage: "bubble.left.and.bubble.right",
                                               description: Text("在助手页发起对话后，会话会保存在这里。"))
                    }
                }
                if !starred.isEmpty {
                    Section {
                        ForEach(starred) { row($0) }
                    } header: {
                        Label("已收藏", systemImage: "star.fill").foregroundStyle(p.warning)
                    }
                }
                if !others.isEmpty {
                    Section {
                        ForEach(others) { row($0) }
                    } header: {
                        if !starred.isEmpty { Text("全部会话") }
                    } footer: {
                        Text(searching ? "找到 \(filtered.count) 段对话" : "\(sessions.count) 段对话 · 左滑改名或删除，右滑收藏")
                    }
                }
            }
            .scrollContentBackground(.hidden)
            .background(p.canvas.ignoresSafeArea())
            .searchable(text: $query, prompt: "搜索标题或消息")
            .onChange(of: query) { _, new in
                if new.count > HistoryFilter.maxQuery { query = String(new.prefix(HistoryFilter.maxQuery)) }
            }
            .overlay { if loading && sessions.isEmpty { ProgressView() } }
            .navigationTitle("历史会话")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("完成") { dismiss() } } }
            .task { await load() }
            .refreshable { await load() }
            .toast($toast)
            .sensoryFeedback(.selection, trigger: toast) { _, new in new.hasPrefix("已") }
            .alert("重命名会话", isPresented: Binding(get: { renaming != nil }, set: { if !$0 { renaming = nil } })) {
                TextField("标题", text: $newTitle)
                Button("保存") { rename() }
                Button("取消", role: .cancel) { renaming = nil }
            }
            .confirmationDialog("删除这段会话？", isPresented: Binding(get: { pendingDelete != nil }, set: { if !$0 { pendingDelete = nil } }),
                                titleVisibility: .visible, presenting: pendingDelete) { session in
                Button("删除", role: .destructive) { delete(session) }
            } message: { session in
                Text("“\(session.title)”及其消息会从所有设备上删除，无法恢复。")
            }
        }
    }

    private func row(_ session: SessionSummary) -> some View {
        HStack(alignment: .top, spacing: 10) {
            Button {
                onOpen(session.sessionId); dismiss()
            } label: {
                VStack(alignment: .leading, spacing: 4) {
                    Text(session.title).font(.body.weight(.medium)).foregroundStyle(p.ink).lineLimit(1)
                    if !session.lastMessage.isEmpty {
                        Text(session.lastMessage).font(.subheadline).foregroundStyle(p.secondary).lineLimit(2)
                    }
                    Text("\(session.messageCount) 条消息 · \(CFDate.parse(session.updatedAt).map(CFDate.relative) ?? "")")
                        .font(.caption).foregroundStyle(p.outline)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            Button { toggleStar(session) } label: {
                Group {
                    if starringId == session.id {
                        ProgressView().controlSize(.small)
                    } else {
                        Image(systemName: session.isStarred ? "star.fill" : "star")
                            .foregroundStyle(session.isStarred ? p.warning : p.outline)
                            .contentTransition(.symbolEffect(.replace))
                    }
                }
                .frame(width: 32, height: 32)
                .contentShape(Rectangle())
            }
            .buttonStyle(.borderless)
            .disabled(starringId != nil)
            .accessibilityLabel(session.isStarred ? "取消收藏「\(session.title)」" : "收藏「\(session.title)」")
        }
        .listRowBackground(p.surface)
        .swipeActions(edge: .trailing) {
            Button("删除", role: .destructive) { pendingDelete = session }
            Button("改名") { renaming = session; newTitle = session.title }.tint(p.accent)
        }
        .swipeActions(edge: .leading) {
            Button(session.isStarred ? "取消收藏" : "收藏", systemImage: session.isStarred ? "star.slash" : "star") {
                toggleStar(session)
            }
            .tint(p.warning)
        }
    }

    private func load() async {
        loading = true; defer { loading = false }
        do { sessions = try await model.api.sessions(); error = "" } catch { self.error = model.handle(error) }
    }

    /// 收藏以服务端确认为准：返回状态不一致、会话已删除或网络失败时不改动列表。同一时间只处理一个请求。
    private func toggleStar(_ s: SessionSummary) {
        guard starringId == nil else { return }
        let target = !s.isStarred
        let account = model.user?.userId
        starringId = s.id
        Task {
            defer { starringId = nil }
            do {
                let updated = try await model.api.starSession(s.sessionId, starred: target)
                guard model.user?.userId == account else { return }
                guard updated.isStarred == target, updated.sessionId == s.sessionId else {
                    toast = "收藏状态未能确认，请下拉刷新后再试"; return
                }
                withAnimation(model.animation) {
                    if let i = sessions.firstIndex(where: { $0.id == s.id }) { sessions[i] = updated }
                }
                error = ""
                toast = target ? "已收藏" : "已取消收藏"
            } catch let failure as APIError where failure.status == 404 {
                withAnimation(model.animation) { sessions.removeAll { $0.id == s.id } }
                toast = "这段会话已不存在"
            } catch {
                self.error = model.handle(error)
            }
        }
    }

    private func delete(_ s: SessionSummary) {
        pendingDelete = nil
        Task {
            do {
                try await model.api.deleteSession(s.sessionId)
                withAnimation(model.animation) { sessions.removeAll { $0.id == s.id } }
                toast = "已删除会话"
            } catch { self.error = model.handle(error) }
        }
    }

    private func rename() {
        guard let s = renaming else { return }
        renaming = nil
        let title = newTitle.trimmingCharacters(in: .whitespaces)
        guard !title.isEmpty, title != s.title else { return }
        Task {
            do {
                let updated = try await model.api.renameSession(s.sessionId, title: title)
                if let i = sessions.firstIndex(where: { $0.id == s.id }) { sessions[i] = updated }
                toast = "已改名"
            } catch { self.error = model.handle(error) }
        }
    }
}
