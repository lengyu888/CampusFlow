import SwiftUI

/// 四主入口：今日 / 助手 / 计划 / 校园；头像进入个人设置。
struct MainTabView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        @Bindable var model = model
        TabView(selection: $model.tab) {
            Tab("今日", systemImage: "sun.max", value: AppModel.Tab.today) { TodayView() }
            Tab("助手", systemImage: "sparkles", value: AppModel.Tab.assistant) { AssistantView() }
            Tab("计划", systemImage: "calendar", value: AppModel.Tab.plan) { PlanView() }
            Tab("校园", systemImage: "building.columns", value: AppModel.Tab.campus) { CampusView() }
        }
    }
}

/// 顶部右侧头像按钮，打开个人设置
struct ProfileButton: View {
    @Environment(AppModel.self) private var model
    @State private var open = false
    var body: some View {
        Button { open = true } label: { Avatar(name: model.user?.displayName ?? "行", size: 36) }
            .accessibilityLabel("打开个人设置")
            .sheet(isPresented: $open) { ProfileView() }
    }
}
