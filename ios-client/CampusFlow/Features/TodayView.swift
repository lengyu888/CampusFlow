import SwiftUI

/// 对应鸿蒙端 HomePage.ets：今日日程（课程 + 定时待办）、接下来、待安排、目标进展、专注与常用工具。
struct TodayView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p

    @State private var courses: [TimetableEntry] = []
    @State private var allCourses: [TimetableEntry] = []
    @State private var overview = PlanningOverview.empty
    @State private var weather: WeatherForecast?
    @State private var loading = true
    @State private var error = ""
    @State private var captureOpen = false
    @State private var capturePrefill: TaskPrefill?
    @State private var focusOpen = false
    @State private var focusTask: PlanningTask?
    @State private var reviewOpen = false
    @State private var earlierExpanded = false
    @State private var statusFlow = TaskStatusFlow()
    @State private var now = Date()

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: p.sectionGap) {
                    header
                    if !error.isEmpty {
                        Banner(kind: .error, text: error, actionTitle: "重试") { Task { await load() } }
                    }
                    if loading && courses.isEmpty && overview.tasks.isEmpty {
                        SkeletonBlock(rows: 3, label: "正在读取今日安排")
                    } else {
                        summaryStrip
                        if let next = agenda.next { NextUpCard(item: next) }
                        timeline
                        tomorrowPreview
                        unscheduled
                        goals
                        StudyGlanceSection()
                        tools
                        freeTime
                    }
                }
                .padding(.horizontal, p.pageInset).padding(.top, 8).padding(.bottom, 32)
            }
            .pageBackground()
            .edgeScrims()
            .refreshable { await load() }
            .toolbar(.hidden, for: .navigationBar)
            .navigationDestination(for: String.self) { StudyRoute.destination($0) }
            .task(id: model.planningRevision) { await load() }
            .onReceive(Timer.publish(every: 60, on: .main, in: .common).autoconnect()) { now = $0 }
            .sheet(isPresented: $captureOpen, onDismiss: { capturePrefill = nil }) { TaskEditorSheet(prefill: capturePrefill) }
            .sheet(isPresented: $reviewOpen) { ReviewView() }
            .fullScreenCover(isPresented: $focusOpen) { FocusView(initialTask: focusTask) }
            .taskStatusAlerts(statusFlow, model: model)
            .toast($statusFlow.message)
            .sensoryFeedback(.success, trigger: statusFlow.message) { _, new in new.hasPrefix("已完成") }
        }
    }

    // MARK: 头部

    private var header: some View {
        HStack(alignment: .center, spacing: 10) {
            VStack(alignment: .leading, spacing: 4) {
                Text("\(CFDate.greeting(now))，\(model.user?.displayName ?? "同学")")
                    .font(.subheadline.weight(.medium)).foregroundStyle(p.accent)
                Text("今日").font(.system(size: 34, weight: .bold)).foregroundStyle(p.ink)
                HStack(spacing: 8) {
                    Text(CFDate.title(now)).font(.body).foregroundStyle(p.secondary)
                    if let weather, weather.available { WeatherChip(weather: weather) }
                }
            }
            Spacer()
            Button { captureOpen = true } label: {
                Image(systemName: "plus").font(.system(size: 18, weight: .semibold)).foregroundStyle(p.accent)
                    .frame(width: 40, height: 40).background(p.surface, in: Circle())
                    .shadow(color: p.shadow, radius: 6, y: 2)
            }
            .accessibilityLabel("添加待办，记一件事")
            ProfileButton()
        }
        .padding(.top, 8)
    }

    private var summaryStrip: some View {
        let todayTasks = agenda.timed.filter { !$0.isCourse }
        let done = todayTasks.filter { $0.done }.count + agenda.allDay.filter(\.isDone).count
        let total = todayTasks.count + agenda.allDay.count
        return HStack(spacing: 10) {
            StatTile(value: "\(courses.count)", label: courseProgressLabel, symbol: "book.closed.fill", tint: p.courseTint)
            StatTile(value: "\(done)/\(total)", label: "今日待办", symbol: "checklist", tint: p.accent)
            let overdue = overview.tasks.filter(\.isOverdue).count
            StatTile(value: "\(overdue)", label: "已逾期", symbol: "clock.badge.exclamationmark.fill",
                     tint: overdue > 0 ? p.warning : p.success)
        }
    }

    // MARK: 今日日程

    private var timeline: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: "今日日程", action: "查看日历") { model.tab = .plan }
            let groups = agenda
            if groups.upcoming.isEmpty && groups.earlier.isEmpty && groups.allDay.isEmpty {
                EmptyHint(symbol: "calendar", text: "今天没有课程或定时安排")
            }
            if !groups.upcoming.isEmpty {
                Card(padding: 0) { timelineRows(groups.upcoming) }
            }
            if !groups.allDay.isEmpty {
                Text("今天 · 未指定时刻").font(.subheadline.weight(.semibold)).foregroundStyle(p.secondary).padding(.horizontal, 4)
                Card(padding: 0) {
                    ForEach(groups.allDay) { task in
                        TaskRow(task: task, caption: "全天事项，未占用具体时段") { Task { await statusFlow.toggle(task, model: model) } }
                            .padding(.horizontal, p.cardInset)
                        if task.id != groups.allDay.last?.id { Divider().padding(.leading, 50) }
                    }
                }
            }
            if !groups.overdue.isEmpty {
                Text("更早逾期 \(groups.overdue.count) 项").font(.subheadline.weight(.semibold)).foregroundStyle(p.warning).padding(.horizontal, 4)
                Card(padding: 0) {
                    ForEach(groups.overdue) { task in
                        TaskRow(task: task, caption: task.timeCaption) { Task { await statusFlow.toggle(task, model: model) } }
                            .padding(.horizontal, p.cardInset)
                        if task.id != groups.overdue.last?.id { Divider().padding(.leading, 50) }
                    }
                }
            }
            if !groups.earlier.isEmpty {
                Button { withAnimation(model.animation) { earlierExpanded.toggle() } } label: {
                    HStack {
                        Text("早些时候 · \(groups.earlier.count) 项").foregroundStyle(p.secondary)
                        Spacer()
                        Text(earlierExpanded ? "收起" : "展开").foregroundStyle(p.accent)
                    }
                    .font(.subheadline).padding(.horizontal, p.cardInset).frame(minHeight: 44)
                    .background(p.surface, in: RoundedRectangle(cornerRadius: p.controlRadius))
                }
                if earlierExpanded { Card(padding: 0) { timelineRows(groups.earlier) } }
            }
        }
    }

    @ViewBuilder
    private func timelineRows(_ items: [AgendaItem]) -> some View {
        ForEach(Array(items.enumerated()), id: \.element.id) { index, item in
            AgendaRow(item: item, isNow: item.contains(now), isLast: index == items.count - 1) {
                if let task = item.task { Task { await statusFlow.toggle(task, model: model) } }
            }
        }
    }

    // MARK: 待安排 / 目标

    @ViewBuilder
    private var unscheduled: some View {
        let items = overview.tasks.filter { $0.start == nil && !$0.isDone }
        if !items.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                SectionHeader(title: "待安排", action: "全部待办") { model.tab = .plan }
                Card(padding: 0) {
                    ForEach(items.prefix(5)) { task in
                        TaskRow(task: task, caption: "未安排时间") { Task { await statusFlow.toggle(task, model: model) } }
                            .padding(.horizontal, p.cardInset)
                            .contextMenu {
                                Button { focusTask = task; focusOpen = true } label: { Label("开始专注", systemImage: "timer") }
                                Button { model.askAssistant("帮我把「\(task.title)」安排进这周的空档") } label: { Label("请助手安排", systemImage: "sparkles") }
                            }
                        if task.id != items.prefix(5).last?.id { Divider().padding(.leading, 50) }
                    }
                }
                if items.count > 5 {
                    Text("还有 \(items.count - 5) 项，可在全部待办中查看").font(.footnote).foregroundStyle(p.secondary).padding(.horizontal, 4)
                }
            }
        }
    }

    @ViewBuilder
    private var goals: some View {
        let plans = overview.plans.filter { $0.status != "completed" }
        if !plans.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                SectionHeader(title: "目标进展", action: "查看全部") { model.tab = .plan }
                ForEach(plans.prefix(3)) { PlanProgressCard(plan: $0) }
            }
        }
    }

    private var tools: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: "常用工具")
            Card(padding: 0) {
                ActionRow(symbol: "timer", title: "开始专注", subtitle: "选择一项待办，记录真实投入时间", tint: p.success) {
                    focusTask = nil; focusOpen = true
                }
                Divider().padding(.leading, 62)
                ActionRow(symbol: "sparkles", title: "请助手安排", subtitle: "结合课表和待办生成计划提案") {
                    model.askAssistant(CFDate.isEvening(now) ? "请结合我今天没完成的待办和明天的课表，帮我安排今晚的学习时间"
                                       : "请结合我今天剩下的课和待办，帮我安排今天的学习时间")
                }
                Divider().padding(.leading, 62)
                ActionRow(symbol: "chart.bar.doc.horizontal", title: "日 / 周回看", subtitle: "完成情况与专注时长", tint: p.courseTint) {
                    reviewOpen = true
                }
            }
        }
    }

    /// 今日最长空档。与鸿蒙端一致：主操作直接把这段时间记成一项 25 分钟的复习待办（可在表单里改），
    /// 想让助手统筹时再点右侧的助手按钮。
    @ViewBuilder
    private var freeTime: some View {
        if let window = FreeWindow.largest(courses: courses, tasks: overview.tasks, now: now) {
            VStack(alignment: .leading, spacing: 12) {
                HStack(spacing: 12) {
                    IconBadge(symbol: "leaf.fill", tint: p.success)
                    VStack(alignment: .leading, spacing: 2) {
                        Text("今日空档 \(window.label)").font(.subheadline.weight(.semibold)).foregroundStyle(p.ink)
                            .monospacedDigit()
                        Text("约 \(window.minutes) 分钟，前后已预留 10 分钟缓冲").font(.caption).foregroundStyle(p.secondary)
                    }
                    Spacer(minLength: 0)
                }
                HStack(spacing: 10) {
                    Button {
                        capturePrefill = TaskPrefill(title: "复习", start: window.start, durationMinutes: 25)
                        captureOpen = true
                    } label: {
                        Label("留 25 分钟复习", systemImage: "plus")
                            .font(.subheadline.weight(.semibold)).foregroundStyle(p.onAccent)
                            .frame(maxWidth: .infinity, minHeight: 40)
                            .background(p.success, in: Capsule())
                    }
                    .buttonStyle(PressScaleStyle())
                    Button { model.askAssistant("我今天 \(window.label) 有空，帮我安排一段学习") } label: {
                        Image(systemName: "sparkles").font(.subheadline.weight(.semibold)).foregroundStyle(p.success)
                            .frame(width: 40, height: 40).background(p.success.opacity(0.14), in: Circle())
                    }
                    .buttonStyle(PressScaleStyle())
                    .accessibilityLabel("请助手安排这段空档")
                }
            }
            .padding(p.cardInset)
            .background(p.successSoft, in: RoundedRectangle(cornerRadius: p.cardRadius, style: .continuous))
        }
    }

    // MARK: 明日预告

    /// 今天的定时安排都已过去，或已到晚上时，预告明天的课和定时待办。
    private var showsTomorrow: Bool {
        CFDate.isEvening(now) || agenda.upcoming.allSatisfy(\.done)
    }

    private var courseProgressLabel: String {
        guard !courses.isEmpty else { return "节课程" }
        let finished = courses.filter { c in
            guard let end = CFDate.combine(day: c.date, time: c.endTime) else { return false }
            return end <= now
        }.count
        if finished == courses.count { return "节课已上完" }
        return finished == 0 ? "节课程" : "还剩 \(courses.count - finished) 节"
    }

    @ViewBuilder
    private var tomorrowPreview: some View {
        if showsTomorrow {
            let preview = TomorrowPreview(courses: allCourses, tasks: overview.tasks, now: now)
            Button { model.tab = .plan } label: {
                VStack(alignment: .leading, spacing: 10) {
                    HStack(spacing: 8) {
                        Image(systemName: "sunrise.fill").foregroundStyle(p.warning)
                        Text("明天 · \(CFDate.title(preview.date))").font(.subheadline.weight(.semibold)).foregroundStyle(p.ink)
                        Spacer()
                        Text(preview.summary).font(.footnote).foregroundStyle(p.secondary)
                        Image(systemName: "chevron.right").font(.caption.weight(.semibold)).foregroundStyle(p.outline)
                    }
                    if let first = preview.courses.first {
                        HStack(alignment: .firstTextBaseline, spacing: 10) {
                            Text(first.startTime).font(.title3.weight(.bold).monospacedDigit()).foregroundStyle(p.courseTint)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(first.title).font(.body.weight(.medium)).foregroundStyle(p.ink).lineLimit(1)
                                Text(["第一节", first.location].filter { !$0.isEmpty }.joined(separator: " · "))
                                    .font(.caption).foregroundStyle(p.secondary).lineLimit(1)
                            }
                        }
                    } else if let task = preview.tasks.first {
                        // 明天没课时，把最早的一项待办直接列出来，不只给一个数字。
                        HStack(alignment: .firstTextBaseline, spacing: 10) {
                            Text(task.isAllDay ? "全天" : task.start.map(CFDate.time) ?? "")
                                .font(.title3.weight(.bold).monospacedDigit()).foregroundStyle(p.accent)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(task.title).font(.body.weight(.medium)).foregroundStyle(p.ink).lineLimit(1)
                                Text(["明天没有课", task.location ?? ""].filter { !$0.isEmpty }.joined(separator: " · "))
                                    .font(.caption).foregroundStyle(p.secondary).lineLimit(1)
                            }
                        }
                    } else {
                        Text("明天没有课，也没有定时待办，可以提前安排复习。")
                            .font(.footnote).foregroundStyle(p.secondary)
                    }
                }
                .padding(p.cardInset)
                .frame(maxWidth: .infinity, alignment: .leading)
                .cardSurface()
            }
            .buttonStyle(PressScaleStyle())
            .accessibilityLabel("明天\(preview.summary)\(preview.courses.first.map { "，第一节 \($0.startTime) \($0.title)" } ?? preview.tasks.first.map { "，\($0.title)" } ?? "")，打开计划")
        }
    }

    // MARK: 数据

    private var agenda: Agenda { Agenda(courses: courses, tasks: overview.tasks, now: now) }

    private func load() async {
        loading = true; defer { loading = false }
        let today = CFDate.dayString()
        async let timetable = model.api.timetable()
        async let planning = model.api.planning()
        do {
            let (t, plan) = try await (timetable, planning)
            allCourses = t.entries
            courses = t.entries.filter { $0.date == today }.sorted { $0.startTime < $1.startTime }
            overview = plan
            error = ""
        } catch { self.error = model.handle(error) }
        weather = try? await model.api.weather(date: today)
        now = Date()
    }
}

