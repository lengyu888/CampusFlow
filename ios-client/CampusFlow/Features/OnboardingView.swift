import SwiftUI

/// 对应鸿蒙端 OnboardingPage.ets：学校/校区/学期 → 校园地点 → 手动连续录课 → 确认保存。
struct OnboardingView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p

    @State private var step = 0
    @State private var school = "杭州电子科技大学"
    @State private var campus = "下沙校区"
    @State private var semester = "2026-2027 第一学期"
    @State private var places: [CampusPlaceInput] = []
    @State private var packageNote = ""
    @State private var customPlace = ""
    @State private var entries: [TimetableEntry] = []
    @State private var revision = ""
    @State private var busy = false
    @State private var error = ""
    @State private var editorOpen = false

    private let titles = ["学校与学期", "校园地点", "录入课表"]

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    header
                    switch step {
                    case 0: schoolStep
                    case 1: placesStep
                    default: timetableStep
                    }
                    if !error.isEmpty { Banner(kind: .error, text: error) }
                    footer
                }
                .padding(.horizontal, p.pageInset).padding(.vertical, 12)
                .animation(model.animation, value: step)
            }
            .pageBackground()
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button("退出") { Task { await model.signOut() } }.foregroundStyle(p.secondary)
                }
            }
            .sheet(isPresented: $editorOpen) {
                CourseEditorSheet { newEntries in entries.append(contentsOf: newEntries); entries.sort { ($0.date, $0.startTime) < ($1.date, $1.startTime) } }
            }
            .task { await loadSnapshot() }
        }
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("首次配置").font(.subheadline.weight(.semibold)).foregroundStyle(p.accent)
            Text(titles[step]).font(.system(size: 30, weight: .bold)).foregroundStyle(p.ink)
            HStack(spacing: 6) {
                ForEach(0..<titles.count, id: \.self) { i in
                    Capsule().fill(i <= step ? p.accent : p.line).frame(height: 4)
                }
            }
        }
    }

    private var schoolStep: some View {
        Card {
            VStack(spacing: 14) {
                FieldBox(label: "学校") { TextField("学校全称", text: $school) }
                FieldBox(label: "校区") { TextField("如：下沙校区", text: $campus) }
                FieldBox(label: "学期") { TextField("如：2026-2027 第一学期", text: $semester) }
                Text("杭电下沙校区内置 17 个校园地点与开放时段参考资料；其他学校可手动添加常用地点。")
                    .font(.footnote).foregroundStyle(p.secondary).frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }

    private var placesStep: some View {
        VStack(alignment: .leading, spacing: 12) {
            if !packageNote.isEmpty { Banner(kind: .info, text: packageNote) }
            Card(padding: 0) {
                ForEach(Array(places.enumerated()), id: \.offset) { index, place in
                    HStack(spacing: 12) {
                        IconBadge(symbol: symbol(for: place.category), size: 30)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(place.aliases.first ?? place.name).foregroundStyle(p.ink)
                            Text([place.category, place.zone].filter { !$0.isEmpty }.joined(separator: " · "))
                                .font(.caption).foregroundStyle(p.secondary)
                        }
                        Spacer()
                        Button { places.remove(at: index) } label: {
                            Image(systemName: "minus.circle.fill").foregroundStyle(p.danger.opacity(0.8))
                        }
                    }
                    .padding(.horizontal, p.cardInset).padding(.vertical, 10)
                    if index < places.count - 1 { Divider().padding(.leading, 58) }
                }
                if places.isEmpty {
                    Text("暂无地点，请至少添加一个常去的校园地点。").font(.subheadline).foregroundStyle(p.secondary).padding(p.cardInset)
                }
            }
            HStack {
                FieldBox(label: "添加地点") { TextField("如：图书馆", text: $customPlace) }
                Button("添加") {
                    let name = customPlace.trimmingCharacters(in: .whitespaces)
                    guard !name.isEmpty else { return }
                    places.append(.init(name: name, category: "其他", zone: "", aliases: [name])); customPlace = ""
                }
                .buttonStyle(SoftButtonStyle()).padding(.top, 22)
            }
        }
    }

    private var timetableStep: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("逐节录入或按周重复录入课程；也可以跳过，稍后在「计划 → 课表」中维护。")
                .font(.subheadline).foregroundStyle(p.secondary)
            Button { editorOpen = true } label: { Label("添加课程", systemImage: "plus") }
                .buttonStyle(SoftButtonStyle())
            if entries.isEmpty {
                EmptyHint(symbol: "calendar.badge.plus", text: "还没有课程")
            } else {
                Card(padding: 0) {
                    ForEach(Array(entries.enumerated()), id: \.element.id) { index, entry in
                        CourseRow(entry: entry, showDate: true)
                            .padding(.horizontal, p.cardInset).padding(.vertical, 10)
                            .swipeActions { Button("删除", role: .destructive) { entries.remove(at: index) } }
                            .contextMenu { Button("删除", role: .destructive) { entries.remove(at: index) } }
                        if index < entries.count - 1 { Divider().padding(.leading, p.cardInset) }
                    }
                }
                Text("共 \(entries.count) 节 · 长按可删除").font(.footnote).foregroundStyle(p.secondary)
            }
        }
    }

    private var footer: some View {
        HStack(spacing: 12) {
            if step > 0 {
                Button("上一步") { step -= 1; error = "" }
                    .buttonStyle(SoftButtonStyle()).frame(width: 96)
            }
            Button(action: next) {
                HStack { if busy { ProgressView().tint(p.onAccent) }; Text(step == 2 ? "完成配置" : "下一步") }
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(busy || (step == 0 && (school.isEmpty || campus.isEmpty || semester.isEmpty)) || (step == 1 && places.isEmpty))
        }
        .padding(.top, 4)
    }

    private func symbol(for category: String) -> String {
        switch category {
        case let c where c.contains("学习"): "books.vertical.fill"
        case let c where c.contains("餐"): "fork.knife"
        case let c where c.contains("医"): "cross.case.fill"
        case let c where c.contains("运动") || c.contains("体育"): "figure.run"
        case let c where c.contains("教学"): "building.columns.fill"
        case let c where c.contains("生活"): "house.fill"
        default: "mappin.circle.fill"
        }
    }

    private func loadSnapshot() async {
        do {
            let snapshot = try await model.api.onboarding()
            revision = snapshot.revision
            if let s = snapshot.user.school, !s.isEmpty { school = s }
            if let c = snapshot.user.campus, !c.isEmpty { campus = c }
            if let t = snapshot.user.semester, !t.isEmpty { semester = t }
            if !snapshot.timetable.isEmpty { entries = snapshot.timetable }
            if !snapshot.campusMap.places.isEmpty { places = snapshot.campusMap.places }
        } catch { self.error = model.handle(error) }
    }

    private func next() {
        error = ""
        switch step {
        case 0:
            busy = true
            Task {
                defer { busy = false }
                do {
                    let data = try await model.api.onboardingCampusData(school: school, campus: campus)
                    if places.isEmpty {
                        places = data.places.map { .init(name: $0.name, category: $0.category, zone: $0.zone, aliases: Array($0.aliases.prefix(10))) }
                    }
                    packageNote = "已载入「\(data.package.campus)」数据包 v\(data.package.version)：\(data.package.placeCount) 个地点，开放时段仅供参考。"
                } catch {
                    packageNote = "当前学校或校区没有内置校园数据包，请手动添加常用地点。"
                }
                step = 1
            }
        case 1:
            step = 2
        default:
            busy = true
            Task {
                defer { busy = false }
                do {
                    let map = CampusMapSummary(campusName: campus, places: places, warnings: [])
                    let response = try await model.api.completeOnboarding(school: school, campus: campus, semester: semester,
                                                                          timetable: entries, map: map, revision: revision)
                    model.apply(response.user)
                } catch {
                    self.error = model.handle(error)
                    if let snapshot = try? await model.api.onboarding() { revision = snapshot.revision }
                }
            }
        }
    }
}

