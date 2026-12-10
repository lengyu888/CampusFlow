import Foundation

// 快速记录：从一句话里提取日期、时刻和时长。
// 逐条对应鸿蒙/安卓端 arkui-x-client/entry/src/main/ets/utils/QuickCaptureParser.ets，
// 两端规则必须一致；修改任一端后运行 ios-client/scripts/check-quick-capture-parity.sh 核对。
// 只给出建议：不明确的说法（“下午”“八九点”“每周”等）一律留给用户手动填写，绝不悄悄猜一个时间。
// 本文件只依赖 Foundation，便于脱离 App 单独编译校验。

struct QuickCaptureIssue: Equatable, Codable {
    var field: String
    var code: String
    var message: String
}

struct QuickCaptureCandidate: Equatable, Codable {
    var originalText: String
    var title: String
    var date: String
    var time: String
    var durationMinutes: Int?
    var anchorDate: String
    var timezone: String
    var issues: [QuickCaptureIssue]
    var unsupported: [String]
    var requiresReview: Bool
}

enum QuickCapture {
    private struct Span { var start: Int; var end: Int; var value: String }

    // MARK: 正则与 UTF-16 下标工具（与 JS 字符串下标一致）

    private static func regex(_ pattern: String) -> NSRegularExpression {
        // 规则均为常量；编译失败属于程序错误。
        try! NSRegularExpression(pattern: pattern)
    }

    private static func test(_ pattern: String, _ text: String) -> Bool {
        regex(pattern).firstMatch(in: text, range: NSRange(location: 0, length: (text as NSString).length)) != nil
    }

    private static func groups(_ pattern: String, _ text: String) -> [String?]? {
        let ns = text as NSString
        guard let m = regex(pattern).firstMatch(in: text, range: NSRange(location: 0, length: ns.length)) else { return nil }
        return (0..<m.numberOfRanges).map { i in
            let r = m.range(at: i)
            return r.location == NSNotFound ? nil : ns.substring(with: r)
        }
    }

    private static func matches(_ text: String, _ pattern: String) -> [Span] {
        let ns = text as NSString
        return regex(pattern).matches(in: text, range: NSRange(location: 0, length: ns.length)).map {
            Span(start: $0.range.location, end: $0.range.location + $0.range.length, value: ns.substring(with: $0.range))
        }
    }

    /// 等价于 JS 的 text.substring(start, end)：越界时截断，start > end 时交换。
    private static func sub(_ text: String, _ start: Int, _ end: Int) -> String {
        let ns = text as NSString
        var a = max(0, min(start, ns.length)), b = max(0, min(end, ns.length))
        if a > b { swap(&a, &b) }
        return ns.substring(with: NSRange(location: a, length: b - a))
    }

    // MARK: 日期

    static func validDate(_ value: String) -> Bool {
        guard test("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", value) else { return false }
        let parts = value.split(separator: "-").compactMap { Int($0) }
        guard parts.count == 3 else { return false }
        let (year, month, day) = (parts[0], parts[1], parts[2])
        if year < 1 || year > 9999 || month < 1 || month > 12 || day < 1 { return false }
        let leap = year % 400 == 0 || (year % 4 == 0 && year % 100 != 0)
        let lengths = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        return day <= lengths[month - 1]
    }

    /// 日期运算使用纯整数的公历日序（proleptic Gregorian），与 JS Date 的 UTC 运算逐日一致，
    /// 避免 Foundation 公历在 1582 年前切换儒略历、上海时区历史夏令时带来的差异。
    private static func ymd(_ value: String) -> (Int, Int, Int)? {
        let parts = value.split(separator: "-").compactMap { Int($0) }
        return parts.count == 3 ? (parts[0], parts[1], parts[2]) : nil
    }

    private static func daysFromCivil(_ y0: Int, _ m: Int, _ d: Int) -> Int {
        let y = m <= 2 ? y0 - 1 : y0
        let era = (y >= 0 ? y : y - 399) / 400
        let yoe = y - era * 400
        let mp = (m + 9) % 12
        let doy = (153 * mp + 2) / 5 + d - 1
        let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy
        return era * 146097 + doe - 719468
    }

    private static func civilFromDays(_ z0: Int) -> (Int, Int, Int) {
        let z = z0 + 719468
        let era = (z >= 0 ? z : z - 146096) / 146097
        let doe = z - era * 146097
        let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365
        let doy = doe - (365 * yoe + yoe / 4 - yoe / 100)
        let mp = (5 * doy + 2) / 153
        let d = doy - (153 * mp + 2) / 5 + 1
        let m = mp < 10 ? mp + 3 : mp - 9
        return (m <= 2 ? yoe + era * 400 + 1 : yoe + era * 400, m, d)
    }

