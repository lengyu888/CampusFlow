import SwiftUI

/// 对应鸿蒙端 CampusServicesPage：空闲教室、教室占用、寝室电费，以及 HDUHelp 校园档案分区。
/// 数据均为 HDUHelp 实时或缓存数据；上游失败时如实提示，不猜测。

// MARK: - 空闲教室

struct ClassroomsView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p

    @State private var result: ClassroomSearchResponse?
    @State private var building = "全部"
    @State private var query = ""
    @State private var loading = false
    @State private var error = ""
    @State private var selected: ClassroomItem?

    private var buildings: [String] {
        let names = Set((result?.items ?? []).map(\.buildingName))
        return ["全部"] + names.sorted()
    }

    private var rooms: [ClassroomItem] {
        (result?.items ?? []).filter {
            (building == "全部" || $0.buildingName == building) &&
            (query.isEmpty || $0.locationName.localizedCaseInsensitiveContains(query))
        }
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                if let r = result {
                    HStack(spacing: 10) {
                        IconBadge(symbol: "door.left.hand.open", tint: p.success, size: 40)
                        VStack(alignment: .leading, spacing: 2) {
                            Text("\(r.total) 间空闲").font(.title3.bold()).foregroundStyle(p.ink)
                            Text(r.queryLabel).font(.footnote).foregroundStyle(p.secondary)
                        }
                        Spacer()
                        if let status = r.dataStatus { StatusPill(status: status) }
                    }
                    .padding(p.cardInset)
                    .background(p.surface, in: RoundedRectangle(cornerRadius: p.cardRadius, style: .continuous))
                }
                if !error.isEmpty { Banner(kind: .error, text: error, actionTitle: "重试") { Task { await load() } } }
                HStack(spacing: 8) {
                    Image(systemName: "magnifyingglass").foregroundStyle(p.outline)
                    TextField("搜索教室，如 402", text: $query)
                }
                .padding(.horizontal, 12).frame(minHeight: 42)
                .background(p.surface, in: RoundedRectangle(cornerRadius: p.controlRadius, style: .continuous))
                ChipBar(options: buildings, selection: $building)
                if loading && result == nil { ProgressView("正在查询空闲教室…").frame(maxWidth: .infinity).padding(.top, 30) }
                if result != nil && rooms.isEmpty { EmptyHint(symbol: "door.left.hand.closed", text: "没有符合条件的空闲教室") }
                LazyVGrid(columns: [GridItem(.flexible(), spacing: 10), GridItem(.flexible(), spacing: 10)], spacing: 10) {
                    ForEach(rooms.prefix(120)) { room in
                        Button { selected = room } label: { RoomTile(room: room) }.buttonStyle(.plain)
                    }
                }
                if rooms.count > 120 { Text("仅显示前 120 间，可按教学楼或教室号筛选。").font(.caption).foregroundStyle(p.outline) }
                Text("数据来自 HDUHelp 当前时段查询，点教室可查看本学期占用安排。").font(.caption).foregroundStyle(p.outline)
            }
            .padding(p.pageInset)
        }
        .background(p.canvas.ignoresSafeArea())
        .navigationTitle("空闲教室")
        .refreshable { await load() }
        .task { if result == nil { await load() } }
        .sheet(item: $selected) { ClassroomUsageSheet(room: $0) }
    }

    private func load() async {
        loading = true; defer { loading = false }
        do { result = try await model.api.classrooms(); error = "" }
        catch { self.error = model.handle(error) }
    }
}

struct RoomTile: View {
    @Environment(\.palette) private var p
    var room: ClassroomItem
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text(room.locationName).font(.subheadline.weight(.semibold)).foregroundStyle(p.ink).lineLimit(1)
                Spacer(minLength: 2)
                Circle().fill(room.available ? p.success : p.outline).frame(width: 7, height: 7)
            }
            Text(room.buildingName).font(.caption).foregroundStyle(p.secondary).lineLimit(1)
            HStack(spacing: 6) {
                if room.capacity > 0 { Label("\(room.capacity)", systemImage: "person.2.fill").font(.caption2).foregroundStyle(p.secondary) }
                if room.selfStudy { Pill(text: "自习", tint: p.success) }
            }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(p.surface, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
    }
}

