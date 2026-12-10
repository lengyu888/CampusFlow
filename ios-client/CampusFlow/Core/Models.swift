import Foundation

// MARK: - 与 agent-service FastAPI 对齐的 JSON 模型（snake_case 由解码器自动转换）

struct UserProfile: Codable, Equatable {
    var userId: String
    var email: String
    var displayName: String
    var school: String?
    var campus: String?
    var semester: String?
    var onboardingComplete: Bool
    var role: String
    var apiKeyConfigured: Bool
    var apiKeyHint: String?
}

struct AuthResponse: Codable {
    var user: UserProfile
    var accessToken: String
    var tokenType: String
}

struct HealthResponse: Codable {
    var status: String
    var supportedModels: [String]?
}

struct DataEvidence: Codable, Hashable {
    var sourceId: String
    var label: String
    var kind: String
    var status: String
    var updatedAt: String?
    var expiresAt: String?
    var url: String?
    var note: String?
}

struct WeatherForecast: Codable {
    var date: String
    var locationLabel: String
    var available: Bool
    var condition: String?
    var temperatureMinC: Double?
    var temperatureMaxC: Double?
    var precipitationProbability: Double?
}

// MARK: 课表

struct TimetableEntry: Codable, Hashable, Identifiable {
    var date: String
    var title: String
    var startTime: String
    var endTime: String
    var location: String = ""
    var teacher: String = ""
    var id: String { "\(date)-\(startTime)-\(title)" }
}

struct TimetableSnapshot: Codable {
    var entries: [TimetableEntry]
    var revision: String
}

struct TimetableSaveReceipt: Codable {
    var operationId: String?
    var revision: String?
}

// MARK: 校园

struct CampusPlaceInput: Codable, Hashable {
    var name: String
    var category: String
    var zone: String
    var aliases: [String]
}

struct CampusMapSummary: Codable {
    var campusName: String
    var places: [CampusPlaceInput]
    var warnings: [String]
}

struct CampusDataPackage: Codable {
    var packageId: String
    var school: String
    var campus: String
    var version: String
    var publishedAt: String
    var description: String
    var placeCount: Int
    var noticeCount: Int
}

struct CampusDataPlace: Codable, Identifiable, Hashable {
    var placeId: String
    var name: String
    var category: String
    var zone: String
    var aliases: [String]
    var openNow: Bool?
    var openHours: String
    var walkMinutes: Int?
    var source: String
    var id: String { placeId }

    /// 移动端展示名：优先使用常用别名（如「第3教研楼（信礼楼）」），全称留给详情页。
    var shortName: String {
        if let alias = aliases.first, !alias.isEmpty { return alias }
        if let range = name.range(of: ")-") { return String(name[range.upperBound...]) }
        return name
    }
}

struct CampusNotice: Codable, Identifiable, Hashable {
    var noticeId: String
    var title: String
    var content: String
    var category: String
    var publishedAt: String
    var source: String
    var id: String { noticeId }
}

struct CampusDataSnapshot: Codable {
    var package: CampusDataPackage
    var places: [CampusDataPlace]
    var notices: [CampusNotice]
}

struct OnboardingSnapshot: Codable {
    var revision: String
    var user: UserProfile
    var timetable: [TimetableEntry]
    var campusMap: CampusMapSummary
}

struct OnboardingResponse: Codable {
    var user: UserProfile
    var timetableCount: Int
    var campusPlaceCount: Int
}

// MARK: 规划

struct CourseOverlapState: Codable, Hashable {
    var state: String
    var reason: String?
}

struct PlanningTask: Codable, Identifiable, Hashable {
    var taskId: String
    var planId: String?
    var milestoneId: String?
    var title: String
    var startAt: String?
    var endAt: String?
    var reminderMinutes: Int?
    var location: String?
    var status: String
    var source: String
    var createdAt: String
    var completedAt: String?
    var completionOperationId: String?
    var taskVersion: Int
    var allowDuringCourse: Bool?
    var courseOverlap: CourseOverlapState?
    var id: String { taskId }
    var isDone: Bool { status == "completed" }
    var start: Date? { CFDate.parse(startAt) }
    var end: Date? { CFDate.parse(endAt) }
}

