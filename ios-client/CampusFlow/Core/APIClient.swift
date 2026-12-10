import Foundation

struct APIError: LocalizedError, Equatable {
    var status: Int
    var code: String
    var message: String
    var errorDescription: String? { message }

    var isUnauthorized: Bool { status == 401 }
    var needsModelKey: Bool { code == "MODEL_KEY_REQUIRED" }

    static func network(_ detail: String = "") -> APIError {
        APIError(status: 0, code: "NETWORK_ERROR",
                 message: "无法连接服务，请检查地址、网络或后端是否已启动。")
    }
}

/// 统一的 FastAPI 请求层：Bearer 鉴权、snake_case 转换、错误中文化。
final class APIClient: @unchecked Sendable {
    let baseURL: String
    var token: String

    init(baseURL: String, token: String = "") {
        self.baseURL = APIClient.normalize(baseURL) ?? baseURL
        self.token = token
    }

    static func normalize(_ raw: String) -> String? {
        var value = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        while value.hasSuffix("/") { value.removeLast() }
        guard let url = URL(string: value), let scheme = url.scheme?.lowercased(),
              ["http", "https"].contains(scheme), url.host != nil else { return nil }
        return value
    }

    private static let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        return d
    }()

    private static let encoder: JSONEncoder = {
        let e = JSONEncoder()
        e.keyEncodingStrategy = .convertToSnakeCase
        return e
    }()

    static func jsonObject<T: Encodable>(_ value: T) -> Any {
        let data = (try? encoder.encode(value)) ?? Data("null".utf8)
        return (try? JSONSerialization.jsonObject(with: data, options: [.fragmentsAllowed])) ?? NSNull()
    }

    private lazy var session: URLSession = {
        let config = URLSessionConfiguration.ephemeral
        config.requestCachePolicy = .reloadIgnoringLocalCacheData
        config.timeoutIntervalForRequest = 90
        return URLSession(configuration: config)
    }()

    @discardableResult
    func send<T: Decodable>(_ method: String, _ path: String, body: [String: Any]? = nil,
                            timeout: TimeInterval = 30, as type: T.Type = T.self) async throws -> T {
        let data = try await raw(method, path, body: body, timeout: timeout)
        if T.self == EmptyResponse.self { return EmptyResponse() as! T }
        do {
            return try APIClient.decoder.decode(T.self, from: data)
        } catch {
            #if DEBUG
            print("[CampusFlow] decode \(path) failed: \(error)")
            #endif
            throw APIError(status: 200, code: "INVALID_RESPONSE", message: "服务返回的数据格式与行简不一致，请确认后端版本。")
        }
    }

    func raw(_ method: String, _ path: String, body: [String: Any]? = nil, timeout: TimeInterval = 30) async throws -> Data {
        guard let url = URL(string: baseURL + path) else {
            throw APIError(status: 0, code: "INVALID_SERVICE_URL", message: "服务地址格式不正确，请重新核对。")
        }
        var request = URLRequest(url: url, timeoutInterval: timeout)
        request.httpMethod = method
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        if !token.isEmpty { request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization") }
        if let body {
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONSerialization.data(withJSONObject: body)
        } else if method == "POST" {
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = Data("{}".utf8)
        }
        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await session.data(for: request)
        } catch {
            if (error as? URLError)?.code == .cancelled { throw CancellationError() }
            throw APIError.network()
        }
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard (200..<300).contains(status) else { throw APIClient.failure(status: status, data: data) }
        return data
    }

    static func failure(status: Int, data: Data) -> APIError {
        var code = "HTTP_ERROR"
        var message = ""
        if let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
            code = object["code"] as? String ?? code
            if let detail = object["detail"] as? String {
                message = detail
            } else if let detail = object["detail"] as? [String: Any] {
                message = detail["message"] as? String ?? ""
            } else if let list = object["detail"] as? [[String: Any]] {
                message = list.compactMap { $0["msg"] as? String }.prefix(2).joined(separator: "；")
                if !message.isEmpty { message = "提交内容未通过校验：" + message }
            } else if let text = object["message"] as? String {
                message = text
            }
        }
        if message.isEmpty {
            switch status {
            case 401: message = "登录已过期，请重新登录。"
            case 403: message = "当前账号没有权限执行此操作。"
            case 404: message = "请求的资源不存在或已被删除。"
            case 409: message = "数据已被其他操作修改，请刷新后重试。"
            case 500...: message = "服务暂时不可用，请稍后重试。"
            default: message = "请求失败（\(status)）。"
            }
        }
        if status == 401 { code = "UNAUTHORIZED" }
        return APIError(status: status, code: code, message: message)
    }
}

struct EmptyResponse: Decodable {}

// MARK: - 业务接口

extension APIClient {
    func health() async throws -> HealthResponse { try await send("GET", "/health", timeout: 5) }

    func login(email: String, password: String) async throws -> AuthResponse {
        try await send("POST", "/api/v1/auth/login", body: ["email": email, "password": password], timeout: 10)
    }

