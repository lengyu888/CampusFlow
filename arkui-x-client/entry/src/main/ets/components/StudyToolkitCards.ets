import { Countdown, Habit, HabitBoard, RecallCard, RecallDeck } from '../model/ToolkitModels';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { RECALL_GRADES, ToolkitOption, applyRecallReview, countdownCaption, countdownCategoryLabel, countdownElapsed, countdownFigure, countdownPhrase, dayCountLabel, habitsTodayLabel, nearestCountdown, recallNextDays, replaceHabit, weekdayLabel } from '../utils/StudyToolkit';
import { AppIcon } from './AppIcon';
import { AppTheme } from '../theme/AppTheme';
import { ThemePalette, themePalette } from '../theme/ThemePalette';

// Home cards: the nearest countdown, today's habit check-ins and the next due recall card.
// Check-ins and recall reviews happen here in place; the cards add no navigation of their own
// (the pages are reached from the campus tab).
@Component
export struct StudyToolkitCards {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('connectionChanged') @Prop baseUrl: string;
  @Watch('connectionChanged') @Prop token: string;
  @Watch('refreshRequested') @Prop refreshKey: number = 0;
  @Watch('activeChanged') @Prop active: boolean = true;
  @State private countdown: Countdown | null = null;
  @State private board: HabitBoard = { today: '', window_start: '', habits: [] };
  @State private busyId: string = '';
  @State private notice: string = '';
  @State private recall: RecallDeck | null = null;
  @State private recallFlipped: boolean = false;
  @State private recallBusy: boolean = false;
  @State private recallNotice: string = '';
  private pageActive: boolean = false;
  private requestRevision: number = 0;

  aboutToAppear(): void { this.pageActive = true; this.activeChanged(); }
  aboutToDisappear(): void { this.pageActive = false; this.requestRevision++; }

  private activeChanged(): void {
    this.requestRevision++;
    if (this.active && this.pageActive) { this.load(); }
  }

  private refreshRequested(): void { if (this.active && this.pageActive) { this.load(); } }

  private connectionChanged(): void {
    this.requestRevision++;
    this.countdown = null;
    this.board = { today: '', window_start: '', habits: [] };
    this.busyId = ''; this.notice = '';
    this.recall = null; this.recallFlipped = false; this.recallBusy = false; this.recallNotice = '';
    this.activeChanged();
  }

  private current(revision: number, token: string, baseUrl: string): boolean {
    return this.pageActive && this.active && revision === this.requestRevision && token === this.token && baseUrl === this.baseUrl;
  }

  // Each source settles on its own; a failed read keeps the card hidden rather than adding a second error banner.
  private async load(): Promise<void> {
    if (!this.pageActive || !this.active || this.token.length === 0 || this.busyId.length > 0 || this.recallBusy) { return; }
    const revision = ++this.requestRevision;
    const token = this.token; const baseUrl = this.baseUrl;
    const api = new CampusFlowApi(baseUrl, token);
    await Promise.all([
      api.countdowns().then((items: Countdown[]) => {
        if (this.current(revision, token, baseUrl)) { this.countdown = nearestCountdown(items); }
      }).catch(() => {
        if (this.current(revision, token, baseUrl)) { this.countdown = null; }
      }),
      api.habitBoard().then((board: HabitBoard) => {
        if (this.current(revision, token, baseUrl)) { this.board = board; this.notice = ''; }
      }).catch(() => {
        if (this.current(revision, token, baseUrl)) { this.board = { today: '', window_start: '', habits: [] }; }
      }),
      api.recallDeck().then((deck: RecallDeck) => {
        if (this.current(revision, token, baseUrl)) { this.recall = deck; this.recallFlipped = false; this.recallNotice = ''; }
      }).catch(() => {
        if (this.current(revision, token, baseUrl)) { this.recall = null; }
      })
    ]);
  }

