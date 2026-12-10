import SwiftUI

// MARK: - 通用卡片与分区（对应鸿蒙端 AppPageHeader / AppSectionHeader / AppActionRow）

struct Card<Content: View>: View {
    @Environment(\.palette) private var p
    var padding: CGFloat? = nil
    @ViewBuilder var content: Content

    var body: some View {
        VStack(alignment: .leading, spacing: 0) { content }
            .padding(padding ?? p.cardInset)
            .frame(maxWidth: .infinity, alignment: .leading)
            .cardSurface()
    }
}

/// 卡片底色、轮廓与阴影。浅色主题下卡片与画布色差很小（纸页绿 FFFEFB / F6F4EF），
/// 只靠极淡阴影时边界发虚，这里加一圈半像素描边勾出轮廓；深色主题明度差足够，不加描边。
struct CardSurface: ViewModifier {
    @Environment(\.palette) private var p
    var radius: CGFloat?

    func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: radius ?? p.cardRadius, style: .continuous)
        content
            .background(p.surface, in: shape)
            .overlay {
                if !p.isDark {
                    shape.strokeBorder(p.line.opacity(0.7), lineWidth: 0.5).allowsHitTesting(false)
                }
            }
            .shadow(color: p.isDark ? .black.opacity(0.3) : .black.opacity(0.05), radius: 12, y: 4)
    }
}

extension View {
    func cardSurface(radius: CGFloat? = nil) -> some View { modifier(CardSurface(radius: radius)) }
}

/// 编辑表单统一使用主题画布与卡片色。系统 Form 在深色下行背景是中性灰，
/// 与夜幕黑的蓝黑卡片不一致；这里把每行背景换成 palette.surface。
struct ThemedForm<Content: View>: View {
    @Environment(\.palette) private var p
    @ViewBuilder var content: Content

    var body: some View {
        Form { Group { content }.listRowBackground(p.surface) }
            .scrollContentBackground(.hidden)
            .background(p.canvas.ignoresSafeArea())
    }
}

struct SectionHeader: View {
    @Environment(\.palette) private var p
    var title: String
    var action: String? = nil
    var onAction: (() -> Void)? = nil

    var body: some View {
        HStack(alignment: .firstTextBaseline) {
            Text(title).font(.system(size: 19, weight: .semibold)).foregroundStyle(p.ink)
            Spacer()
            if let action, let onAction {
                Button(action, action: onAction).font(.subheadline).foregroundStyle(p.accent)
            }
        }
        .padding(.horizontal, 4)
    }
}

struct IconBadge: View {
    @Environment(\.palette) private var p
    var symbol: String
    var tint: Color? = nil
    var size: CGFloat = 34

    var body: some View {
        Image(systemName: symbol)
            .font(.system(size: size * 0.46, weight: .semibold))
            .foregroundStyle(tint ?? p.accent)
            .frame(width: size, height: size)
            .background((tint ?? p.accent).opacity(0.12), in: RoundedRectangle(cornerRadius: size * 0.3, style: .continuous))
    }
}

struct ActionRow: View {
    @Environment(\.palette) private var p
    var symbol: String
    var title: String
    var subtitle: String? = nil
    var tint: Color? = nil
    var action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 12) {
                IconBadge(symbol: symbol, tint: tint)
                VStack(alignment: .leading, spacing: 2) {
                    Text(title).font(.body).foregroundStyle(p.ink)
                    if let subtitle { Text(subtitle).font(.footnote).foregroundStyle(p.secondary).lineLimit(2) }
                }
                Spacer(minLength: 8)
                Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(p.outline.opacity(0.7))
            }
            .padding(.horizontal, p.cardInset).padding(.vertical, 12)
            .contentShape(Rectangle())
        }
        .buttonStyle(PressableRowStyle())
    }
}

struct PressableRowStyle: ButtonStyle {
    @Environment(\.palette) private var p
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.background(configuration.isPressed ? p.accentSoft.opacity(0.6) : .clear)
    }
}

