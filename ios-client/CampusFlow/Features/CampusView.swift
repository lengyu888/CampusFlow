import SwiftUI

/// 对应鸿蒙端 CampusPage + CampusServicesPage + SkillsPage：校园地点、通知、校园服务（HDUHelp）与能力管理。
struct CampusView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p

    @State private var data: CampusDataSnapshot?
    @State private var hdu: HDUHelpStatus?
    @State private var skillCount = (installed: 0, total: 0)
    @State private var query = ""
    @State private var category = "全部"
    @State private var error = ""
    @State private var loading = false
    @State private var selectedPlace: CampusDataPlace?

    private var categories: [String] {
        ["全部"] + Array(Set((data?.places ?? []).map(\.category))).sorted()
    }

    private var places: [CampusDataPlace] {
        (data?.places ?? []).filter { place in
            (category == "全部" || place.category == category) &&
            (query.isEmpty || place.name.localizedCaseInsensitiveContains(query) || place.aliases.contains { $0.localizedCaseInsensitiveContains(query) })
        }
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: p.sectionGap) {
                    header
                    if !error.isEmpty { Banner(kind: .error, text: error, actionTitle: "重试") { Task { await load() } } }
                    servicesGrid
                    entries
                    studyTools
                    placesSection
                    if let notices = data?.notices, !notices.isEmpty { noticesSection(notices) }
                }
                .padding(.horizontal, p.pageInset).padding(.top, 8).padding(.bottom, 32)
            }
            .pageBackground()
            .edgeScrims()
            .refreshable { await load() }
            .toolbar(.hidden, for: .navigationBar)
            .task { await load() }
            .sheet(item: $selectedPlace) { PlaceDetailSheet(place: $0) }
            .navigationDestination(for: String.self) { route in
                switch route {
                case "skills": SkillsView()
                case "hduhelp": HDUHelpView(onChange: { Task { await load() } })
                case "classrooms": ClassroomsView()
                case "electricity": ElectricityView()
                case "library": CampusArchiveScreen(title: "图书馆", prefixes: ["library"])
                case "card": CampusArchiveScreen(title: "校园卡", prefixes: ["card"])
                case StudyRoute.countdowns, StudyRoute.habits, StudyRoute.grades, StudyRoute.recall:
                    StudyRoute.destination(route)
                default: EmptyView()
                }
            }
        }
    }

    private var header: some View {
        HStack(alignment: .center) {
            VStack(alignment: .leading, spacing: 4) {
                Text("校园").font(.system(size: 34, weight: .bold)).foregroundStyle(p.ink)
                Text([model.user?.school, model.user?.campus].compactMap { $0 }.joined(separator: " · "))
                    .font(.subheadline).foregroundStyle(p.secondary)
            }
            Spacer()
            ProfileButton()
        }
        .padding(.top, 8)
    }

    private var connected: Bool { hdu?.connectionState == "connected" }

    private var servicesGrid: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: "校园服务")
            // 未连接时只提示一次，四个服务仍说明各自能看什么，而不是重复四遍“需连接”。
            if !connected {
                NavigationLink(value: "hduhelp") {
                    HStack(spacing: 12) {
                        IconBadge(symbol: "link", tint: p.accent, size: 32)
                        VStack(alignment: .leading, spacing: 2) {
                            Text("连接 HDUHelp").font(.subheadline.weight(.semibold)).foregroundStyle(p.ink)
                            Text("连接后即可查看下面四项校园服务").font(.caption).foregroundStyle(p.secondary)
                        }
                        Spacer()
                        Text("去连接").font(.subheadline.weight(.semibold)).foregroundStyle(p.onAccent)
                            .padding(.horizontal, 14).padding(.vertical, 7)
                            .background(p.accent, in: Capsule())
                    }
                    .padding(12)
                    .background(p.accentSoft, in: RoundedRectangle(cornerRadius: p.cardRadius, style: .continuous))
                }
                .buttonStyle(PressScaleStyle())
            }
            LazyVGrid(columns: [GridItem(.flexible(), spacing: 10), GridItem(.flexible(), spacing: 10)], spacing: 10) {
                ForEach(services, id: \.title) { item in
                    NavigationLink(value: connected ? item.route : "hduhelp") {
                        ServiceTile(symbol: item.symbol, title: item.title, subtitle: item.detail, tint: item.tint, locked: !connected)
                    }
                    .buttonStyle(PressScaleStyle())
                    .accessibilityLabel(connected ? "\(item.title)，\(item.detail)" : "\(item.title)，需先连接 HDUHelp")
                }
            }
        }
    }

    private var services: [(symbol: String, title: String, detail: String, tint: Color, route: String)] {
        [("door.left.hand.open", "空闲教室", "当前时段 · 按楼筛选", p.accent, "classrooms"),
         ("bolt.fill", "寝室电费", "余额与近 14 天记录", p.warning, "electricity"),
         ("books.vertical.fill", "图书馆", "到馆、借阅与座位记录", p.courseTint, "library"),
         ("creditcard.fill", "校园卡", "可用余额", p.success, "card")]
    }

    private var entries: some View {
        Card(padding: 0) {
            NavigationLink(value: "hduhelp") {
                rowLabel(symbol: "person.text.rectangle.fill", title: "我的校园档案",
                         subtitle: connected ? "已连接 HDUHelp\(hdu?.externalName.map { " · \($0)" } ?? "")" : "连接 HDUHelp 后同步学籍、成绩与考试",
                         tint: connected ? p.success : p.outline)
            }
            Divider().padding(.leading, 62)
            NavigationLink(value: "skills") {
                rowLabel(symbol: "puzzlepiece.extension.fill", title: "能力管理",
                         subtitle: "官方 Skills 已启用 \(skillCount.installed)/\(skillCount.total)", tint: p.courseTint)
            }
            Divider().padding(.leading, 62)
            Button { model.askAssistant("从宿舍到图书馆怎么走，大概多久？") } label: {
                rowLabel(symbol: "map.fill", title: "校园导航", subtitle: "通过助手查询参考路线与步行时间", tint: p.accent)
            }
        }
        .buttonStyle(PressableRowStyle())
    }

    private var studyTools: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: "学习工具")
            Card(padding: 0) {
                NavigationLink(value: StudyRoute.countdowns) {
                    rowLabel(symbol: "calendar.badge.clock", title: "倒数日", subtitle: "考试、截止与假期还剩几天", tint: p.accent)
                }
                Divider().padding(.leading, 62)
                NavigationLink(value: StudyRoute.habits) {
                    rowLabel(symbol: "checkmark.seal.fill", title: "习惯打卡", subtitle: "每周目标、连续天数与 5 周记录", tint: p.success)
                }
                Divider().padding(.leading, 62)
                NavigationLink(value: StudyRoute.grades) {
                    rowLabel(symbol: "graduationcap.fill", title: "成绩 GPA", subtitle: "学分加权绩点与目标测算", tint: p.courseTint)
                }
                Divider().padding(.leading, 62)
                NavigationLink(value: StudyRoute.recall) {
                    rowLabel(symbol: "rectangle.on.rectangle.angled", title: "回忆卡", subtitle: "每节课一个问题，按间隔复习", tint: p.warning)
                }
            }
            .buttonStyle(PressableRowStyle())
        }
    }

    private func rowLabel(symbol: String, title: String, subtitle: String, tint: Color) -> some View {
        HStack(spacing: 12) {
            IconBadge(symbol: symbol, tint: tint)
            VStack(alignment: .leading, spacing: 2) {
                Text(title).foregroundStyle(p.ink)
                Text(subtitle).font(.footnote).foregroundStyle(p.secondary).lineLimit(1)
            }
            Spacer()
            Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(p.outline.opacity(0.7))
        }
        .padding(.horizontal, p.cardInset).padding(.vertical, 12)
        .contentShape(Rectangle())
    }

    private var placesSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: "校园地点")
            HStack(spacing: 8) {
                Image(systemName: "magnifyingglass").foregroundStyle(p.outline)
                TextField("搜索地点或别名", text: $query)
                if !query.isEmpty { Button { query = "" } label: { Image(systemName: "xmark.circle.fill").foregroundStyle(p.outline) } }
            }
            .padding(.horizontal, 12).frame(minHeight: 42)
            .background(p.surface, in: RoundedRectangle(cornerRadius: p.controlRadius, style: .continuous))
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(categories, id: \.self) { c in
                        Button(c) { withAnimation(model.animation) { category = c } }
                            .font(.footnote.weight(.medium))
                            .foregroundStyle(category == c ? p.onAccent : p.ink)
                            .padding(.horizontal, 12).frame(minHeight: 32)
                            .background(category == c ? p.accent : p.surface, in: Capsule())
                    }
                }
            }
            if let package = data?.package {
                Text("数据包 v\(package.version) · 开放时段为参考资料，当前开放情况未实时核验。")
                    .font(.caption).foregroundStyle(p.outline).padding(.horizontal, 4)
            }
            if loading && data == nil { ProgressView().frame(maxWidth: .infinity) }
            if data != nil && places.isEmpty { EmptyHint(symbol: "mappin.slash", text: "没有匹配的地点") }
            Card(padding: 0) {
                ForEach(places) { place in
                    Button { selectedPlace = place } label: {
                        HStack(spacing: 12) {
                            IconBadge(symbol: PlaceStyle.symbol(place.category), tint: PlaceStyle.tint(place.category, p), size: 34)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(place.shortName).foregroundStyle(p.ink)
                                Text([place.category, place.zone].filter { !$0.isEmpty }.joined(separator: " · "))
                                    .font(.caption).foregroundStyle(p.secondary)
                            }
                            Spacer()
                            Text(place.openHours).font(.caption.monospacedDigit()).foregroundStyle(p.secondary)
                        }
                        .padding(.horizontal, p.cardInset).padding(.vertical, 10)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(PressableRowStyle())
                    if place.id != places.last?.id { Divider().padding(.leading, 62) }
                }
            }
            .opacity(places.isEmpty ? 0 : 1)
        }
    }

    private func noticesSection(_ notices: [CampusNotice]) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: "校园通知")
            ForEach(notices) { notice in
                Card {
                    VStack(alignment: .leading, spacing: 6) {
                        HStack { Pill(text: notice.category, tint: p.accent); Spacer()
                            Text(CFDate.parse(notice.publishedAt).map(CFDate.relative) ?? "").font(.caption).foregroundStyle(p.outline) }
                        Text(notice.title).font(.headline).foregroundStyle(p.ink)
                        Text(notice.content).font(.subheadline).foregroundStyle(p.secondary).lineLimit(4)
                        Text("来源：\(notice.source)").font(.caption).foregroundStyle(p.outline)
                    }
                }
            }
        }
    }

    private func load() async {
        loading = true; defer { loading = false }
        do {
            data = try await model.api.campusData()
            error = ""
        } catch let e as APIError where e.code == "DATA_SCOPE_UNSUPPORTED" {
            error = "当前学校或校区还没有内置校园数据包。"
        } catch { self.error = model.handle(error) }
        hdu = try? await model.api.hduhelpStatus()
        if let skills = try? await model.api.skills() {
            skillCount = (skills.filter { $0.installed && $0.enabled }.count, skills.count)
        }
    }
}

