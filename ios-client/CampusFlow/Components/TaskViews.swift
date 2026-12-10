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
    var timeCaption: String {
        guard let start else { return "未安排时间" }
        var text = CFDate.relative(start)
        if let end { text += "–" + CFDate.time(end) }
        if let location, !location.isEmpty { text += " · " + location }
        return text
    }

    var isOverdue: Bool {
        guard !isDone else { return false }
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

struct TaskEditorSheet: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p

    var defaultDate: Date = Date()
    var onCreated: (PlanningTask) -> Void = { _ in }

    @State private var title = ""
    @State private var scheduled = false
    @State private var start = Date()
    @State private var hasEnd = false
    @State private var end = Date()
    @State private var location = ""
    @State private var reminder: Int? = nil
    @State private var busy = false
    @State private var error = ""
    @FocusState private var focused: Bool

    private let reminders: [(String, Int?)] = [("不提醒", nil), ("准时", 0), ("提前 10 分钟", 10), ("提前 30 分钟", 30), ("提前 1 小时", 60)]

    var body: some View {
        NavigationStack {
            ThemedForm {
                Section {
                    TextField("想做什么？如：复习线性代数第三章", text: $title, axis: .vertical)
                        .focused($focused).lineLimit(1...3)
                    TextField("地点（可选）", text: $location)
                }
                Section {
                    Toggle("安排时间", isOn: $scheduled.animation())
                    if scheduled {
                        DatePicker("开始", selection: $start, displayedComponents: [.date, .hourAndMinute])
                        Toggle("设置结束时间", isOn: $hasEnd.animation())
                        if hasEnd {
                            DatePicker("结束", selection: $end, in: start..., displayedComponents: [.date, .hourAndMinute])
                        }
                        Picker("提醒", selection: $reminder) {
                            ForEach(reminders, id: \.0) { Text($0.0).tag($0.1) }
                        }
                    }
                } footer: {
                    Text(scheduled ? "保存时会与课表核对，与课程重叠时会提示。" : "未安排时间的事项会出现在「待安排」。")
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

    private func save() {
        busy = true; error = ""
        Task {
            defer { busy = false }
            do {
                let task = try await model.api.createTask(title: title.trimmingCharacters(in: .whitespaces),
                                                          start: scheduled ? start : nil,
                                                          end: scheduled && hasEnd ? end : nil,
                                                          location: location, reminder: scheduled ? reminder : nil)
                model.planningRevision += 1
                onCreated(task)
                dismiss()
            } catch { self.error = model.handle(error) }
        }
    }
}
