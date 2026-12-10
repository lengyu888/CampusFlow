import SwiftUI

// MARK: - 待办行：带核对回执的完成 / 恢复（对应 TaskStatusController + TaskStatusPanel）

struct TaskRow: View {
    @Environment(\.palette) private var p
    var task: PlanningTask
    var caption: String? = nil
    var onToggle: () -> Void

    var body: some View {
        HStack(spacing: 12) {
            Button(action: onToggle) {
                Image(systemName: task.isDone ? "checkmark.circle.fill" : "circle")
                    .font(.system(size: 22))
                    .foregroundStyle(task.isDone ? p.success : p.outline)
                    .contentTransition(.symbolEffect(.replace))
            }
            .buttonStyle(.plain)
            .accessibilityLabel(task.isDone ? "恢复未完成：\(task.title)" : "标记完成：\(task.title)")

            VStack(alignment: .leading, spacing: 3) {
                Text(task.title)
                    .font(.body).foregroundStyle(task.isDone ? p.secondary : p.ink)
                    .strikethrough(task.isDone, color: p.secondary)
                HStack(spacing: 6) {
                    if let caption { Text(caption).font(.caption).foregroundStyle(p.secondary) }
                    if task.source == "agent" { Pill(text: "助手", tint: p.accent) }
                    if task.courseOverlap?.state == "needs_review" || task.courseOverlap?.state == "blocked" {
                        Pill(text: "与课程重叠", tint: p.warning)
                    }
                }
            }
            Spacer(minLength: 0)
        }
        .padding(.vertical, 10)
        .contentShape(Rectangle())
    }
}

extension PlanningTask {
    /// 全天事项所在日（当天零点）。与鸿蒙端 DailyAgenda.allDayDate 一致：
    /// start_at 只有日期，或手动创建、没有结束时间且开始于 23:59（旧版全天记录的写法）。
    var allDayDate: Date? {
        if let s = startAt, s.count == 10, QuickCapture.validDate(s), let day = CFDate.day(s) { return day }
        if source == "manual", endAt == nil, let st = start, CFDate.time(st) == "23:59" {
            return CFDate.calendar.startOfDay(for: st)
        }
        return nil
    }
    var isAllDay: Bool { allDayDate != nil }
    /// 归入哪一天：全天事项按其日期，定时事项按开始时刻。
    var scheduleDate: Date? { allDayDate ?? start }

    var timeCaption: String {
        if let day = allDayDate {
            var text = CFDate.relativeDay(day) + " · 全天"
            if let location, !location.isEmpty { text += " · " + location }
            return text
        }
        guard let start else { return "未安排时间" }
        var text = CFDate.relative(start)
        if let end { text += "–" + CFDate.time(end) }
        if let location, !location.isEmpty { text += " · " + location }
        return text
    }

    var isOverdue: Bool {
        guard !isDone else { return false }
        // 全天事项当天都不算逾期，过了那一天才算。
        if let day = allDayDate { return day < CFDate.calendar.startOfDay(for: Date()) }
        let due = end ?? start
        return due.map { $0 < Date() } ?? false
    }
}

/// 完成与恢复流程。完成直接生效；恢复需先预览，若涉及课程重叠须显式确认。
@MainActor
@Observable
final class TaskStatusFlow {
    var pendingRestore: (task: PlanningTask, operation: TaskStatusOperation)?
    var busyIds: Set<String> = []
    var message = ""

    func toggle(_ task: PlanningTask, model: AppModel) async {
        guard !busyIds.contains(task.taskId) else { return }
        busyIds.insert(task.taskId); defer { busyIds.remove(task.taskId) }
        do {
            if task.isDone {
                let op = try await model.api.restoreTask(task)
                if op.state == "pending" {
                    pendingRestore = (task, op)
                } else {
                    model.planningRevision += 1
                }
            } else {
                _ = try await model.api.completeTask(task)
                message = "已完成「\(task.title)」"
                model.planningRevision += 1
            }
        } catch {
            message = model.handle(error)
            model.planningRevision += 1
        }
    }

