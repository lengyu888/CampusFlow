import SwiftUI

// 学习工具：倒数日、习惯打卡、成绩 GPA、课后回忆卡。对应鸿蒙端 CountdownPage / HabitsPage / GradesPage / RecallPage。
// 所有改动以服务端返回为准：保存成功后再刷新列表，失败时保留原状态并给出提示。

enum StudyRoute {
    static let countdowns = "countdowns", habits = "habits", grades = "grades", recall = "recall"

    @ViewBuilder
    static func destination(_ route: String) -> some View {
        switch route {
        case countdowns: CountdownsView()
        case habits: HabitsView()
        case grades: GradesView()
        case recall: RecallView()
        default: EmptyView()
        }
    }
}

extension Palette {
    /// 习惯的 6 种颜色，顺序与鸿蒙端 hueColor 一致（第 6 种为赭石色）。
    func hue(_ index: Int) -> Color {
        let colors = [accent, success, courseTint, warning, danger, isDark ? Color(hex: 0xF08A5D) : Color(hex: 0xB4532A)]
        return colors[min(5, max(0, index - 1))]
    }
}

/// 学习工具页共用的“读取中 / 出错”外壳。
private struct LoadState: View {
    @Environment(\.palette) private var p
    var loading: Bool
    var error: String
    var retry: () -> Void
    var body: some View {
        if !error.isEmpty {
            Banner(kind: .error, text: error, actionTitle: "重试", action: retry)
        } else if loading {
            HStack(spacing: 12) { ProgressView(); Text("正在读取…").foregroundStyle(p.secondary) }
                .padding(p.cardInset).frame(maxWidth: .infinity, alignment: .leading)
                .background(p.surface, in: RoundedRectangle(cornerRadius: p.cardRadius, style: .continuous))
        }
    }
}

/// 空状态：说明这里会出现什么，并给出第一步操作。
private struct StartHint: View {
    @Environment(\.palette) private var p
    var symbol: String
    var title: String
    var detail: String
    var action: String
    var tint: Color? = nil
    var onAction: () -> Void
    var body: some View {
        VStack(spacing: 12) {
            IconBadge(symbol: symbol, tint: tint, size: 52)
            Text(title).font(.headline).foregroundStyle(p.ink)
            Text(detail).font(.subheadline).foregroundStyle(p.secondary).multilineTextAlignment(.center)
            Button(action, action: onAction).buttonStyle(SoftButtonStyle(tint: tint)).padding(.top, 4)
        }
        .padding(24).frame(maxWidth: .infinity)
        .background(p.surface, in: RoundedRectangle(cornerRadius: p.cardRadius, style: .continuous))
    }
}

private struct ChipButton: View {
    @Environment(\.palette) private var p
    var title: String
    var selected: Bool
    var tint: Color? = nil
    var action: () -> Void
    var body: some View {
        let color = tint ?? p.accent
        Button(action: action) {
            Text(title).font(.subheadline.weight(selected ? .semibold : .regular))
                .foregroundStyle(selected ? color : p.secondary)
                .padding(.horizontal, 12).frame(minHeight: 32)
                .background(selected ? color.opacity(0.14) : p.surface, in: Capsule())
                .overlay(Capsule().stroke(selected ? color.opacity(0.5) : p.line, lineWidth: 1))
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(selected ? .isSelected : [])
    }
}

private func trimmed(_ value: String) -> String { value.trimmingCharacters(in: .whitespacesAndNewlines) }

// MARK: - 倒数日

struct CountdownsView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    @State private var items: [Countdown] = []
    @State private var loading = true
    @State private var error = ""
    @State private var editing: CountdownDraft?
    @State private var toast = ""

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: p.sectionGap) {
                LoadState(loading: loading && items.isEmpty, error: error) { Task { await load() } }
                if let hero = Toolkit.hero(items) {
                    CountdownHero(item: hero).onTapGesture { editing = CountdownDraft(hero) }
                } else if !loading && error.isEmpty {
                    StartHint(symbol: "calendar.badge.clock", title: "记下一个重要的日子",
                              detail: "考试、作业截止、活动或假期，都会按剩余天数排好。", action: "添加倒数日") {
                        editing = CountdownDraft()
                    }
                }
                if !items.isEmpty {
                    VStack(alignment: .leading, spacing: 10) {
                        SectionHeader(title: "全部日子")
                        Card(padding: 0) {
                            ForEach(Array(items.enumerated()), id: \.element.id) { index, item in
                                if index > 0 { Divider().padding(.leading, 62) }
                                Button { editing = CountdownDraft(item) } label: { CountdownRow(item: item) }
                                    .buttonStyle(PressableRowStyle())
                            }
                        }
                    }
                }
            }
            .padding(.horizontal, p.pageInset).padding(.top, 8).padding(.bottom, 32)
        }
        .pageBackground()
        .navigationTitle("倒数日")
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button { editing = CountdownDraft() } label: { Image(systemName: "plus") }.accessibilityLabel("添加倒数日")
            }
        }
        .refreshable { await load() }
        .task { await load() }
        .sheet(item: $editing) { draft in
            CountdownEditor(draft: draft) { message in toast = message; Task { await load() } }
        }
        .toast($toast)
    }

    private func load() async {
        loading = true; defer { loading = false }
        do { items = try await model.api.countdowns(); error = "" } catch { self.error = model.handle(error) }
    }
}

private struct CountdownHero: View {
    @Environment(\.palette) private var p
    var item: Countdown
    var body: some View {
        let progress = Toolkit.elapsed(createdAt: item.createdAt, target: item.targetDate, daysLeft: item.daysLeft)
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 6) {
                Image(systemName: Toolkit.categorySymbol(item.category))
                Text(Toolkit.categoryLabel(item.category) + (item.pinned ? " · 置顶" : ""))
                Spacer()
                Text("\(item.targetDate) \(Toolkit.weekday(item.targetDate))")
            }
            .font(.caption.weight(.semibold)).foregroundStyle(p.onHero.opacity(0.85))
            Text(item.title).font(.title3.weight(.semibold)).foregroundStyle(p.onHero).lineLimit(2)
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                Text(Toolkit.caption(item.daysLeft)).font(.subheadline).foregroundStyle(p.onHero.opacity(0.85))
                Text(Toolkit.figure(item.daysLeft))
                    .font(.system(size: 56, weight: .bold, design: .rounded)).monospacedDigit()
                    .foregroundStyle(p.onHero).contentTransition(.numericText())
                if item.daysLeft != 0 { Text("天").font(.headline).foregroundStyle(p.onHero.opacity(0.85)) }
            }
            if item.daysLeft >= 0 {
                VStack(alignment: .leading, spacing: 6) {
                    GeometryReader { geo in
                        ZStack(alignment: .leading) {
                            Capsule().fill(p.onHero.opacity(0.22))
                            Capsule().fill(p.onHero).frame(width: max(6, geo.size.width * progress))
                        }
                    }
                    .frame(height: 6)
                    Text("从添加那天算起，已走过 \(Int((progress * 100).rounded()))%")
                        .font(.caption).foregroundStyle(p.onHero.opacity(0.85))
                }
                .accessibilityElement(children: .combine)
            }
            if !item.note.isEmpty {
                Text(item.note).font(.footnote).foregroundStyle(p.onHero.opacity(0.9)).lineLimit(3)
            }
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(LinearGradient(colors: [p.accent, p.accent.opacity(0.76)], startPoint: .topLeading, endPoint: .bottomTrailing),
                    in: RoundedRectangle(cornerRadius: 22, style: .continuous))
        .shadow(color: p.accent.opacity(0.25), radius: 14, y: 6)
        .accessibilityElement(children: .combine)
        .accessibilityHint("点按编辑")
    }
}