// MARK: - 明日预告

struct TomorrowPreview {
    var date: Date
    var courses: [TimetableEntry]
    var tasks: [PlanningTask]

    init(courses: [TimetableEntry], tasks: [PlanningTask], now: Date) {
        let day = CFDate.tomorrow(of: now)
        let key = CFDate.dayString(day)
        date = day
        self.courses = courses.filter { $0.date == key }.sorted { $0.startTime < $1.startTime }
        self.tasks = tasks.filter { t in
            guard !t.isDone, let s = t.scheduleDate else { return false }
            return CFDate.calendar.isDate(s, inSameDayAs: day)
        }.sorted { ($0.isAllDay ? 1 : 0, $0.start ?? .distantFuture) < ($1.isAllDay ? 1 : 0, $1.start ?? .distantFuture) }
    }

    var summary: String {
        var parts: [String] = []
        if !courses.isEmpty { parts.append("\(courses.count) 节课") }
        if !tasks.isEmpty { parts.append("\(tasks.count) 项待办") }
        return parts.isEmpty ? "暂无安排" : parts.joined(separator: " · ")
    }
}

// MARK: - 日程合并

struct AgendaItem: Identifiable, Hashable {
    var id: String
    var title: String
    var start: Date
    var end: Date?
    var subtitle: String
    var isCourse: Bool
    var done: Bool
    var task: PlanningTask?