struct PlanMilestone: Codable, Hashable, Identifiable {
    var milestoneId: String
    var title: String
    var dueAt: String?
    var taskCount: Int
    var completedCount: Int
    var id: String { milestoneId }
}

struct PlanSummary: Codable, Identifiable, Hashable {
    var planId: String
    var title: String
    var summary: String
    var targetDate: String?
    var status: String
    var progress: Int
    var taskCount: Int
    var completedCount: Int
    var overdueCount: Int
    var milestones: [PlanMilestone]
    var createdAt: String
    var id: String { planId }
}

struct PlanningOverview: Codable {
    var plans: [PlanSummary]
    var tasks: [PlanningTask]
    var totalTasks: Int
    var completedTasks: Int
    var dueToday: Int
    var overdueTasks: Int
    var progress: Int

    static let empty = PlanningOverview(plans: [], tasks: [], totalTasks: 0, completedTasks: 0,
                                        dueToday: 0, overdueTasks: 0, progress: 0)
}

struct TaskStatusOperation: Codable {
    var operationId: String
    var taskId: String
    var kind: String
    var state: String
    var preview: TaskStatusPreview?
}

struct TaskStatusPreview: Codable {
    var candidateId: String
    var courseReview: CourseReview
    var conflicts: [String]
    var warnings: [String]
}

struct CourseOverlap: Codable, Hashable {
    var courseKey: String
    var course: TimetableEntry
}

struct CourseReview: Codable, Hashable {
    var candidateId: String
    var allowDuringCourse: Bool
    var state: String
    var reviewDigest: String
    var requiresAcknowledgement: Bool
    var overlaps: [CourseOverlap]
}

struct CourseAcknowledgement: Codable, Hashable {
    var candidateId: String
    var reviewDigest: String
}

// MARK: Agent

struct ModelEntry: Codable, Identifiable, Hashable {
    var id: String
    var label: String
    var provider: String
    var available: Bool
    var unavailableReason: String
}

struct ModelCatalog: Codable {
    var models: [ModelEntry]
    var defaultModel: String
}

struct ToolDisplaySummary: Codable, Hashable {
    var label: String
    var state: String
    var summary: String
}

struct ToolTrace: Codable, Hashable {
    var toolCallId: String
    var toolName: String
    var status: String?
    var display: ToolDisplaySummary?
}

struct PendingAction: Codable, Identifiable, Hashable {
    var proposalId: String
    var action: String
    var kind: String
    var title: String
    var startAt: String?
    var endAt: String?
    var reason: String?
    var conflicts: [String]
    var status: String
    var warnings: [String]?
    var courseReviews: [CourseReview]?
    var id: String { proposalId }

    var verb: String {
        let a = action == "create" ? "创建" : action == "update" ? "修改" : "删除"
        return a + (kind == "task" ? "待办" : "计划")
    }
}

struct ChatResponse: Codable {
    var sessionId: String
    var message: String
    var toolTraces: [ToolTrace]
    var pendingActions: [PendingAction]
}

struct RunToolProgress: Codable, Hashable {
    var callId: String
    var toolName: String
    var label: String
    var state: String
    var summary: String
}

struct RunSnapshot: Codable {
    var runId: String
    var sessionId: String
    var model: String
    var message: String
    var status: String
    var seq: Int
    var partialAnswer: String
    var toolProgress: [RunToolProgress]
    var preparedActions: [PendingAction]?
    var phase: String?
    var result: ChatResponse?
    var errorCode: String?
    var errorMessage: String?

    var isTerminal: Bool { !["queued", "running"].contains(status) }
}

struct ConfirmActionResponse: Codable {
    var action: PendingAction
    var applied: Bool
    var message: String
}

struct HistoryMessage: Codable, Hashable {
    var role: String
    var content: String
    var createdAt: String
    var tools: [ToolDisplaySummary]?
}

struct SessionSummary: Codable, Identifiable, Hashable {
    var sessionId: String
    var title: String
    var modelName: String
    var lastMessage: String
    var messageCount: Int
    var createdAt: String
    var updatedAt: String
    /// 跨设备收藏；旧后端不返回该字段时视为未收藏。
    var starred: Bool?
    var id: String { sessionId }
    var isStarred: Bool { starred ?? false }
}