private struct CountdownRow: View {
    @Environment(\.palette) private var p
    var item: Countdown
    var body: some View {
        let tint = item.daysLeft < 0 ? p.outline : (item.daysLeft == 0 ? p.warning : p.accent)
        HStack(spacing: 12) {
            IconBadge(symbol: Toolkit.categorySymbol(item.category), tint: item.daysLeft < 0 ? p.outline : p.accent)
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 4) {
                    if item.pinned { Image(systemName: "pin.fill").font(.caption2).foregroundStyle(p.warning) }
                    Text(item.title).foregroundStyle(item.daysLeft < 0 ? p.secondary : p.ink).lineLimit(1)
                }
                Text("\(item.targetDate) \(Toolkit.weekday(item.targetDate)) · \(Toolkit.categoryLabel(item.category))")
                    .font(.footnote).foregroundStyle(p.secondary)
            }
            Spacer(minLength: 8)
            Text(Toolkit.phrase(item.daysLeft)).font(.subheadline.weight(.semibold)).monospacedDigit().foregroundStyle(tint)
        }
        .padding(.horizontal, p.cardInset).padding(.vertical, 12)
        .contentShape(Rectangle())
    }
}

struct CountdownDraft: Identifiable {
    var id: String
    var existing: Countdown?
    var title = ""
    var date = CFDate.calendar.date(byAdding: .day, value: 7, to: CFDate.calendar.startOfDay(for: Date())) ?? Date()
    var category = "exam"
    var note = ""
    var pinned = false

    init() { id = "new-" + UUID().uuidString }
    init(_ item: Countdown) {
        id = item.id; existing = item; title = item.title; category = item.category; note = item.note; pinned = item.pinned
        date = CFDate.day(item.targetDate) ?? Date()
    }
}

private struct CountdownEditor: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p
    @State var draft: CountdownDraft
    var onDone: (String) -> Void
    @State private var busy = false
    @State private var error = ""
    @State private var confirmDelete = false

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("名称，例如 高数期末", text: $draft.title)
                    DatePicker("日期", selection: $draft.date, displayedComponents: .date)
                    Picker("类别", selection: $draft.category) {
                        ForEach(Toolkit.categories) { Text($0.label).tag($0.value) }
                    }
                    .pickerStyle(.segmented)
                    Toggle("置顶到页面主卡", isOn: $draft.pinned)
                }
                Section("备注") {
                    TextField("可选，例如 考场与要带的东西", text: $draft.note, axis: .vertical).lineLimit(2...4)
                }
                if !error.isEmpty { Section { Text(error).foregroundStyle(p.danger).font(.footnote) } }
                if draft.existing != nil {
                    Section { Button("删除这个倒数日", role: .destructive) { confirmDelete = true } }
                }
            }
            .scrollContentBackground(.hidden)
            .background(p.canvas.ignoresSafeArea())
            // 与其他编辑页一致：日期按北京时间显示和保存，避免设备在其他时区时日期差一天。
            .environment(\.timeZone, CFDate.zone)
            .navigationTitle(draft.existing == nil ? "添加倒数日" : "编辑倒数日")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("取消") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    if busy { ProgressView() } else { Button("保存", action: save).bold() }
                }
            }
            .confirmationDialog("删除“\(draft.title)”？", isPresented: $confirmDelete, titleVisibility: .visible) {
                Button("删除", role: .destructive, action: remove)
            }
            .interactiveDismissDisabled(busy)
        }
        .presentationDetents([.medium, .large])
    }

    private func save() {
        error = Toolkit.countdownError(title: draft.title, note: draft.note)
        guard error.isEmpty else { return }
        let body: [String: Any] = ["title": trimmed(draft.title), "target_date": CFDate.dayString(draft.date),
                                   "category": draft.category, "note": trimmed(draft.note), "pinned": draft.pinned]
        busy = true
        Task {
            defer { busy = false }
            do {
                if let existing = draft.existing { _ = try await model.api.updateCountdown(existing.countdownId, body) }
                else { _ = try await model.api.createCountdown(body) }
                onDone(draft.existing == nil ? "已添加倒数日" : "已保存修改"); dismiss()
            } catch { self.error = model.handle(error) }
        }
    }

    private func remove() {
        guard let existing = draft.existing else { return }
        busy = true
        Task {
            defer { busy = false }
            do { try await model.api.deleteCountdown(existing.countdownId); onDone("已删除倒数日"); dismiss() }
            catch { self.error = model.handle(error) }
        }
    }
}

// MARK: - 习惯打卡