    func contains(_ date: Date) -> Bool {
        guard let end else { return false }
        return start <= date && date < end
    }
}

struct Agenda {
    var timed: [AgendaItem] = []
    /// 今天的全天事项：不占具体时段，单独列出（对应鸿蒙端“今天 · 未指定时刻”）。
    var allDay: [PlanningTask] = []
    var upcoming: [AgendaItem] = []
    var earlier: [AgendaItem] = []
    var overdue: [PlanningTask] = []
    var next: AgendaItem?

    init(courses: [TimetableEntry], tasks: [PlanningTask], now: Date) {
        var items: [AgendaItem] = courses.compactMap { c in
            guard let s = CFDate.combine(day: c.date, time: c.startTime) else { return nil }
            return AgendaItem(id: "course-\(c.id)", title: c.title, start: s, end: CFDate.combine(day: c.date, time: c.endTime),
                              subtitle: [c.location, c.teacher].filter { !$0.isEmpty }.joined(separator: " · "),
                              isCourse: true, done: false, task: nil)
        }
        for t in tasks {
            if let day = t.allDayDate {
                if CFDate.isToday(day) { allDay.append(t) }
                continue
            }
            guard let s = t.start, CFDate.isToday(s) else { continue }
            items.append(AgendaItem(id: t.taskId, title: t.title, start: s, end: t.end, subtitle: t.location ?? "",
                                    isCourse: false, done: t.isDone, task: t))
        }
        items.sort { $0.start < $1.start }
        timed = items
        let startOfDay = CFDate.calendar.startOfDay(for: now)
        overdue = tasks.filter { t in
            guard !t.isDone, let s = t.scheduleDate else { return false }
            return s < startOfDay
        }
        for item in items {
            let finished = (item.end ?? item.start.addingTimeInterval(1800)) < now
            if finished && (item.isCourse || item.done) { earlier.append(item) } else { upcoming.append(item) }
        }
        // “接下来”只取尚未结束的安排；已过结束时间但未勾选的待办留在时间轴里，计入逾期。
        next = upcoming.first { !$0.done && ($0.end ?? $0.start.addingTimeInterval(1800)) > now }
    }
}