    private static func format(days: Int) -> String {
        let (y, m, d) = civilFromDays(days)
        return y < 0 ? "" : String(format: "%04d-%02d-%02d", y, m, d)
    }

    private static func shiftDate(_ anchor: String, _ days: Int) -> String {
        guard let (y, m, d) = ymd(anchor) else { return "" }
        let value = format(days: daysFromCivil(y, m, d) + days)
        return validDate(value) ? value : ""
    }

    private static func weekdayIndex(_ anchor: String) -> Int {
        guard let (y, m, d) = ymd(anchor) else { return 0 }
        let days = daysFromCivil(y, m, d) // 1970-01-01 为周四
        return ((days % 7) + 7 + 4) % 7   // 0 = 周日，与 JS getUTCDay 一致
    }

    private static func numberWord(_ value: String) -> Double? {
        if test("^[0-9]+(?:\\.[0-9]+)?$", value) { return Double(value) }
        if value == "半" { return 0.5 }
        let digits = Array("零一二三四五六七八九")
        let word = value.replacingOccurrences(of: "两", with: "二").replacingOccurrences(of: "〇", with: "零")
        if word.count == 1, let i = digits.firstIndex(of: word.first!) { return Double(i) }
        if let g = groups("^([一二三四五六七八九]?)十([一二三四五六七八九]?)$", word) {
            let tens = (g[1] ?? "").isEmpty ? 1 : (digits.firstIndex(of: g[1]!.first!) ?? 0)
            let ones = (g[2] ?? "").isEmpty ? 0 : (digits.firstIndex(of: g[2]!.first!) ?? 0)
            return Double(tens * 10 + ones)
        }
        return nil
    }

    private static func dateValue(_ token: String, _ anchor: String) -> String {
        if test("^[0-9]", token) { return validDate(token) ? token : "" }
        if test("^(明天|明晚|明早|明晨)$", token) { return shiftDate(anchor, 1) }
        if token == "后天" { return shiftDate(anchor, 2) }
        if test("^(今天|今日|今晚|今早|今晨|今夜)$", token) { return anchor }
        let last = String(token.suffix(1)).replacingOccurrences(of: "天", with: "日")
        let weekday = Array("一二三四五六日").firstIndex(of: last.first ?? " ") ?? -1
        let mondayIndex = (weekdayIndex(anchor) + 6) % 7
        if token.hasPrefix("下周") { return shiftDate(anchor, 7 - mondayIndex + weekday) }
        if token.hasPrefix("本周") || token.hasPrefix("这周") { return shiftDate(anchor, weekday - mondayIndex) }
        return shiftDate(anchor, ((weekday - mondayIndex) % 7 + 7) % 7)
    }

    private static func pad2(_ value: Int) -> String { String(format: "%02d", value) }

    private static func timeValue(_ token: String) -> String {
        if let colon = groups("^([0-9]{1,2}):([0-9]{2})$", token) {
            let hour = Int(colon[1] ?? "") ?? 99, minute = Int(colon[2] ?? "") ?? 99
            return hour <= 23 && minute <= 59 ? pad2(hour) + ":" + (colon[2] ?? "") : ""
        }
        guard let words = groups("^(明|今)?(凌晨|早上|上午|中午|下午|晚上|早|晚)?([0-9]+|[零〇一二两三四五六七八九十百]+)点(半|([0-9]+|[零〇一二两三四五六七八九十百]+)分)?$", token)
        else { return "" }
        let hourValue = numberWord(words[3] ?? "")
        let minuteValue: Double? = words[4] == "半" ? 30 : (words[5] == nil ? 0 : numberWord(words[5]!))
        let period = words[2] ?? ""
        guard let h = hourValue, let m = minuteValue, h == h.rounded(), m == m.rounded(), m <= 59, h <= 23 else { return "" }
        var hour = Int(h); let minute = Int(m)
        if period.isEmpty && hour >= 1 && hour <= 12 { return "" }
        if period == "下午" || period == "晚上" || period == "晚" {
            if hour < 1 || hour > 12 { return "" }
            if hour < 12 { hour += 12 }
            // 十二点晚上可能指次日零点；不悄悄选择日期。
            if (period == "晚上" || period == "晚") && hour == 12 { return "" }
        } else if period == "中午" {
            if hour != 12 { return "" }
        } else if !period.isEmpty && (hour > 11 || (period != "凌晨" && hour == 0)) {
            return ""
        }
        return pad2(hour) + ":" + pad2(minute)
    }

