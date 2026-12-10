import Foundation

// 学习工具与课后回忆卡：对应鸿蒙端 model/ToolkitModels.ets 与 utils/StudyToolkit.ets。
// 天数、连续打卡、绩点与复习排期都以服务端为准，这里只负责展示格式化与提交前校验。

// MARK: - 模型

struct Countdown: Codable, Identifiable, Hashable {
    var countdownId: String
    var title: String
    var targetDate: String
    var category: String
    var note: String
    var pinned: Bool
    var daysLeft: Int
    var createdAt: String
    var updatedAt: String
    var id: String { countdownId }
}

struct Habit: Codable, Identifiable, Hashable {
    var habitId: String
    var title: String
    var hue: Int
    var weeklyTarget: Int
    var doneToday: Bool
    var streak: Int
    var bestStreak: Int
    var weekDone: Int
    var totalDone: Int
    var recent: [String]
    var createdAt: String
    var id: String { habitId }
}

struct HabitBoard: Codable, Hashable {
    var today: String
    var windowStart: String
    var habits: [Habit]
}

struct GradeCourse: Codable, Identifiable, Hashable {
    var gradeId: String
    var semester: String
    var title: String
    var credit: Double
    var score: Double
    var counted: Bool
    var gradePoint: Double
    var createdAt: String
    var id: String { gradeId }
}

struct GradeTotals: Codable, Hashable {
    var gpa: Double?
    var average: Double?
    var credits: Double
    var courses: Int
}

struct SemesterTotals: Codable, Hashable {
    var semester: String
    var gpa: Double?
    var average: Double?
    var credits: Double
    var courses: Int
    var totals: GradeTotals { GradeTotals(gpa: gpa, average: average, credits: credits, courses: courses) }
}

struct GradeBook: Codable, Hashable {
    var scale: String
    var courses: [GradeCourse]
    var overall: GradeTotals
    var semesters: [SemesterTotals]
}

struct RecallCard: Codable, Identifiable, Hashable {
    var cardId: String
    var course: String
    var prompt: String
    var answer: String
    var stage: Int
    var dueOn: String
    var dueInDays: Int
    var reviews: Int
    var lapses: Int
    var lastReviewedOn: String?
    var createdAt: String
    var id: String { cardId }
}

struct RecallDeck: Codable, Hashable {
    var today: String
    var due: [RecallCard]
    var cards: [RecallCard]
    var total: Int
    var dueCount: Int
    var reviewedToday: Int
    var mastered: Int
}

// MARK: - 接口

extension APIClient {
    func countdowns() async throws -> [Countdown] { try await send("GET", "/api/v1/toolkit/countdowns") }
    func createCountdown(_ body: [String: Any]) async throws -> Countdown {
        try await send("POST", "/api/v1/toolkit/countdowns", body: body)
    }
    func updateCountdown(_ id: String, _ body: [String: Any]) async throws -> Countdown {
        try await send("PATCH", "/api/v1/toolkit/countdowns/\(id.urlPath)", body: body)
    }
    func deleteCountdown(_ id: String) async throws { _ = try await raw("DELETE", "/api/v1/toolkit/countdowns/\(id.urlPath)") }

    func habits() async throws -> HabitBoard { try await send("GET", "/api/v1/toolkit/habits") }
    func createHabit(_ body: [String: Any]) async throws -> Habit { try await send("POST", "/api/v1/toolkit/habits", body: body) }
    func updateHabit(_ id: String, _ body: [String: Any]) async throws -> Habit {
        try await send("PATCH", "/api/v1/toolkit/habits/\(id.urlPath)", body: body)
    }
    func deleteHabit(_ id: String) async throws { _ = try await raw("DELETE", "/api/v1/toolkit/habits/\(id.urlPath)") }
    func setCheckin(_ id: String, day: String, done: Bool) async throws -> Habit {
        try await send("PUT", "/api/v1/toolkit/habits/\(id.urlPath)/checkins/\(day.urlPath)", body: ["done": done])
    }

    func grades(scale: String) async throws -> GradeBook {
        try await send("GET", "/api/v1/toolkit/grades?scale=\(scale.urlPath)")
    }
    func createGrade(_ body: [String: Any]) async throws -> GradeCourse { try await send("POST", "/api/v1/toolkit/grades", body: body) }
    func updateGrade(_ id: String, _ body: [String: Any]) async throws -> GradeCourse {
        try await send("PATCH", "/api/v1/toolkit/grades/\(id.urlPath)", body: body)
    }
    func deleteGrade(_ id: String) async throws { _ = try await raw("DELETE", "/api/v1/toolkit/grades/\(id.urlPath)") }

