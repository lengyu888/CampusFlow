import Foundation

// 读入 [{text, anchor}]，输出 Swift 端解析结果，供 check-quick-capture-parity.mjs 与 ArkUI 端逐字段比对。
struct Input: Decodable { var text: String; var anchor: String }
struct Output: Encodable { var candidate: QuickCaptureCandidate; var endAt: String? }

let data = FileHandle.standardInput.readDataToEndOfFile()
let inputs = try JSONDecoder().decode([Input].self, from: data)
let outputs = inputs.map { input -> Output in
    let c = QuickCapture.parse(input.text, anchorDate: input.anchor)
    return Output(candidate: c, endAt: QuickCapture.endAt(date: c.date, time: c.time, durationMinutes: c.durationMinutes))
}
let encoder = JSONEncoder()
encoder.outputFormatting = [.withoutEscapingSlashes]
FileHandle.standardOutput.write(try encoder.encode(outputs))
