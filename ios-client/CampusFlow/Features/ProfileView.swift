import SwiftUI

/// 对应鸿蒙端 ProfilePage.ets：资料、DeepSeek Key、主题切换、减少动态效果、连接检查与退出。
struct ProfileView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @Environment(\.palette) private var p

    @State private var displayName = ""
    @State private var school = ""
    @State private var campus = ""
    @State private var semester = ""
    @State private var apiKey = ""
    @State private var busy = false
    @State private var message = ""
    @State private var error = ""
    @State private var probe = ""
    @State private var confirmLogout = false

    var body: some View {
        @Bindable var model = model
        NavigationStack {
            Form {
                Section {
                    HStack(spacing: 14) {
                        Avatar(name: model.user?.displayName ?? "行", size: 56)
                        VStack(alignment: .leading, spacing: 3) {
                            Text(model.user?.displayName ?? "").font(.title3.bold()).foregroundStyle(p.ink)
                            Text(model.user?.email ?? "").font(.subheadline).foregroundStyle(p.secondary)
                            if model.user?.role == "admin" { Pill(text: "管理员", tint: p.accent) }
                        }
                    }
                    .padding(.vertical, 4)
                }

                Section("个人资料") {
                    labeled("昵称", text: $displayName, prompt: "如：小航")
                    labeled("学校", text: $school, prompt: "学校全称")
                    labeled("校区", text: $campus, prompt: "如：下沙校区")
                    labeled("学期", text: $semester, prompt: "如：2026-2027 第一学期")
                }

                Section {
                    SecureField(model.user?.apiKeyConfigured == true ? "已配置（\(model.user?.apiKeyHint ?? "")），留空保持不变" : "填写 DeepSeek API Key",
                                text: $apiKey)
                        .textInputAutocapitalization(.never).autocorrectionDisabled()
                } header: {
                    Text("模型")
                } footer: {
                    Text("Key 由后端使用 Fernet 加密保存，不会写入本机或回显。")
                }

                Section {
                    Button(action: save) {
                        HStack { Spacer(); if busy { ProgressView() }; Text(busy ? "保存中…" : "保存修改").bold(); Spacer() }
                    }
                    .disabled(busy || displayName.trimmingCharacters(in: .whitespaces).isEmpty)
                    if !message.isEmpty { Text(message).foregroundStyle(p.success).font(.footnote) }
                    if !error.isEmpty { Text(error).foregroundStyle(p.danger).font(.footnote) }
                }

                Section("外观") {
                    HStack(spacing: 12) {
                        ForEach(ThemeID.allCases) { theme in
                            ThemeSwatch(theme: theme, selected: model.themeID == theme) {
                                withAnimation(model.animation) { model.themeID = theme }
                            }
                        }
                    }
                    .padding(.vertical, 6)
                    Toggle("减少动态效果", isOn: $model.reduceMotion)
                }

                Section {
                    LabeledContent("服务地址", value: model.api.baseURL)
                    Button("检查连接") {
                        Task {
                            do { _ = try await model.api.health(); probe = "连接正常" } catch { probe = "网络不可达或后端未启动" }
                        }
                    }
                    if !probe.isEmpty { Text(probe).font(.footnote).foregroundStyle(probe == "连接正常" ? p.success : p.danger) }
                } header: { Text("服务与本机数据") } footer: {
                    Text("保持登录令牌仅存放在本机钥匙串，退出时清除。")
                }

                Section {
                    Button("退出登录", role: .destructive) { confirmLogout = true }
                }
            }
            .scrollContentBackground(.hidden)
            .background(p.canvas.ignoresSafeArea())
            .navigationTitle("个人设置")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("完成") { dismiss() } } }
            .onAppear(perform: fill)
            .confirmationDialog("退出登录？", isPresented: $confirmLogout, titleVisibility: .visible) {
                Button("退出", role: .destructive) { Task { dismiss(); await model.signOut() } }
            } message: {
                Text("服务器上的课表、待办与会话会保留，下次登录可继续使用。")
            }
        }
        .environment(\.palette, model.palette)
        .tint(model.palette.accent)
        // 主题在本页内切换时，sheet 自身也要跟着切换明暗，否则会停留在打开时的配色。
        .preferredColorScheme(model.themeID.isDark ? .dark : .light)
    }

    private func labeled(_ title: String, text: Binding<String>, prompt: String) -> some View {
        HStack(spacing: 16) {
            Text(title).foregroundStyle(p.secondary).frame(width: 44, alignment: .leading)
            TextField(prompt, text: text).foregroundStyle(p.ink)
        }
    }

    private func fill() {
        guard let user = model.user else { return }
        displayName = user.displayName
        school = user.school ?? ""
        campus = user.campus ?? ""
        semester = user.semester ?? ""
    }

    private func save() {
        busy = true; message = ""; error = ""
        Task {
            defer { busy = false }
            do {
                let profile = try await model.api.updateSettings(displayName: displayName.trimmingCharacters(in: .whitespaces),
                                                                 school: school, campus: campus, semester: semester,
                                                                 apiKey: apiKey.trimmingCharacters(in: .whitespaces))
                model.user = profile
                apiKey = ""
                message = "已保存"
            } catch { self.error = model.handle(error) }
        }
    }
}

struct ThemeSwatch: View {
    var theme: ThemeID
    var selected: Bool
    var action: () -> Void
    var body: some View {
        let palette = Palette.make(theme)
        Button(action: action) {
            VStack(spacing: 8) {
                ZStack(alignment: .bottomLeading) {
                    RoundedRectangle(cornerRadius: 12, style: .continuous).fill(palette.canvas)
                    VStack(alignment: .leading, spacing: 4) {
                        RoundedRectangle(cornerRadius: 3).fill(palette.ink).frame(width: 36, height: 6)
                        RoundedRectangle(cornerRadius: 6).fill(palette.surface).frame(height: 18)
                            .overlay(alignment: .leading) { Circle().fill(palette.accent).frame(width: 8).padding(.leading, 6) }
                        RoundedRectangle(cornerRadius: 6).fill(palette.accent).frame(height: 14)
                    }
                    .padding(8)
                }
                .frame(height: 76)
                .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .stroke(selected ? palette.accent : Color.gray.opacity(0.25), lineWidth: selected ? 2.5 : 1))
                HStack(spacing: 4) {
                    if selected { Image(systemName: "checkmark.circle.fill").foregroundStyle(palette.accent) }
                    Text(theme.name).font(.footnote.weight(.medium)).foregroundStyle(.primary)
                }
            }
        }
        .buttonStyle(.plain)
        .frame(maxWidth: .infinity)
    }
}
