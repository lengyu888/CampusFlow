import SwiftUI

/// 对应鸿蒙端 LoginPage.ets：登录 / 注册、服务地址、匿名“检查连接”、保持登录。
struct LoginView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var p

    @State private var registering = false
    @State private var email = ""
    @State private var password = ""
    @State private var displayName = ""
    @State private var apiKey = ""
    @State private var busy = false
    @State private var error = ""
    @State private var probe: (ok: Bool, text: String)?
    @State private var probing = false
    @State private var showServer = false
    @FocusState private var field: Field?

    private enum Field: Hashable { case name, email, password, key }

    private var canSubmit: Bool {
        !busy && email.contains("@") && password.count >= 8 && (!registering || !displayName.trimmingCharacters(in: .whitespaces).isEmpty)
    }

    var body: some View {
        @Bindable var model = model
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                VStack(alignment: .leading, spacing: 12) {
                    BrandMark(size: 60)
                    Text(registering ? "创建行简账号" : "欢迎回到行简").font(.system(size: 30, weight: .bold)).foregroundStyle(p.ink)
                    Text("课表、待办与校园助手，一处安排。").font(.body).foregroundStyle(p.secondary)
                }
                .padding(.top, 36)

                if !model.restoreNotice.isEmpty {
                    Banner(kind: .warning, text: model.restoreNotice,
                           actionTitle: SessionVault.load() != nil ? "重试" : nil) {
                        Task { model.phase = .restoring; await model.restore() }
                    }
                }

                Picker("", selection: $registering.animation(model.animation)) {
                    Text("登录").tag(false)
                    Text("注册").tag(true)
                }
                .pickerStyle(.segmented)

                Card {
                    VStack(spacing: 14) {
                        if registering {
                            FieldBox(label: "昵称") {
                                TextField("如：小航", text: $displayName).textContentType(.nickname)
                                    .focused($field, equals: .name).submitLabel(.next).onSubmit { field = .email }
                            }
                        }
                        FieldBox(label: "邮箱") {
                            TextField("student@example.com", text: $email)
                                .textContentType(.username).keyboardType(.emailAddress)
                                .textInputAutocapitalization(.never).autocorrectionDisabled()
                                .focused($field, equals: .email).submitLabel(.next).onSubmit { field = .password }
                        }
                        FieldBox(label: "密码") {
                            SecureField("至少 8 位", text: $password).textContentType(registering ? .newPassword : .password)
                                .focused($field, equals: .password)
                                .submitLabel(registering ? .next : .go)
                                .onSubmit { if registering { field = .key } else if canSubmit { submit() } }
                        }
                        if registering {
                            FieldBox(label: "DeepSeek API Key（可选）") {
                                SecureField("稍后也可在个人设置中填写", text: $apiKey)
                                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                                    .focused($field, equals: .key).submitLabel(.go)
                                    .onSubmit { if canSubmit { submit() } }
                            }
                            Text("没有 Key 仍可维护课表、管理待办和查看回看；Key 由后端加密保存。")
                                .font(.footnote).foregroundStyle(p.secondary)
                        }
                        Toggle(isOn: $model.keepSignedIn) {
                            VStack(alignment: .leading, spacing: 2) {
                                Text("保持登录").font(.subheadline).foregroundStyle(p.ink)
                                Text("令牌仅保存在本机钥匙串，不保存密码").font(.caption).foregroundStyle(p.secondary)
                            }
                        }
                        .tint(p.accent)
                    }
                }

                if !error.isEmpty { Banner(kind: .error, text: error) }

                Button(action: submit) {
                    HStack(spacing: 8) {
                        if busy { ProgressView().tint(p.onAccent) }
                        Text(busy ? "请稍候…" : registering ? "注册并开始配置" : "登录")
                    }
                }
                .buttonStyle(PrimaryButtonStyle())
                .disabled(!canSubmit)

                serverSection
            }
            .padding(.horizontal, p.pageInset)
            .padding(.bottom, 40)
        }
        .scrollDismissesKeyboard(.interactively)
        .contentShape(Rectangle())
        .onTapGesture { field = nil }
        .pageBackground()
    }

    private var serverSection: some View {
        @Bindable var model = model
        return VStack(alignment: .leading, spacing: 10) {
            Button {
                withAnimation(model.animation) { showServer.toggle() }
            } label: {
                HStack {
                    Image(systemName: "server.rack")
                    Text("服务地址").font(.subheadline)
                    Text(model.baseURL).font(.footnote).foregroundStyle(p.secondary).lineLimit(1)
                    Spacer()
                    Image(systemName: showServer ? "chevron.up" : "chevron.down").font(.caption)
                }
                .foregroundStyle(p.ink)
            }
            if showServer {
                Card {
                    VStack(alignment: .leading, spacing: 12) {
                        FieldBox(label: "后端地址") {
                            TextField("http://127.0.0.1:8000", text: $model.baseURL)
                                .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                        }
                        Text("iOS 模拟器使用 http://127.0.0.1:8000；真机请填写电脑的局域网 IP。")
                            .font(.footnote).foregroundStyle(p.secondary)
                        HStack {
                            Button(probing ? "检查中…" : "检查连接", action: checkConnection)
                                .buttonStyle(SoftButtonStyle()).disabled(probing)
                            if let probe {
                                Label(probe.text, systemImage: probe.ok ? "checkmark.circle.fill" : "xmark.circle.fill")
                                    .font(.footnote).foregroundStyle(probe.ok ? p.success : p.danger)
                            }
                        }
                    }
                }
            }
        }
    }

    private func checkConnection() {
        guard let base = APIClient.normalize(model.baseURL) else { probe = (false, "地址格式不正确"); return }
        probing = true
        Task {
            let started = Date()
            do {
                let health = try await APIClient(baseURL: base).health()
                let ms = Int(Date().timeIntervalSince(started) * 1000)
                probe = health.status == "ok" ? (true, "行简服务正常 · \(ms)ms") : (false, "响应不是行简服务")
            } catch let e as APIError where e.code == "INVALID_RESPONSE" {
                probe = (false, "响应不是行简服务")
            } catch {
                probe = (false, "网络不可达或后端未启动")
            }
            probing = false
        }
    }

    private func submit() {
        guard let base = APIClient.normalize(model.baseURL) else { error = "服务地址格式不正确。"; return }
        busy = true; error = ""; field = nil
        Task {
            defer { busy = false }
            do {
                let client = APIClient(baseURL: base)
                let auth = registering
                    ? try await client.register(email: email.trimmingCharacters(in: .whitespaces), password: password,
                                                displayName: displayName.trimmingCharacters(in: .whitespaces), apiKey: apiKey)
                    : try await client.login(email: email.trimmingCharacters(in: .whitespaces), password: password)
                password = ""; apiKey = ""
                model.signIn(auth)
            } catch {
                self.error = (error as? APIError)?.message ?? error.localizedDescription
            }
        }
    }
}