/// 当天课程所处的阶段；只在查看“今天”时传入，其余日期为 nil。
enum CoursePhase { case upcoming, ongoing, finished }

extension TimetableEntry {
    func phase(at now: Date = Date()) -> CoursePhase? {
        guard let start = CFDate.combine(day: date, time: startTime),
              let end = CFDate.combine(day: date, time: endTime),
              CFDate.isToday(start) else { return nil }
        if now >= end { return .finished }
        return now >= start ? .ongoing : .upcoming
    }
}

struct CourseRow: View {
    @Environment(\.palette) private var p
    var entry: TimetableEntry
    var showDate = false
    var phase: CoursePhase? = nil
    var body: some View {
        HStack(spacing: 12) {
            VStack(alignment: .trailing, spacing: 2) {
                Text(entry.startTime).font(.subheadline.monospacedDigit().weight(.semibold)).foregroundStyle(p.ink)
                Text(entry.endTime).font(.caption.monospacedDigit()).foregroundStyle(p.secondary)
            }
            .frame(width: 46)
            RoundedRectangle(cornerRadius: 2).fill(phase == .finished ? p.outline : p.courseTint)
                .frame(width: phase == .ongoing ? 4 : 3, height: 34)
            VStack(alignment: .leading, spacing: 2) {
                Text(entry.title).font(.body).foregroundStyle(p.ink)
                let meta = [showDate ? CFDate.day(entry.date).map { CFDate.monthDayFormatter.string(from: $0) } : nil,
                            entry.location.isEmpty ? nil : entry.location,
                            entry.teacher.isEmpty ? nil : entry.teacher].compactMap { $0 }
                if !meta.isEmpty { Text(meta.joined(separator: " · ")).font(.caption).foregroundStyle(p.secondary) }
            }
            Spacer()
            if phase == .ongoing {
                Pill(text: "进行中", tint: p.courseTint)
            } else if phase == .finished {
                Text("已结束").font(.caption).foregroundStyle(p.outline)
            }
        }
        // 已经上完的课淡一些，视线自然落到接下来的课上。
        .opacity(phase == .finished ? 0.55 : 1)
        .accessibilityElement(children: .combine)
    }
}

