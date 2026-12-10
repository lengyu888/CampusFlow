import SwiftUI

@main
struct CampusFlowApp: App {
    @State private var model = AppModel()

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(model)
                .environment(\.palette, model.palette)
                .tint(model.palette.accent)
                .preferredColorScheme(model.themeID.isDark ? .dark : .light)
        }
    }
}

struct RootView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        Group {
            switch model.phase {
            case .restoring: LaunchView()
            case .signedOut: LoginView()
            case .onboarding: OnboardingView()
            case .ready: MainTabView()
            }
        }
        .transition(.opacity)
        .task { if model.phase == .restoring { await model.restore() } }
    }
}

struct LaunchView: View {
    @Environment(\.palette) private var p
    var body: some View {
        VStack(spacing: 16) {
            BrandMark(size: 72)
            Text("行简").font(.title.bold()).foregroundStyle(p.ink)
            ProgressView().padding(.top, 8)
            Text("正在核对登录状态…").font(.footnote).foregroundStyle(p.secondary)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .pageBackground()
    }
}

/// 行简品牌标识：圆角方块内的“行”字路径意象
struct BrandMark: View {
    @Environment(\.palette) private var p
    var size: CGFloat = 56
    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: size * 0.28, style: .continuous)
                .fill(LinearGradient(colors: [p.accent, p.accent.opacity(0.72)], startPoint: .topLeading, endPoint: .bottomTrailing))
            Image(systemName: "point.topleft.down.to.point.bottomright.curvepath.fill")
                .font(.system(size: size * 0.46, weight: .semibold))
                .foregroundStyle(p.onAccent)
        }
        .frame(width: size, height: size)
        .shadow(color: p.accent.opacity(0.3), radius: 12, y: 6)
    }
}