struct PrimaryButtonStyle: ButtonStyle {
    @Environment(\.palette) private var p
    @Environment(\.isEnabled) private var enabled
    var tint: Color? = nil

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.body.weight(.semibold))
            .foregroundStyle(enabled ? p.onAccent : p.outline)
            .frame(maxWidth: .infinity, minHeight: 50)
            .background(enabled ? (configuration.isPressed ? p.pressed : (tint ?? p.accent)) : p.line,
                        in: RoundedRectangle(cornerRadius: p.controlRadius, style: .continuous))
            .scaleEffect(configuration.isPressed ? 0.98 : 1)
            .animation(.easeOut(duration: 0.15), value: configuration.isPressed)
    }
}

struct SoftButtonStyle: ButtonStyle {
    @Environment(\.palette) private var p
    var tint: Color? = nil
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.subheadline.weight(.semibold))
            .foregroundStyle(tint ?? p.accent)
            .padding(.horizontal, 14).frame(minHeight: 38)
            .background((tint ?? p.accent).opacity(configuration.isPressed ? 0.2 : 0.1), in: Capsule())
            .scaleEffect(configuration.isPressed ? 0.96 : 1)
            .animation(.snappy(duration: 0.18), value: configuration.isPressed)
    }
}

/// 卡片、图标按钮等自带外观的可点区域：按下时轻微缩小，松手回弹，让“点到了”有触感。
struct PressScaleStyle: ButtonStyle {
    var scale: CGFloat = 0.97
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed ? scale : 1)
            .opacity(configuration.isPressed ? 0.92 : 1)
            .animation(.snappy(duration: 0.18), value: configuration.isPressed)
    }
}

// MARK: - 骨架屏（对应鸿蒙端 AppSkeleton）

/// 加载时先画出内容的轮廓，比转圈更能预告页面结构，数据到了也不会整页跳动。
struct SkeletonBlock: View {
    @Environment(\.palette) private var p
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    var rows: Int = 3
    var label: String = "正在读取"
    @State private var phase: CGFloat = -1

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            ForEach(0..<rows, id: \.self) { index in
                HStack(spacing: 12) {
                    RoundedRectangle(cornerRadius: 10, style: .continuous).frame(width: 36, height: 36)
                    VStack(alignment: .leading, spacing: 7) {
                        Capsule().frame(width: index == 0 ? 180 : 140, height: 11)
                        Capsule().frame(width: index == 0 ? 110 : 90, height: 9).opacity(0.7)
                    }
                    Spacer(minLength: 0)
                }
            }
        }
        .foregroundStyle(p.line.opacity(p.isDark ? 0.9 : 0.75))
        .overlay {
            if !reduceMotion {
                GeometryReader { geo in
                    LinearGradient(colors: [.clear, p.surface.opacity(0.55), .clear], startPoint: .leading, endPoint: .trailing)
                        .frame(width: geo.size.width * 0.6)
                        .offset(x: phase * geo.size.width)
                }
                .mask {
                    VStack(alignment: .leading, spacing: 14) {
                        ForEach(0..<rows, id: \.self) { _ in Rectangle().frame(height: 36) }
                    }
                }
                .allowsHitTesting(false)
            }
        }
        .padding(p.cardInset)
        .frame(maxWidth: .infinity, alignment: .leading)
        .cardSurface()
        .onAppear {
            guard !reduceMotion else { return }
            withAnimation(.linear(duration: 1.3).repeatForever(autoreverses: false)) { phase = 1.4 }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(label)
    }
}

struct Pill: View {
    @Environment(\.palette) private var p
    var text: String
    var tint: Color? = nil
    var body: some View {
        Text(text).font(.caption.weight(.medium))
            .foregroundStyle(tint ?? p.secondary)
            .padding(.horizontal, 8).padding(.vertical, 3)
            .background((tint ?? p.secondary).opacity(0.1), in: Capsule())
    }
}

