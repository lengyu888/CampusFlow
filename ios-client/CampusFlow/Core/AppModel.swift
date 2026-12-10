import SwiftUI
import Security

/// 全局账户与导航状态。对应鸿蒙端 Index.ets 中的登录、主题、主入口与跨页刷新信号。
@MainActor
@Observable
final class AppModel {
    enum Phase: Equatable { case restoring, signedOut, onboarding, ready }
    enum Tab: Hashable { case today, assistant, plan, campus }

    var phase: Phase = .restoring
    var baseURL: String {
        didSet { UserDefaults.standard.set(baseURL, forKey: "apiBaseUrl") }
    }
    var user: UserProfile?
    var api: APIClient
    var tab: Tab = .today

    var themeID: ThemeID {
        didSet { UserDefaults.standard.set(themeID.rawValue, forKey: "campusflowThemeId"); palette = .make(themeID) }
    }
    var palette: Palette
    var reduceMotion: Bool {
        didSet { UserDefaults.standard.set(reduceMotion, forKey: "reduceMotion") }
    }
    var keepSignedIn: Bool {
        didSet { UserDefaults.standard.set(keepSignedIn, forKey: "keepSignedIn") }
    }

    /// 跨页刷新：待办/计划被助手或其他页面修改后递增。
    var planningRevision = 0
    /// 从今日或计划页带入助手的提示词。
    var pendingPrompt: String?
    var restoreNotice: String = ""

    init() {
        let defaults = UserDefaults.standard
        let base = defaults.string(forKey: "apiBaseUrl") ?? "http://127.0.0.1:8000"
        let theme = ThemeID(rawValue: defaults.string(forKey: "campusflowThemeId") ?? "") ?? .iosBlue
        baseURL = base
        themeID = theme
        palette = .make(theme)
        reduceMotion = defaults.bool(forKey: "reduceMotion")
        keepSignedIn = defaults.object(forKey: "keepSignedIn") as? Bool ?? true
        api = APIClient(baseURL: base)
    }

    var animation: Animation? { reduceMotion ? nil : .snappy(duration: 0.28) }

    // MARK: 会话恢复（Keychain 保存令牌 + 服务地址，冷启动由原服务重新验证）

    func restore() async {
        guard let saved = SessionVault.load(), saved.baseURL == APIClient.normalize(baseURL) else {
            phase = .signedOut; return
        }
        let client = APIClient(baseURL: saved.baseURL, token: saved.token)
        do {
            let profile = try await client.me()
            guard profile.userId == saved.userId else { throw APIError(status: 401, code: "UNAUTHORIZED", message: "") }
            api = client
            apply(profile)
        } catch let error as APIError where error.isUnauthorized {
            SessionVault.clear()
            restoreNotice = "登录已过期，请重新登录。"
            phase = .signedOut
        } catch {
            restoreNotice = "暂时无法连接原服务，已保留登录状态，可检查网络后重试。"
            phase = .signedOut
        }
    }

    func signIn(_ auth: AuthResponse) {
        api = APIClient(baseURL: baseURL, token: auth.accessToken)
        if keepSignedIn, let base = APIClient.normalize(baseURL) {
            SessionVault.save(.init(baseURL: base, token: auth.accessToken, userId: auth.user.userId))
        } else {
            SessionVault.clear()
        }
        restoreNotice = ""
        apply(auth.user)
    }

    func apply(_ profile: UserProfile) {
        user = profile
        let next: Phase = profile.onboardingComplete ? .ready : .onboarding
        if phase != next { withAnimation(animation) { phase = next } }
    }

    func refreshUser() async {
        if let profile = try? await api.me() { user = profile }
    }

    func signOut() async {
        await api.logout()
        SessionVault.clear()
        api = APIClient(baseURL: baseURL)
        user = nil
        tab = .today
        withAnimation(animation) { phase = .signedOut }
    }

    /// 任何 401 都回到登录页，避免停留在失效会话。
    func handle(_ error: Error) -> String {
        if let api = error as? APIError {
            if api.isUnauthorized {
                SessionVault.clear()
                restoreNotice = "登录已过期，请重新登录。"
                phase = .signedOut
            }
            return api.message
        }
        if error is CancellationError { return "" }
        return error.localizedDescription
    }

    func askAssistant(_ prompt: String) {
        pendingPrompt = prompt
        withAnimation(animation) { tab = .assistant }
    }
}

// MARK: - Keychain：鸿蒙端用系统 Asset 安全存储，iOS 对应使用 Keychain（仅本机、不随备份迁移）

enum SessionVault {
    struct Saved: Codable { var baseURL: String; var token: String; var userId: String }
    private static let service = "com.campusflow.session"

    static func save(_ value: Saved) {
        guard let data = try? JSONEncoder().encode(value) else { return }
        clear()
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: "current",
            kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
            kSecValueData as String: data
        ]
        SecItemAdd(query as CFDictionary, nil)
    }

    static func load() -> Saved? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: "current",
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne
        ]
        var item: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &item) == errSecSuccess, let data = item as? Data else { return nil }
        return try? JSONDecoder().decode(Saved.self, from: data)
    }

    static func clear() {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: "current"
        ]
        SecItemDelete(query as CFDictionary)
    }
}