    /// 结束时刻（固定 +08:00，ISO 8601）。与 ArkUI captureEndAt 一致，供一致性校验使用。
    static func endAt(date: String, time: String, durationMinutes: Int?) -> String? {
        guard validDate(date), test("^([01][0-9]|2[0-3]):[0-5][0-9]$", time),
              let duration = durationMinutes, duration > 0, duration <= 1440,
              let (y, m, d) = ymd(date) else { return nil }
        let hm = time.split(separator: ":").compactMap { Int($0) }
        let total = hm[0] * 60 + hm[1] + duration
        let endDate = format(days: daysFromCivil(y, m, d) + total / 1440)
        guard validDate(endDate) else { return nil }
        let rest = total % 1440
        return "\(endDate)T\(pad2(rest / 60)):\(pad2(rest % 60)):00+08:00"
    }

    /// 固定 +08:00 下的开始时刻（应用内上海时区在 1992 年后与之相同）。
    static func startDate(date: String, time: String) -> Date? {
        guard validDate(date), let (y, m, d) = ymd(date) else { return nil }
        let hm = time.split(separator: ":").compactMap { Int($0) }
        guard hm.count == 2 else { return nil }
        let minutes = daysFromCivil(y, m, d) * 1440 + hm[0] * 60 + hm[1] - 8 * 60
        return Date(timeIntervalSince1970: Double(minutes) * 60)
    }

    // MARK: 解析