struct Banner: View {
    enum Kind { case error, warning, info, success }
    @Environment(\.palette) private var p
    var kind: Kind
    var text: String
    var actionTitle: String? = nil
    var action: (() -> Void)? = nil

    private var tint: Color {
        switch kind { case .error: p.danger; case .warning: p.warning; case .info: p.accent; case .success: p.success }
    }
    private var symbol: String {
        switch kind {
        case .error: "exclamationmark.circle.fill"; case .warning: "exclamationmark.triangle.fill"
        case .info: "info.circle.fill"; case .success: "checkmark.circle.fill"
        }
    }

    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: symbol).foregroundStyle(tint)
            Text(text).font(.subheadline).foregroundStyle(p.ink).frame(maxWidth: .infinity, alignment: .leading)
            if let actionTitle, let action {
                Button(actionTitle, action: action).font(.subheadline.weight(.semibold)).foregroundStyle(tint)
            }
        }
        .padding(12)
        .background(tint.opacity(0.09), in: RoundedRectangle(cornerRadius: p.controlRadius, style: .continuous))
    }
}

struct EmptyHint: View {
    @Environment(\.palette) private var p
    var symbol: String
    var text: String
    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: symbol).font(.title3).foregroundStyle(p.outline.opacity(0.8))
            Text(text).font(.subheadline).foregroundStyle(p.secondary)
            Spacer()
        }
        .padding(p.cardInset)
        .frame(maxWidth: .infinity)
        .cardSurface()
    }
}

struct Avatar: View {
    @Environment(\.palette) private var p
    var name: String
    var size: CGFloat = 40
    var body: some View {
        Text(String(name.prefix(1)))
            .font(.system(size: size * 0.42, weight: .semibold))
            .foregroundStyle(p.onAccent)
            .frame(width: size, height: size)
            .background(LinearGradient(colors: [p.accent, p.accent.opacity(0.7)], startPoint: .topLeading, endPoint: .bottomTrailing),
                        in: Circle())
    }
}

struct ProgressRing: View {
    @Environment(\.palette) private var p
    var progress: Double
    var lineWidth: CGFloat = 6
    var tint: Color? = nil
    var body: some View {
        ZStack {
            Circle().stroke((tint ?? p.accent).opacity(0.15), lineWidth: lineWidth)
            Circle().trim(from: 0, to: max(0.001, min(progress, 1)))
                .stroke(tint ?? p.accent, style: StrokeStyle(lineWidth: lineWidth, lineCap: .round))
                .rotationEffect(.degrees(-90))
        }
    }
}

/// 统一的表单输入框样式
struct FieldBox<Content: View>: View {
    @Environment(\.palette) private var p
    var label: String
    @ViewBuilder var content: Content
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(label).font(.footnote.weight(.medium)).foregroundStyle(p.secondary)
            content
                .padding(.horizontal, 14).frame(minHeight: 48)
                .background(p.canvas, in: RoundedRectangle(cornerRadius: p.controlRadius, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: p.controlRadius, style: .continuous).stroke(p.line, lineWidth: 1))
        }
    }
}

/// 页面背景：顶部轻微主题色晕染
struct PageBackground: View {
    @Environment(\.palette) private var p
    var body: some View {
        ZStack(alignment: .top) {
            p.canvas
            LinearGradient(colors: [p.heroTop, p.canvas], startPoint: .top, endPoint: .bottom)
                .frame(height: 320)
        }
        .ignoresSafeArea()
    }
}

extension View {
    func pageBackground() -> some View { background(PageBackground()) }
}

// MARK: - 轻提示（完成、恢复等操作回执）

struct ToastModifier: ViewModifier {
    @Environment(\.palette) private var p
    @Binding var message: String

