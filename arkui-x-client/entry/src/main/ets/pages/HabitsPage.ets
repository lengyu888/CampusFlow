import { Habit, HabitBoard, HabitWrite } from '../model/ToolkitModels';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { CampusFlowRequestError } from '../utils/AgentFeedback';
import { WEEKLY_TARGETS, HABIT_WEEKDAYS, HabitCell, habitDraftError, habitStreakLabel, habitWeeks, habitsTodayLabel, replaceHabit, weekProgress } from '../utils/StudyToolkit';
import { AppPageHeader } from '../components/AppPageHeader';
import { AppIcon } from '../components/AppIcon';
import { FeedbackPanel } from '../components/FeedbackPanel';
import { AppSegmented } from '../components/AppSegmented';
import { AppSkeleton } from '../components/AppSkeleton';
import { AppTheme } from '../theme/AppTheme';
import { ThemePalette, themePalette } from '../theme/ThemePalette';

// Habit check-ins: one round button per habit checks today; the streak is the large light numeral.
@Component
export struct HabitsPage {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('connectionChanged') @Prop baseUrl: string;
  @Watch('connectionChanged') @Prop token: string;
  @Watch('activeChanged') @Prop active: boolean = true;
  onBack: () => void = () => {};
  @State private board: HabitBoard = { today: '', window_start: '', habits: [] };
  @State private loading: boolean = false;
  @State private pulling: boolean = false;
  @State private loaded: boolean = false;
  @State private busyId: string = '';
  @State private errorText: string = '';
  @State private message: string = '';
  @State private formOpen: boolean = false;
  @State private formError: string = '';
  @State private draftTitle: string = '';
  @State private draftTarget: number = 7;
  @State private draftHue: number = 1;
  @State private expandedId: string = '';
  @State private confirmDeleteId: string = '';
  private pageActive: boolean = false;
  private requestRevision: number = 0;

  aboutToAppear(): void { this.pageActive = true; if (this.active) { this.reload(); } }
  aboutToDisappear(): void { this.pageActive = false; this.requestRevision++; }

  private activeChanged(): void {
    this.requestRevision++;
    this.loading = false;
    this.confirmDeleteId = '';
    if (this.active && this.pageActive && this.busyId.length === 0) { this.reload(); }
  }

  private connectionChanged(): void {
    this.requestRevision++;
    this.board = { today: '', window_start: '', habits: [] };
    this.loaded = false; this.loading = false; this.busyId = '';
    this.errorText = ''; this.message = ''; this.expandedId = ''; this.confirmDeleteId = '';
    this.closeForm();
    if (this.active && this.pageActive) { this.reload(); }
  }

  private current(revision: number): boolean {
    return this.pageActive && this.active && revision === this.requestRevision;
  }

  private failure(error: Error): string {
    if (error instanceof CampusFlowRequestError) {
      if (error.statusCode === 401 || error.statusCode === 403) { return '登录已失效，请在个人设置中重新登录。'; }
      return error.message;
    }
    return '暂时无法连接服务，请稍后重试。';
  }

  // Pull-to-refresh only re-reads; the spinner stays until that read settles.
  private async pullRefresh(): Promise<void> {
    try { await this.reload(); } finally { this.pulling = false; }
  }

  private async reload(): Promise<void> {
    if (!this.pageActive || !this.active || this.loading || this.busyId.length > 0 || this.token.length === 0) { return; }
    const revision = ++this.requestRevision;
    this.loading = true;
    this.errorText = '';
    try {
      const board = await new CampusFlowApi(this.baseUrl, this.token).habitBoard();
      if (!this.current(revision)) { return; }
      this.board = board;
      this.loaded = true;
      if (board.habits.length === 0 && !this.formOpen) { this.openForm(); }
    } catch (error) {
      if (this.current(revision)) { this.errorText = this.failure(error as Error); }
    } finally {
      if (this.current(revision)) { this.loading = false; }
    }
  }

  private openForm(): void {
    this.formOpen = true; this.formError = ''; this.draftTitle = ''; this.draftTarget = 7;
    this.draftHue = (this.board.habits.length % 6) + 1;
  }

