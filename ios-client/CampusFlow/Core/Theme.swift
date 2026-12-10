import SwiftUI

/// 复刻鸿蒙端 ThemePalette：「清透蓝」(ios-blue)、「纸页绿」(paper-green) 与「夜幕黑」(night-ink) 三套本机持久主题。
enum ThemeID: String, CaseIterable, Identifiable {
    case iosBlue = "ios-blue"
    case paperGreen = "paper-green"
    case nightInk = "night-ink"
    var id: String { rawValue }
    var name: String {
        switch self {
        case .iosBlue: "清透蓝"
        case .paperGreen: "纸页绿"
        case .nightInk: "夜幕黑"
        }
    }
    var isDark: Bool { self == .nightInk }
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

    var isDark: Bool { id.isDark }
    /// 卡片投影：深色主题下用更深更淡的阴影，避免浅色投影在黑底上发灰。
    var shadow: Color { isDark ? .black.opacity(0.35) : .black.opacity(0.06) }
    /// 彩色渐变卡（下一项、电费）上的文字：夜幕黑的强调色偏亮，白字对比不足，改用深色字。
    var onHero: Color { isDark ? Color(hex: 0x0B1220) : .white }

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
        case .nightInk:
            // 与鸿蒙端 ThemePalette.ets 的夜幕黑取值一致；heroTop/pressed 为 iOS 端渐变与按压态补充。
            return Palette(id: id,
                canvas: Color(hex: 0x0E1117), surface: Color(hex: 0x171C26), ink: Color(hex: 0xF2F5FA),
                secondary: Color(hex: 0x9BA5B7), accent: Color(hex: 0x4DA3FF), accentSoft: Color(hex: 0x192B44),
                onAccent: .white, line: Color(hex: 0x273042), outline: Color(hex: 0x6F7B91),
                success: Color(hex: 0x42C767), successSoft: Color(hex: 0x173123),
                warning: Color(hex: 0xF5A524), warningSoft: Color(hex: 0x332714),
                danger: Color(hex: 0xFF6B72), dangerSoft: Color(hex: 0x381B20), pressed: Color(hex: 0x2F86E6),
                heroTop: Color(hex: 0x14223A), courseTint: Color(hex: 0xACA4FF), courseSoft: Color(hex: 0x252347))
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