enum PlaceStyle {
    static func symbol(_ category: String) -> String {
        switch category {
        case let c where c.contains("学习"): "books.vertical.fill"
        case let c where c.contains("餐") || c.contains("食"): "fork.knife"
        case let c where c.contains("医"): "cross.case.fill"
        case let c where c.contains("运动") || c.contains("体育"): "figure.run"
        case let c where c.contains("教学"): "building.columns.fill"
        case let c where c.contains("生活") || c.contains("宿"): "house.fill"
        case let c where c.contains("行政") || c.contains("办事"): "building.2.fill"
        case let c where c.contains("交通") || c.contains("门"): "door.garage.open"
        default: "mappin.circle.fill"
        }
    }

    static func tint(_ category: String, _ p: Palette) -> Color {
        switch category {
        case let c where c.contains("学习"): p.courseTint
        case let c where c.contains("餐") || c.contains("食"): p.warning
        case let c where c.contains("医"): p.danger
        case let c where c.contains("运动") || c.contains("体育"): p.success
        default: p.accent
        }
    }
}

struct ServiceTile: View {
    @Environment(\.palette) private var p
    var symbol: String
    var title: String
    var subtitle: String
    var tint: Color
    var locked = false
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .top) {
                IconBadge(symbol: symbol, tint: locked ? p.outline : tint, size: 36)
                Spacer()
                if locked {
                    Image(systemName: "lock.fill").font(.caption2).foregroundStyle(p.outline)
                }
            }
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.subheadline.weight(.semibold)).foregroundStyle(p.ink)
                Text(subtitle).font(.caption).foregroundStyle(p.secondary).lineLimit(1)
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(p.surface, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .shadow(color: .black.opacity(0.03), radius: 6, y: 2)
    }
}