struct ClassroomUsageSheet: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p
    var room: ClassroomItem

    @State private var usage: ClassroomUsageResponse?
    @State private var error = ""
    @State private var weekday = max(1, (CFDate.calendar.component(.weekday, from: Date()) + 5) % 7 + 1)

    private let weekdays = ["一", "二", "三", "四", "五", "六", "日"]

    private var dayItems: [ClassroomUsageItem] {
        let items = (usage?.items ?? []).filter { $0.weekday == weekday }
        // 同一课节在多个周重复出现时只展示一次，并汇总周次。
        var seen: [String: ClassroomUsageItem] = [:]
        for item in items where seen["\(item.section)-\(item.courseName)"] == nil { seen["\(item.section)-\(item.courseName)"] = item }
        return seen.values.sorted { $0.section < $1.section }
    }

    private func weeks(for item: ClassroomUsageItem) -> String {
        let ws = Set((usage?.items ?? []).filter { $0.weekday == item.weekday && $0.section == item.section && $0.courseName == item.courseName }.map(\.week)).sorted()
        guard let first = ws.first, let last = ws.last else { return "" }
        if first == last { return "第 \(first) 周" }
        return ws.count == last - first + 1 ? "第 \(first)–\(last) 周" : "第 " + ws.map(String.init).joined(separator: "、") + " 周"
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Text(room.buildingName + (room.capacity > 0 ? " · \(room.capacity) 座" : "")).foregroundStyle(p.secondary)
                    Picker("", selection: $weekday) {
                        ForEach(1...7, id: \.self) { Text("周" + weekdays[$0 - 1]).tag($0) }
                    }
                    .pickerStyle(.segmented)
                    if !error.isEmpty { Banner(kind: .error, text: error) }
                    if usage == nil && error.isEmpty { ProgressView().frame(maxWidth: .infinity).padding(.top, 20) }
                    if let usage, usage.items.isEmpty {
                        Banner(kind: .info, text: "HDUHelp 没有返回这间教室本学期的占用记录，无法判断各时段是否有课；当前时段显示为空闲。")
                    } else if usage != nil && dayItems.isEmpty {
                        EmptyHint(symbol: "checkmark.seal", text: "这一天没有排课记录")
                    }
                    if !dayItems.isEmpty {
                        Card(padding: 0) {
                            ForEach(dayItems, id: \.self) { item in
                                HStack(spacing: 12) {
                                    VStack(spacing: 1) {
                                        Text("第\(item.section)节").font(.caption.weight(.semibold)).foregroundStyle(p.courseTint)
                                        if !item.startTime.isEmpty { Text(item.startTime).font(.caption2.monospacedDigit()).foregroundStyle(p.secondary) }
                                    }
                                    .frame(width: 52)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(item.courseName.isEmpty ? "已占用" : item.courseName).foregroundStyle(p.ink)
                                        Text(weeks(for: item)).font(.caption).foregroundStyle(p.secondary)
                                    }
                                    Spacer()
                                }
                                .padding(.horizontal, p.cardInset).padding(.vertical, 10)
                                if item != dayItems.last { Divider().padding(.leading, 76) }
                            }
                        }
                    }
                }
                .padding(p.pageInset)
            }
            .background(p.canvas.ignoresSafeArea())
            .navigationTitle(room.locationName)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("完成") { dismiss() } } }
            .task {
                do { usage = try await model.api.classroomUsage(room) } catch { self.error = model.handle(error) }
            }
        }
        .presentationDetents([.medium, .large])
    }
}

// MARK: - 寝室电费