  private closeForm(): void { this.formOpen = false; this.formError = ''; this.draftTitle = ''; }

  private toggleForm(): void {
    if (this.busyId.length > 0) { return; }
    this.message = '';
    if (this.formOpen) { this.closeForm(); } else { this.openForm(); }
  }

  private toggleExpanded(id: string): void {
    this.expandedId = this.expandedId === id ? '' : id;
    this.confirmDeleteId = '';
  }

  // Check-ins return the server's habit copy (streak, week count, recent days), applied in place.
  private async setCheckin(habit: Habit, day: string, done: boolean): Promise<void> {
    if (!this.pageActive || !this.active || this.busyId.length > 0 || this.loading) { return; }
    const revision = ++this.requestRevision;
    this.busyId = habit.habit_id; this.errorText = ''; this.message = '';
    try {
      const updated = await new CampusFlowApi(this.baseUrl, this.token).setHabitCheckin(habit.habit_id, day, done);
      if (!this.current(revision)) { return; }
      if (updated.habit_id !== habit.habit_id || updated.recent.includes(day) !== done) {
        this.errorText = '服务返回的打卡状态与操作不一致，请刷新核对。';
        return;
      }
      this.board = replaceHabit(this.board, updated);
    } catch (error) {
      if (this.current(revision)) { this.errorText = this.failure(error as Error); }
    } finally {
      if (this.pageActive) {
        this.busyId = '';
        if (!this.current(revision) && this.active) { this.reload(); }
      }
    }
  }

  private async checkToday(habit: Habit): Promise<void> {
    await this.setCheckin(habit, this.board.today, !habit.done_today);
  }

  private async toggleCell(habit: Habit, cell: HabitCell): Promise<void> {
    if (!cell.editable) { return; }
    await this.setCheckin(habit, cell.day, !cell.done);
  }

  private async submit(): Promise<void> {
    if (!this.pageActive || !this.active || this.busyId.length > 0) { return; }
    const problem = habitDraftError(this.draftTitle, this.draftTarget);
    if (problem.length > 0) { this.formError = problem; return; }
    const payload: HabitWrite = { title: this.draftTitle.trim(), hue: this.draftHue, weekly_target: this.draftTarget };
    const revision = ++this.requestRevision;
    this.busyId = 'new'; this.formError = ''; this.errorText = ''; this.message = '';
    let saved = false;
    try {
      const habit = await new CampusFlowApi(this.baseUrl, this.token).createHabit(payload);
      saved = true;
      if (!this.current(revision)) { return; }
      this.closeForm();
      this.message = `已添加「${habit.title}」，每周目标 ${habit.weekly_target} 次。`;
    } catch (error) {
      if (this.current(revision)) { this.formError = this.failure(error as Error); }
    } finally {
      if (this.pageActive) {
        this.busyId = '';
        if (this.active && (saved || !this.current(revision))) { this.reload(); }
      }
    }
  }

  private async remove(habit: Habit): Promise<void> {
    if (!this.pageActive || !this.active || this.busyId.length > 0) { return; }
    if (this.confirmDeleteId !== habit.habit_id) { this.confirmDeleteId = habit.habit_id; return; }
    const revision = ++this.requestRevision;
    this.busyId = habit.habit_id; this.errorText = ''; this.message = '';
    let removed = false;
    try {
      await new CampusFlowApi(this.baseUrl, this.token).deleteHabit(habit.habit_id);
      removed = true;
      if (!this.current(revision)) { return; }
      this.expandedId = '';
      this.message = `已删除「${habit.title}」及其打卡记录。`;
    } catch (error) {
      if (this.current(revision)) { this.errorText = this.failure(error as Error); }
    } finally {
      this.confirmDeleteId = '';
      if (this.pageActive) {
        this.busyId = '';
        if (this.active && (removed || !this.current(revision))) { this.reload(); }
      }
    }
  }

  private hueColor(hue: number): string {
    const colors: string[] = [this.palette.accent, this.palette.success, this.palette.courseInk, this.palette.warning,
      this.palette.danger, this.palette.terracotta];
    return colors[Math.min(5, Math.max(0, hue - 1))];
  }

