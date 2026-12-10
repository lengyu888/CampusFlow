import SwiftUI

/// 对应鸿蒙端 ReviewPage.ets：按可靠记录生成的日 / 周回看。
struct ReviewView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p

    @State private var period = "day"
    @State private var anchor = Date()
    @State private var snapshot: ReviewSnapshot?
    @State private var error = ""
    @State private var loading = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    Picker("", selection: $period) {
                        Text("日回看").tag("day")
                        Text("周回看").tag("week")
                    }
                    .pickerStyle(.segmented)
                    HStack {
                        Button { shift(-1) } label: { Image(systemName: "chevron.left") }
                        Spacer()
                        Text(rangeLabel).font(.headline).foregroundStyle(p.ink)
                        Spacer()
                        Button { shift(1) } label: { Image(systemName: "chevron.right") }.disabled(isCurrent)
                    }
                    if !error.isEmpty { Banner(kind: .error, text: error) }
                    if let s = snapshot {
                        HStack(spacing: 10) {
                            StatTile(value: "\(s.totals.currentCompletedCount)", label: "完成事项", symbol: "checkmark.circle.fill", tint: p.success)
                            StatTile(value: CFDate.duration(ms: s.totals.confirmedElapsedMs), label: "确认专注", symbol: "timer", tint: p.accent)
                            StatTile(value: "\(s.totals.currentUnscheduledCount)", label: "待安排", symbol: "tray.fill", tint: p.warning)
                        }
                        list("已完成", s.completedTasks, symbol: "checkmark.circle.fill", tint: p.success, empty: "这段时间还没有完成记录")
                        list("待安排", s.unscheduledTasks, symbol: "circle", tint: p.outline, empty: "没有待安排的事项")
                        Text("统计按北京时间计算；只计入有完成回执或明确时间的记录，未知间隔 \(s.totals.unknownGapCount) 段不计入。")
                            .font(.caption).foregroundStyle(p.outline)
                    } else if loading {
                        ProgressView().frame(maxWidth: .infinity).padding(.top, 40)
                    }
                }
                .padding(p.pageInset)
            }
            .background(p.canvas.ignoresSafeArea())
            .navigationTitle("回看")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("完成") { dismiss() } } }
            .task(id: "\(period)-\(CFDate.dayString(anchor))") { await load() }
        }
    }

    private var isCurrent: Bool {
        CFDate.calendar.isDate(anchor, equalTo: Date(), toGranularity: period == "day" ? .day : .weekOfYear)
    }

    private var rangeLabel: String {
        if period == "day" { return isCurrent ? "今天" : CFDate.title(anchor) }
        guard let week = CFDate.calendar.dateInterval(of: .weekOfYear, for: anchor) else { return "" }
        let end = week.end.addingTimeInterval(-1)
        return "\(CFDate.monthDayFormatter.string(from: week.start)) – \(CFDate.monthDayFormatter.string(from: end))"
    }

    private func shift(_ delta: Int) {
        anchor = CFDate.calendar.date(byAdding: period == "day" ? .day : .weekOfYear, value: delta, to: anchor) ?? anchor
    }

    private func list(_ title: String, _ tasks: [ReviewTask], symbol: String, tint: Color, empty: String) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.subheadline.weight(.semibold)).foregroundStyle(p.secondary)
            if tasks.isEmpty {
                EmptyHint(symbol: "sparkles", text: empty)
            } else {
                Card(padding: 0) {
                    ForEach(tasks) { t in
                        HStack(spacing: 10) {
                            Image(systemName: symbol).foregroundStyle(tint)
                            Text(t.title).foregroundStyle(p.ink)
                            Spacer()
                            if let done = CFDate.parse(t.completedAt) { Text(CFDate.relative(done)).font(.caption).foregroundStyle(p.secondary) }
                        }
                        .padding(.horizontal, p.cardInset).padding(.vertical, 11)
                        if t.id != tasks.last?.id { Divider().padding(.leading, 44) }
                    }
                }
            }
        }
    }

    private func load() async {
        loading = true; defer { loading = false }
        do {
            snapshot = try await model.api.review(period: period, anchor: CFDate.dayString(anchor))
            error = ""
        } catch { self.error = model.handle(error) }
    }
}
