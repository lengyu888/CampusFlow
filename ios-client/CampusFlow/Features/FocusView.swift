import SwiftUI

/// 对应鸿蒙端 FocusPage + FocusController：关联待办的专注计时，结束时提交带区间的专注记录。
/// 简化版：单段计时（start → end），暂停按本机计时扣除，提交为多个确认区间。
struct FocusView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p

    var initialTask: PlanningTask?

    @State private var tasks: [PlanningTask] = []
    @State private var selected: PlanningTask?
    @State private var targetMinutes = 25
    @State private var session: FocusSession?
    @State private var now = Date()
    @State private var error = ""
    @State private var busy = false
    @State private var finished: (title: String, ms: Int)?
    @State private var records: [FocusRecord] = []

    private static let deviceId: String = {
        if let id = UserDefaults.standard.string(forKey: "focusDeviceId") { return id }
        let id = UUID().uuidString.lowercased()
        UserDefaults.standard.set(id, forKey: "focusDeviceId")
        return id
    }()

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 24) {
                    if let finished {
                        finishedView(finished)
                    } else if let session {
                        runningView(session)
                    } else {
                        setupView
                    }
                    if !error.isEmpty { Banner(kind: .error, text: error) }
                }
                .padding(p.pageInset)
            }
            .background(LinearGradient(colors: [p.successSoft, p.canvas], startPoint: .top, endPoint: .center).ignoresSafeArea())
            .navigationTitle("专注")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(session == nil ? "关闭" : "收起") { dismiss() }
                }
            }
            .task { await load() }
            .onReceive(Timer.publish(every: 1, on: .main, in: .common).autoconnect()) { now = $0 }
        }
    }

    // MARK: 设置

    private var setupView: some View {
        VStack(alignment: .leading, spacing: 18) {
            VStack(alignment: .leading, spacing: 6) {
                Text("选一件事，专心做完").font(.system(size: 26, weight: .bold)).foregroundStyle(p.ink)
                Text("结束后会把真实投入时间同步到行简，在回看中查看。").font(.subheadline).foregroundStyle(p.secondary)
            }
            VStack(alignment: .leading, spacing: 8) {
                Text("关联待办").font(.footnote.weight(.semibold)).foregroundStyle(p.secondary)
                if tasks.isEmpty {
                    EmptyHint(symbol: "checklist", text: "没有未完成的待办，先去记一件事吧")
                }
                Card(padding: 0) {
                    ForEach(tasks.prefix(8)) { task in
                        Button { selected = task } label: {
                            HStack {
                                Image(systemName: selected?.id == task.id ? "largecircle.fill.circle" : "circle")
                                    .foregroundStyle(selected?.id == task.id ? p.success : p.outline)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(task.title).foregroundStyle(p.ink)
                                    Text(task.timeCaption).font(.caption).foregroundStyle(p.secondary)
                                }
                                Spacer()
                            }
                            .padding(.horizontal, p.cardInset).padding(.vertical, 10).contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        if task.id != tasks.prefix(8).last?.id { Divider().padding(.leading, 44) }
                    }
                }
                .opacity(tasks.isEmpty ? 0 : 1)
            }
            VStack(alignment: .leading, spacing: 8) {
                Text("目标时长").font(.footnote.weight(.semibold)).foregroundStyle(p.secondary)
                HStack(spacing: 8) {
                    ForEach([15, 25, 45, 60, 90], id: \.self) { m in
                        Button("\(m) 分") { targetMinutes = m }
                            .font(.subheadline.weight(.semibold))
                            .foregroundStyle(targetMinutes == m ? p.onAccent : p.ink)
                            .frame(maxWidth: .infinity, minHeight: 40)
                            .background(targetMinutes == m ? p.success : p.surface, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    }
                }
            }
            Button(action: start) {
                HStack { if busy { ProgressView().tint(p.onAccent) }; Image(systemName: "play.fill"); Text("开始专注") }
            }
            .buttonStyle(PrimaryButtonStyle(tint: p.success))
            .disabled(selected == nil || busy)

            if !records.isEmpty {
                VStack(alignment: .leading, spacing: 8) {
                    Text("最近专注").font(.footnote.weight(.semibold)).foregroundStyle(p.secondary)
                    Card(padding: 0) {
                        ForEach(records.prefix(5)) { r in
                            HStack {
                                Image(systemName: "timer").foregroundStyle(p.success)
                                Text(r.taskTitle ?? "已删除的待办").foregroundStyle(p.ink).lineLimit(1)
                                Spacer()
                                Text(CFDate.duration(ms: r.confirmedElapsedMs)).font(.caption.monospacedDigit()).foregroundStyle(p.secondary)
                            }
                            .padding(.horizontal, p.cardInset).padding(.vertical, 10)
                            if r.id != records.prefix(5).last?.id { Divider().padding(.leading, 44) }
                        }
                    }
                }
            }
        }
    }

    // MARK: 计时中

    private func runningView(_ s: FocusSession) -> some View {
        let elapsed = s.elapsed(at: now)
        let target = Double(s.targetMs) / 1000
        let progress = min(elapsed / target, 1)
        let remaining = max(0, target - elapsed)
        return VStack(spacing: 28) {
            Text(s.title).font(.title3.weight(.semibold)).foregroundStyle(p.ink).multilineTextAlignment(.center).padding(.top, 20)
            ZStack {
                ProgressRing(progress: progress, lineWidth: 14, tint: p.success)
                VStack(spacing: 6) {
                    Text(Self.clock(remaining > 0 ? remaining : elapsed))
                        .font(.system(size: 52, weight: .semibold, design: .rounded)).monospacedDigit().foregroundStyle(p.ink)
                        .contentTransition(.numericText())
                    Text(remaining > 0 ? (s.paused ? "已暂停" : "剩余") : "已超出目标，继续加油")
                        .font(.subheadline).foregroundStyle(s.paused ? p.warning : p.secondary)
                }
            }
            .frame(width: 260, height: 260)
            HStack(spacing: 14) {
                Button {
                    session?.togglePause(at: Date())
                } label: {
                    Label(s.paused ? "继续" : "暂停", systemImage: s.paused ? "play.fill" : "pause.fill")
                }
                .buttonStyle(SoftButtonStyle(tint: p.warning))
                Button(action: end) {
                    HStack { if busy { ProgressView().tint(p.onAccent) }; Text("结束并保存") }
                }
                .buttonStyle(PrimaryButtonStyle(tint: p.success))
                .disabled(busy)
            }
            Text("计时以本机为准；暂停期间不计入专注时长。").font(.caption).foregroundStyle(p.outline)
        }
    }

    private func finishedView(_ result: (title: String, ms: Int)) -> some View {
        VStack(spacing: 18) {
            Image(systemName: "checkmark.seal.fill").font(.system(size: 64)).foregroundStyle(p.success).padding(.top, 40)
                .symbolEffect(.bounce, value: result.ms)
            Text("专注了 \(CFDate.duration(ms: result.ms))").font(.title.bold()).foregroundStyle(p.ink)
            Text("「\(result.title)」的专注记录已同步，可在日 / 周回看中查看。").multilineTextAlignment(.center).foregroundStyle(p.secondary)
            if let task = selected, !task.isDone {
                Button("同时标记待办完成") {
                    Task {
                        _ = try? await model.api.completeTask(task)
                        model.planningRevision += 1
                        dismiss()
                    }
                }
                .buttonStyle(PrimaryButtonStyle(tint: p.success))
            }
            Button("完成") { dismiss() }.buttonStyle(SoftButtonStyle())
        }
    }

    static func clock(_ seconds: Double) -> String {
        let s = Int(seconds)
        return s >= 3600 ? String(format: "%d:%02d:%02d", s / 3600, s % 3600 / 60, s % 60) : String(format: "%02d:%02d", s / 60, s % 60)
    }

    // MARK: 数据

    private func load() async {
        if let plan = try? await model.api.planning() {
            tasks = plan.tasks.filter { !$0.isDone }
            if let initialTask, tasks.contains(where: { $0.id == initialTask.id }) { selected = initialTask }
            else if selected == nil { selected = tasks.first }
        }
        records = (try? await model.api.focusRecords()) ?? []
        // 若服务器上已有本机未结束的专注，提示结束（避免重复开始）。
        if session == nil, let active = try? await model.api.activeFocus(), active.state != "ended" {
            if active.currentDeviceId == Self.deviceId, let started = CFDate.parse(active.startedAt) {
                session = FocusSession(recordId: active.recordId, title: active.taskTitle ?? "专注", taskId: active.taskId,
                                       clockSessionId: active.clockSessionId ?? UUID().uuidString.lowercased(),
                                       segmentId: active.segmentId ?? "", revision: active.revision,
                                       targetMs: active.targetMs ?? 25 * 60_000, segments: [(started, nil)])
            } else {
                error = "另一台设备上有未结束的专注「\(active.taskTitle ?? "")」，请先在原设备结束。"
            }
        }
    }

    private func start() {
        guard let task = selected else { return }
        busy = true; error = ""
        Task {
            defer { busy = false }
            let recordId = UUID().uuidString.lowercased()
            let clock = UUID().uuidString.lowercased()
            let begin = Date()
            do {
                try await model.api.focusOperation(record: recordId, body: [
                    "kind": "start", "operation_id": UUID().uuidString.lowercased(), "expected_revision": 0,
                    "device_id": Self.deviceId, "occurred_at": CFDate.isoUTC(begin), "task_id": task.taskId,
                    "clock_session_id": clock, "target_ms": targetMinutes * 60_000
                ])
                guard let active = try await model.api.activeFocus() else { throw APIError(status: 0, code: "", message: "专注已开始，但暂时无法读取记录。") }
                session = FocusSession(recordId: recordId, title: task.title, taskId: task.taskId, clockSessionId: clock,
                                       segmentId: active.segmentId ?? "", revision: active.revision,
                                       targetMs: targetMinutes * 60_000, segments: [(CFDate.parse(active.startedAt) ?? begin, nil)])
            } catch { self.error = model.handle(error) }
        }
    }

    private func end() {
        guard var s = session else { return }
        busy = true; error = ""
        let stop = Date()
        s.close(at: stop)
        let intervals: [[String: Any]] = s.segments.enumerated().compactMap { index, seg in
            guard let e = seg.1 else { return nil }
            let ms = Int(e.timeIntervalSince(seg.0) * 1000)
            guard ms > 0 else { return nil }
            return ["interval_id": UUID().uuidString.lowercased(), "segment_id": s.segmentId, "clock_session_id": s.clockSessionId,
                    "sequence": index + 1, "started_at": CFDate.isoUTC(seg.0), "ended_at": CFDate.isoUTC(e), "elapsed_ms": ms]
        }
        Task {
            defer { busy = false }
            do {
                try await model.api.focusOperation(record: s.recordId, body: [
                    "kind": "end", "operation_id": UUID().uuidString.lowercased(), "expected_revision": s.revision,
                    "device_id": Self.deviceId, "occurred_at": CFDate.isoUTC(stop), "reason": "local_end",
                    "segment_id": s.segmentId, "clock_session_id": s.clockSessionId,
                    "intervals": intervals, "unknown_gaps": []
                ])
                finished = (s.title, Int(s.elapsed(at: stop) * 1000))
                session = nil
                model.planningRevision += 1
            } catch { self.error = model.handle(error) }
        }
    }
}

struct FocusSession {
    var recordId: String
    var title: String
    var taskId: String
    var clockSessionId: String
    var segmentId: String
    var revision: Int
    var targetMs: Int
    /// 本机计时片段：(开始, 结束)；结束为 nil 表示正在计时。
    var segments: [(Date, Date?)]

    var paused: Bool { segments.last?.1 != nil }

    func elapsed(at now: Date) -> Double {
        segments.reduce(0) { $0 + (($1.1 ?? now).timeIntervalSince($1.0)) }
    }

    mutating func togglePause(at date: Date) {
        if paused { segments.append((date, nil)) } else { segments[segments.count - 1].1 = date }
    }

    mutating func close(at date: Date) {
        if !paused { segments[segments.count - 1].1 = date }
    }
}