    func body(content: Content) -> some View {
        content.overlay(alignment: .bottom) {
            if !message.isEmpty {
                HStack(spacing: 8) {
                    Image(systemName: message.hasPrefix("已") ? "checkmark.circle.fill" : "info.circle.fill")
                        .foregroundStyle(message.hasPrefix("已") ? p.success : p.warning)
                    Text(message).font(.subheadline.weight(.medium)).foregroundStyle(p.ink).lineLimit(2)
                }
                .padding(.horizontal, 16).padding(.vertical, 12)
                .background(.regularMaterial, in: Capsule())
                .shadow(color: .black.opacity(0.12), radius: 12, y: 4)
                .padding(.bottom, 96)
                .transition(.move(edge: .bottom).combined(with: .opacity))
                .task(id: message) {
                    try? await Task.sleep(for: .seconds(2.2))
                    withAnimation(.easeOut(duration: 0.25)) { message = "" }
                }
            }
        }
        .animation(.snappy(duration: 0.3), value: message)
    }
}

extension View {
    func toast(_ message: Binding<String>) -> some View { modifier(ToastModifier(message: message)) }
}

// MARK: - 主题分段控件（替代系统灰色分段器）

/// 与“记一件事”等胶囊按钮同一语言：卡片色轨道 + 主题浅色选中块，切换带滑动动画与选择反馈。
struct ThemedSegmented<Value: Hashable>: View {
    @Environment(\.palette) private var p
    @Namespace private var namespace
    @Binding var selection: Value
    var options: [(value: Value, label: String)]

    var body: some View {
        HStack(spacing: 2) {
            ForEach(options.indices, id: \.self) { index in
                let option = options[index]
                let selected = option.value == selection
                Button { selection = option.value } label: {
                    Text(option.label)
                        .font(.subheadline.weight(selected ? .semibold : .medium))
                        .foregroundStyle(selected ? p.accent : p.secondary)
                        .lineLimit(1).minimumScaleFactor(0.75)
                        .frame(maxWidth: .infinity, minHeight: 36)
                        .background {
                            if selected {
                                Capsule().fill(p.accentSoft)
                                    .matchedGeometryEffect(id: "selection", in: namespace)
                            }
                        }
                        .contentShape(Capsule())
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(selected ? .isSelected : [])
            }
        }
        .padding(3)
        .background(p.surface, in: Capsule())
        .overlay(Capsule().strokeBorder(p.line.opacity(0.6), lineWidth: 0.5))
        .animation(.snappy(duration: 0.28), value: selection)
        .sensoryFeedback(.selection, trigger: selection)
    }
}

// MARK: - 顶部状态栏与底部标签栏的渐隐

/// 滚动内容经过状态栏和悬浮标签栏时逐渐隐去，避免文字透过玻璃标签栏清晰可见、显得杂乱。
struct EdgeScrims: ViewModifier {
    @Environment(\.palette) private var p
    func body(content: Content) -> some View {
        if #available(iOS 26.0, *) {
            // 系统液态玻璃标签栏：深色主题下文字透过玻璃最明显，用硬边缘效果形成不透明分界；
            // 浅色主题下硬边缘会在栏上方切出一条发白的色带、把标题拦腰截断，改用柔和渐隐。
            content.scrollEdgeEffectStyle(p.isDark ? .hard : .soft, for: .bottom)
        } else {
            fallback(content)
        }
    }

    private func fallback(_ content: Content) -> some View {
        content
            .overlay(alignment: .top) {
                LinearGradient(colors: [p.heroTop, p.heroTop.opacity(0)], startPoint: .top, endPoint: .bottom)
                    .frame(height: 12)
                    .ignoresSafeArea(edges: .top)
                    .allowsHitTesting(false)
            }
            .overlay(alignment: .bottom) {
                LinearGradient(colors: [p.canvas.opacity(0), p.canvas.opacity(0.94)], startPoint: .top, endPoint: .bottom)
                    .frame(height: 48)
                    .ignoresSafeArea(edges: .bottom)
                    .allowsHitTesting(false)
            }
    }
}

extension View {
    func edgeScrims() -> some View { modifier(EdgeScrims()) }
}