struct PlaceDetailSheet: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p
    var place: CampusDataPlace

    var body: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: 16) {
                HStack(spacing: 14) {
                    IconBadge(symbol: PlaceStyle.symbol(place.category), tint: PlaceStyle.tint(place.category, p), size: 52)
                    VStack(alignment: .leading, spacing: 4) {
                        Text(place.shortName).font(.title2.bold()).foregroundStyle(p.ink)
                        Text([place.category, place.zone].filter { !$0.isEmpty }.joined(separator: " · ")).foregroundStyle(p.secondary)
                    }
                }
                Card {
                    VStack(alignment: .leading, spacing: 10) {
                        LabeledContent("开放时段", value: place.openHours)
                        if let walk = place.walkMinutes { LabeledContent("步行", value: "约 \(walk) 分钟") }
                        if !place.aliases.isEmpty { LabeledContent("别名", value: place.aliases.joined(separator: "、")) }
                        LabeledContent("来源", value: place.source)
                    }
                    .font(.subheadline)
                }
                Text("开放时段为参考资料，当前开放情况未实时核验，请以现场公告为准。").font(.caption).foregroundStyle(p.outline)
                Spacer()
                Button {
                    dismiss()
                    model.askAssistant("帮我查一下去\(place.aliases.first ?? place.shortName)的路线和步行时间")
                } label: { Label("请助手规划路线", systemImage: "figure.walk") }
                .buttonStyle(PrimaryButtonStyle())
            }
            .padding(p.pageInset)
            .background(p.canvas.ignoresSafeArea())
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("完成") { dismiss() } } }
        }
        .presentationDetents([.medium, .large])
    }
}