  private async toggle(habit: Habit): Promise<void> {
    if (!this.pageActive || !this.active || this.busyId.length > 0 || this.board.today.length === 0) { return; }
    const revision = ++this.requestRevision;
    const token = this.token; const baseUrl = this.baseUrl;
    const done = !habit.done_today;
    this.busyId = habit.habit_id; this.notice = '';
    try {
      const updated = await new CampusFlowApi(baseUrl, token).setHabitCheckin(habit.habit_id, this.board.today, done);
      if (!this.current(revision, token, baseUrl)) { return; }
      if (updated.habit_id !== habit.habit_id || updated.done_today !== done) {
        this.notice = '打卡状态未能核对，请到习惯页刷新。';
        return;
      }
      this.board = replaceHabit(this.board, updated);
    } catch {
      if (this.current(revision, token, baseUrl)) { this.notice = '打卡未保存，请检查连接后重试。'; }
    } finally {
      if (this.pageActive) {
        this.busyId = '';
        if (!this.current(revision, token, baseUrl) && this.active) { this.load(); }
      }
    }
  }

  private dueCard(): RecallCard | null {
    return this.recall !== null && this.recall.due.length > 0 ? this.recall.due[0] : null;
  }

  private flipRecall(): void {
    if (this.dueCard() !== null && !this.recallBusy) { this.recallFlipped = !this.recallFlipped; }
  }

  private async review(grade: string): Promise<void> {
    const card = this.dueCard();
    if (!this.pageActive || !this.active || this.recallBusy || this.busyId.length > 0 || card === null || !this.recallFlipped) { return; }
    const revision = ++this.requestRevision;
    const token = this.token; const baseUrl = this.baseUrl;
    this.recallBusy = true; this.recallNotice = '';
    try {
      const updated = await new CampusFlowApi(baseUrl, token).reviewRecallCard(card.card_id, grade);
      if (!this.current(revision, token, baseUrl) || this.recall === null) { return; }
      if (updated.card_id !== card.card_id || updated.due_in_days <= 0) {
        this.recallNotice = '复习结果未能核对，请到回忆卡页刷新。';
        return;
      }
      animateTo({ duration: AppTheme.motion(220), curve: Curve.FastOutSlowIn }, () => {
        this.recall = applyRecallReview(this.recall!, updated);
        this.recallFlipped = false;
      });
    } catch {
      if (this.current(revision, token, baseUrl)) { this.recallNotice = '这次复习未保存，请检查连接后重试。'; }
    } finally {
      if (this.pageActive) {
        this.recallBusy = false;
        if (!this.current(revision, token, baseUrl) && this.active) { this.load(); }
      }
    }
  }