struct ElectricityView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    @State private var overview: ElectricityOverview?
    @State private var error = ""
    @State private var loading = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if loading && overview == nil { ProgressView("正在读取电费…").frame(maxWidth: .infinity).padding(.top, 40) }
                if !error.isEmpty {
                    Banner(kind: .warning, text: error + " 若 HDUHelp 账户尚未绑定电表，请先在 HDUHelp 中绑定。", actionTitle: "重试") { Task { await load() } }
                }
                if let o = overview {
                    if !o.bound {
                        EmptyHint(symbol: "bolt.slash", text: "HDUHelp 账户还没有绑定寝室电表")
                    } else {
                        VStack(alignment: .leading, spacing: 8) {
                            Text([o.campusName, o.buildingName, o.roomName].filter { !$0.isEmpty }.joined(separator: " · "))
                                .font(.subheadline).foregroundStyle(p.onHero.opacity(0.9))
                            Text(o.balance.map { String(format: "¥%.2f", $0) } ?? "—")
                                .font(.system(size: 44, weight: .bold, design: .rounded)).foregroundStyle(p.onHero)
                            HStack {
                                if !o.dailyAverage.isEmpty { Text("日均 \(o.dailyAverage)") }
                                Spacer()
                                if let at = CFDate.parse(o.balanceUpdatedAt) { Text("更新于 " + CFDate.relative(at)) }
                            }
                            .font(.caption).foregroundStyle(p.onHero.opacity(0.85))
                        }
                        .padding(20)
                        .background(LinearGradient(colors: [p.warning, p.warning.opacity(0.75)], startPoint: .topLeading, endPoint: .bottomTrailing),
                                    in: RoundedRectangle(cornerRadius: 22, style: .continuous))
                        if !o.history.isEmpty {
                            SectionHeader(title: "近 14 天")
                            Card(padding: 0) {
                                ForEach(o.history, id: \.self) { h in
                                    HStack {
                                        Text(h.date).foregroundStyle(p.ink)
                                        Spacer()
                                        Text(h.change).foregroundStyle(h.change.hasPrefix("-") ? p.danger : p.success).monospacedDigit()
                                        Text(h.balance).foregroundStyle(p.secondary).monospacedDigit().frame(width: 70, alignment: .trailing)
                                    }
                                    .font(.subheadline)
                                    .padding(.horizontal, p.cardInset).padding(.vertical, 10)
                                    if h != o.history.last { Divider().padding(.leading, p.cardInset) }
                                }
                            }
                        }
                    }
                }
            }
            .padding(p.pageInset)
        }
        .background(p.canvas.ignoresSafeArea())
        .navigationTitle("寝室电费")
        .refreshable { await load() }
        .task { await load() }
    }

    private func load() async {
        loading = true; defer { loading = false }
        do { overview = try await model.api.electricity(); error = "" }
        catch { self.error = model.handle(error) }
    }
}

// MARK: - 校园档案分区（学籍、校园卡、图书馆、提醒订阅…）