struct FreeWindow {
    var start: Date
    var end: Date
    var minutes: Int { Int(end.timeIntervalSince(start) / 60) }
    var label: String { "\(CFDate.time(start))–\(CFDate.time(end))" }

    /// 今日 08:00–22:00 内、扣除课程与定时待办（各预留 10 分钟）后最长的空档（≥ 45 分钟）。
    static func largest(courses: [TimetableEntry], tasks: [PlanningTask], now: Date) -> FreeWindow? {
        let day = CFDate.dayString(now)
        guard let dayStart = CFDate.combine(day: day, time: "08:00"), let dayEnd = CFDate.combine(day: day, time: "22:00") else { return nil }
        var busy: [(Date, Date)] = courses.compactMap {
            guard let s = CFDate.combine(day: $0.date, time: $0.startTime), let e = CFDate.combine(day: $0.date, time: $0.endTime) else { return nil }
            return (s, e)
        }
        busy += tasks.compactMap { t in
            guard !t.isDone, !t.isAllDay, let s = t.start, CFDate.isToday(s) else { return nil }
            return (s, t.end ?? s.addingTimeInterval(3600))
        }
        busy = busy.map { ($0.0.addingTimeInterval(-600), $0.1.addingTimeInterval(600)) }.sorted { $0.0 < $1.0 }
        var cursor = max(dayStart, now)
        var best: FreeWindow?
        for (s, e) in busy {
            if s > cursor, s.timeIntervalSince(cursor) >= 45 * 60 {
                let w = FreeWindow(start: cursor, end: min(s, dayEnd))
                if w.minutes > (best?.minutes ?? 0) { best = w }
            }
            cursor = max(cursor, e)
        }
        if dayEnd.timeIntervalSince(cursor) >= 45 * 60 {
            let w = FreeWindow(start: cursor, end: dayEnd)
            if w.minutes > (best?.minutes ?? 0) { best = w }
        }
        if var b = best {
            // 起点取整到 5 分钟
            let minute = CFDate.calendar.component(.minute, from: b.start)
            if minute % 5 != 0 { b.start = b.start.addingTimeInterval(Double(5 - minute % 5) * 60) }
            return b.minutes >= 45 ? b : nil
        }
        return nil
    }
}