// MARK: - 能力管理（官方 Skills）

struct SkillsView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    @State private var skills: [SkillSummary] = []
    @State private var error = ""
    @State private var installing: SkillSummary?
    @State private var busy: Set<String> = []

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                Text("安装前会逐项列出权限；写入类操作仍需你逐笔确认。").font(.subheadline).foregroundStyle(p.secondary)
                if !error.isEmpty { Banner(kind: .error, text: error) }
                ForEach(skills) { skill in
                    Card {
                        VStack(alignment: .leading, spacing: 10) {
                            HStack(alignment: .top) {
                                VStack(alignment: .leading, spacing: 4) {
                                    HStack(spacing: 6) {
                                        Text(skill.name).font(.headline).foregroundStyle(p.ink)
                                        if skill.official { Image(systemName: "checkmark.seal.fill").foregroundStyle(p.accent).font(.footnote) }
                                    }
                                    Text("\(skill.category) · v\(skill.installedVersion ?? skill.version)").font(.caption).foregroundStyle(p.secondary)
                                }
                                Spacer()
                                if skill.installed {
                                    Toggle("", isOn: Binding(get: { skill.enabled }, set: { value in Task { await toggle(skill, value) } }))
                                        .labelsHidden().tint(p.accent).disabled(busy.contains(skill.id))
                                } else {
                                    Button("安装") { installing = skill }.buttonStyle(SoftButtonStyle()).disabled(busy.contains(skill.id))
                                }
                            }
                            Text(skill.description).font(.subheadline).foregroundStyle(p.secondary)
                            FlowTags(tags: skill.capabilities)
                            if skill.installed {
                                Button("卸载", role: .destructive) { Task { await uninstall(skill) } }.font(.footnote)
                            }
                        }
                    }
                }
            }
            .padding(p.pageInset)
        }
        .background(p.canvas.ignoresSafeArea())
        .navigationTitle("能力管理")
        .task { await load() }
        .alert("安装「\(installing?.name ?? "")」", isPresented: Binding(get: { installing != nil }, set: { _ in })) {
            Button("同意并安装") { if let s = installing { installing = nil; Task { await install(s) } } }
            Button("取消", role: .cancel) { installing = nil }
        } message: {
            Text((installing?.permissions ?? []).map { "\($0.access == "write" ? "【写入】" : "【读取】")\($0.label)：\($0.description)" }.joined(separator: "\n"))
        }
    }

    private func load() async {
        do { skills = try await model.api.skills() } catch { self.error = model.handle(error) }
    }

    private func replace(_ s: SkillSummary) { if let i = skills.firstIndex(where: { $0.id == s.id }) { skills[i] = s } }

    private func install(_ s: SkillSummary) async {
        busy.insert(s.id); defer { busy.remove(s.id) }
        do { replace(try await model.api.installSkill(s)) } catch { self.error = model.handle(error) }
    }

    private func toggle(_ s: SkillSummary, _ on: Bool) async {
        busy.insert(s.id); defer { busy.remove(s.id) }
        do { replace(try await model.api.setSkill(s.id, enabled: on)) } catch { self.error = model.handle(error) }
    }

    private func uninstall(_ s: SkillSummary) async {
        busy.insert(s.id); defer { busy.remove(s.id) }
        do { try await model.api.uninstallSkill(s.id); await load() } catch { self.error = model.handle(error) }
    }
}