    func recallDeck() async throws -> RecallDeck { try await send("GET", "/api/v1/recall") }
    func createRecallCard(_ body: [String: Any]) async throws -> RecallCard { try await send("POST", "/api/v1/recall/cards", body: body) }
    func updateRecallCard(_ id: String, _ body: [String: Any]) async throws -> RecallCard {
        try await send("PATCH", "/api/v1/recall/cards/\(id.urlPath)", body: body)
    }
    func deleteRecallCard(_ id: String) async throws { _ = try await raw("DELETE", "/api/v1/recall/cards/\(id.urlPath)") }
    func reviewRecallCard(_ id: String, grade: String) async throws -> RecallCard {
        try await send("POST", "/api/v1/recall/cards/\(id.urlPath)/reviews", body: ["grade": grade])
    }
}

// MARK: - 展示与校验

enum Toolkit {
    struct Option: Hashable, Identifiable { var value: String; var label: String; var id: String { value } }

    static let categories = [Option(value: "exam", label: "考试"), Option(value: "deadline", label: "截止"),
                             Option(value: "event", label: "活动"), Option(value: "holiday", label: "假期")]
    static let scales = [Option(value: "five", label: "五分制"), Option(value: "standard4", label: "标准 4.0"),
                         Option(value: "pku4", label: "北大 4.0")]
    static let levels = [Option(value: "95", label: "优秀"), Option(value: "85", label: "良好"), Option(value: "75", label: "中等"),
                         Option(value: "65", label: "及格"), Option(value: "0", label: "不及格")]
    static let weekdays = ["一", "二", "三", "四", "五", "六", "日"]

    static func categoryLabel(_ value: String) -> String { categories.first { $0.value == value }?.label ?? "活动" }
    static func categorySymbol(_ value: String) -> String {
        switch value {
        case "exam": "pencil.and.list.clipboard"
        case "deadline": "flag.checkered"
        case "holiday": "sun.max.fill"
        default: "sparkles"
        }
    }

    static func figure(_ days: Int) -> String { days == 0 ? "今天" : "\(abs(days))" }
    static func caption(_ days: Int) -> String { days > 0 ? "还有" : (days == 0 ? "就是" : "已过") }
    static func phrase(_ days: Int) -> String {
        days > 0 ? "还有 \(days) 天" : (days == 0 ? "就是今天" : "已过 \(abs(days)) 天")
    }

    /// 首页卡片：最近一个未过去的日子，与置顶无关。
    static func nearest(_ items: [Countdown]) -> Countdown? {
        items.filter { $0.daysLeft >= 0 }.min { $0.daysLeft < $1.daysLeft }
    }
    /// 页面主卡：服务端顺序里第一个未过去的（置顶优先），否则第一个。
    static func hero(_ items: [Countdown]) -> Countdown? { items.first { $0.daysLeft >= 0 } ?? items.first }