// MARK: - 子组件

struct StatTile: View {
    @Environment(\.palette) private var p
    var value: String
    var label: String
    var symbol: String
    var tint: Color
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Image(systemName: symbol).font(.footnote.weight(.semibold)).foregroundStyle(tint)
            Text(value).font(.system(size: 22, weight: .bold, design: .rounded)).foregroundStyle(p.ink).monospacedDigit()
            Text(label).font(.caption).foregroundStyle(p.secondary)
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .cardSurface(radius: 16)
    }
}

struct WeatherChip: View {
    @Environment(\.palette) private var p
    var weather: WeatherForecast
    private var symbol: String {
        let c = weather.condition ?? ""
        if c.contains("雨") { return "cloud.rain.fill" }
        if c.contains("雪") { return "cloud.snow.fill" }
        if c.contains("阴") || c.contains("云") { return "cloud.sun.fill" }
        if c.contains("雾") { return "cloud.fog.fill" }
        return "sun.max.fill"
    }
    var body: some View {
        HStack(spacing: 4) {
            // 多色模式下云朵是白色，浅色主题里会“消失”；改为按图层着色：云用次级色，雨雪蓝、太阳暖色。
            Image(systemName: symbol).symbolRenderingMode(.palette)
                .foregroundStyle(symbol == "sun.max.fill" ? p.warning : p.secondary,
                                 symbol.contains("sun") ? p.warning : p.accent)
            if let lo = weather.temperatureMinC, let hi = weather.temperatureMaxC {
                Text("\(Int(lo.rounded()))°/\(Int(hi.rounded()))°")
            }
        }
        .font(.footnote.weight(.medium)).foregroundStyle(p.secondary)
        .padding(.horizontal, 8).padding(.vertical, 3)
        .background(p.surface.opacity(0.8), in: Capsule())
        .accessibilityLabel("\(weather.condition ?? "")，\(weather.locationLabel)")
    }
}