  @Builder
  private RecallFace(card: RecallCard) {
    Column({ space: 6 }) {
      if (!this.recallFlipped) {
        Text(card.prompt).fontSize(17).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).lineHeight(25)
          .width('100%').maxLines(4).textOverflow({ overflow: TextOverflow.Ellipsis })
          .transition(TransitionEffect.rotate({ x: 1, angle: -70 }).combine(TransitionEffect.OPACITY)
            .animation({ duration: AppTheme.motion(200), curve: Curve.FastOutSlowIn }))
        Text('想好了再点按翻面').fontSize(12).fontColor(this.palette.secondary)
      } else {
        Text(card.answer.length > 0 ? card.answer : '没有写答案，对照笔记核对一下。')
          .fontSize(card.answer.length > 0 ? 16 : this.palette.metaSize)
          .fontColor(card.answer.length > 0 ? this.palette.ink : this.palette.secondary).lineHeight(24)
          .width('100%').maxLines(5).textOverflow({ overflow: TextOverflow.Ellipsis })
          .transition(TransitionEffect.rotate({ x: 1, angle: 70 }).combine(TransitionEffect.OPACITY)
            .animation({ duration: AppTheme.motion(200), curve: Curve.FastOutSlowIn }))
      }
    }.width('100%').alignItems(HorizontalAlign.Start).padding(14)
      .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
      .clickEffect({ level: ClickEffectLevel.LIGHT, scale: 0.98 })
      .accessibilityText(this.recallFlipped ? `答案：${card.answer.length > 0 ? card.answer : '未填写'}` : `问题：${card.prompt}，点按查看答案`)
      .onClick(() => this.flipRecall())
  }

  @Builder
  private RecallCardView(card: RecallCard) {
    Column({ space: 10 }) {
      Row({ space: 6 }) {
        Text(card.course.length > 0 ? `回忆卡 · ${card.course}` : '回忆卡').fontSize(this.palette.metaSize)
          .fontColor(this.palette.secondary).layoutWeight(1).maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis })
        Text(`还有 ${this.recall!.due_count} 张`).fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium)
          .fontColor(this.palette.ink)
      }.width('100%')
      this.RecallFace(card)
      if (this.recallFlipped) {
        Row({ space: 6 }) {
          ForEach(RECALL_GRADES, (option: ToolkitOption) => {
            Button({ type: ButtonType.Normal }) {
              Column({ space: 1 }) {
                Text(option.label).fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink)
                Text(dayCountLabel(recallNextDays(card.stage, option.value))).fontSize(11).fontColor(this.palette.secondary)
              }
            }.layoutWeight(1).constraintSize({ minHeight: 48 })
              .backgroundColor(option.value === 'again' ? this.palette.dangerSoft : this.palette.accentSoft)
              .borderRadius(this.palette.controlRadius).enabled(!this.recallBusy)
              .clickEffect({ level: ClickEffectLevel.LIGHT, scale: 0.94 })
              .accessibilityText(`${option.label}，${dayCountLabel(recallNextDays(card.stage, option.value))}再复习`)
              .onClick(() => this.review(option.value))
          }, (option: ToolkitOption) => option.value)
        }.width('100%')
        .transition(TransitionEffect.OPACITY.combine(TransitionEffect.translate({ y: 6 }))
          .animation({ duration: AppTheme.motion(180), curve: Curve.FastOutSlowIn }))
      }
      if (this.recallNotice.length > 0) {
        Text(this.recallNotice).fontSize(this.palette.metaSize).fontColor(this.palette.warning).width('100%')
      }
    }.width('100%').padding({ left: 16, right: 16, top: 12, bottom: 14 })
      .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
      .border({ width: 0.5, color: this.palette.line })
      .shadow({ radius: 12, color: this.palette.shadowSoft, offsetX: 0, offsetY: 3 })
  }

  // A hairline along the card's foot: how much of the wait since the countdown was created has passed.
  @Builder
  private ElapsedLine(fraction: number) {
    Row() {
      Row().width(`${Math.round(fraction * 1000) / 10}%`).height(2).backgroundColor(this.palette.accent).borderRadius(1)
    }.width('100%').height(2).backgroundColor(this.palette.field).borderRadius(1)
      .accessibilityText(`距离创建时已过去 ${Math.round(fraction * 100)}%`)
  }

  @Builder
  private CountdownCard(item: Countdown) {
    Column({ space: 10 }) {
      Row({ space: 12 }) {
        Column({ space: 3 }) {
          Text(`倒数日 · ${countdownCategoryLabel(item.category)}`).fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
          Text(item.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink)
            .width('100%').maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis })
          Text(`${item.target_date} ${weekdayLabel(item.target_date)}`).fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
        }.layoutWeight(1).alignItems(HorizontalAlign.Start)
        Row({ space: 4 }) {
          if (item.days_left > 0) {
            Text(countdownCaption(item.days_left)).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).margin({ bottom: 7 })
          }
          Text(countdownFigure(item.days_left)).fontSize(item.days_left === 0 ? 28 : 42).fontWeight(FontWeight.Lighter)
            .fontColor(this.palette.ink).maxLines(1)
          if (item.days_left > 0) {
            Text('天').fontSize(this.palette.metaSize).fontColor(this.palette.secondary).margin({ bottom: 7 })
          }
        }.alignItems(VerticalAlign.Bottom)
      }.width('100%')
      if (countdownElapsed(item.created_at, item.target_date, item.days_left) > 0) {
        this.ElapsedLine(countdownElapsed(item.created_at, item.target_date, item.days_left))
      }
    }.width('100%').padding({ left: 16, right: 16, top: 12, bottom: 12 })
      .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
      .border({ width: 0.5, color: this.palette.line })
      .shadow({ radius: 12, color: this.palette.shadowSoft, offsetX: 0, offsetY: 3 })
      .accessibilityGroup(true).accessibilityText(`倒数日，${item.title}，${countdownPhrase(item.days_left)}`)
  }

  @Builder
  private HabitsCard() {
    Column({ space: 10 }) {
      Row() {
        Text('今日习惯').fontSize(this.palette.metaSize).fontColor(this.palette.secondary).layoutWeight(1)
        Text(habitsTodayLabel(this.board.habits)).fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium)
          .fontColor(this.palette.ink)
      }.width('100%')
      Flex({ wrap: FlexWrap.Wrap }) {
        ForEach(this.board.habits, (habit: Habit) => {
          Button({ type: ButtonType.Normal }) {
            Row({ space: 6 }) {
              if (this.busyId === habit.habit_id) {
                LoadingProgress().width(14).height(14).color(habit.done_today ? this.palette.onAccent : this.palette.accent)
              } else if (habit.done_today) {
                AppIcon({ name: 'check', iconSize: 14, color: this.palette.onAccent })
              } else {
                // 未打卡时给一个空心圆，和已打卡的对勾对应，一眼看出可以点按打卡。
                Circle().width(14).height(14).fill(Color.Transparent).stroke(this.palette.accent).strokeWidth(1.5)
              }
              Text(habit.title).fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium)
                .fontColor(habit.done_today ? this.palette.onAccent : this.palette.ink).maxLines(1)
                .textOverflow({ overflow: TextOverflow.Ellipsis }).constraintSize({ maxWidth: 140 })
            }
          }.constraintSize({ minHeight: 36 }).padding({ left: 12, right: 12 }).margin({ right: 8, bottom: 8 })
            .backgroundColor(habit.done_today ? this.palette.accent : this.palette.field).borderRadius(18)
            .border({ width: habit.done_today ? 0 : 1, color: this.palette.line })
            .animation({ duration: AppTheme.motion(200), curve: Curve.FastOutSlowIn })
            .clickEffect({ level: ClickEffectLevel.LIGHT, scale: 0.94 })
            .enabled(this.busyId.length === 0)
            .accessibilityText(`${habit.title}，${habit.done_today ? '今天已打卡，点按取消' : '今天未打卡，点按打卡'}`)
            .onClick(() => this.toggle(habit))
        }, (habit: Habit) => `${habit.habit_id}-${habit.done_today}`)
      }.width('100%')
      if (this.notice.length > 0) {
        Text(this.notice).fontSize(this.palette.metaSize).fontColor(this.palette.warning).width('100%')
      }
    }.width('100%').padding({ left: 16, right: 16, top: 12, bottom: 4 })
      .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
      .border({ width: 0.5, color: this.palette.line })
      .shadow({ radius: 12, color: this.palette.shadowSoft, offsetX: 0, offsetY: 3 })
  }

  build() {
    Column({ space: 8 }) {
      if (this.countdown !== null) { this.CountdownCard(this.countdown!) }
      if (this.board.habits.length > 0) { this.HabitsCard() }
      if (this.dueCard() !== null) { this.RecallCardView(this.dueCard()!) }
    }.width('100%')
    .visibility(this.countdown !== null || this.board.habits.length > 0 || this.dueCard() !== null ? Visibility.Visible : Visibility.None)
  }
}