    func register(email: String, password: String, displayName: String, apiKey: String?) async throws -> AuthResponse {
        var body: [String: Any] = ["email": email, "password": password, "display_name": displayName]
        if let apiKey, !apiKey.isEmpty { body["api_key"] = apiKey }
        return try await send("POST", "/api/v1/auth/register", body: body, timeout: 10)
    }

    func logout() async { _ = try? await raw("POST", "/api/v1/auth/logout", timeout: 5) }
    func me() async throws -> UserProfile { try await send("GET", "/api/v1/me", timeout: 8) }

    func updateSettings(displayName: String, school: String?, campus: String?, semester: String?, apiKey: String?) async throws -> UserProfile {
        var body: [String: Any] = ["display_name": displayName]
        if let school { body["school"] = school }
        if let campus { body["campus"] = campus }
        if let semester { body["semester"] = semester }
        if let apiKey, !apiKey.isEmpty { body["api_key"] = apiKey }
        return try await send("PUT", "/api/v1/me/settings", body: body)
    }

    // 首次配置
    func onboarding() async throws -> OnboardingSnapshot { try await send("GET", "/api/v1/onboarding") }

    func onboardingCampusData(school: String, campus: String) async throws -> CampusDataSnapshot {
        try await send("GET", "/api/v1/onboarding/campus-data?school=\(school.urlQuery)&campus=\(campus.urlQuery)")
    }

    func completeOnboarding(school: String, campus: String, semester: String, timetable: [TimetableEntry],
                            map: CampusMapSummary, revision: String) async throws -> OnboardingResponse {
        try await send("PUT", "/api/v1/onboarding", body: [
            "school": school, "campus": campus, "semester": semester,
            "timetable": APIClient.jsonObject(timetable),
            "campus_map": APIClient.jsonObject(map),
            "operation_id": UUID().uuidString.lowercased(),
            "expected_revision": revision
        ])
    }

    // 课表
    func timetable() async throws -> TimetableSnapshot { try await send("GET", "/api/v1/me/timetable") }

    func saveTimetable(_ entries: [TimetableEntry], revision: String, confirmClear: Bool = false) async throws {
        _ = try await raw("PUT", "/api/v1/me/timetable", body: [
            "entries": APIClient.jsonObject(entries), "expected_revision": revision,
            "operation_id": UUID().uuidString.lowercased(), "confirm_clear": confirmClear
        ])
    }

    func weather(date: String) async throws -> WeatherForecast {
        try await send("GET", "/api/v1/weather?date=\(date)", timeout: 12)
    }

    // 规划与待办
    func planning() async throws -> PlanningOverview { try await send("GET", "/api/v1/planning") }

    func createTask(title: String, start: Date?, end: Date?, location: String?, reminder: Int?) async throws -> PlanningTask {
        var body: [String: Any] = ["title": title]
        if let start { body["start_at"] = CFDate.iso(start) }
        if let end { body["end_at"] = CFDate.iso(end) }
        if let location, !location.isEmpty { body["location"] = location }
        if let reminder { body["reminder_minutes"] = reminder }
        return try await send("POST", "/api/v1/tasks", body: body)
    }

    func deleteTask(_ id: String) async throws { _ = try await raw("DELETE", "/api/v1/tasks/\(id.urlPath)") }
    func deletePlan(_ id: String) async throws { _ = try await raw("DELETE", "/api/v1/plans/\(id.urlPath)") }

    func completeTask(_ task: PlanningTask) async throws -> TaskStatusOperation {
        try await send("POST", "/api/v1/tasks/\(task.taskId.urlPath)/status-operations", body: [
            "operation_id": UUID().uuidString.lowercased(), "kind": "complete", "expected_revision": task.taskVersion
        ])
    }

    func restoreTask(_ task: PlanningTask) async throws -> TaskStatusOperation {
        try await send("POST", "/api/v1/tasks/\(task.taskId.urlPath)/status-operations", body: [
            "operation_id": UUID().uuidString.lowercased(), "kind": "restore",
            "expected_revision": task.taskVersion, "source_operation_id": task.completionOperationId ?? ""
        ])
    }

    func confirmStatus(_ operationId: String, acknowledgements: [CourseAcknowledgement]) async throws -> TaskStatusOperation {
        try await send("POST", "/api/v1/task-status-operations/\(operationId.urlPath)/confirm",
                       body: ["acknowledgements": APIClient.jsonObject(acknowledgements)])
    }

    // Agent
    func models() async throws -> ModelCatalog { try await send("GET", "/api/v1/models") }
    func sessions() async throws -> [SessionSummary] { try await send("GET", "/api/v1/sessions") }
    func sessionContext(_ id: String) async throws -> SessionContext { try await send("GET", "/api/v1/sessions/\(id.urlPath)/context") }
    func deleteSession(_ id: String) async throws { _ = try await raw("DELETE", "/api/v1/sessions/\(id.urlPath)") }
    func renameSession(_ id: String, title: String) async throws -> SessionSummary {
        try await send("PUT", "/api/v1/sessions/\(id.urlPath)", body: ["title": title])
    }
    func starSession(_ id: String, starred: Bool) async throws -> SessionSummary {
        try await send("PUT", "/api/v1/sessions/\(id.urlPath)/star", body: ["starred": starred])
    }