struct NextUpCard: View {
    @Environment(\.palette) private var p
    var item: AgendaItem

    private func countdown(at now: Date) -> String {
        if item.contains(now), let end = item.end { return "进行中 · 还剩 \(max(1, Int(end.timeIntervalSince(now) / 60))) 分钟" }
        let seconds = item.start.timeIntervalSince(now)
        if seconds < 0 { return "已开始" }
        // 向上取整，避免开课前几十秒显示“0 分钟后开始”。
        let minutes = Int((seconds / 60).rounded(.up))
        if minutes <= 1 { return "马上开始" }
        if minutes < 60 { return "\(minutes) 分钟后开始" }
        if minutes % 60 == 0 { return "\(minutes / 60) 小时后开始" }
        return "\(minutes / 60) 小时 \(minutes % 60) 分后开始"
    }

    var body: some View {
        let tint = item.isCourse ? p.courseTint : p.accent
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 6) {
                Image(systemName: item.isCourse ? "book.closed.fill" : "checklist")
                Text(item.isCourse ? "接下来 · 课程" : "接下来 · 待办")
                Spacer(minLength: 8)
                // 每分钟刷新一次，停留在今日页时倒计时也会走。
                TimelineView(.everyMinute) { context in
                    Text(countdown(at: context.date)).foregroundStyle(tint)
                        .contentTransition(.numericText())
                        .padding(.horizontal, 10).padding(.vertical, 5)
                        .background(p.isDark ? p.canvas : .white, in: Capsule())
                }
            }
            .font(.caption.weight(.semibold)).foregroundStyle(p.onHero.opacity(0.9))
            Text(item.title).font(.title2.weight(.bold)).foregroundStyle(p.onHero).lineLimit(2)
            HStack(spacing: 12) {
                Label(CFDate.time(item.start) + (item.end.map { "–" + CFDate.time($0) } ?? ""), systemImage: "clock")
                if !item.subtitle.isEmpty { Label(item.subtitle, systemImage: "mappin.and.ellipse").lineLimit(1) }
            }
            .font(.subheadline).foregroundStyle(p.onHero.opacity(0.9))
            .labelStyle(CompactLabelStyle())
        }
        .padding(18)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(
            LinearGradient(colors: [tint, tint.opacity(0.78)], startPoint: .topLeading, endPoint: .bottomTrailing),
            in: RoundedRectangle(cornerRadius: 22, style: .continuous))
        .shadow(color: tint.opacity(0.28), radius: 14, y: 6)
    }
}