  private hueSoft(hue: number): string {
    const colors: string[] = [this.palette.accentSoft, this.palette.successSoft, this.palette.courseSoft, this.palette.warningSoft,
      this.palette.dangerSoft, this.palette.orangeSoft];
    return colors[Math.min(5, Math.max(0, hue - 1))];
  }

  private bestStreak(): number {
    let best = 0;
    for (const habit of this.board.habits) { best = Math.max(best, habit.streak); }
    return best;
  }

  @Builder
  private Summary() {
    Row({ space: 12 }) {
      Column({ space: 2 }) {
        Text('今日已打卡').fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
        Text(habitsTodayLabel(this.board.habits)).fontSize(56).fontWeight(FontWeight.Lighter).fontColor(this.palette.ink).maxLines(1)
      }.layoutWeight(1).alignItems(HorizontalAlign.Start)
      Column({ space: 2 }) {
        Text('当前最长连续').fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
        Row({ space: 4 }) {
          Text(`${this.bestStreak()}`).fontSize(56).fontWeight(FontWeight.Lighter).fontColor(this.palette.ink).maxLines(1)
          Text('天').fontSize(this.palette.bodySize).fontColor(this.palette.secondary).margin({ bottom: 10 })
        }.alignItems(VerticalAlign.Bottom)
      }.layoutWeight(1).alignItems(HorizontalAlign.Start)
    }.width('100%').padding(this.palette.cardInset + 4).backgroundColor(this.palette.surface)
      .borderRadius(this.palette.cardRadius).border({ width: 0.5, color: this.palette.line })
      .accessibilityGroup(true)
      .accessibilityText(`今日已打卡 ${habitsTodayLabel(this.board.habits)}，最长连续 ${this.bestStreak()} 天`)
  }