    func confirmRestore(model: AppModel) async {
        guard let pending = pendingRestore else { return }
        pendingRestore = nil
        do {
            var acks: [CourseAcknowledgement] = []
            if let review = pending.operation.preview?.courseReview, review.requiresAcknowledgement {
                acks = [.init(candidateId: review.candidateId, reviewDigest: review.reviewDigest)]
            }
            _ = try await model.api.confirmStatus(pending.operation.operationId, acknowledgements: acks)
            message = "已恢复「\(pending.task.title)」为未完成"
        } catch { message = model.handle(error) }
        model.planningRevision += 1
    }

    var restoreDetail: String {
        guard let preview = pendingRestore?.operation.preview else { return "恢复后将重新出现在待办中。" }
        var lines = ["恢复后将重新出现在待办中。"]
        lines += preview.conflicts
        lines += preview.warnings
        if !preview.courseReview.overlaps.isEmpty {
            lines.append("与课程重叠：" + preview.courseReview.overlaps.map(\.course.title).joined(separator: "、"))
        }
        return lines.joined(separator: "\n")
    }
}

extension View {
    func taskStatusAlerts(_ flow: TaskStatusFlow, model: AppModel) -> some View {
        // 关闭弹窗时 SwiftUI 会先写回 isPresented=false；这里不在 setter 中清空，
        // 否则“确认恢复”的回调执行时待恢复操作已丢失。清空交给按钮自身。
        alert("核对恢复未完成", isPresented: Binding(get: { flow.pendingRestore != nil }, set: { _ in })) {
            Button("确认恢复") { Task { await flow.confirmRestore(model: model) } }
            Button("取消", role: .cancel) { flow.pendingRestore = nil }
        } message: {
            Text(flow.restoreDetail)
        }
    }
}

// MARK: - 记一件事（新增待办）

/// 预填内容：今日空档“留 25 分钟复习”等入口使用（对应鸿蒙端 TaskCaptureIntent）。
struct TaskPrefill: Equatable {
    var title: String
    var start: Date
    var durationMinutes: Int
}

