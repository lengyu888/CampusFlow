import Foundation

/// 与后端一致：所有业务日期固定按 Asia/Shanghai（UTC+8）解释，不随设备时区漂移。
enum CFDate {
    static let zone = TimeZone(identifier: "Asia/Shanghai")!

    static var calendar: Calendar = {
        var c = Calendar(identifier: .gregorian)
        c.timeZone = zone
        c.locale = Locale(identifier: "zh_CN")
        c.firstWeekday = 2
        return c
    }()

    private static let isoFractional: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return f
    }()

    private static let isoPlain: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime]
        return f
    }()

    static func parse(_ value: String?) -> Date? {
        guard let value, !value.isEmpty else { return nil }
        return isoFractional.date(from: value) ?? isoPlain.date(from: value) ?? day(value)
    }

    /// 带 +08:00 偏移的 ISO 字符串，供创建待办等请求使用。
    static func iso(_ date: Date) -> String {
        let f = ISO8601DateFormatter()
        f.timeZone = zone
        f.formatOptions = [.withInternetDateTime]
        return f.string(from: date)
    }

    static func isoUTC(_ date: Date) -> String { isoFractional.string(from: date) }

    private static func formatter(_ pattern: String) -> DateFormatter {
        let f = DateFormatter()
        f.calendar = calendar
        f.timeZone = zone
        f.locale = Locale(identifier: "zh_CN")
        f.dateFormat = pattern
        return f
    }

    static let dayFormatter = formatter("yyyy-MM-dd")
    static let timeFormatter = formatter("HH:mm")
    static let titleFormatter = formatter("M月d日 EEEE")
    static let shortFormatter = formatter("M/d HH:mm")
    static let monthDayFormatter = formatter("M月d日")

    static func day(_ value: String) -> Date? { dayFormatter.date(from: value) }
    static func dayString(_ date: Date = Date()) -> String { dayFormatter.string(from: date) }
    static func time(_ date: Date) -> String { timeFormatter.string(from: date) }
    static func title(_ date: Date = Date()) -> String { titleFormatter.string(from: date) }
    static func short(_ date: Date) -> String { shortFormatter.string(from: date) }

    /// "2026-11-19" + "08:00" → Date
    static func combine(day: String, time: String) -> Date? {
        formatter("yyyy-MM-dd HH:mm").date(from: "\(day) \(time)")
    }

    static func isToday(_ date: Date) -> Bool { calendar.isDate(date, inSameDayAs: Date()) }

    static func relative(_ date: Date) -> String {
        if isToday(date) { return "今天 " + time(date) }
        if let tomorrow = calendar.date(byAdding: .day, value: 1, to: Date()),
           calendar.isDate(date, inSameDayAs: tomorrow) { return "明天 " + time(date) }
        if let yesterday = calendar.date(byAdding: .day, value: -1, to: Date()),
           calendar.isDate(date, inSameDayAs: yesterday) { return "昨天 " + time(date) }
        return short(date)
    }

    static let weekdayDayFormatter = formatter("M月d日 EEE")

    /// 只说日期：今天 / 明天 / 后天，其余为“12月14日 周一”。
    static func relativeDay(_ date: Date) -> String {
        let start = calendar.startOfDay(for: Date())
        let days = calendar.dateComponents([.day], from: start, to: calendar.startOfDay(for: date)).day ?? 99
        switch days {
        case 0: return "今天"
        case 1: return "明天"
        case 2: return "后天"
        default: return weekdayDayFormatter.string(from: date)
        }
    }

    /// 18:00 之后视为晚间：首页预告明天，助手建议改为准备明天。凌晨不算，避免“明天”指向用户心中的后天。
    static func isEvening(_ date: Date = Date()) -> Bool { calendar.component(.hour, from: date) >= 18 }

    static func tomorrow(of date: Date = Date()) -> Date {
        calendar.date(byAdding: .day, value: 1, to: calendar.startOfDay(for: date)) ?? date.addingTimeInterval(86_400)
    }

    static func greeting(_ date: Date = Date()) -> String {
        switch calendar.component(.hour, from: date) {
        case 5..<11: return "早上好"
        case 11..<14: return "中午好"
        case 14..<18: return "下午好"
        default: return "晚上好"
        }
    }

    static func duration(ms: Int) -> String {
        let minutes = ms / 60_000
        if minutes < 60 { return "\(minutes) 分钟" }
        return "\(minutes / 60) 小时 \(minutes % 60) 分"
    }
}