struct HabitsView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    @State private var board: HabitBoard?
    @State private var loading = true
    @State private var error = ""
    @State private var editing: HabitDraft?
    @State private var busyCells: Set<String> = []
    @State private var toast = ""

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: p.sectionGap) {
                LoadState(loading: loading && board == nil, error: error) { Task { await load() } }
                if let board {
                    if board.habits.isEmpty {
                        StartHint(symbol: "checkmark.seal", title: "从一个小习惯开始",
                                  detail: "比如背 20 个单词、跑步 3 公里。每周目标可以少于 7 天。",
                                  action: "添加习惯", tint: p.success) { editing = HabitDraft() }
                    } else {
                        summary(board)
                        ForEach(board.habits) { habit in
                            HabitCard(board: board, habit: habit, busyCells: busyCells,
                                      onToggle: { day, done in toggle(habit, day: day, done: done) },
                                      onEdit: { editing = HabitDraft(habit) })
                        }
                    }
                }
            }
            .padding(.horizontal, p.pageInset).padding(.top, 8).padding(.bottom, 32)
        }
        .pageBackground()
        .navigationTitle("习惯打卡")
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button { editing = HabitDraft() } label: { Image(systemName: "plus") }.accessibilityLabel("添加习惯")
            }
        }
        .refreshable { await load() }
        .task { await load() }
        .sheet(item: $editing) { draft in
            HabitEditor(draft: draft) { message in toast = message; Task { await load() } }
        }
        .toast($toast)
        .sensoryFeedback(.success, trigger: toast) { _, new in new.hasPrefix("已打卡") }
    }

    private func summary(_ board: HabitBoard) -> some View {
        let done = board.habits.filter(\.doneToday).count
        return HStack(spacing: 10) {
            StatTile(value: "\(done)/\(board.habits.count)", label: "今日完成", symbol: "checkmark.circle.fill",
                     tint: done == board.habits.count ? p.success : p.accent)
            StatTile(value: "\(board.habits.map(\.streak).max() ?? 0)", label: "最长连续", symbol: "flame.fill", tint: p.warning)
            StatTile(value: "\(board.habits.map(\.totalDone).reduce(0, +))", label: "累计打卡", symbol: "calendar", tint: p.courseTint)
        }
    }

    private func load() async {
        loading = true; defer { loading = false }
        do { board = try await model.api.habits(); error = "" } catch { self.error = model.handle(error) }
    }

    private func toggle(_ habit: Habit, day: String, done: Bool) {
        let key = habit.id + day
        guard !busyCells.contains(key) else { return }
        busyCells.insert(key)
        Task {
            defer { busyCells.remove(key) }
            do {
                let updated = try await model.api.setCheckin(habit.habitId, day: day, done: done)
                withAnimation(model.animation) {
                    if var current = board, let i = current.habits.firstIndex(where: { $0.id == updated.id }) {
                        current.habits[i] = updated; board = current
                    }
                }
                if day == board?.today { toast = done ? "已打卡：\(habit.title)" : "已取消今天的打卡" }
            } catch { toast = model.handle(error) }
        }
    }
}

private struct HabitCard: View {
    @Environment(\.palette) private var p
    var board: HabitBoard
    var habit: Habit
    var busyCells: Set<String>
    var onToggle: (String, Bool) -> Void
    var onEdit: () -> Void

    var body: some View {
        let tint = p.hue(habit.hue)
        Card {
            VStack(alignment: .leading, spacing: 14) {
                HStack(spacing: 12) {
                    VStack(alignment: .leading, spacing: 3) {
                        Text(habit.title).font(.headline).foregroundStyle(p.ink).lineLimit(1)
                        Text("\(Toolkit.streakLabel(habit)) · 本周 \(habit.weekDone)/\(habit.weeklyTarget) \(habit.weeklyTarget == 7 ? "天" : "次")")
                            .font(.footnote).foregroundStyle(p.secondary)
                    }
                    Spacer()
                    Button(action: onEdit) {
                        Image(systemName: "ellipsis").foregroundStyle(p.outline).frame(width: 32, height: 32).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain).accessibilityLabel("编辑「\(habit.title)」")
                    todayButton(tint)
                }
                ProgressView(value: Toolkit.weekProgress(habit)).tint(tint)
                    .accessibilityLabel("本周进度 \(habit.weekDone)/\(habit.weeklyTarget)")
                grid(tint)
            }
        }
    }

    private func todayButton(_ tint: Color) -> some View {
        let busy = busyCells.contains(habit.id + board.today)
        return Button { onToggle(board.today, !habit.doneToday) } label: {
            ZStack {
                Circle().fill(habit.doneToday ? tint : tint.opacity(0.12))
                if busy { ProgressView().tint(habit.doneToday ? p.onAccent : tint) }
                else {
                    Image(systemName: "checkmark").font(.system(size: 18, weight: .bold))
                        .foregroundStyle(habit.doneToday ? p.onAccent : tint)
                        .symbolEffect(.bounce, value: habit.doneToday)
                }
            }
            .frame(width: 46, height: 46)
        }
        .buttonStyle(.plain)
        .disabled(busy)
        .accessibilityLabel(habit.doneToday ? "取消今天的打卡" : "今天打卡")
    }

    private func grid(_ tint: Color) -> some View {
        let weeks = Toolkit.weeks(board: board, habit: habit)
        return VStack(spacing: 6) {
            HStack(spacing: 6) {
                ForEach(Toolkit.weekdays, id: \.self) { Text($0).font(.caption2).foregroundStyle(p.outline).frame(maxWidth: .infinity) }
            }
            ForEach(weeks.indices, id: \.self) { week in
                HStack(spacing: 6) {
                    ForEach(weeks[week]) { cell in
                        Button { onToggle(cell.day, !cell.done) } label: {
                            RoundedRectangle(cornerRadius: 6, style: .continuous)
                                .fill(cell.done ? tint : (cell.future ? Color.clear : p.line.opacity(p.isDark ? 0.8 : 0.45)))
                                .overlay(RoundedRectangle(cornerRadius: 6, style: .continuous)
                                    .stroke(cell.today ? tint : (cell.future ? p.line : .clear), lineWidth: cell.today ? 2 : 1))
                                .frame(height: 20).frame(maxWidth: .infinity)
                                .opacity(busyCells.contains(habit.id + cell.day) ? 0.4 : 1)
                        }
                        .buttonStyle(.plain)
                        .disabled(!cell.editable)
                        .accessibilityLabel("\(cell.day)\(cell.done ? "，已打卡" : "，未打卡")")
                    }
                }
            }
        }
    }
}

struct HabitDraft: Identifiable {
    var id: String
    var existing: Habit?
    var title = ""
    var hue = 1
    var weeklyTarget = 7
    init() { id = "new-" + UUID().uuidString }
    init(_ habit: Habit) { id = habit.id; existing = habit; title = habit.title; hue = habit.hue; weeklyTarget = habit.weeklyTarget }
}

