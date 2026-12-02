import SwiftUI

/// 复刻鸿蒙端 ThemePalette：「清透蓝」(ios-blue) 与「纸页绿」(paper-green) 两套本机持久主题。
enum ThemeID: String, CaseIterable, Identifiable {
    case iosBlue = "ios-blue"
    case paperGreen = "paper-green"
    var id: String { rawValue }
    var name: String { self == .iosBlue ? "清透蓝" : "纸页绿" }
}

struct Palette: Equatable {
    var id: ThemeID
    var canvas, surface, ink, secondary, accent, accentSoft, onAccent, line, outline: Color
    var success, successSoft, warning, warningSoft, danger, dangerSoft, pressed: Color
    /// 页面顶部柔和渐变（前端微调新增，替代鸿蒙端纯色背景）
    var heroTop: Color
    var courseTint: Color
    var courseSoft: Color

    let pageInset: CGFloat = 20
    let sectionGap: CGFloat = 20
    let cardInset: CGFloat = 16
    let cardRadius: CGFloat = 18
    let controlRadius: CGFloat = 12

    static func make(_ id: ThemeID) -> Palette {
        switch id {
        case .iosBlue:
            return Palette(id: id,
                canvas: Color(hex: 0xF2F2F7), surface: .white, ink: Color(hex: 0x1C1C1E),
                secondary: Color(hex: 0x565865), accent: Color(hex: 0x007AFF), accentSoft: Color(hex: 0xEAF3FF),
                onAccent: .white, line: Color(hex: 0xE5E5EA), outline: Color(hex: 0x8E8E93),
                success: Color(hex: 0x248A3D), successSoft: Color(hex: 0xEAF7EE),
                warning: Color(hex: 0xC05600), warningSoft: Color(hex: 0xFFF4E5),
                danger: Color(hex: 0xD70015), dangerSoft: Color(hex: 0xFFF0F1), pressed: Color(hex: 0x005FCC),
                heroTop: Color(hex: 0xDCEBFF), courseTint: Color(hex: 0x5856D6), courseSoft: Color(hex: 0xEEEDFC))
        case .paperGreen:
            return Palette(id: id,
                canvas: Color(hex: 0xF6F4EF), surface: Color(hex: 0xFFFEFB), ink: Color(hex: 0x29352F),
                secondary: Color(hex: 0x54635B), accent: Color(hex: 0x416454), accentSoft: Color(hex: 0xE7EEE6),
                onAccent: Color(hex: 0xFFFEFB), line: Color(hex: 0xDCE2D8), outline: Color(hex: 0x788578),
                success: Color(hex: 0x3D7054), successSoft: Color(hex: 0xEDF4EA),
                warning: Color(hex: 0x886023), warningSoft: Color(hex: 0xFBF2DF),
                danger: Color(hex: 0xA4493E), dangerSoft: Color(hex: 0xFFF0EC), pressed: Color(hex: 0x355445),
                heroTop: Color(hex: 0xE4ECDF), courseTint: Color(hex: 0x9B573B), courseSoft: Color(hex: 0xF5E9E1))
        }
    }
}

extension Color {
    init(hex: UInt32, alpha: Double = 1) {
        self.init(.sRGB, red: Double((hex >> 16) & 0xFF) / 255, green: Double((hex >> 8) & 0xFF) / 255,
                  blue: Double(hex & 0xFF) / 255, opacity: alpha)
    }
}

private struct PaletteKey: EnvironmentKey { static let defaultValue = Palette.make(.iosBlue) }

extension EnvironmentValues {
    var palette: Palette {
        get { self[PaletteKey.self] }
        set { self[PaletteKey.self] = newValue }
    }
}