struct FlowTags: View {
    @Environment(\.palette) private var p
    var tags: [String]
    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 6) { ForEach(tags, id: \.self) { Pill(text: $0, tint: p.accent) } }
        }
    }
}

// MARK: - HDUHelp 校园档案

struct HDUHelpView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p
    var onChange: () -> Void
    @State private var status: HDUHelpStatus?
    @State private var data: HDUHelpDataResponse?
    @State private var pat = ""
    @State private var busy = false
    @State private var error = ""
    @State private var notice = ""
    @State private var confirmDisconnect = false

    private var connected: Bool { status?.connectionState == "connected" }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                statusCard
                if !error.isEmpty { Banner(kind: .error, text: error) }
                if !notice.isEmpty { Banner(kind: .success, text: notice) }
                if connected {
                    if let data { CampusArchiveSections(data: data) }
                    else { ProgressView("正在读取校园资料…").frame(maxWidth: .infinity).padding(.top, 20) }
                    Button("断开连接并清理数据", role: .destructive) { confirmDisconnect = true }
                        .font(.subheadline).frame(maxWidth: .infinity).padding(.top, 8)
                } else {
                    connectForm
                }
            }
            .padding(p.pageInset)
        }
        .background(p.canvas.ignoresSafeArea())
        .navigationTitle("我的校园档案")
        .refreshable { await reload() }
        .task { await reload() }
        .confirmationDialog("断开 HDUHelp？", isPresented: $confirmDisconnect, titleVisibility: .visible) {
            Button("断开并清理", role: .destructive) {
                Task { await run { try await model.api.disconnectHDUHelp(); data = nil; notice = "已断开，已同步的校园资料已清理" } }
            }
        } message: {
            Text("会删除行简后端保存的令牌与已同步资料；不影响你在 HDUHelp 的账户。")
        }
    }

    private var statusCard: some View {
        HStack(spacing: 12) {
            IconBadge(symbol: connected ? "checkmark.shield.fill" : "link", tint: connected ? p.success : p.outline, size: 44)
            VStack(alignment: .leading, spacing: 3) {
                Text(connected ? "已连接 HDUHelp" : "未连接 HDUHelp").font(.headline).foregroundStyle(p.ink)
                Group {
                    if connected {
                        Text([status?.externalName, status?.tokenHint.map { "令牌 \($0)" },
                              CFDate.parse(status?.lastSyncedAt).map { "同步于 " + CFDate.relative($0) }]
                            .compactMap { $0 }.joined(separator: " · "))
                    } else {
                        Text("连接后可查看学籍、校园卡、图书馆与空闲教室")
                    }
                }
                .font(.caption).foregroundStyle(p.secondary)
            }
            Spacer(minLength: 4)
            if connected {
                Button { Task { await run { try await model.api.syncHDUHelp(); notice = "已同步可访问的校园资料" } } } label: {
                    if busy { ProgressView() } else { Image(systemName: "arrow.clockwise") }
                }
                .buttonStyle(SoftButtonStyle()).disabled(busy).accessibilityLabel("立即同步")
            }
        }
        .padding(p.cardInset)
        .cardSurface()
    }

    private var connectForm: some View {
        VStack(alignment: .leading, spacing: 12) {
            FieldBox(label: "个人访问令牌") {
                SecureField("hduhelp_pat_…", text: $pat).textInputAutocapitalization(.never).autocorrectionDisabled()
            }
            Button {
                Task { await run { try await model.api.connectHDUHelp(pat: pat.trimmingCharacters(in: .whitespaces)); pat = ""; notice = "连接成功" } }
            } label: {
                HStack { if busy { ProgressView().tint(p.onAccent) }; Text(busy ? "连接中…" : "连接 HDUHelp") }
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(busy || !pat.hasPrefix("hduhelp_pat_"))
            Text("行简不收集杭电密码。令牌仅提交给你自己的行简后端，以密文保存，页面只显示末四位；系统按令牌实际权限同步，单项未授权不影响其他资料。")
                .font(.footnote).foregroundStyle(p.secondary)
        }
    }

    private func reload() async {
        status = try? await model.api.hduhelpStatus()
        if connected {
            do { data = try await model.api.hduhelpData() } catch { self.error = model.handle(error) }
        }
    }

    private func run(_ work: () async throws -> Void) async {
        busy = true; error = ""; notice = ""
        defer { busy = false }
        do { try await work() } catch { self.error = model.handle(error) }
        await reload()
        onChange()
    }
}