private struct HabitEditor: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p
    @State var draft: HabitDraft
    var onDone: (String) -> Void
    @State private var busy = false
    @State private var error = ""
    @State private var confirmDelete = false

    var body: some View {
        NavigationStack {
            Form {
                Section { TextField("习惯名称，例如 背 20 个单词", text: $draft.title) }
                Section("颜色") {
                    HStack(spacing: 12) {
                        ForEach(1...6, id: \.self) { hue in
                            Button { draft.hue = hue } label: {
                                Circle().fill(p.hue(hue)).frame(width: 32, height: 32)
                                    .overlay { if draft.hue == hue { Image(systemName: "checkmark").font(.caption.bold()).foregroundStyle(p.onAccent) } }
                                    .overlay(Circle().stroke(p.ink.opacity(draft.hue == hue ? 0.35 : 0), lineWidth: 2).padding(-3))
                            }
                            .buttonStyle(.plain)
                            .accessibilityLabel("颜色 \(hue)\(draft.hue == hue ? "，已选中" : "")")
                        }
                    }
                    .padding(.vertical, 4)
                }
                Section {
                    Picker("每周目标", selection: $draft.weeklyTarget) {
                        ForEach(1...7, id: \.self) { Text($0 == 7 ? "每天" : "\($0) 次").tag($0) }
                    }
                } footer: { Text("本周完成次数达到目标即算达成，不必每天都打卡。") }
                if !error.isEmpty { Section { Text(error).foregroundStyle(p.danger).font(.footnote) } }
                if draft.existing != nil {
                    Section { Button("删除这个习惯", role: .destructive) { confirmDelete = true } }
                }
            }
            .scrollContentBackground(.hidden)
            .background(p.canvas.ignoresSafeArea())
            .navigationTitle(draft.existing == nil ? "添加习惯" : "编辑习惯")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("取消") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    if busy { ProgressView() } else { Button("保存", action: save).bold() }
                }
            }
            .confirmationDialog("删除“\(draft.title)”？", isPresented: $confirmDelete, titleVisibility: .visible) {
                Button("删除", role: .destructive, action: remove)
            } message: { Text("打卡记录会一起删除。") }
            .interactiveDismissDisabled(busy)
        }
        .presentationDetents([.medium, .large])
    }

    private func save() {
        error = Toolkit.habitError(title: draft.title)
        guard error.isEmpty else { return }
        let body: [String: Any] = ["title": trimmed(draft.title), "hue": draft.hue, "weekly_target": draft.weeklyTarget]
        busy = true
        Task {
            defer { busy = false }
            do {
                if let existing = draft.existing { _ = try await model.api.updateHabit(existing.habitId, body) }
                else { _ = try await model.api.createHabit(body) }
                onDone(draft.existing == nil ? "已添加习惯" : "已保存修改"); dismiss()
            } catch { self.error = model.handle(error) }
        }
    }

    private func remove() {
        guard let existing = draft.existing else { return }
        busy = true
        Task {
            defer { busy = false }
            do { try await model.api.deleteHabit(existing.habitId); onDone("已删除习惯"); dismiss() }
            catch { self.error = model.handle(error) }
        }
    }
}

// MARK: - 成绩与 GPA

struct GradesView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    @AppStorage("campusflowGradeScale") private var scale = "five"
    @State private var book: GradeBook?
    @State private var semester = ""
    @State private var loading = true
    @State private var error = ""
    @State private var editing: GradeDraft?
    @State private var toast = ""
    @State private var target = ""
    @State private var futureCredits = ""

    private var courses: [GradeCourse] {
        guard let book else { return [] }
        return semester.isEmpty ? book.courses : book.courses.filter { $0.semester == semester }
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: p.sectionGap) {
                LoadState(loading: loading && book == nil, error: error) { Task { await load() } }
                if let book {
                    summary(book)
                    Picker("绩点换算", selection: $scale) {
                        ForEach(Toolkit.scales) { Text($0.label).tag($0.value) }
                    }
                    .pickerStyle(.segmented)
                    if book.courses.isEmpty {
                        StartHint(symbol: "graduationcap", title: "录入第一门课的成绩",
                                  detail: "按学分加权计算 GPA 与平均分，可在五分制、标准 4.0、北大 4.0 间切换。",
                                  action: "添加成绩", tint: p.courseTint) { editing = GradeDraft(semester: semester) }
                    } else {
                        if book.semesters.count > 1 {
                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(spacing: 8) {
                                    ChipButton(title: "全部", selected: semester.isEmpty) { semester = "" }
                                    ForEach(book.semesters, id: \.semester) { s in
                                        ChipButton(title: s.semester, selected: semester == s.semester) { semester = s.semester }
                                    }
                                }
                            }
                        }
                        courseList
                        estimator(book)
                    }
                }
            }
            .padding(.horizontal, p.pageInset).padding(.top, 8).padding(.bottom, 32)
            .animation(model.animation, value: semester)
        }
        .scrollDismissesKeyboard(.interactively)
        .pageBackground()
        .navigationTitle("成绩 GPA")
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button { editing = GradeDraft(semester: semester.isEmpty ? (book?.courses.last?.semester ?? "") : semester) } label: {
                    Image(systemName: "plus")
                }
                .accessibilityLabel("添加成绩")
            }
        }
        .refreshable { await load() }
        .task(id: scale) { await load() }
        .sheet(item: $editing) { draft in
            GradeEditor(draft: draft, semesters: book?.semesters.map(\.semester) ?? []) { message in
                toast = message; Task { await load() }
            }
        }
        .toast($toast)
    }

    private func summary(_ book: GradeBook) -> some View {
        let totals = Toolkit.totals(book, semester: semester)
        return HStack(alignment: .bottom, spacing: 16) {
            VStack(alignment: .leading, spacing: 2) {
                Text(semester.isEmpty ? "总 GPA" : "\(semester) GPA").font(.subheadline).foregroundStyle(p.onHero.opacity(0.85))
                Text(Toolkit.gpaText(totals.gpa)).font(.system(size: 48, weight: .bold, design: .rounded)).monospacedDigit()
                    .foregroundStyle(p.onHero).contentTransition(.numericText())
                Text("满分 \(Int(Toolkit.scaleMax(book.scale))) · \(Toolkit.scaleLabel(book.scale))")
                    .font(.caption).foregroundStyle(p.onHero.opacity(0.85))
            }
            Spacer()
            VStack(alignment: .trailing, spacing: 6) {
                metric("加权平均", Toolkit.averageText(totals.average))
                metric("计入学分", Toolkit.creditText(totals.credits))
                metric("课程", "\(totals.courses) 门")
            }
        }
        .padding(20)
        .background(LinearGradient(colors: [p.courseTint, p.courseTint.opacity(0.76)], startPoint: .topLeading, endPoint: .bottomTrailing),
                    in: RoundedRectangle(cornerRadius: 22, style: .continuous))
        .shadow(color: p.courseTint.opacity(0.25), radius: 14, y: 6)
        .accessibilityElement(children: .combine)
    }

    private func metric(_ label: String, _ value: String) -> some View {
        HStack(spacing: 6) {
            Text(label).font(.caption).foregroundStyle(p.onHero.opacity(0.8))
            Text(value).font(.subheadline.weight(.semibold)).monospacedDigit().foregroundStyle(p.onHero)
        }
    }

    private var courseList: some View {
        Card(padding: 0) {
            ForEach(Array(courses.enumerated()), id: \.element.id) { index, course in
                if index > 0 { Divider().padding(.leading, p.cardInset) }
                Button { editing = GradeDraft(course) } label: {
                    HStack(spacing: 12) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(course.title).foregroundStyle(course.counted ? p.ink : p.secondary).lineLimit(1)
                            Text("\(course.semester) · \(Toolkit.creditText(course.credit)) 学分\(course.counted ? "" : " · 不计入")")
                                .font(.footnote).foregroundStyle(p.secondary)
                        }
                        Spacer(minLength: 8)
                        VStack(alignment: .trailing, spacing: 2) {
                            Text(Toolkit.scoreText(course.score)).font(.body.weight(.semibold)).monospacedDigit()
                                .foregroundStyle(course.score < 60 ? p.danger : p.ink)
                            Text("绩点 " + Toolkit.gpaText(course.gradePoint)).font(.caption).monospacedDigit().foregroundStyle(p.secondary)
                        }
                    }
                    .padding(.horizontal, p.cardInset).padding(.vertical, 12)
                    .contentShape(Rectangle())
                }
                .buttonStyle(PressableRowStyle())
            }
        }
    }

    private func estimator(_ book: GradeBook) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: "目标测算")
            Card {
                VStack(alignment: .leading, spacing: 12) {
                    HStack(spacing: 12) {
                        FieldBox(label: "目标总绩点") {
                            TextField("如 \(book.scale == "five" ? "4.0" : "3.5")", text: $target).keyboardType(.decimalPad)
                        }
                        FieldBox(label: "后续还要修的学分") {
                            TextField("如 40", text: $futureCredits).keyboardType(.decimalPad)
                        }
                    }
                    if !target.isEmpty || !futureCredits.isEmpty {
                        Label(Toolkit.targetEstimate(book.overall, scale: book.scale, target: target, credits: futureCredits),
                              systemImage: "scope")
                            .font(.subheadline).foregroundStyle(p.ink)
                    } else {
                        Text("按当前全部计入课程估算后续需要的平均绩点。").font(.footnote).foregroundStyle(p.secondary)
                    }
                }
            }
        }
    }

    private func load() async {
        loading = true; defer { loading = false }
        do {
            let next = try await model.api.grades(scale: scale)
            book = next; error = ""
            if !semester.isEmpty, !next.semesters.contains(where: { $0.semester == semester }) { semester = "" }
        } catch { self.error = model.handle(error) }
    }
}