    static func validDay(_ value: String) -> Bool {
        guard value.range(of: #"^\d{4}-\d{2}-\d{2}$"#, options: .regularExpression) != nil,
              let date = CFDate.day(value) else { return false }
        return CFDate.dayString(date) == value
    }

    static func shift(_ day: String, by offset: Int) -> String {
        guard let date = CFDate.day(day), let moved = CFDate.calendar.date(byAdding: .day, value: offset, to: date) else { return day }
        return CFDate.dayString(moved)
    }

    static func weekday(_ day: String) -> String {
        guard let date = CFDate.day(day) else { return "" }
        let index = CFDate.calendar.component(.weekday, from: date) - 1
        return "周" + ["日", "一", "二", "三", "四", "五", "六"][index]
    }

    /// 已走过的比例（0–1），用于倒数日主卡的进度条。
    static func elapsed(createdAt: String, target: String, daysLeft: Int) -> Double {
        let created = String(createdAt.prefix(10))
        guard let start = CFDate.day(created), let end = CFDate.day(target) else { return 0 }
        let span = CFDate.calendar.dateComponents([.day], from: start, to: end).day ?? 0
        if span <= 0 { return daysLeft <= 0 ? 1 : 0 }
        return min(1, max(0, Double(span - daysLeft) / Double(span)))
    }

    static func countdownError(title: String, note: String) -> String {
        let cleaned = title.trimmingCharacters(in: .whitespacesAndNewlines)
        if cleaned.isEmpty { return "请填写名称。" }
        if cleaned.count > 60 { return "名称最多 60 个字。" }
        if note.trimmingCharacters(in: .whitespacesAndNewlines).count > 200 { return "备注最多 200 个字。" }
        return ""
    }

    static func habitError(title: String) -> String {
        let cleaned = title.trimmingCharacters(in: .whitespacesAndNewlines)
        if cleaned.isEmpty { return "请填写习惯名称。" }
        if cleaned.count > 40 { return "习惯名称最多 40 个字。" }
        return ""
    }

    static func number(_ text: String) -> Double? {
        let trimmed = text.trimmingCharacters(in: .whitespaces)
        guard trimmed.range(of: #"^\d+(\.\d+)?$"#, options: .regularExpression) != nil else { return nil }
        return Double(trimmed)
    }

    static func gradeError(semester: String, title: String, credit: String, score: String) -> String {
        let s = semester.trimmingCharacters(in: .whitespaces), t = title.trimmingCharacters(in: .whitespaces)
        if s.isEmpty { return "请填写学期，例如 大一上。" }
        if s.count > 40 { return "学期名称最多 40 个字。" }
        if t.isEmpty { return "请填写课程名称。" }
        if t.count > 60 { return "课程名称最多 60 个字。" }
        guard let c = number(credit), c > 0, c <= 30 else { return "学分需大于 0 且不超过 30。" }
        guard let v = number(score), v >= 0, v <= 100 else { return "分数需在 0 到 100 之间；等级制可点选换算。" }
        _ = c; _ = v
        return ""
    }

    struct HabitCell: Hashable, Identifiable {
        var day: String; var done: Bool; var today: Bool; var future: Bool; var editable: Bool
        var id: String { day }
    }

    /// 以周一开头的 5 周，最后一周包含今天。超出服务端回填窗口或晚于今天的格子只展示、不可切换。
    static func weeks(board: HabitBoard, habit: Habit) -> [[HabitCell]] {
        guard let today = CFDate.day(board.today) else { return [] }
        let weekday = (CFDate.calendar.component(.weekday, from: today) + 5) % 7
        let start = shift(board.today, by: -weekday - 28)
        let done = Set(habit.recent)
        return (0..<5).map { week in
            (0..<7).map { index in
                let day = shift(start, by: week * 7 + index)
                let future = day > board.today
                return HabitCell(day: day, done: done.contains(day), today: day == board.today, future: future,
                                 editable: !future && (!validDay(board.windowStart) || day >= board.windowStart))
            }
        }
    }

    static func weekProgress(_ habit: Habit) -> Double {
        habit.weeklyTarget <= 0 ? 0 : min(1, max(0, Double(habit.weekDone) / Double(habit.weeklyTarget)))
    }

    static func streakLabel(_ habit: Habit) -> String {
        if habit.streak > 0 { return "连续 \(habit.streak) 天" }
        return habit.bestStreak > 0 ? "最长 \(habit.bestStreak) 天" : "今天开始"
    }

    static func gpaText(_ value: Double?) -> String { value.map { String(format: "%.2f", $0) } ?? "—" }
    static func averageText(_ value: Double?) -> String { value.map { String(format: "%.1f", $0) } ?? "—" }
    /// 单科分数：整数不带小数点（92），有小数时保留一位（92.5）。
    static func scoreText(_ value: Double) -> String {
        value == value.rounded() ? String(Int(value)) : String(format: "%.1f", value)
    }
    static func creditText(_ value: Double) -> String {
        value == value.rounded() ? String(Int(value)) : String(format: "%g", (value * 10).rounded() / 10)
    }
    static func scaleMax(_ scale: String) -> Double { scale == "five" ? 5 : 4 }
    static func scaleLabel(_ scale: String) -> String { scales.first { $0.value == scale }?.label ?? "五分制" }

    static func totals(_ book: GradeBook, semester: String) -> GradeTotals {
        if semester.isEmpty { return book.overall }
        return book.semesters.first { $0.semester == semester }?.totals ?? GradeTotals(gpa: nil, average: nil, credits: 0, courses: 0)
    }

    /// 后续 `futureCredits` 学分需达到的平均绩点，才能让总绩点到 `target`。
    static func targetEstimate(_ current: GradeTotals, scale: String, target: String, credits: String) -> String {
        let max = scaleMax(scale)
        guard let gpa = current.gpa, current.credits > 0 else { return "先录入计入绩点的课程。" }
        guard let t = number(target), t > 0, t <= max else { return "目标绩点需在 0 到 \(Int(max)) 之间。" }
        guard let future = number(credits), future > 0, future <= 300 else { return "填写后续还要修的学分。" }
        let needed = (t * (current.credits + future) - gpa * current.credits) / future
        if needed > max { return String(format: "后续需平均 %.2f，超过满绩 %d，这些学分内难以达到。", needed, Int(max)) }
        if needed <= 0 { return "保持现有成绩即可达到目标。" }
        return "后续 \(creditText(future)) 学分需平均绩点 " + String(format: "%.2f。", needed)
    }

    // MARK: 回忆卡

    static let recallIntervals = [1, 2, 4, 7, 15, 30, 60]
    static let masteredStage = 4
    static let recallGrades = [Option(value: "again", label: "忘了"), Option(value: "hard", label: "模糊"),
                               Option(value: "good", label: "记得"), Option(value: "easy", label: "很熟")]

    /// 与服务端排期一致，让每个评分按钮能说明卡片何时再出现。
    static func recallNextDays(stage: Int, grade: String) -> Int {
        let last = recallIntervals.count - 1
        if grade == "again" { return 1 }
        var next = max(0, min(stage, last))
        if grade == "good" { next = min(stage + 1, last) }
        if grade == "easy" { next = min(stage + 2, last) }
        return recallIntervals[next]
    }

    static func dayCount(_ days: Int) -> String { days <= 0 ? "今天" : (days == 1 ? "明天" : "\(days) 天后") }

    static func stageLabel(_ card: RecallCard) -> String {
        if card.stage >= masteredStage { return "已掌握" }
        return card.reviews == 0 ? "新卡" : "第 \(card.stage + 1) 轮"
    }

    static func recallError(prompt: String, answer: String, course: String) -> String {
        let cleaned = prompt.trimmingCharacters(in: .whitespacesAndNewlines)
        if cleaned.isEmpty { return "先写下一个问题，例如“红黑树插入最多旋转几次？”" }
        if cleaned.count > 200 { return "问题最多 200 个字。" }
        if answer.trimmingCharacters(in: .whitespacesAndNewlines).count > 500 { return "答案最多 500 个字。" }
        if course.trimmingCharacters(in: .whitespaces).count > 40 { return "课程名称最多 40 个字。" }
        return ""
    }

    /// 今天已开始的课在前（最近的在最前），随后是今天稍后的课和最近用过的课程名，最多 6 个。
    static func courseChoices(entries: [TimetableEntry], today: String, now: String, used: [String]) -> [String] {
        let todays = entries.filter { $0.date == today && !$0.title.trimmingCharacters(in: .whitespaces).isEmpty }
        let started = todays.filter { $0.startTime <= now }.sorted { $0.startTime > $1.startTime }
        let later = todays.filter { $0.startTime > now }.sorted { $0.startTime < $1.startTime }
        var candidates: [String] = started.map { $0.title }
        candidates.append(contentsOf: later.map { $0.title })
        candidates.append(contentsOf: used)
        var names: [String] = []
        for name in candidates {
            let cleaned = name.trimmingCharacters(in: .whitespaces)
            if !cleaned.isEmpty, cleaned.count <= 40, !names.contains(cleaned) { names.append(cleaned) }
            if names.count >= 6 { break }
        }
        return names
    }

    static func recentCourses(_ cards: [RecallCard]) -> [String] {
        cards.sorted { $0.createdAt > $1.createdAt }.map(\.course).filter { !$0.isEmpty }
    }

    /// 应用服务端返回的复习结果：卡片离开今日队列，排期随之更新。
    static func applyReview(_ deck: RecallDeck, _ updated: RecallCard) -> RecallDeck {
        let wasDue = deck.due.contains { $0.id == updated.id }
        let replaced: [RecallCard] = deck.cards.map { (card: RecallCard) -> RecallCard in card.id == updated.id ? updated : card }
        let cards: [RecallCard] = replaced.sorted { (a: RecallCard, b: RecallCard) -> Bool in
            if a.dueOn != b.dueOn { return a.dueOn < b.dueOn }
            return a.createdAt < b.createdAt
        }
        let due = deck.due.filter { $0.id != updated.id }
        return RecallDeck(today: deck.today, due: due, cards: cards, total: deck.total, dueCount: due.count,
                          reviewedToday: deck.reviewedToday + (wasDue ? 1 : 0),
                          mastered: cards.filter { $0.stage >= masteredStage }.count)
    }

    static func sessionProgress(_ deck: RecallDeck) -> Double {
        let total = deck.dueCount + deck.reviewedToday
        return total == 0 ? 0 : Double(deck.reviewedToday) / Double(total)
    }
}