/// 课程录入：支持按周重复，生成多条按日期展开的课表条目（后端按日期存储）。
struct CourseEditorSheet: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p
    var initial: TimetableEntry? = nil
    var onSave: ([TimetableEntry]) -> Void

    @State private var title = ""
    @State private var date = Date()
    @State private var start = CFDate.combine(day: CFDate.dayString(), time: "08:00") ?? Date()
    @State private var end = CFDate.combine(day: CFDate.dayString(), time: "09:35") ?? Date()
    @State private var location = ""
    @State private var teacher = ""
    @State private var weeks = 1

    var body: some View {
        NavigationStack {
            ThemedForm {
                Section {
                    TextField("课程名称", text: $title)
                    TextField("上课地点（可选）", text: $location)
                    TextField("教师（可选）", text: $teacher)
                }
                Section {
                    DatePicker("首次上课", selection: $date, displayedComponents: .date)
                    DatePicker("开始", selection: $start, displayedComponents: .hourAndMinute)
                    DatePicker("结束", selection: $end, displayedComponents: .hourAndMinute)
                    if initial == nil {
                        Stepper("每周重复 \(weeks) 周", value: $weeks, in: 1...20)
                    }
                } footer: {
                    Text(endBeforeStart ? "结束时间需晚于开始时间。" : "时间按北京时间（UTC+8）保存。")
                        .foregroundStyle(endBeforeStart ? p.danger : p.secondary)
                }
            }
            .environment(\.timeZone, CFDate.zone)
            .scrollDismissesKeyboard(.immediately)
            .toolbar {
                ToolbarItemGroup(placement: .keyboard) {
                    Spacer()
                    Button("完成") { UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil) }
                }
            }
            .navigationTitle(initial == nil ? "添加课程" : "编辑课程")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("取消") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("保存") { save() }.disabled(title.trimmingCharacters(in: .whitespaces).isEmpty || endBeforeStart)
                }
            }
            .onAppear {
                guard let e = initial else { return }
                title = e.title; location = e.location; teacher = e.teacher
                date = CFDate.day(e.date) ?? Date()
                start = CFDate.combine(day: e.date, time: e.startTime) ?? start
                end = CFDate.combine(day: e.date, time: e.endTime) ?? end
            }
        }
        .presentationDetents([.large])
    }

    private var endBeforeStart: Bool { CFDate.time(end) <= CFDate.time(start) }

    private func save() {
        let result = (0..<weeks).compactMap { week -> TimetableEntry? in
            guard let day = CFDate.calendar.date(byAdding: .day, value: 7 * week, to: date) else { return nil }
            return TimetableEntry(date: CFDate.dayString(day), title: title.trimmingCharacters(in: .whitespaces),
                                  startTime: CFDate.time(start), endTime: CFDate.time(end),
                                  location: location.trimmingCharacters(in: .whitespaces),
                                  teacher: teacher.trimmingCharacters(in: .whitespaces))
        }
        onSave(result)
        dismiss()
    }
}