struct GradeDraft: Identifiable {
    var id: String
    var existing: GradeCourse?
    var semester = ""
    var title = ""
    var credit = ""
    var score = ""
    var counted = true
    init(semester: String) { id = "new-" + UUID().uuidString; self.semester = semester }
    init(_ course: GradeCourse) {
        id = course.id; existing = course; semester = course.semester; title = course.title; counted = course.counted
        credit = Toolkit.creditText(course.credit)
        score = course.score == course.score.rounded() ? String(Int(course.score)) : String(course.score)
    }
}

private struct GradeEditor: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p
    @State var draft: GradeDraft
    var semesters: [String]
    var onDone: (String) -> Void
    @State private var busy = false
    @State private var error = ""
    @State private var confirmDelete = false

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("学期，例如 大一上", text: $draft.semester)
                    if !semesters.isEmpty {
                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack(spacing: 8) {
                                ForEach(semesters, id: \.self) { s in
                                    ChipButton(title: s, selected: draft.semester == s, tint: p.courseTint) { draft.semester = s }
                                }
                            }
                        }
                    }
                    TextField("课程名称", text: $draft.title)
                    TextField("学分，例如 3", text: $draft.credit).keyboardType(.decimalPad)
                } header: { Text("课程") }
                Section {
                    TextField("百分制分数，0–100", text: $draft.score).keyboardType(.decimalPad)
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 8) {
                            ForEach(Toolkit.levels) { level in
                                ChipButton(title: level.label, selected: draft.score == level.value, tint: p.courseTint) { draft.score = level.value }
                            }
                        }
                    }
                    Toggle("计入 GPA", isOn: $draft.counted)
                } header: { Text("成绩") } footer: { Text("等级制成绩可点选换算为百分制；公选课等不计入的课程关闭“计入 GPA”。") }
                if !error.isEmpty { Section { Text(error).foregroundStyle(p.danger).font(.footnote) } }
                if draft.existing != nil {
                    Section { Button("删除这门课", role: .destructive) { confirmDelete = true } }
                }
            }
            .scrollContentBackground(.hidden)
            .background(p.canvas.ignoresSafeArea())
            .navigationTitle(draft.existing == nil ? "添加成绩" : "编辑成绩")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("取消") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    if busy { ProgressView() } else { Button("保存", action: save).bold() }
                }
            }
            .confirmationDialog("删除“\(draft.title)”？", isPresented: $confirmDelete, titleVisibility: .visible) {
                Button("删除", role: .destructive, action: remove)
            }
            .interactiveDismissDisabled(busy)
        }
    }

    private func save() {
        error = Toolkit.gradeError(semester: draft.semester, title: draft.title, credit: draft.credit, score: draft.score)
        guard error.isEmpty, let credit = Toolkit.number(draft.credit), let score = Toolkit.number(draft.score) else { return }
        let body: [String: Any] = ["semester": trimmed(draft.semester), "title": trimmed(draft.title),
                                   "credit": credit, "score": score, "counted": draft.counted]
        busy = true
        Task {
            defer { busy = false }
            do {
                if let existing = draft.existing { _ = try await model.api.updateGrade(existing.gradeId, body) }
                else { _ = try await model.api.createGrade(body) }
                onDone(draft.existing == nil ? "已添加成绩" : "已保存修改"); dismiss()
            } catch { self.error = model.handle(error) }
        }
    }

    private func remove() {
        guard let existing = draft.existing else { return }
        busy = true
        Task {
            defer { busy = false }
            do { try await model.api.deleteGrade(existing.gradeId); onDone("已删除成绩"); dismiss() }
            catch { self.error = model.handle(error) }
        }
    }
}

// MARK: - 课后回忆卡

