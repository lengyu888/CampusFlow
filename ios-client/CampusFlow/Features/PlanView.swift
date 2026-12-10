import SwiftUI

/// 对应鸿蒙端 PlanCenterPage + TimetablePage：待办、目标计划与课表维护。
struct PlanView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p

    enum Section: String, CaseIterable { case tasks = "待办", goals = "目标", timetable = "课表" }

    @State private var section: Section = .tasks
    @State private var overview = PlanningOverview.empty
    @State private var timetable: TimetableSnapshot?
    @State private var loading = false
    @State private var error = ""
    @State private var notice = ""
    @State private var showDone = false
    @State private var query = ""
    @State private var captureOpen = false
    @State private var courseEditorOpen = false
    @State private var editingCourse: TimetableEntry?
    @State private var selectedDay = Date()
    @State private var weekOffset = 0
    @State private var focusTask: PlanningTask?
    @State private var deleting: PlanningTask?
    @State private var deletingPlan: PlanSummary?
    @State private var statusFlow = TaskStatusFlow()

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    header
                    ThemedSegmented(selection: $section.animation(model.animation),
                                    options: Section.allCases.map { ($0, $0.rawValue) })
                    if !error.isEmpty { Banner(kind: .error, text: error, actionTitle: "重试") { Task { await load() } } }
                    switch section {
                    case .tasks: tasksSection
                    case .goals: goalsSection
                    case .timetable: timetableSection
                    }
                }
                .padding(.horizontal, p.pageInset).padding(.top, 8).padding(.bottom, 32)
            }
            // 搜索时向下滑动列表即可收起键盘，与系统搜索的手感一致。
            .scrollDismissesKeyboard(.interactively)
            .pageBackground()
            .edgeScrims()
            .refreshable { await load() }
            .toolbar(.hidden, for: .navigationBar)
            .task(id: model.planningRevision) { await load() }
            .sheet(isPresented: $captureOpen) { TaskEditorSheet() }
            .sheet(isPresented: $courseEditorOpen) {
                CourseEditorSheet(initial: editingCourse) { entries in Task { await saveCourses(entries, replacing: editingCourse) } }
            }
            .fullScreenCover(item: $focusTask) { FocusView(initialTask: $0) }
            .taskStatusAlerts(statusFlow, model: model)
            .confirmationDialog("删除待办", isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } }),
                                titleVisibility: .visible, presenting: deleting) { task in
                Button("删除「\(task.title)」", role: .destructive) { Task { await delete(task) } }
            } message: { _ in Text("删除后不能从行简恢复。") }
            .confirmationDialog("删除计划", isPresented: Binding(get: { deletingPlan != nil }, set: { if !$0 { deletingPlan = nil } }),
                                titleVisibility: .visible, presenting: deletingPlan) { plan in
                Button("删除「\(plan.title)」及其待办", role: .destructive) { Task { await deletePlan(plan) } }
            }
            // 操作回执用底部浮动轻提示，不再插入页面顶部把列表往下推。
            .toast($notice)
            .onChange(of: statusFlow.message) { _, value in flash(value) }
            .sensoryFeedback(.success, trigger: statusFlow.message) { _, new in new.hasPrefix("已完成") }
        }
    }

    private var header: some View {
        HStack(alignment: .center) {
            VStack(alignment: .leading, spacing: 4) {
                Text("计划").font(.system(size: 34, weight: .bold)).foregroundStyle(p.ink)
                Text(headerCaption)
                    .font(.subheadline).foregroundStyle(p.secondary)
                    .contentTransition(.numericText())
            }
            Spacer()
            // 没有待办时，0% 圆环只会让人误以为“落后了”，所以不显示。
            if overview.totalTasks > 0 {
                ZStack {
                    // 全部完成时圆环与对勾统一为成功色，不再蓝绿混用。
                    ProgressRing(progress: Double(overview.progress) / 100, lineWidth: 4,
                                 tint: overview.progress >= 100 ? p.success : nil)
                    if overview.progress >= 100 {
                        // “100%” 在 44pt 圆环里太挤，全部完成时换成对勾。
                        Image(systemName: "checkmark").font(.system(size: 16, weight: .bold)).foregroundStyle(p.success)
                            .transition(.scale.combined(with: .opacity))
                    } else {
                        Text("\(overview.progress)%").font(.caption2.weight(.bold)).foregroundStyle(p.accent)
                            .contentTransition(.numericText())
                    }
                }
                .frame(width: 38, height: 38)
                .accessibilityElement(children: .ignore)
                .accessibilityLabel("待办完成 \(overview.progress)%")
                .transition(.scale.combined(with: .opacity))
            }
            ProfileButton()
        }
        .padding(.top, 8)
    }

    private var headerCaption: String {
        if overview.totalTasks == 0 { return loading ? "正在同步待办…" : "还没有待办 · 课表和目标都在这里" }
        let open = overview.totalTasks - overview.completedTasks
        if open == 0 { return "\(overview.totalTasks) 项全部完成" }
        var text = "还有 \(open) 项未完成"
        if overview.dueToday > 0 { text += " · 今天到期 \(overview.dueToday)" }
        return text
    }

    private var doneCount: Int { overview.tasks.filter(\.isDone).count }
    private var openCount: Int { overview.tasks.count - doneCount }

    // MARK: 待办

    private struct TaskGroup: Identifiable { var id: String; var title: String; var tint: Color?; var tasks: [PlanningTask] }

    private var searchText: String { query.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() }
    private var searching: Bool { !searchText.isEmpty }

    /// 与鸿蒙端 filterPlanningTasks 一致：标题或地点包含关键字（不区分大小写）。
    private func matches(_ task: PlanningTask) -> Bool {
        guard searching else { return true }
        return task.title.lowercased().contains(searchText) || (task.location ?? "").lowercased().contains(searchText)
    }

    private var groups: [TaskGroup] {
        let cal = CFDate.calendar
        let open = overview.tasks.filter { !$0.isDone && matches($0) }
        var overdue: [PlanningTask] = [], today: [PlanningTask] = [], tomorrow: [PlanningTask] = [], later: [PlanningTask] = [], none: [PlanningTask] = []
        for t in open {
            guard let s = t.scheduleDate else { none.append(t); continue }
            if t.isOverdue && !CFDate.isToday(s) { overdue.append(t) }
            else if CFDate.isToday(s) { today.append(t) }
            else if let tm = cal.date(byAdding: .day, value: 1, to: Date()), cal.isDate(s, inSameDayAs: tm) { tomorrow.append(t) }
            else if s > Date() { later.append(t) } else { overdue.append(t) }
        }
        // 同一天里定时事项按时刻排在前，全天事项排在后。
        let key: (PlanningTask) -> (Date, Int, Date) = { t in
            (t.scheduleDate.map { cal.startOfDay(for: $0) } ?? .distantFuture, t.isAllDay ? 1 : 0, t.start ?? .distantFuture)
        }
        let sort: ([PlanningTask]) -> [PlanningTask] = { $0.sorted { key($0) < key($1) } }
        var result = [TaskGroup(id: "overdue", title: "已逾期", tint: p.warning, tasks: sort(overdue)),
                      TaskGroup(id: "today", title: "今天", tint: p.accent, tasks: sort(today)),
                      TaskGroup(id: "tomorrow", title: "明天", tint: nil, tasks: sort(tomorrow)),
                      TaskGroup(id: "later", title: "之后", tint: nil, tasks: sort(later)),
                      TaskGroup(id: "none", title: "待安排", tint: nil, tasks: none)]
        // 搜索时已完成的也一并查找，免得“找不到”其实是被收起了。
        if showDone || searching {
            let done = overview.tasks.filter { $0.isDone && matches($0) }.sorted { ($0.completedAt ?? "") > ($1.completedAt ?? "") }
            result.append(TaskGroup(id: "done", title: "已完成", tint: p.success, tasks: done))
        }
        return result.filter { !$0.tasks.isEmpty }
    }

    private var tasksSection: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(spacing: 10) {
                Button { captureOpen = true } label: { Label("记一件事", systemImage: "plus") }.buttonStyle(SoftButtonStyle())
                Button { model.askAssistant("帮我把未安排的待办排进本周空档") } label: { Label("请助手排期", systemImage: "sparkles") }
                    .buttonStyle(SoftButtonStyle(tint: p.courseTint))
                Spacer(minLength: 0)
            }
            if overview.tasks.count > 3 || searching { searchField }
            if searching {
                let found = groups.reduce(0) { $0 + $1.tasks.count }
                if found == 0 {
                    EmptyHint(symbol: "magnifyingglass", text: "没有标题或地点包含「\(query.trimmingCharacters(in: .whitespaces))」的待办")
                } else {
                    Text("找到 \(found) 项").font(.footnote).foregroundStyle(p.secondary).padding(.horizontal, 4)
                        .contentTransition(.numericText())
                }
            } else if overview.tasks.isEmpty && !loading {
                EmptyHint(symbol: "checklist", text: "还没有待办，记下第一件事吧")
            } else if openCount == 0 && !loading {
                EmptyHint(symbol: "checkmark.seal", text: "待办都完成了，休息一下吧")
            }
            ForEach(groups) { group in
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text(group.title).font(.subheadline.weight(.semibold)).foregroundStyle(group.tint ?? p.secondary)
                        Text("\(group.tasks.count)").font(.caption.weight(.semibold)).foregroundStyle(p.outline)
                    }
                    .padding(.horizontal, 4)
                    Card(padding: 0) {
                        ForEach(group.tasks) { task in
                            TaskRow(task: task, caption: task.timeCaption) { Task { await statusFlow.toggle(task, model: model) } }
                                .padding(.horizontal, p.cardInset)
                                .opacity(statusFlow.busyIds.contains(task.taskId) ? 0.5 : 1)
                                .contextMenu { taskMenu(task) }
                            if task.id != group.tasks.last?.id { Divider().padding(.leading, 50) }
                        }
                    }
                }
            }
            if doneCount > 0 && !searching { doneToggle }
            if openCount > 0 {
                Text("长按待办可开始专注、请助手安排或删除。").font(.caption).foregroundStyle(p.outline).padding(.horizontal, 4)
            }
        }
    }

    private var searchField: some View {
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass").font(.subheadline).foregroundStyle(p.outline)
            TextField("搜索标题或地点", text: $query.animation(model.animation))
                .font(.subheadline).foregroundStyle(p.ink)
                .submitLabel(.search).autocorrectionDisabled()
            if !query.isEmpty {
                Button { withAnimation(model.animation) { query = "" } } label: {
                    Image(systemName: "xmark.circle.fill").foregroundStyle(p.outline)
                }
                .buttonStyle(.plain)
                .accessibilityLabel("清除搜索")
            }
        }
        .padding(.horizontal, 14).frame(minHeight: 42)
        .background(p.surface, in: Capsule())
        .overlay(Capsule().strokeBorder(p.line.opacity(p.isDark ? 1 : 0.8), lineWidth: 0.5))
    }

    /// 已完成事项默认收起；用一个带数量的按钮展开，比原来的“已完成”开关更容易看出能点。
    private var doneToggle: some View {
        Button {
            withAnimation(model.animation) { showDone.toggle() }
        } label: {
            HStack(spacing: 6) {
                Image(systemName: showDone ? "chevron.up" : "checkmark.circle")
                Text(showDone ? "收起已完成" : "查看已完成 \(doneCount) 项")
            }
            .font(.footnote.weight(.medium))
            .foregroundStyle(p.success)
            .padding(.horizontal, 14).padding(.vertical, 8)
            .background(p.successSoft, in: Capsule())
        }
        .buttonStyle(.plain)
        .frame(maxWidth: .infinity)
        .sensoryFeedback(.selection, trigger: showDone)
    }

    @ViewBuilder
    private func taskMenu(_ task: PlanningTask) -> some View {
        if !task.isDone {
            Button { focusTask = task } label: { Label("开始专注", systemImage: "timer") }
            Button { model.askAssistant("帮我重新安排「\(task.title)」的时间") } label: { Label("请助手改期", systemImage: "sparkles") }
        }
        Button(role: .destructive) { deleting = task } label: { Label("删除", systemImage: "trash") }
    }

    // MARK: 目标

    private var goalsSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            if overview.plans.isEmpty {
                VStack(alignment: .leading, spacing: 12) {
                    EmptyHint(symbol: "target", text: "还没有目标计划")
                    Button { model.askAssistant("帮我制定一个两周的期末复习计划，拆成每天的待办") } label: {
                        Label("让助手帮我拆解一个目标", systemImage: "sparkles")
                    }
                    .buttonStyle(PrimaryButtonStyle())
                }
            }
            ForEach(overview.plans) { plan in
                VStack(alignment: .leading, spacing: 0) {
                    PlanProgressCard(plan: plan)
                        .contextMenu { Button(role: .destructive) { deletingPlan = plan } label: { Label("删除计划", systemImage: "trash") } }
                    if !plan.summary.isEmpty || !plan.milestones.isEmpty {
                        VStack(alignment: .leading, spacing: 8) {
                            if !plan.summary.isEmpty { Text(plan.summary).font(.subheadline).foregroundStyle(p.secondary) }
                            ForEach(plan.milestones) { m in
                                HStack(spacing: 8) {
                                    Image(systemName: m.completedCount >= m.taskCount && m.taskCount > 0 ? "flag.checkered" : "flag")
                                        .foregroundStyle(p.accent).font(.caption)
                                    Text(m.title).font(.subheadline).foregroundStyle(p.ink)
                                    Spacer()
                                    Text("\(m.completedCount)/\(m.taskCount)").font(.caption.monospacedDigit()).foregroundStyle(p.secondary)
                                }
                            }
                            let tasks = overview.tasks.filter { $0.planId == plan.planId }
                            ForEach(tasks.prefix(6)) { task in
                                TaskRow(task: task, caption: task.timeCaption) { Task { await statusFlow.toggle(task, model: model) } }
                            }
                        }
                        .padding(.horizontal, p.cardInset).padding(.bottom, 8).padding(.top, 4)
                    }
                }
                .cardSurface()
            }
        }
    }

    // MARK: 课表

    private var weekDays: [Date] {
        let cal = CFDate.calendar
        let base = cal.date(byAdding: .weekOfYear, value: weekOffset, to: Date()) ?? Date()
        let start = cal.dateInterval(of: .weekOfYear, for: base)?.start ?? base
        return (0..<7).compactMap { cal.date(byAdding: .day, value: $0, to: start) }
    }

    private var timetableSection: some View {
        let entries = timetable?.entries ?? []
        let dayString = CFDate.dayString(selectedDay)
        let dayEntries = entries.filter { $0.date == dayString }.sorted { $0.startTime < $1.startTime }
        return VStack(alignment: .leading, spacing: 14) {
            HStack {
                Button { shiftWeek(-1) } label: {
                    Image(systemName: "chevron.left").frame(width: 36, height: 36).contentShape(Rectangle())
                }
                .accessibilityLabel("上一周")
                Spacer()
                VStack(spacing: 2) {
                    Text(weekOffset == 0 ? "本周" : weekOffset == 1 ? "下周" : weekOffset == -1 ? "上周" :
                            "\(CFDate.monthDayFormatter.string(from: weekDays[0])) 起")
                        .font(.headline).foregroundStyle(p.ink)
                        .contentTransition(.numericText(value: Double(weekOffset)))
                    if weekOffset != 0 {
                        Button("回到本周") { backToToday() }
                            .font(.caption.weight(.medium)).foregroundStyle(p.accent)
                            .transition(.opacity)
                    }
                }
                Spacer()
                Button { shiftWeek(1) } label: {
                    Image(systemName: "chevron.right").frame(width: 36, height: 36).contentShape(Rectangle())
                }
                .accessibilityLabel("下一周")
            }
            .padding(.horizontal, 4)
            HStack(spacing: 6) {
                ForEach(weekDays, id: \.self) { day in
                    let selected = CFDate.calendar.isDate(day, inSameDayAs: selectedDay)
                    let count = entries.filter { $0.date == CFDate.dayString(day) }.count
                    Button { withAnimation(model.animation) { selectedDay = day } } label: {
                        VStack(spacing: 4) {
                            Text(["一", "二", "三", "四", "五", "六", "日"][(CFDate.calendar.component(.weekday, from: day) + 5) % 7])
                                .font(.caption2).foregroundStyle(selected ? p.onAccent.opacity(0.85) : p.secondary)
                            Text("\(CFDate.calendar.component(.day, from: day))")
                                .font(.body.weight(.semibold)).foregroundStyle(selected ? p.onAccent : CFDate.isToday(day) ? p.accent : p.ink)
                            Circle().fill(count > 0 ? (selected ? p.onAccent : p.courseTint) : .clear).frame(width: 5, height: 5)
                        }
                        .frame(maxWidth: .infinity).padding(.vertical, 8)
                        .background(selected ? p.accent : p.surface, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                    }
                    .buttonStyle(.plain)
                }
            }
            // 左右滑动日期条即可切换周，和日历类应用的习惯一致。
            .contentShape(Rectangle())
            .gesture(DragGesture(minimumDistance: 24).onEnded { value in
                guard abs(value.translation.width) > abs(value.translation.height) * 1.5,
                      abs(value.translation.width) > 50 else { return }
                shiftWeek(value.translation.width < 0 ? 1 : -1)
            })
            .sensoryFeedback(.selection, trigger: selectedDay)
            HStack {
                Text(CFDate.title(selectedDay)).font(.subheadline.weight(.semibold)).foregroundStyle(p.secondary)
                Spacer()
                Button { editingCourse = nil; courseEditorOpen = true } label: { Label("添加课程", systemImage: "plus") }
                    .buttonStyle(SoftButtonStyle())
            }
            if dayEntries.isEmpty {
                EmptyHint(symbol: "cup.and.saucer", text: "这天没有课程")
            } else {
                TimelineView(.everyMinute) { context in
                Card(padding: 0) {
                    ForEach(dayEntries) { entry in
                        CourseRow(entry: entry, phase: entry.phase(at: context.date))
                            .padding(.horizontal, p.cardInset).padding(.vertical, 12)
                            .contentShape(Rectangle())
                            .contextMenu {
                                Button { editingCourse = entry; courseEditorOpen = true } label: { Label("编辑", systemImage: "pencil") }
                                Button(role: .destructive) { Task { await removeCourse(entry) } } label: { Label("删除这节课", systemImage: "trash") }
                            }
                        if entry.id != dayEntries.last?.id { Divider().padding(.leading, 70) }
                    }
                }
                }
            }
            Text("课表共 \(entries.count) 节。长按课程可编辑或删除；保存时会核对版本，避免覆盖其他设备的修改。")
                .font(.caption).foregroundStyle(p.outline)
        }
    }

    private func shiftWeek(_ delta: Int) {
        withAnimation(model.animation) {
            weekOffset += delta
            // 回到本周时选中今天，其余周默认选周一。
            selectedDay = weekOffset == 0 ? Date() : weekDays[0]
        }
    }

    private func backToToday() {
        withAnimation(model.animation) { weekOffset = 0; selectedDay = Date() }
    }

    // MARK: 数据

    private func load() async {
        loading = true; defer { loading = false }
        do {
            async let plan = model.api.planning()
            async let table = model.api.timetable()
            (overview, timetable) = try await (plan, table)
            error = ""
        } catch { self.error = model.handle(error) }
    }

    private func flash(_ text: String) {
        guard !text.isEmpty else { return }
        notice = text
        statusFlow.message = ""
    }

    private func delete(_ task: PlanningTask) async {
        do { try await model.api.deleteTask(task.taskId); flash("已删除「\(task.title)」") } catch { self.error = model.handle(error) }
        model.planningRevision += 1
    }

    private func deletePlan(_ plan: PlanSummary) async {
        do { try await model.api.deletePlan(plan.planId); flash("已删除计划「\(plan.title)」") } catch { self.error = model.handle(error) }
        model.planningRevision += 1
    }

    private func saveCourses(_ added: [TimetableEntry], replacing: TimetableEntry?) async {
        guard let snapshot = timetable else { return }
        var entries = snapshot.entries
        if let replacing { entries.removeAll { $0 == replacing } }
        let clashes = added.flatMap { new in
            entries.filter { $0.date == new.date && $0.startTime < new.endTime && new.startTime < $0.endTime }.map(\.title)
        }
        entries.append(contentsOf: added)
        var message = replacing == nil ? "已添加 \(added.count) 节课" : "已更新课程"
        if !clashes.isEmpty { message += "；注意与「\(Array(Set(clashes)).sorted().joined(separator: "、"))」时间重叠" }
        await persist(entries, revision: snapshot.revision, message: message)
    }

    private func removeCourse(_ entry: TimetableEntry) async {
        guard let snapshot = timetable else { return }
        let entries = snapshot.entries.filter { $0 != entry }
        await persist(entries, revision: snapshot.revision, message: "已删除「\(entry.title)」", confirmClear: entries.isEmpty)
    }

    private func persist(_ entries: [TimetableEntry], revision: String, message: String, confirmClear: Bool = false) async {
        do {
            try await model.api.saveTimetable(entries.sorted { ($0.date, $0.startTime) < ($1.date, $1.startTime) },
                                              revision: revision, confirmClear: confirmClear)
            flash(message)
        } catch { self.error = model.handle(error) }
        model.planningRevision += 1
    }
}