struct SessionContext: Codable {
    var sessionId: String
    var summary: SessionSummary
    var messages: [HistoryMessage]
    var contextRevision: String
    var activeRun: RunSnapshot?
}

// MARK: Skills

struct SkillPermission: Codable, Hashable {
    var code: String
    var label: String
    var description: String
    var access: String
}

struct SkillSummary: Codable, Identifiable, Hashable {
    var skillId: String
    var name: String
    var description: String
    var category: String
    var version: String
    var author: String
    var official: Bool
    var permissions: [SkillPermission]
    var capabilities: [String]
    var installed: Bool
    var enabled: Bool
    var installedVersion: String?
    var updateAvailable: Bool
    var id: String { skillId }
}

// MARK: HDUHelp

struct HDUHelpStatus: Codable {
    var configured: Bool
    var connectionState: String
    var tokenHint: String?
    var externalName: String?
    var lastSyncedAt: String?
    var lastError: String?
}

// MARK: 回看与专注

struct ReviewTask: Codable, Identifiable, Hashable {
    var taskId: String
    var title: String
    var status: String
    var startAt: String?
    var completedAt: String?
    var id: String { taskId }
}

struct ReviewTotals: Codable {
    var currentCompletedCount: Int
    var currentUnscheduledCount: Int
    var confirmedElapsedMs: Int
    var unknownGapCount: Int
}

struct ReviewSnapshot: Codable {
    var period: String
    var anchor: String
    var periodStart: String
    var periodEnd: String
    var totals: ReviewTotals
    var completedTasks: [ReviewTask]
    var unscheduledTasks: [ReviewTask]
}

struct FocusRecord: Codable, Identifiable, Hashable {
    var recordId: String
    var taskId: String
    var taskTitle: String?
    var state: String
    var revision: Int
    var currentDeviceId: String
    var clockSessionId: String?
    var segmentId: String?
    var startedAt: String
    var endedAt: String?
    var targetMs: Int?
    var confirmedElapsedMs: Int
    var id: String { recordId }
}

struct FocusActive: Codable { var record: FocusRecord? }
struct FocusList: Codable { var records: [FocusRecord] }

// MARK: 校园档案与实时服务（HDUHelp）

struct CampusDataStatus: Codable, Hashable {
    var state: String
    var updatedAt: String?
    var message: String
    var action: String
}

struct HDUHelpDisplayItem: Codable, Hashable {
    var label: String
    var value: String
    var emphasis: Bool
}

struct HDUHelpDisplaySection: Codable, Hashable, Identifiable {
    var resource: String
    var title: String
    var summary: String
    var items: [HDUHelpDisplayItem]
    var id: String { resource }
}

struct HDUHelpSuggestedPrompt: Codable, Hashable, Identifiable {
    var promptId: String
    var title: String
    var prompt: String
    var id: String { promptId }
}

struct HDUHelpDataResponse: Codable {
    var status: HDUHelpStatus
    var sections: [HDUHelpDisplaySection]
    var suggestedPrompts: [HDUHelpSuggestedPrompt]
    var syncErrors: [String: String]
    var resourceStatuses: [String: CampusDataStatus]
}

struct ClassroomItem: Codable, Hashable, Identifiable {
    var buildingId: String
    var buildingName: String
    var locationId: String
    var locationName: String
    var capacity: Int
    var selfStudy: Bool
    var available: Bool
    var schoolYear: String
    var semester: String
    var id: String { locationId }
}

struct ClassroomSearchResponse: Codable {
    var queryLabel: String
    var items: [ClassroomItem]
    var total: Int
    var hasMore: Bool
    var dataStatus: CampusDataStatus?
}

struct ClassroomUsageItem: Codable, Hashable {
    var week: Int
    var weekday: Int
    var section: Int
    var courseName: String
    var locationName: String
    var startTime: String
    var endTime: String
}

struct ClassroomUsageResponse: Codable {
    var locationId: String
    var items: [ClassroomUsageItem]
}

struct ElectricityHistoryItem: Codable, Hashable {
    var date: String
    var balance: String
    var change: String
}

struct ElectricityOverview: Codable {
    var bound: Bool
    var roomName: String
    var campusName: String
    var buildingName: String
    var balance: Double?
    var balanceUpdatedAt: String?
    var dailyAverage: String
    var history: [ElectricityHistoryItem]
}