struct CompactLabelStyle: LabelStyle {
    func makeBody(configuration: Configuration) -> some View {
        HStack(spacing: 4) { configuration.icon.font(.caption); configuration.title }
    }
}

struct AgendaRow: View {
    @Environment(\.palette) private var p
    var item: AgendaItem
    var isNow: Bool
    var isLast: Bool
    var onToggle: () -> Void

    var body: some View {
        let tint = item.isCourse ? p.courseTint : p.accent
        HStack(alignment: .top, spacing: 12) {
            VStack(alignment: .trailing, spacing: 2) {
                Text(CFDate.time(item.start)).font(.subheadline.monospacedDigit().weight(.semibold)).foregroundStyle(p.ink)
                if let end = item.end { Text(CFDate.time(end)).font(.caption.monospacedDigit()).foregroundStyle(p.secondary) }
            }
            .frame(width: 46, alignment: .trailing)
            .padding(.top, 2)

            VStack(spacing: 0) {
                Circle().fill(isNow ? tint : tint.opacity(0.35)).frame(width: 10, height: 10)
                    .overlay(Circle().stroke(tint.opacity(isNow ? 0.3 : 0), lineWidth: 5))
                    .padding(.top, 6)
                if !isLast { Rectangle().fill(p.line).frame(width: 2).frame(maxHeight: .infinity) }
            }
            .frame(width: 12)

            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 3) {
                    HStack(spacing: 6) {
                        Text(item.title).font(.body.weight(isNow ? .semibold : .regular))
                            .foregroundStyle(item.done ? p.secondary : p.ink)
                            .strikethrough(item.done)
                        if isNow && !item.done { Pill(text: "进行中", tint: tint) }
                    }
                    HStack(spacing: 6) {
                        Pill(text: item.isCourse ? "课程" : "待办", tint: tint)
                        if !item.subtitle.isEmpty { Text(item.subtitle).font(.caption).foregroundStyle(p.secondary).lineLimit(1) }
                    }
                }
                Spacer(minLength: 4)
                if !item.isCourse {
                    Button(action: onToggle) {
                        Image(systemName: item.done ? "checkmark.circle.fill" : "circle")
                            .font(.system(size: 22)).foregroundStyle(item.done ? p.success : p.outline)
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(item.done ? "核对恢复未完成：\(item.title)" : "标记完成：\(item.title)")
                }
            }
            .padding(.bottom, isLast ? 0 : 14)
        }
        .padding(.horizontal, p.cardInset)
        .padding(.top, 12)
        .padding(.bottom, isLast ? 12 : 0)
    }
}

struct PlanProgressCard: View {
    @Environment(\.palette) private var p
    var plan: PlanSummary
    var body: some View {
        Card {
            HStack(spacing: 14) {
                ZStack {
                    ProgressRing(progress: Double(plan.progress) / 100, lineWidth: 5)
                    Text("\(plan.progress)%").font(.caption.weight(.bold)).foregroundStyle(p.accent)
                }
                .frame(width: 50, height: 50)
                VStack(alignment: .leading, spacing: 4) {
                    Text(plan.title).font(.body.weight(.semibold)).foregroundStyle(p.ink).lineLimit(2)
                    HStack(spacing: 6) {
                        Text("\(plan.completedCount)/\(plan.taskCount) 项完成").font(.caption).foregroundStyle(p.secondary)
                        if let target = plan.targetDate { Text("· 目标 \(target)").font(.caption).foregroundStyle(p.secondary) }
                        if plan.overdueCount > 0 { Pill(text: "逾期 \(plan.overdueCount)", tint: p.warning) }
                    }
                }
                Spacer()
            }
        }
    }
}