struct CampusArchiveSections: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    var data: HDUHelpDataResponse
    var resourcePrefixes: [String]? = nil

    private static let names: [String: String] = [
        "grades": "成绩", "exams": "考试", "library_bookings": "图书馆预约", "sunrun_overview": "阳光长跑",
        "sunrun_group": "长跑分组", "sunrun_detail": "长跑明细", "card_balance": "校园卡", "electricity": "电费"
    ]

    private func included(_ resource: String) -> Bool {
        guard let prefixes = resourcePrefixes else { return true }
        return prefixes.contains { resource.hasPrefix($0) }
    }

    var body: some View {
        let sections = data.sections.filter { included($0.resource) }
        let failures = data.syncErrors.keys.filter(included).sorted()
        VStack(alignment: .leading, spacing: 14) {
            if !failures.isEmpty {
                Banner(kind: .warning, text: "以下资料本次未能从 HDUHelp 更新：" + failures.map { Self.names[$0] ?? $0 }.joined(separator: "、") + "。可稍后同步重试；不会用猜测数据代替。")
            }
            if sections.isEmpty { EmptyHint(symbol: "tray", text: "暂无可展示的资料") }
            ForEach(sections) { section in
                Card {
                    VStack(alignment: .leading, spacing: 10) {
                        HStack {
                            IconBadge(symbol: symbol(section.resource), tint: tint(section.resource), size: 30)
                            Text(section.title).font(.headline).foregroundStyle(p.ink)
                            Spacer()
                            if let status = data.resourceStatuses[section.resource] { StatusPill(status: status) }
                        }
                        if !section.summary.isEmpty { Text(section.summary).font(.footnote).foregroundStyle(p.secondary) }
                        ForEach(Array(section.items.prefix(12).enumerated()), id: \.offset) { _, item in
                            HStack(alignment: .firstTextBaseline) {
                                Text(item.label).font(.subheadline).foregroundStyle(p.secondary)
                                Spacer(minLength: 12)
                                Text(item.value).font(item.emphasis ? .title3.weight(.bold) : .subheadline)
                                    .foregroundStyle(item.emphasis ? tint(section.resource) : p.ink)
                                    .multilineTextAlignment(.trailing)
                            }
                        }
                        if section.items.count > 12 {
                            Text("另有 \(section.items.count - 12) 条").font(.caption).foregroundStyle(p.outline)
                        }
                    }
                }
            }
            if resourcePrefixes == nil && !data.suggestedPrompts.isEmpty {
                SectionHeader(title: "让助手用这些资料")
                ForEach(data.suggestedPrompts) { item in
                    Button { model.askAssistant(item.prompt) } label: {
                        HStack {
                            Image(systemName: "sparkles").foregroundStyle(p.accent)
                            Text(item.title).foregroundStyle(p.ink)
                            Spacer()
                            Image(systemName: "arrow.up.right").font(.caption).foregroundStyle(p.outline)
                        }
                        .padding(14)
                        .background(p.surface, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                    }
                    .buttonStyle(.plain)
                }
            }
        }
    }

    private func symbol(_ r: String) -> String {
        switch r {
        case "identity": "person.crop.circle.fill"
        case "person": "graduationcap.fill"
        case "card_balance": "creditcard.fill"
        case let x where x.hasPrefix("library"): "books.vertical.fill"
        case "subscriptions": "bell.badge.fill"
        case "grades": "chart.bar.fill"
        case "exams": "pencil.and.list.clipboard"
        default: "doc.text.fill"
        }
    }

    private func tint(_ r: String) -> Color {
        switch r {
        case "card_balance": p.success
        case let x where x.hasPrefix("library"): p.courseTint
        case "subscriptions": p.warning
        default: p.accent
        }
    }
}

/// 只看某几类资料（图书馆、校园卡入口复用）
struct CampusArchiveScreen: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    var title: String
    var prefixes: [String]
    @State private var data: HDUHelpDataResponse?
    @State private var error = ""

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                if !error.isEmpty { Banner(kind: .error, text: error) }
                if let data { CampusArchiveSections(data: data, resourcePrefixes: prefixes) }
                else if error.isEmpty { ProgressView().frame(maxWidth: .infinity).padding(.top, 40) }
            }
            .padding(p.pageInset)
        }
        .background(p.canvas.ignoresSafeArea())
        .navigationTitle(title)
        .refreshable { await load() }
        .task { await load() }
    }

    private func load() async {
        do { data = try await model.api.hduhelpData(); error = "" } catch { self.error = model.handle(error) }
    }
}

// MARK: - 小组件

struct StatusPill: View {
    @Environment(\.palette) private var p
    var status: CampusDataStatus
    var body: some View {
        let (text, tint): (String, Color) = switch status.state {
        case "live": ("实时", p.success)
        case "cached": ("已缓存", p.accent)
        case "stale": ("可能过期", p.warning)
        case "unavailable": ("不可用", p.danger)
        default: ("未核验", p.outline)
        }
        Pill(text: text, tint: tint).accessibilityLabel(status.message)
    }
}

struct ChipBar: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    var options: [String]
    @Binding var selection: String
    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(options, id: \.self) { c in
                    Button(c) { withAnimation(model.animation) { selection = c } }
                        .font(.footnote.weight(.medium))
                        .foregroundStyle(selection == c ? p.onAccent : p.ink)
                        .padding(.horizontal, 12).frame(minHeight: 32)
                        .background(selection == c ? p.accent : p.surface, in: Capsule())
                }
            }
        }
    }
}