    static func parse(_ text: String, anchorDate: String) -> QuickCaptureCandidate {
        var result = QuickCaptureCandidate(originalText: text, title: text.trimmingCharacters(in: .whitespacesAndNewlines),
                                           date: "", time: "", durationMinutes: nil, anchorDate: anchorDate,
                                           timezone: "Asia/Shanghai", issues: [], unsupported: [], requiresReview: false)
        func issue(_ field: String, _ code: String, _ message: String) {
            if !result.issues.contains(where: { $0.code == code }) {
                result.issues.append(QuickCaptureIssue(field: field, code: code, message: message))
            }
        }
        guard validDate(anchorDate) else {
            issue("date", "ANCHOR_INVALID", "输入基准日期无效，请重新选择具体日期。"); result.requiresReview = true; return result
        }
        if text.unicodeScalars.count > 2048 {
            issue("title", "INPUT_TOO_LONG", "这句话过长，请缩短后再解析；原文仍保留。"); result.requiresReview = true; return result
        }
        var remove: [Span] = []
        let unsupported: [(String, String)] = [
            ("(每周|每天|每月|隔天|工作日|节假日|周末)", "循环或范围日期请手动选择。"),
            ("(下课后|上课前|晚点|稍后|有空时|找一天|放学后)", "相对事件或模糊时刻请手动填写。"),
            ("([一二三四五六七八九][一二三四五六七八九]点|[0-9]+[到至~～][0-9]+点)", "大概时刻不自动换成某一个整点。"),
            ("(然后|以及|同时|；|;|\\n)", "一句多项暂不拆分，请一次记录一件事。")
        ]
        for (index, rule) in unsupported.enumerated() where test(rule.0, text) {
            result.unsupported.append(rule.1); issue("text", "UNSUPPORTED_\(index)", rule.1)
        }

        let dates = matches(text, "[0-9]{4}-[0-9]{2}-[0-9]{2}|今天|今日|明天|后天|明晚|明早|明晨|今晚|今早|今晨|今夜|(?:本周|下周|这周|周|星期)[一二三四五六日天]")
        if dates.count > 1 {
            issue("date", "DATE_AMBIGUOUS", "发现多个日期，请选择本次事项的日期。")
        } else if dates.count == 1 && !test("(每周|每天|每月|隔天|工作日|节假日|周末)", text) {
            let d = dates[0]
            result.date = dateValue(d.value, anchorDate)
            if test("^[0-9]", d.value) && (test("[0-9-]", sub(text, max(0, d.start - 1), d.start)) ||
                                            test("[0-9-]", sub(text, d.end, d.end + 1))) { result.date = "" }
            if result.date.isEmpty {
                issue("date", "DATE_INVALID", "日期不存在或超出范围，请手动核对。")
            } else {
                remove.append(d)
                if result.date < anchorDate { issue("date", "DATE_IN_PAST", "这个日期早于输入基准日，已保留原日期，请核对。") }
            }
        }

        let times = matches(text, "[0-9]{1,2}:[0-9]{2}|(?:明|今)?(?:凌晨|早上|上午|中午|下午|晚上|早|晚)?(?:[0-9]+|[零〇一二两三四五六七八九十百]+)点(?:半|(?:[0-9]+|[零〇一二两三四五六七八九十百]+)分)?")
        if times.count > 1 {
            issue("time", "TIME_AMBIGUOUS", "发现多个时刻，请手动选择开始时间。")
        } else if times.count == 1 {
            let item = times[0]
            result.time = timeValue(item.value)
            let period = groups("(凌晨|早上|上午|中午|下午|晚上|早|晚)$", sub(text, 0, item.start))
            if item.value.contains(":"), let label = period?[1], !result.time.isEmpty {
                let hour = Int(result.time.prefix(2)) ?? 0
                let consistent: Bool
                if test("^(凌晨|早上|上午|早)$", label) { consistent = hour < 12 }
                else if label == "中午" { consistent = hour == 12 }
                else if label == "下午" { consistent = hour >= 12 && hour < 18 }
                else { consistent = hour >= 18 }
                if !consistent {
                    result.time = ""
                    issue("time", "TIME_PERIOD_CONFLICT", "时段和 24 小时时刻不一致，请明确选择开始时间。")
                } else {
                    let length = (label as NSString).length
                    remove.append(Span(start: item.start - length, end: item.start, value: label))
                }
            }
            if (item.start > 0 && test("[0-9:第约近负\\-]", sub(text, item.start - 1, item.start))) ||
                test("[0-9:]", sub(text, item.end, item.end + 1)) || sub(text, item.end, item.end + 2) == "左右" {
                result.time = ""
            }
            if result.time.isEmpty {
                issue("time", "TIME_NEEDS_CLARIFICATION", "时刻不明确或无效，请填写 24 小时制时间。")
            } else {
                remove.append(item)
            }
        } else if test("(下午|上午|晚上|中午|凌晨|早上|明晚|今晚)", text) {
            issue("time", "TIME_REQUIRED", "只识别到时段，请填写明确时刻，或主动选择不指定时刻。")
        }

        let durations = matches(text, "(?:半|[0-9]+(?:\\.[0-9]+)?|[零〇一二两三四五六七八九十百]+)(?:个)?(?:小时|分钟)")
        if durations.count > 1 {
            issue("duration", "DURATION_AMBIGUOUS", "发现多个时长，请合并后填写本次所需分钟数。")
        } else if durations.count == 1 {
            let item = durations[0]
            let parts = groups("^(半|[0-9]+(?:\\.[0-9]+)?|[零〇一二两三四五六七八九十百]+)(?:个)?(小时|分钟)$", item.value)
            let value = parts.flatMap { numberWord($0[1] ?? "") }
            let minutes = (value ?? 0) * (parts?[2] == "小时" ? 60 : 1)
            let previous = sub(text, max(0, item.start - 1), item.start)
            let adjacentField = remove.contains { $0.end == item.start }
            if minutes <= 0 || minutes > 1440 || minutes != minutes.rounded() || test("[第负约近.\\-+]", previous) ||
                (test("[0-9]", previous) && !adjacentField) || sub(text, item.end, item.end + 2) == "左右" {
                issue("duration", "DURATION_INVALID", "时长未能确定，请填写 1–1440 的整分钟数。")
            } else {
                result.durationMinutes = Int(minutes); remove.append(item)
            }
        }
        if !result.time.isEmpty && result.date.isEmpty { issue("date", "DATE_REQUIRED", "已有时刻，请补上日期；不会自动当作今天。") }
        if result.durationMinutes != nil && result.time.isEmpty { issue("time", "TIME_REQUIRED", "已保留时长，请补上明确开始时间。") }
        if result.time == "23:59" && result.durationMinutes == nil {
            issue("time", "TIME_PRECISION_REQUIRED", "23:59 未填写时长会与旧全天记录混淆，请补时长或明确选择全天。")
        }

        // 原句始终保留；只把识别明确的片段从可编辑标题中去掉。按 UTF-16 单元处理，与 JS 一致。
        let units = Array(text.utf16)
        var kept: [UInt16] = []
        for (index, unit) in units.enumerated() where !remove.contains(where: { index >= $0.start && index < $0.end }) {
            kept.append(unit)
        }
        var title = String(decoding: kept, as: UTF16.self)
        title = regex("^[\\s，,；;：:]+|[\\s，,；;：:]+$").stringByReplacingMatches(
            in: title, range: NSRange(location: 0, length: (title as NSString).length), withTemplate: "")
        title = regex("[ \\t]{2,}").stringByReplacingMatches(
            in: title, range: NSRange(location: 0, length: (title as NSString).length), withTemplate: " ")
        result.title = title
        if result.title.isEmpty { issue("title", "TITLE_REQUIRED", "还没有事项名称，请补充要做什么。") }
        if result.title.unicodeScalars.count > 120 { issue("title", "TITLE_TOO_LONG", "事项名称请控制在 120 字以内，原文没有截断。") }
        result.requiresReview = !result.issues.isEmpty || !result.unsupported.isEmpty
        return result
    }
}