    func startRun(runId: String, sessionId: String, model: String, message: String, newSession: Bool) async throws -> RunSnapshot {
        try await send("POST", "/api/v1/agent-runs", body: [
            "run_id": runId, "session_id": sessionId, "model": model, "message": message,
            "session_mode": newSession ? "new" : "continue"
        ])
    }

    func run(_ id: String) async throws -> RunSnapshot { try await send("GET", "/api/v1/agent-runs/\(id.urlPath)", timeout: 15) }
    func cancelRun(_ id: String) async throws -> RunSnapshot { try await send("POST", "/api/v1/agent-runs/\(id.urlPath)/cancel") }

    func confirmAction(_ action: PendingAction) async throws -> ConfirmActionResponse {
        let acks = (action.courseReviews ?? []).filter(\.requiresAcknowledgement)
            .map { CourseAcknowledgement(candidateId: $0.candidateId, reviewDigest: $0.reviewDigest) }
        return try await send("POST", "/api/v1/actions/\(action.proposalId.urlPath)/confirm",
                              body: ["course_acknowledgements": APIClient.jsonObject(acks)])
    }

    func cancelAction(_ id: String) async throws -> ConfirmActionResponse {
        try await send("POST", "/api/v1/actions/\(id.urlPath)/cancel")
    }

    // 校园
    func campusData() async throws -> CampusDataSnapshot { try await send("GET", "/api/v1/campus-data") }
    func skills() async throws -> [SkillSummary] { try await send("GET", "/api/v1/skills") }

    func installSkill(_ skill: SkillSummary) async throws -> SkillSummary {
        try await send("POST", "/api/v1/skills/\(skill.skillId.urlPath)/install",
                       body: ["accepted_permissions": skill.permissions.map(\.code)])
    }

    func setSkill(_ id: String, enabled: Bool) async throws -> SkillSummary {
        try await send("PATCH", "/api/v1/skills/\(id.urlPath)", body: ["enabled": enabled])
    }

    func uninstallSkill(_ id: String) async throws { _ = try await raw("DELETE", "/api/v1/skills/\(id.urlPath)") }
    func hduhelpStatus() async throws -> HDUHelpStatus { try await send("GET", "/api/v1/hduhelp/status") }
    func connectHDUHelp(pat: String) async throws { _ = try await raw("PUT", "/api/v1/hduhelp/pat", body: ["pat": pat], timeout: 60) }
    func disconnectHDUHelp() async throws { _ = try await raw("DELETE", "/api/v1/hduhelp/connection") }
    func syncHDUHelp() async throws { _ = try await raw("POST", "/api/v1/hduhelp/sync", timeout: 90) }
    func hduhelpData() async throws -> HDUHelpDataResponse { try await send("GET", "/api/v1/hduhelp/data", timeout: 30) }

    func classrooms(buildingId: String? = nil, limit: Int = 100, offset: Int = 0) async throws -> ClassroomSearchResponse {
        var path = "/api/v1/campus-services/classrooms?limit=\(limit)&offset=\(offset)"
        if let buildingId { path += "&building_id=\(buildingId.urlQuery)" }
        return try await send("GET", path, timeout: 30)
    }

    func classroomUsage(_ room: ClassroomItem) async throws -> ClassroomUsageResponse {
        var path = "/api/v1/campus-services/classrooms/\(room.locationId.urlPath)/usage"
        if !room.schoolYear.isEmpty && !room.semester.isEmpty {
            path += "?school_year=\(room.schoolYear.urlQuery)&semester=\(room.semester.urlQuery)"
        }
        return try await send("GET", path, timeout: 40)
    }

    func electricity() async throws -> ElectricityOverview { try await send("GET", "/api/v1/campus-services/electricity", timeout: 30) }

    // 回看与专注
    func review(period: String, anchor: String) async throws -> ReviewSnapshot {
        try await send("GET", "/api/v1/reviews?period=\(period)&anchor=\(anchor)")
    }

    func activeFocus() async throws -> FocusRecord? { try await (send("GET", "/api/v1/focus-records/active") as FocusActive).record }
    func focusRecords() async throws -> [FocusRecord] { try await (send("GET", "/api/v1/focus-records?limit=20") as FocusList).records }

    func focusOperation(record: String, body: [String: Any]) async throws {
        _ = try await raw("POST", "/api/v1/focus-records/\(record.urlPath)/operations", body: body)
    }
}

extension String {
    var urlQuery: String { addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed.subtracting(CharacterSet(charactersIn: "&=+?"))) ?? self }
    var urlPath: String { addingPercentEncoding(withAllowedCharacters: .urlPathAllowed.subtracting(CharacterSet(charactersIn: "/"))) ?? self }
}
