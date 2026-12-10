import SwiftUI

/// 轻量 Markdown 渲染：标题、列表、引用、代码块、表格、分隔线；行内样式交给 AttributedString。
/// 对应鸿蒙端 MarkdownParser + MarkdownMessage，实时回复与历史共用。
struct MarkdownText: View {
    @Environment(\.palette) private var p
    var source: String

    enum Block: Hashable {
        case heading(Int, String)
        case paragraph(String)
        case bullet([String])
        case ordered([String])
        case quote(String)
        case code(String)
        case table([[String]])
        case rule
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(Array(Self.parse(source).enumerated()), id: \.offset) { _, block in
                render(block)
            }
        }
        .textSelection(.enabled)
    }

    @ViewBuilder
    private func render(_ block: Block) -> some View {
        switch block {
        case .heading(let level, let text):
            inline(text).font(level <= 1 ? .title3.bold() : level == 2 ? .headline : .subheadline.bold())
                .foregroundStyle(p.ink).padding(.top, 2)
        case .paragraph(let text):
            inline(text).font(.body).foregroundStyle(p.ink).fixedSize(horizontal: false, vertical: true)
        case .bullet(let items):
            VStack(alignment: .leading, spacing: 6) {
                ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        Circle().fill(p.accent).frame(width: 5, height: 5).alignmentGuide(.firstTextBaseline) { $0[.bottom] + 1 }
                        inline(item).font(.body).foregroundStyle(p.ink)
                    }
                }
            }
        case .ordered(let items):
            VStack(alignment: .leading, spacing: 6) {
                ForEach(Array(items.enumerated()), id: \.offset) { index, item in
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        Text("\(index + 1).").font(.body.monospacedDigit().weight(.semibold)).foregroundStyle(p.accent)
                        inline(item).font(.body).foregroundStyle(p.ink)
                    }
                }
            }
        case .quote(let text):
            HStack(spacing: 10) {
                RoundedRectangle(cornerRadius: 2).fill(p.accent.opacity(0.5)).frame(width: 3)
                inline(text).font(.subheadline).foregroundStyle(p.secondary)
            }
        case .code(let code):
            ScrollView(.horizontal, showsIndicators: false) {
                Text(code).font(.system(.footnote, design: .monospaced)).foregroundStyle(p.ink).padding(10)
            }
            .background(p.canvas, in: RoundedRectangle(cornerRadius: 10))
        case .table(let rows):
            ScrollView(.horizontal, showsIndicators: false) {
                Grid(alignment: .leading, horizontalSpacing: 14, verticalSpacing: 6) {
                    ForEach(Array(rows.enumerated()), id: \.offset) { r, row in
                        GridRow {
                            ForEach(Array(row.enumerated()), id: \.offset) { _, cell in
                                inline(cell).font(r == 0 ? .footnote.bold() : .footnote).foregroundStyle(p.ink)
                            }
                        }
                        if r == 0 { Divider() }
                    }
                }
                .padding(10)
            }
            .background(p.canvas, in: RoundedRectangle(cornerRadius: 10))
        case .rule:
            Divider()
        }
    }

    private func inline(_ text: String) -> Text {
        let options = AttributedString.MarkdownParsingOptions(interpretedSyntax: .inlineOnlyPreservingWhitespace,
                                                              failurePolicy: .returnPartiallyParsedIfPossible)
        if let attributed = try? AttributedString(markdown: text, options: options) { return Text(attributed) }
        return Text(text)
    }

    static func parse(_ source: String) -> [Block] {
        var blocks: [Block] = []
        var paragraph: [String] = []
        var bullets: [String] = []
        var ordered: [String] = []
        var table: [[String]] = []
        var code: [String]? = nil

        func flush() {
            if !paragraph.isEmpty { blocks.append(.paragraph(paragraph.joined(separator: "\n"))); paragraph = [] }
            if !bullets.isEmpty { blocks.append(.bullet(bullets)); bullets = [] }
            if !ordered.isEmpty { blocks.append(.ordered(ordered)); ordered = [] }
            if !table.isEmpty { blocks.append(.table(table)); table = [] }
        }

        for rawLine in source.replacingOccurrences(of: "\r\n", with: "\n").components(separatedBy: "\n") {
            let line = rawLine.trimmingCharacters(in: .whitespaces)
            if line.hasPrefix("```") {
                if let current = code { blocks.append(.code(current.joined(separator: "\n"))); code = nil }
                else { flush(); code = [] }
                continue
            }
            if code != nil { code?.append(rawLine); continue }
            if line.isEmpty { flush(); continue }
            if line.hasPrefix("|") && line.hasSuffix("|") {
                if !paragraph.isEmpty || !bullets.isEmpty || !ordered.isEmpty { let t = table; table = []; flush(); table = t }
                let cells = line.dropFirst().dropLast().components(separatedBy: "|").map { $0.trimmingCharacters(in: .whitespaces) }
                if cells.allSatisfy({ $0.allSatisfy { "-: ".contains($0) } }) { continue }
                table.append(cells); continue
            }
            if line == "---" || line == "***" { flush(); blocks.append(.rule); continue }
            if let hashes = line.firstIndex(where: { $0 != "#" }), line.hasPrefix("#") {
                let level = line.distance(from: line.startIndex, to: hashes)
                if level <= 6, line[hashes] == " " {
                    flush(); blocks.append(.heading(level, String(line[hashes...]).trimmingCharacters(in: .whitespaces))); continue
                }
            }
            if line.hasPrefix("> ") { flush(); blocks.append(.quote(String(line.dropFirst(2)))); continue }
            if line.hasPrefix("- ") || line.hasPrefix("* ") || line.hasPrefix("• ") {
                if !paragraph.isEmpty || !ordered.isEmpty || !table.isEmpty { let b = bullets; bullets = []; flush(); bullets = b }
                bullets.append(String(line.dropFirst(2))); continue
            }
            if let dot = line.firstIndex(of: "."), line[..<dot].allSatisfy(\.isNumber), !line[..<dot].isEmpty,
               line.index(after: dot) < line.endIndex, line[line.index(after: dot)] == " " {
                if !paragraph.isEmpty || !bullets.isEmpty || !table.isEmpty { let o = ordered; ordered = []; flush(); ordered = o }
                ordered.append(String(line[line.index(dot, offsetBy: 2)...])); continue
            }
            if !bullets.isEmpty || !ordered.isEmpty || !table.isEmpty { flush() }
            paragraph.append(line)
        }
        if let current = code { blocks.append(.code(current.joined(separator: "\n"))) }
        flush()
        return blocks
    }
}