struct RecallView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    @State private var deck: RecallDeck?
    @State private var loading = true
    @State private var error = ""
    @State private var flipped = false
    @State private var reviewing = false
    @State private var editing: RecallDraft?
    @State private var toast = ""

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: p.sectionGap) {
                LoadState(loading: loading && deck == nil, error: error) { Task { await load(keepError: false) } }
                if let deck {
                    progress(deck)
                    if let card = deck.due.first {
                        RecallFlipCard(card: card, flipped: flipped) {
                            withAnimation(model.reduceMotion ? nil : .spring(duration: 0.45)) { flipped.toggle() }
                        }
                        .id(card.id)
                        .transition(.asymmetric(insertion: .move(edge: .trailing).combined(with: .opacity),
                                                removal: .move(edge: .leading).combined(with: .opacity)))
                        if flipped { grades(card).transition(.opacity) }
                        else {
                            Text("先在心里回答，再点按卡片翻面核对。").font(.footnote).foregroundStyle(p.secondary)
                                .frame(maxWidth: .infinity)
                        }
                    } else if deck.total == 0 {
                        StartHint(symbol: "rectangle.on.rectangle.angled", title: "下课后写一个问题",
                                  detail: "每节课记一个关键问题，按 1、2、4、7、15… 天的间隔回来复习，考前不用从头翻笔记。",
                                  action: "写第一张回忆卡", tint: p.courseTint) { editing = RecallDraft() }
                    } else {
                        doneCard(deck)
                    }
                    if !deck.cards.isEmpty { cardList(deck) }
                }
            }
            .padding(.horizontal, p.pageInset).padding(.top, 8).padding(.bottom, 32)
        }
        .pageBackground()
        .navigationTitle("回忆卡")
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button { editing = RecallDraft() } label: { Image(systemName: "plus") }.accessibilityLabel("写回忆卡")
            }
        }
        .refreshable { await load(keepError: false) }
        .task { await load(keepError: false) }
        .sheet(item: $editing) { draft in
            RecallEditor(draft: draft, used: Toolkit.recentCourses(deck?.cards ?? [])) { message in
                toast = message; Task { await load(keepError: false) }
            }
        }
        .toast($toast)
        .sensoryFeedback(.success, trigger: deck?.reviewedToday ?? 0)
    }

    private func progress(_ deck: RecallDeck) -> some View {
        Card {
            VStack(alignment: .leading, spacing: 10) {
                HStack(alignment: .firstTextBaseline) {
                    Text(deck.dueCount > 0 ? "今天还要复习 \(deck.dueCount) 张" : "今天的复习已完成")
                        .font(.headline).foregroundStyle(p.ink)
                    Spacer()
                    Text("已复习 \(deck.reviewedToday)").font(.subheadline).monospacedDigit().foregroundStyle(p.secondary)
                }
                ProgressView(value: Toolkit.sessionProgress(deck)).tint(p.courseTint)
                HStack(spacing: 16) {
                    Label("共 \(deck.total) 张", systemImage: "square.stack")
                    Label("已掌握 \(deck.mastered)", systemImage: "checkmark.seal")
                }
                .font(.footnote).foregroundStyle(p.secondary)
            }
        }
    }

    private func grades(_ card: RecallCard) -> some View {
        HStack(spacing: 8) {
            ForEach(Toolkit.recallGrades) { grade in
                let tint: Color = switch grade.value {
                case "again": p.danger
                case "hard": p.warning
                case "good": p.accent
                default: p.success
                }
                Button { review(card, grade: grade.value) } label: {
                    VStack(spacing: 2) {
                        Text(grade.label).font(.subheadline.weight(.semibold))
                        Text(Toolkit.dayCount(Toolkit.recallNextDays(stage: card.stage, grade: grade.value)))
                            .font(.caption2).opacity(0.85)
                    }
                    .foregroundStyle(tint)
                    .frame(maxWidth: .infinity, minHeight: 54)
                    .background(tint.opacity(0.12), in: RoundedRectangle(cornerRadius: p.controlRadius, style: .continuous))
                }
                .buttonStyle(.plain)
                .disabled(reviewing)
                .accessibilityLabel("\(grade.label)，\(Toolkit.dayCount(Toolkit.recallNextDays(stage: card.stage, grade: grade.value)))再复习")
            }
        }
        .opacity(reviewing ? 0.5 : 1)
    }

    private func doneCard(_ deck: RecallDeck) -> some View {
        let next = deck.cards.filter { $0.dueInDays > 0 }.min { $0.dueInDays < $1.dueInDays }
        return HStack(spacing: 12) {
            IconBadge(symbol: "checkmark.circle.fill", tint: p.success, size: 44)
            VStack(alignment: .leading, spacing: 3) {
                Text("今天没有待复习的卡片").font(.headline).foregroundStyle(p.ink)
                Text(next.map { "下一张在\(Toolkit.dayCount($0.dueInDays))：\($0.prompt)" } ?? "下课后写一张新卡，明天就会出现在这里。")
                    .font(.subheadline).foregroundStyle(p.secondary).lineLimit(2)
            }
            Spacer(minLength: 0)
        }
        .padding(p.cardInset)
        .background(p.surface, in: RoundedRectangle(cornerRadius: p.cardRadius, style: .continuous))
    }

    private func cardList(_ deck: RecallDeck) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: "全部卡片")
            Card(padding: 0) {
                ForEach(Array(deck.cards.enumerated()), id: \.element.id) { index, card in
                    if index > 0 { Divider().padding(.leading, p.cardInset) }
                    Button { editing = RecallDraft(card) } label: {
                        HStack(spacing: 12) {
                            VStack(alignment: .leading, spacing: 3) {
                                Text(card.prompt).foregroundStyle(p.ink).lineLimit(2)
                                Text([card.course, Toolkit.stageLabel(card)].filter { !$0.isEmpty }.joined(separator: " · "))
                                    .font(.footnote).foregroundStyle(p.secondary)
                            }
                            Spacer(minLength: 8)
                            Text(Toolkit.dayCount(card.dueInDays)).font(.footnote.weight(.semibold))
                                .foregroundStyle(card.dueInDays <= 0 ? p.warning : (card.stage >= Toolkit.masteredStage ? p.success : p.secondary))
                        }
                        .padding(.horizontal, p.cardInset).padding(.vertical, 12)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(PressableRowStyle())
                }
            }
        }
    }

    /// 复习失败后重新读取时保留错误提示，避免提示一闪而过。
    private func load(keepError: Bool) async {
        loading = true; defer { loading = false }
        do {
            deck = try await model.api.recallDeck()
            if !keepError { error = "" }
        } catch { self.error = model.handle(error) }
    }

    private func review(_ card: RecallCard, grade: String) {
        guard !reviewing else { return }
        reviewing = true
        Task {
            defer { reviewing = false }
            do {
                let updated = try await model.api.reviewRecallCard(card.cardId, grade: grade)
                withAnimation(model.reduceMotion ? nil : .snappy(duration: 0.35)) {
                    if let current = deck { deck = Toolkit.applyReview(current, updated) }
                    flipped = false
                }
                toast = "已安排\(Toolkit.dayCount(updated.dueInDays))再复习"
            } catch {
                self.error = model.handle(error)
                await load(keepError: true)
            }
        }
    }
}