  @Builder
  private Form() {
    Column({ space: 10 }) {
      Text('新建习惯').fontSize(this.palette.sectionTitle).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      TextInput({ text: this.draftTitle, placeholder: '例如 背 30 个单词' }).maxLength(40)
        .width('100%').constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
        .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText('习惯名称')
        .onChange((value: string) => { this.draftTitle = value; })
      Text('每周目标').fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium).fontColor(this.palette.secondary).width('100%')
      AppSegmented({ options: WEEKLY_TARGETS, selected: `${this.draftTarget}`, compact: true, label: '每周目标',
        onSelect: (value: string) => { this.draftTarget = Number(value); } })
      Text('颜色').fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium).fontColor(this.palette.secondary).width('100%')
      Row({ space: 12 }) {
        ForEach([1, 2, 3, 4, 5, 6], (hue: number) => {
          Button({ type: ButtonType.Circle }) {
            if (this.draftHue === hue) { AppIcon({ name: 'check', iconSize: 14, color: this.palette.onAccent }) }
          }.width(32).height(32).backgroundColor(this.hueColor(hue))
            .border({ width: this.draftHue === hue ? 2 : 0, color: this.palette.surface })
            .accessibilityText(`颜色 ${hue}${this.draftHue === hue ? '，已选中' : ''}`)
            .onClick(() => { this.draftHue = hue; })
        }, (hue: number) => `${hue}`)
      }.width('100%')
      if (this.formError.length > 0) {
        Text(this.formError).fontSize(this.palette.metaSize).fontColor(this.palette.danger).width('100%')
          .wordBreak(WordBreak.BREAK_WORD)
      }
      Button(this.busyId === 'new' ? '正在保存…' : '添加习惯')
        .width('100%').constraintSize({ minHeight: 48 }).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
        .fontColor(this.palette.onAccent).backgroundColor(this.palette.accent).borderRadius(this.palette.controlRadius)
        .enabled(this.busyId.length === 0).onClick(() => this.submit())
    }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset)
      .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
      .border({ width: 0.5, color: this.palette.line })
      .shadow({ radius: 16, color: this.palette.shadowSoft, offsetX: 0, offsetY: 4 })
      .transition(TransitionEffect.OPACITY.combine(TransitionEffect.translate({ y: -10 }))
        .animation({ duration: AppTheme.motion(220), curve: Curve.FastOutSlowIn }))
  }

  @Builder
  private Calendar(habit: Habit) {
    Column({ space: 6 }) {
      Row({ space: 6 }) {
        ForEach(HABIT_WEEKDAYS, (label: string) => {
          Text(label).fontSize(11).fontColor(this.palette.secondary).layoutWeight(1).textAlign(TextAlign.Center)
        }, (label: string) => label)
      }.width('100%')
      ForEach(habitWeeks(this.board, habit), (week: HabitCell[]) => {
        Row({ space: 6 }) {
          ForEach(week, (cell: HabitCell) => {
            if (cell.editable) {
              Button({ type: ButtonType.Normal }) {
                Text(`${Number(cell.day.substring(8, 10))}`).fontSize(11)
                  .fontColor(cell.done ? this.palette.onAccent : this.palette.secondary)
              }.layoutWeight(1).aspectRatio(1).padding(0).borderRadius(8)
                .backgroundColor(cell.done ? this.hueColor(habit.hue) : this.palette.field)
                .border({ width: cell.today ? 1.5 : 0, color: this.hueColor(habit.hue) })
                .enabled(this.busyId.length === 0)
                .accessibilityText(`${cell.day}${cell.today ? '，今天' : ''}，${cell.done ? '已打卡，点按取消' : '未打卡，点按补记'}`)
                .onClick(() => this.toggleCell(habit, cell))
            } else {
              Row() {
                Text(`${Number(cell.day.substring(8, 10))}`).fontSize(11).fontColor(this.palette.disabledContent)
              }.layoutWeight(1).aspectRatio(1).justifyContent(FlexAlign.Center).borderRadius(8)
                .border({ width: 0.5, color: this.palette.line })
            }
          }, (cell: HabitCell) => `${cell.day}-${cell.done}-${cell.editable}`)
        }.width('100%')
      }, (week: HabitCell[]) => week.length > 0 ? `${week[0].day}-${week.map((cell: HabitCell) => cell.done ? '1' : '0').join('')}` : 'empty')
    }.width('100%')
  }

  @Builder
  private HabitCard(habit: Habit) {
    Column({ space: 12 }) {
      Row({ space: 12 }) {
        Button({ type: ButtonType.Circle, stateEffect: false }) {
          if (this.busyId === habit.habit_id) {
            LoadingProgress().width(20).height(20).color(habit.done_today ? this.palette.onAccent : this.hueColor(habit.hue))
          } else if (habit.done_today) {
            Row() {
              AppIcon({ name: 'check', iconSize: 22, color: this.palette.onAccent })
            }.transition(TransitionEffect.scale({ x: 0.3, y: 0.3 }).combine(TransitionEffect.OPACITY)
              .animation({ duration: AppTheme.motion(260), curve: Curve.FastOutSlowIn }))
          }
        }.width(48).height(48)
          .backgroundColor(habit.done_today ? this.hueColor(habit.hue) : this.hueSoft(habit.hue))
          .border({ width: habit.done_today ? 0 : 2, color: this.hueColor(habit.hue) })
          .shadow({ radius: habit.done_today ? 10 : 0, color: this.palette.shadowRaised, offsetX: 0, offsetY: 3 })
          .animation({ duration: AppTheme.motion(220), curve: Curve.FastOutSlowIn })
          .clickEffect({ level: ClickEffectLevel.MIDDLE, scale: 0.88 })
          .enabled(this.busyId.length === 0)
          .accessibilityText(`${habit.title}，${habit.done_today ? '今天已打卡，点按取消' : '今天未打卡，点按打卡'}`)
          .onClick(() => this.checkToday(habit))
        Button({ type: ButtonType.Normal }) {
          Column({ space: 3 }) {
            Text(habit.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink)
              .width('100%').wordBreak(WordBreak.BREAK_WORD)
            Text(`本周 ${habit.week_done}/${habit.weekly_target} · ${habitStreakLabel(habit)}`)
              .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
          }.width('100%').alignItems(HorizontalAlign.Start)
        }.layoutWeight(1).padding(0).backgroundColor(Color.Transparent).borderRadius(0)
          .accessibilityText(`${habit.title}，${this.expandedId === habit.habit_id ? '收起打卡日历' : '查看打卡日历'}`)
          .onClick(() => this.toggleExpanded(habit.habit_id))
        Row({ space: 2 }) {
          Text(`${habit.streak}`).fontSize(34).fontWeight(FontWeight.Lighter).fontColor(this.palette.ink).maxLines(1)
          Text('天').fontSize(this.palette.metaSize).fontColor(this.palette.secondary).margin({ bottom: 6 })
        }.alignItems(VerticalAlign.Bottom).accessibilityText(`连续 ${habit.streak} 天`)
      }.width('100%')
      Progress({ value: weekProgress(habit) * 100, total: 100, type: ProgressType.Linear })
        .width('100%').height(4).color(this.hueColor(habit.hue)).backgroundColor(this.palette.field)
      if (this.expandedId === habit.habit_id) {
        Column() { this.Calendar(habit) }.width('100%')
          .transition(TransitionEffect.OPACITY.animation({ duration: AppTheme.motion(200) }))
        Row({ space: 8 }) {
          Text(`累计 ${habit.total_done} 次 · 最长连续 ${habit.best_streak} 天`).fontSize(this.palette.metaSize)
            .fontColor(this.palette.secondary).layoutWeight(1)
          Button(this.confirmDeleteId === habit.habit_id ? '确认删除' : '删除').constraintSize({ minHeight: 36 })
            .fontSize(this.palette.metaSize)
            .fontColor(this.confirmDeleteId === habit.habit_id ? this.palette.onAccent : this.palette.danger)
            .backgroundColor(this.confirmDeleteId === habit.habit_id ? this.palette.danger : this.palette.dangerSoft)
            .borderRadius(this.palette.controlRadius).enabled(this.busyId.length === 0).onClick(() => this.remove(habit))
        }.width('100%')
      }
    }.width('100%').padding(this.palette.cardInset).backgroundColor(this.palette.surface)
      .borderRadius(this.palette.cardRadius).border({ width: 0.5, color: this.palette.line })
      .shadow({ radius: 12, color: this.palette.shadowSoft, offsetX: 0, offsetY: 3 })
  }

  build() {
    Column() {
      AppPageHeader({ title: '习惯', subtitle: '每天打一次卡，连续天数自动计算',
        actionLabel: this.formOpen ? '收起' : '新建', actionIcon: this.formOpen ? '' : 'plus', busy: this.busyId === 'new',
        onBack: () => this.onBack(), onAction: () => this.toggleForm() })
      Refresh({ refreshing: $$this.pulling }) {
        Scroll() {
          Column({ space: 14 }) {
            if (this.formOpen) { this.Form() }
            if (this.loading && !this.loaded) {
              AppSkeleton({ hero: true, rows: 2, label: '正在读取习惯' })
            }
            if (this.errorText.length > 0) {
              FeedbackPanel({ kind: 'error', title: '打卡未更新', message: this.errorText, actionLabel: '重新读取',
                busy: this.loading || this.busyId.length > 0, onAction: () => this.reload() })
            } else if (this.message.length > 0) {
              FeedbackPanel({ kind: 'success', title: '已保存', message: this.message, autoHideMs: 2600,
                onHidden: () => { this.message = ''; } })
            }
            if (this.board.habits.length > 0) {
              this.Summary()
              ForEach(this.board.habits, (habit: Habit) => {
                this.HabitCard(habit)
              }, (habit: Habit) => `${habit.habit_id}-${habit.done_today}-${habit.streak}-${habit.week_done}-${habit.total_done}`)
              Text('点习惯名称查看最近 5 周，可补记 35 天内漏打的卡。').fontSize(this.palette.metaSize)
                .fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
            }
          }.width('100%').padding({ left: this.palette.pageInset, right: this.palette.pageInset, top: 16, bottom: 28 })
        }.width('100%').height('100%').align(Alignment.TopStart).scrollBar(BarState.Off)
      }.layoutWeight(1).width('100%').onRefreshing(() => { this.pullRefresh(); })
    }.width('100%').height('100%').backgroundColor(this.palette.canvas)
  }
}