struct TaskEditorSheet: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p

    var defaultDate: Date = Date()
    var prefill: TaskPrefill? = nil
    var onCreated: (PlanningTask) -> Void = { _ in }

    @State private var title = ""
    @State private var scheduled = false
    @State private var allDay = false
    @State private var start = Date()
    @State private var hasEnd = false
    @State private var end = Date()
    @State private var location = ""
    @State private var reminder: Int? = nil
    @State private var busy = false
    @State private var error = ""
    @FocusState private var focused: Bool
    /// 应用识别结果前的快照，用于“撤销”；标题再被手动修改后不再提供撤销。
    @State private var applied: AppliedCapture?

    private struct AppliedCapture {
        var title: String, scheduled: Bool, allDay: Bool, start: Date, hasEnd: Bool, end: Date
        var resultTitle: String
        var summary: String
        var notes: [String]
    }

    private let reminders: [(String, Int?)] = [("不提醒", nil), ("准时", 0), ("提前 10 分钟", 10), ("提前 30 分钟", 30), ("提前 1 小时", 60)]

    var body: some View {
        NavigationStack {
            ThemedForm {
                Section {
                    TextField("想做什么？如：明晚八点复习一小时", text: $title, axis: .vertical)
                        .focused($focused).lineLimit(1...3)
                    captureHint
                    TextField("地点（可选）", text: $location)
                }
                Section {
                    Toggle("安排时间", isOn: $scheduled.animation())
                    if scheduled {
                        // 全天：只定日期、不占具体时段（与鸿蒙端一致，保存为当天 23:59 且无结束时间）。
                        Toggle("全天", isOn: $allDay.animation())
                        if allDay {
                            DatePicker("日期", selection: $start, displayedComponents: [.date])
                        } else {
                            DatePicker("开始", selection: $start, displayedComponents: [.date, .hourAndMinute])
                            Toggle("设置结束时间", isOn: $hasEnd.animation())
                            if hasEnd {
                                DatePicker("结束", selection: $end, in: start..., displayedComponents: [.date, .hourAndMinute])
                            }
                            Picker("提醒", selection: $reminder) {
                                ForEach(reminders, id: \.0) { Text($0.0).tag($0.1) }
                            }
                        }
                    }
                } footer: {
                    Text(!scheduled ? "未安排时间的事项会出现在「待安排」。"
                         : allDay ? "全天事项不占用具体时段，当天之内不算逾期。"
                         : "保存时会与课表核对，与课程重叠时会提示。")
                }
                if !error.isEmpty {
                    Section { Text(error).foregroundStyle(p.danger).font(.subheadline) }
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
            .navigationTitle("记一件事")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("取消") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(busy ? "保存中…" : "保存", action: save)
                        .disabled(busy || title.trimmingCharacters(in: .whitespaces).isEmpty)
                }
            }
            .onAppear {
                focused = true
                if let prefill {
                    title = prefill.title; scheduled = true; start = prefill.start
                    hasEnd = true; end = prefill.start.addingTimeInterval(Double(prefill.durationMinutes) * 60)
                    return
                }
                let base = CFDate.calendar.isDate(defaultDate, inSameDayAs: Date()) ? Date() : defaultDate
                let next = CFDate.calendar.nextDate(after: base, matching: DateComponents(minute: 0), matchingPolicy: .nextTime) ?? base
                start = next
                end = next.addingTimeInterval(3600)
                if !CFDate.calendar.isDate(defaultDate, inSameDayAs: Date()) { scheduled = true }
            }
            .onChange(of: start) { _, value in if end <= value { end = value.addingTimeInterval(3600) } }
        }
        .presentationDetents([.medium, .large])
    }

    // MARK: 识别时间（与鸿蒙端 QuickCaptureParser 规则一致）

    private var candidate: QuickCaptureCandidate {
        QuickCapture.parse(title, anchorDate: CFDate.dayString(Date()))
    }

    /// 输入时实时给出建议：识别到日期才提供“应用”；只有时段、多个日期等情况给出一句提示，不替用户猜。
    @ViewBuilder
    private var captureHint: some View {
        if let applied, applied.resultTitle == title {
            VStack(alignment: .leading, spacing: 6) {
                HStack(spacing: 8) {
                    Image(systemName: "checkmark.circle.fill").foregroundStyle(p.success)
                    Text(applied.summary).font(.subheadline).foregroundStyle(p.ink)
                    Spacer()
                    Button("撤销") { undoCapture() }.font(.subheadline.weight(.semibold)).foregroundStyle(p.accent)
                        .buttonStyle(.borderless)
                }
                ForEach(applied.notes, id: \.self) { note in
                    Text(note).font(.footnote).foregroundStyle(p.warning)
                }
            }
            .transition(.opacity)
        } else if !title.trimmingCharacters(in: .whitespaces).isEmpty {
            let c = candidate
            if !c.date.isEmpty {
                Button { applyCapture(c) } label: {
                    HStack(spacing: 10) {
                        Image(systemName: "wand.and.sparkles").foregroundStyle(p.accent)
                        VStack(alignment: .leading, spacing: 2) {
                            Text("识别到 \(captureSummary(c))").font(.subheadline.weight(.medium)).foregroundStyle(p.ink)
                            Text(c.title.isEmpty ? "补上要做什么后即可保存" : "事项：\(c.title)")
                                .font(.caption).foregroundStyle(p.secondary).lineLimit(1)
                        }
                        Spacer(minLength: 8)
                        Text("应用").font(.subheadline.weight(.semibold)).foregroundStyle(p.onAccent)
                            .padding(.horizontal, 12).padding(.vertical, 6).background(p.accent, in: Capsule())
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.borderless)
                .accessibilityLabel("识别到\(captureSummary(c))，应用到时间设置")
                .transition(.opacity)
            } else if let note = c.issues.first(where: { ["DATE_REQUIRED", "TIME_REQUIRED", "DATE_AMBIGUOUS", "TIME_AMBIGUOUS"].contains($0.code) || $0.code.hasPrefix("UNSUPPORTED_") }) {
                Label(note.message, systemImage: "info.circle").font(.footnote).foregroundStyle(p.secondary)
                    .transition(.opacity)
            }
        }
    }

    private func captureSummary(_ c: QuickCaptureCandidate) -> String {
        guard let day = QuickCapture.startDate(date: c.date, time: c.time.isEmpty ? "12:00" : c.time) else { return c.date }
        guard !c.time.isEmpty else { return CFDate.relativeDay(day) + " · 全天" }
        var text = CFDate.relativeDay(day) + " " + c.time
        if let minutes = c.durationMinutes {
            text += " · " + (minutes % 60 == 0 ? "\(minutes / 60) 小时" : "\(minutes) 分钟")
        }
        return text
    }

    private func applyCapture(_ c: QuickCaptureCandidate) {
        let snapshot = AppliedCapture(title: title, scheduled: scheduled, allDay: allDay, start: start, hasEnd: hasEnd, end: end,
                                      resultTitle: "", summary: "", notes: [])
        // 只有日期、没有明确时刻时设为全天，绝不替用户猜一个时刻；有时刻时连同时长一起填入。
        let time = c.time.isEmpty ? "12:00" : c.time
        guard let newStart = QuickCapture.startDate(date: c.date, time: time) else { return }
        withAnimation(model.animation) {
            if !c.title.isEmpty { title = c.title }
            scheduled = true
            allDay = c.time.isEmpty
            start = newStart
            if let minutes = c.durationMinutes, !c.time.isEmpty {
                hasEnd = true; end = newStart.addingTimeInterval(Double(minutes) * 60)
            } else if end <= newStart {
                end = newStart.addingTimeInterval(3600)
            }
            // 设为全天后，“缺少时刻”由下方同一句说明替代，不再重复列出；“多个时刻”仍保留提示。
            let timeCodes: Set<String> = ["TITLE_REQUIRED", "TIME_REQUIRED"]
            var notes = c.issues.filter { !(c.time.isEmpty ? timeCodes : ["TITLE_REQUIRED"]).contains($0.code) }.map(\.message)
            if c.time.isEmpty {
                let lead: String
                if c.durationMinutes != nil {
                    lead = "原句有时长但没有开始时刻，已先设为全天；关闭「全天」选好时刻后再设结束时间。"
                } else if c.issues.contains(where: { $0.message.contains("时段") }) {
                    lead = "原句只说了时段，已先设为全天；需要具体时刻可关闭「全天」再选。"
                } else {
                    lead = "只识别到日期，已设为全天；需要具体时刻可关闭「全天」。"
                }
                notes.insert(lead, at: 0)
            }
            var record = snapshot
            record.resultTitle = title
            record.summary = c.time.isEmpty ? "已按原句填好日期" : "已按原句填好时间"
            record.notes = notes
            applied = record
        }
    }

    private func undoCapture() {
        guard let applied else { return }
        withAnimation(model.animation) {
            title = applied.title; scheduled = applied.scheduled; allDay = applied.allDay; start = applied.start
            hasEnd = applied.hasEnd; end = applied.end
            self.applied = nil
        }
    }

    private func save() {
        error = ""
        if scheduled && !allDay && !hasEnd && CFDate.time(start) == "23:59" {
            // 与鸿蒙端相同的约束：23:59 且无结束时间是全天事项的存储写法，定时事项不能与之混淆。
            error = "23:59 需要设置结束时间，或改为全天，避免与全天事项混淆。"
            return
        }
        let startAt: Date? = !scheduled ? nil
            : allDay ? QuickCapture.startDate(date: CFDate.dayString(start), time: "23:59") : start
        busy = true
        Task {
            defer { busy = false }
            do {
                let task = try await model.api.createTask(title: title.trimmingCharacters(in: .whitespaces),
                                                          start: startAt,
                                                          end: scheduled && !allDay && hasEnd ? end : nil,
                                                          location: location, reminder: scheduled && !allDay ? reminder : nil)
                model.planningRevision += 1
                onCreated(task)
                dismiss()
            } catch { self.error = model.handle(error) }
        }
    }
}