private struct RecallFlipCard: View {
    @Environment(\.palette) private var p
    var card: RecallCard
    var flipped: Bool
    var onFlip: () -> Void

    var body: some View {
        ZStack {
            face(front: true).opacity(flipped ? 0 : 1)
            face(front: false).opacity(flipped ? 1 : 0).rotation3DEffect(.degrees(180), axis: (x: 0, y: 1, z: 0))
        }
        .rotation3DEffect(.degrees(flipped ? 180 : 0), axis: (x: 0, y: 1, z: 0), perspective: 0.6)
        .onTapGesture(perform: onFlip)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(flipped ? "答案：\(card.answer.isEmpty ? "未填写" : card.answer)" : "问题：\(card.prompt)")
        .accessibilityHint(flipped ? "点按翻回问题" : "点按查看答案")
        .accessibilityAddTraits(.isButton)
    }

    private func face(front: Bool) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                if !card.course.isEmpty { Pill(text: card.course, tint: p.courseTint) }
                Pill(text: Toolkit.stageLabel(card))
                Spacer()
                Text(front ? "问题" : "答案").font(.caption.weight(.semibold)).foregroundStyle(front ? p.courseTint : p.success)
            }
            Spacer(minLength: 0)
            if front {
                Text(card.prompt).font(.title3.weight(.semibold)).foregroundStyle(p.ink)
            } else if card.answer.isEmpty {
                Text("这张卡没有写答案，回想要点后按记忆程度评分。").font(.body).foregroundStyle(p.secondary)
            } else {
                Text(card.answer).font(.body).foregroundStyle(p.ink)
            }
            Spacer(minLength: 0)
            HStack {
                Image(systemName: "hand.tap")
                Text(front ? "想好了再点按翻面" : "点按翻回问题")
                if card.lapses > 0 { Spacer(); Text("忘过 \(card.lapses) 次") }
            }
            .font(.caption).foregroundStyle(p.outline)
        }
        .padding(20)
        .frame(maxWidth: .infinity, minHeight: 220, alignment: .leading)
        .background(p.surface, in: RoundedRectangle(cornerRadius: 22, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous)
            .stroke((front ? p.courseTint : p.success).opacity(0.35), lineWidth: 1.5))
        .shadow(color: p.shadow, radius: 12, y: 4)
    }
}

struct RecallDraft: Identifiable {
    var id: String
    var existing: RecallCard?
    var course = ""
    var prompt = ""
    var answer = ""
    init() { id = "new-" + UUID().uuidString }
    init(_ card: RecallCard) { id = card.id; existing = card; course = card.course; prompt = card.prompt; answer = card.answer }
}

private struct RecallEditor: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p
    @State var draft: RecallDraft
    var used: [String]
    var onDone: (String) -> Void
    @State private var choices: [String] = []
    @State private var busy = false
    @State private var error = ""
    @State private var confirmDelete = false

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("课程（可选）", text: $draft.course)
                    if !choices.isEmpty {
                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack(spacing: 8) {
                                ForEach(choices, id: \.self) { name in
                                    ChipButton(title: name, selected: draft.course == name, tint: p.courseTint) {
                                        draft.course = draft.course == name ? "" : name
                                    }
                                }
                            }
                        }
                    }
                } header: { Text("课程") } footer: {
                    if draft.existing == nil { Text("刚上完的课排在最前。") }
                }
                Section("问题") {
                    TextField("例如：红黑树插入最多旋转几次？", text: $draft.prompt, axis: .vertical).lineLimit(2...5)
                }
                Section {
                    TextField("答案或要点（可选）", text: $draft.answer, axis: .vertical).lineLimit(2...8)
                } header: { Text("答案") } footer: {
                    if let card = draft.existing {
                        Text("已复习 \(card.reviews) 次 · 下次复习：\(Toolkit.dayCount(card.dueInDays))（\(card.dueOn)）")
                    } else {
                        Text("新卡明天第一次出现，之后按记忆程度延长间隔。")
                    }
                }
                if !error.isEmpty { Section { Text(error).foregroundStyle(p.danger).font(.footnote) } }
                if draft.existing != nil {
                    Section { Button("删除这张卡", role: .destructive) { confirmDelete = true } }
                }
            }
            .scrollContentBackground(.hidden)
            .background(p.canvas.ignoresSafeArea())
            .navigationTitle(draft.existing == nil ? "写回忆卡" : "编辑回忆卡")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("取消") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    if busy { ProgressView() } else { Button("保存", action: save).bold() }
                }
            }
            .confirmationDialog("删除这张回忆卡？", isPresented: $confirmDelete, titleVisibility: .visible) {
                Button("删除", role: .destructive, action: remove)
            } message: { Text("复习记录会一起删除。") }
            .interactiveDismissDisabled(busy)
            .task { await loadChoices() }
        }
    }

    private func loadChoices() async {
        let entries = (try? await model.api.timetable().entries) ?? []
        let now = Date()
        choices = Toolkit.courseChoices(entries: entries, today: CFDate.dayString(now), now: CFDate.time(now), used: used)
        if draft.existing == nil, draft.course.isEmpty, let first = choices.first,
           entries.contains(where: { $0.date == CFDate.dayString(now) && $0.title == first && $0.startTime <= CFDate.time(now) }) {
            draft.course = first
        }
    }

    private func save() {
        error = Toolkit.recallError(prompt: draft.prompt, answer: draft.answer, course: draft.course)
        guard error.isEmpty else { return }
        let body: [String: Any] = ["course": trimmed(draft.course), "prompt": trimmed(draft.prompt), "answer": trimmed(draft.answer)]
        busy = true
        Task {
            defer { busy = false }
            do {
                if let existing = draft.existing { _ = try await model.api.updateRecallCard(existing.cardId, body) }
                else { _ = try await model.api.createRecallCard(body) }
                onDone(draft.existing == nil ? "已添加回忆卡，明天开始复习" : "已保存修改"); dismiss()
            } catch { self.error = model.handle(error) }
        }
    }

    private func remove() {
        guard let existing = draft.existing else { return }
        busy = true
        Task {
            defer { busy = false }
            do { try await model.api.deleteRecallCard(existing.cardId); onDone("已删除回忆卡"); dismiss() }
            catch { self.error = model.handle(error) }
        }
    }
}

// MARK: - 今日页的学习工具概览

struct StudyGlanceSection: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    @State private var countdown: Countdown?
    @State private var board: HabitBoard?
    @State private var deck: RecallDeck?
    @State private var busyHabit: String?
    @State private var loaded = false

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: "学习工具")
            HStack(alignment: .top, spacing: 10) {
                NavigationLink(value: StudyRoute.countdowns) { countdownTile }.buttonStyle(.plain)
                NavigationLink(value: StudyRoute.recall) { recallTile }.buttonStyle(.plain)
            }
            habitsStrip
        }
        .onAppear { Task { await load() } }
    }

    private func tile<Content: View>(symbol: String, title: String, tint: Color, @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 6) {
                Image(systemName: symbol).foregroundStyle(tint)
                Text(title).foregroundStyle(p.secondary)
                Spacer(minLength: 0)
                Image(systemName: "chevron.right").font(.caption2.weight(.semibold)).foregroundStyle(p.outline.opacity(0.7))
            }
            .font(.footnote.weight(.medium))
            content()
        }
        .padding(14)
        .frame(maxWidth: .infinity, minHeight: 112, alignment: .topLeading)
        .background(p.surface, in: RoundedRectangle(cornerRadius: p.cardRadius, style: .continuous))
        .shadow(color: p.shadow, radius: 6, y: 2)
    }

    private var countdownTile: some View {
        tile(symbol: "calendar.badge.clock", title: "倒数日", tint: p.accent) {
            if let countdown {
                Text(countdown.title).font(.subheadline.weight(.semibold)).foregroundStyle(p.ink).lineLimit(1)
                HStack(alignment: .firstTextBaseline, spacing: 3) {
                    Text(Toolkit.figure(countdown.daysLeft)).font(.system(size: 30, weight: .bold, design: .rounded))
                        .monospacedDigit().foregroundStyle(p.accent)
                    if countdown.daysLeft != 0 { Text("天").font(.footnote).foregroundStyle(p.secondary) }
                }
            } else {
                Text(loaded ? "记下考试或截止日期" : "正在读取…").font(.subheadline).foregroundStyle(p.secondary)
            }
        }
        .accessibilityElement(children: .combine)
    }

    private var recallTile: some View {
        tile(symbol: "rectangle.on.rectangle.angled", title: "回忆卡", tint: p.courseTint) {
            if let deck, deck.dueCount > 0 {
                Text(deck.due.first?.prompt ?? "").font(.subheadline.weight(.semibold)).foregroundStyle(p.ink).lineLimit(2)
                Text("待复习 \(deck.dueCount) 张").font(.footnote.weight(.semibold)).foregroundStyle(p.courseTint)
            } else if let deck, deck.total > 0 {
                Text("今天已复习完").font(.subheadline.weight(.semibold)).foregroundStyle(p.ink)
                Text("共 \(deck.total) 张 · 已掌握 \(deck.mastered)").font(.footnote).foregroundStyle(p.secondary)
            } else {
                Text(loaded ? "下课后写一个问题，按间隔复习" : "正在读取…").font(.subheadline).foregroundStyle(p.secondary)
            }
        }
        .accessibilityElement(children: .combine)
    }

    @ViewBuilder
    private var habitsStrip: some View {
        Card(padding: 0) {
            NavigationLink(value: StudyRoute.habits) {
                HStack(spacing: 8) {
                    Image(systemName: "checkmark.seal.fill").foregroundStyle(p.success)
                    Text("今日习惯").foregroundStyle(p.ink)
                    Spacer()
                    if let board, !board.habits.isEmpty {
                        Text("\(board.habits.filter(\.doneToday).count)/\(board.habits.count)").monospacedDigit().foregroundStyle(p.secondary)
                    }
                    Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(p.outline.opacity(0.7))
                }
                .font(.subheadline.weight(.medium))
                .padding(.horizontal, p.cardInset).padding(.vertical, 12)
                .contentShape(Rectangle())
            }
            .buttonStyle(PressableRowStyle())
            if let board, !board.habits.isEmpty {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 8) {
                        ForEach(board.habits) { habit in habitChip(habit, today: board.today) }
                    }
                    .padding(.horizontal, p.cardInset).padding(.bottom, 12)
                }
            } else if loaded {
                NavigationLink(value: StudyRoute.habits) {
                    Text("添加一个想坚持的小习惯，每天在这里一键打卡。").font(.footnote).foregroundStyle(p.secondary)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal, p.cardInset).padding(.bottom, 12)
                }
                .buttonStyle(.plain)
            }
        }
    }

    private func habitChip(_ habit: Habit, today: String) -> some View {
        let tint = p.hue(habit.hue)
        return Button { toggle(habit, today: today) } label: {
            HStack(spacing: 6) {
                if busyHabit == habit.id { ProgressView().controlSize(.mini) }
                else { Image(systemName: habit.doneToday ? "checkmark.circle.fill" : "circle") }
                Text(habit.title).lineLimit(1)
            }
            .font(.subheadline.weight(.medium))
            .foregroundStyle(habit.doneToday ? p.onAccent : tint)
            .padding(.horizontal, 12).frame(minHeight: 34)
            .background(habit.doneToday ? tint : tint.opacity(0.12), in: Capsule())
        }
        .buttonStyle(.plain)
        .disabled(busyHabit != nil)
        .sensoryFeedback(.success, trigger: habit.doneToday) { _, new in new }
        .accessibilityLabel(habit.doneToday ? "\(habit.title)，今天已打卡，点按取消" : "\(habit.title)，点按打卡")
    }

    private func load() async {
        async let c = try? model.api.countdowns()
        async let h = try? model.api.habits()
        async let r = try? model.api.recallDeck()
        let (countdowns, habits, recall) = await (c, h, r)
        withAnimation(model.animation) {
            countdown = countdowns.flatMap(Toolkit.nearest)
            board = habits
            deck = recall
            loaded = true
        }
    }

    private func toggle(_ habit: Habit, today: String) {
        guard busyHabit == nil else { return }
        busyHabit = habit.id
        Task {
            defer { busyHabit = nil }
            guard let updated = try? await model.api.setCheckin(habit.habitId, day: today, done: !habit.doneToday) else { return }
            withAnimation(model.animation) {
                if var current = board, let i = current.habits.firstIndex(where: { $0.id == updated.id }) {
                    current.habits[i] = updated; board = current
                }
            }
        }
    }
}
