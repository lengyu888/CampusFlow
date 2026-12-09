import { RecallCard, RecallDeck, RecallWrite } from '../model/ToolkitModels';
import { TimetableEntry } from '../model/ApiModels';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { CampusFlowRequestError } from '../utils/AgentFeedback';
import { RECALL_GRADES, ToolkitOption, applyRecallReview, dayCountLabel, recallCourseChoices, recallDraftError, recallNextDays, recallSessionProgress, recallStageLabel, recentRecallCourses } from '../utils/StudyToolkit';
import { shanghaiDate, shanghaiTime } from '../utils/DailyAgenda';
import { AppPageHeader } from '../components/AppPageHeader';
import { AppSectionHeader } from '../components/AppSectionHeader';
import { AppIcon } from '../components/AppIcon';
import { AppSkeleton } from '../components/AppSkeleton';
import { FeedbackPanel } from '../components/FeedbackPanel';
import { AppTheme } from '../theme/AppTheme';
import { ThemePalette, themePalette } from '../theme/ThemePalette';

// After-class recall: write one question after a lecture; the card comes back on an expanding
// schedule. Review is a flip card — think first, flip, then say how well you remembered.
@Component
export struct RecallPage {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('connectionChanged') @Prop baseUrl: string;
  @Watch('connectionChanged') @Prop token: string;
  @Watch('activeChanged') @Prop active: boolean = true;
  onBack: () => void = () => {};
  @State private deck: RecallDeck = { today: '', due: [], cards: [], total: 0, due_count: 0, reviewed_today: 0, mastered: 0 };
  @State private loading: boolean = false;
  @State private pulling: boolean = false;
  @State private loaded: boolean = false;
  @State private busy: boolean = false;
  @State private errorText: string = '';
  @State private message: string = '';
  @State private flipped: boolean = false;
  @State private formOpen: boolean = false;
  @State private formError: string = '';
  @State private editingId: string = '';
  @State private draftCourse: string = '';
  @State private draftPrompt: string = '';
  @State private draftAnswer: string = '';
  @State private courseChoices: string[] = [];
  @State private listOpen: boolean = false;
  @State private expandedId: string = '';
  @State private confirmDeleteId: string = '';
  private pageActive: boolean = false;
  private requestRevision: number = 0;
  private timetable: TimetableEntry[] = [];

  aboutToAppear(): void { this.pageActive = true; if (this.active) { this.reload(); } }
  aboutToDisappear(): void { this.pageActive = false; this.requestRevision++; }

  private activeChanged(): void {
    this.requestRevision++;
    this.loading = false;
    this.confirmDeleteId = '';
    if (this.active && this.pageActive && !this.busy) { this.reload(); }
  }

  private connectionChanged(): void {
    this.requestRevision++;
    this.deck = { today: '', due: [], cards: [], total: 0, due_count: 0, reviewed_today: 0, mastered: 0 };
    this.timetable = []; this.courseChoices = [];
    this.loaded = false; this.loading = false; this.busy = false; this.flipped = false;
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

  // keepError: a re-read after a failed write keeps that failure on screen until the user acts.
  private async reload(keepError: boolean = false): Promise<void> {
    if (!this.pageActive || !this.active || this.loading || this.busy || this.token.length === 0) { return; }
    const revision = ++this.requestRevision;
    const api = new CampusFlowApi(this.baseUrl, this.token);
    this.loading = true;
    if (!keepError) { this.errorText = ''; }
    try {
      // The timetable only suggests course names; the deck must load even if it fails.
      const timetable = api.timetable().then((snapshot) => snapshot.entries).catch((): TimetableEntry[] => []);
      const deck = await api.recallDeck();
      const entries = await timetable;
      if (!this.current(revision)) { return; }
      this.deck = deck;
      this.timetable = entries;
      this.refreshCourseChoices();
      this.loaded = true;
      if (deck.total === 0 && !this.formOpen) { this.openForm(); }
    } catch (error) {
      if (this.current(revision)) { this.errorText = this.failure(error as Error); }
    } finally {
      if (this.current(revision)) { this.loading = false; }
    }
  }

  private refreshCourseChoices(): void {
    const now = Date.now();
    this.courseChoices = recallCourseChoices(this.timetable, shanghaiDate(now), shanghaiTime(now), recentRecallCourses(this.deck.cards));
  }

  private currentCard(): RecallCard | null { return this.deck.due.length > 0 ? this.deck.due[0] : null; }

  private flip(): void {
    if (this.currentCard() !== null && !this.busy) { this.flipped = !this.flipped; }
  }

  private async grade(value: string): Promise<void> {
    const card = this.currentCard();
    if (!this.pageActive || !this.active || this.busy || card === null || !this.flipped) { return; }
    const revision = ++this.requestRevision;
    this.busy = true; this.errorText = ''; this.message = '';
    let refresh = false;
    try {
      const updated = await new CampusFlowApi(this.baseUrl, this.token).reviewRecallCard(card.card_id, value);
      if (!this.current(revision)) { refresh = true; return; }
      if (updated.card_id !== card.card_id || updated.due_in_days <= 0) {
        this.errorText = '服务返回的复习结果与操作不一致，请刷新核对。';
        refresh = true;
        return;
      }
      this.deck = applyRecallReview(this.deck, updated);
      this.flipped = false;
    } catch (error) {
      refresh = true;
      if (this.current(revision)) { this.errorText = this.failure(error as Error); }
    } finally {
      if (this.pageActive) {
        this.busy = false;
        if (this.active && refresh) { this.reload(true); }
      }
    }
  }

  private openForm(): void {
    this.formOpen = true; this.formError = ''; this.editingId = '';
    this.draftCourse = this.courseChoices.length > 0 ? this.courseChoices[0] : '';
    this.draftPrompt = ''; this.draftAnswer = '';
  }

  private closeForm(): void {
    this.formOpen = false; this.formError = ''; this.editingId = '';
    this.draftCourse = ''; this.draftPrompt = ''; this.draftAnswer = '';
  }

  private toggleForm(): void {
    if (this.busy) { return; }
    this.message = '';
    if (this.formOpen) { this.closeForm(); } else { this.refreshCourseChoices(); this.openForm(); }
  }

  private startEdit(card: RecallCard): void {
    if (this.busy) { return; }
    this.formOpen = true; this.formError = ''; this.message = ''; this.editingId = card.card_id; this.confirmDeleteId = '';
    this.draftCourse = card.course; this.draftPrompt = card.prompt; this.draftAnswer = card.answer;
  }

  private toggleExpanded(id: string): void {
    this.expandedId = this.expandedId === id ? '' : id;
    this.confirmDeleteId = '';
  }

  private async submit(): Promise<void> {
    if (!this.pageActive || !this.active || this.busy) { return; }
    const problem = recallDraftError(this.draftPrompt, this.draftAnswer, this.draftCourse);
    if (problem.length > 0) { this.formError = problem; return; }
    const payload: RecallWrite = { course: this.draftCourse.trim(), prompt: this.draftPrompt.trim(), answer: this.draftAnswer.trim() };
    const editing = this.editingId;
    const revision = ++this.requestRevision;
    this.busy = true; this.loading = false; this.formError = ''; this.errorText = ''; this.message = '';
    let saved = false;
    try {
      const api = new CampusFlowApi(this.baseUrl, this.token);
      const card = editing.length > 0 ? await api.updateRecallCard(editing, payload) : await api.createRecallCard(payload);
      saved = true;
      if (!this.current(revision)) { return; }
      this.closeForm();
      this.message = editing.length > 0 ? '已更新这张卡。' : `已记下，${dayCountLabel(card.due_in_days)}回来考你。`;
    } catch (error) {
      if (this.current(revision)) { this.formError = this.failure(error as Error); }
    } finally {
      if (this.pageActive) {
        this.busy = false;
        if (this.active && (saved || !this.current(revision))) { this.reload(); }
      }
    }
  }

  private async remove(card: RecallCard): Promise<void> {
    if (!this.pageActive || !this.active || this.busy) { return; }
    if (this.confirmDeleteId !== card.card_id) { this.confirmDeleteId = card.card_id; return; }
    const revision = ++this.requestRevision;
    this.busy = true; this.errorText = ''; this.message = '';
    let removed = false;
    try {
      await new CampusFlowApi(this.baseUrl, this.token).deleteRecallCard(card.card_id);
      removed = true;
      if (!this.current(revision)) { return; }
      if (this.editingId === card.card_id) { this.closeForm(); }
      this.expandedId = '';
      this.flipped = false;
      this.message = '已删除这张卡。';
    } catch (error) {
      if (this.current(revision)) { this.errorText = this.failure(error as Error); }
    } finally {
      this.confirmDeleteId = '';
      if (this.pageActive) {
        this.busy = false;
        if (this.active && (removed || !this.current(revision))) { this.reload(); }
      }
    }
  }

  private nextDueLabel(): string {
    const upcoming = this.deck.cards.find((card: RecallCard) => card.due_in_days > 0);
    return upcoming !== undefined ? `下一张${dayCountLabel(upcoming.due_in_days)}到期` : '记下新问题后，明天开始复习';
  }

  private gradeTone(value: string): string {
    if (value === 'again') { return this.palette.danger; }
    if (value === 'hard') { return this.palette.warning; }
    if (value === 'good') { return this.palette.accent; }
    return this.palette.success;
  }

  private gradeSoft(value: string): string {
    if (value === 'again') { return this.palette.dangerSoft; }
    if (value === 'hard') { return this.palette.warningSoft; }
    if (value === 'good') { return this.palette.accentSoft; }
    return this.palette.successSoft;
  }

  @Builder
  private Stat(label: string, value: string) {
    Column({ space: 2 }) {
      Text(value).fontSize(34).fontWeight(FontWeight.Lighter).fontColor(this.palette.ink).maxLines(1)
      Text(label).fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
    }.layoutWeight(1).alignItems(HorizontalAlign.Start)
  }

  @Builder
  private Front(card: RecallCard) {
    Column({ space: 12 }) {
      Row({ space: 8 }) {
        if (card.course.length > 0) {
          Text(card.course).fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium).fontColor(this.palette.courseInk)
            .padding({ left: 9, right: 9, top: 3, bottom: 3 }).backgroundColor(this.palette.courseSoft).borderRadius(99)
            .maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis }).constraintSize({ maxWidth: 180 })
        }
        Blank()
        Text(recallStageLabel(card)).fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
      }.width('100%')
      Text(card.prompt).fontSize(22).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).lineHeight(32)
        .width('100%').wordBreak(WordBreak.BREAK_WORD).layoutWeight(1)
      Row({ space: 6 }) {
        AppIcon({ name: 'history', iconSize: 14, color: this.palette.secondary })
        Text('先在心里答一遍，再点按翻面').fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
      }
    }.width('100%').height('100%').alignItems(HorizontalAlign.Start)
    .transition(TransitionEffect.rotate({ y: 1, angle: -90 }).combine(TransitionEffect.OPACITY)
      .animation({ duration: AppTheme.motion(220), curve: Curve.FastOutSlowIn }))
  }

  @Builder
  private Back(card: RecallCard) {
    Column({ space: 10 }) {
      Text(card.prompt).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
        .maxLines(2).textOverflow({ overflow: TextOverflow.Ellipsis })
      Divider().color(this.palette.line)
      Text(card.answer.length > 0 ? card.answer : '这张卡没有写答案，对照笔记或课件核对一下。')
        .fontSize(card.answer.length > 0 ? 20 : this.palette.bodySize)
        .fontColor(card.answer.length > 0 ? this.palette.ink : this.palette.secondary).lineHeight(30)
        .width('100%').wordBreak(WordBreak.BREAK_WORD).layoutWeight(1)
      Text('你记得怎么样？').fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
    }.width('100%').height('100%').alignItems(HorizontalAlign.Start)
    .transition(TransitionEffect.rotate({ y: 1, angle: 90 }).combine(TransitionEffect.OPACITY)
      .animation({ duration: AppTheme.motion(220), curve: Curve.FastOutSlowIn }))
  }

  @Builder
  private Review() {
    Column({ space: 12 }) {
      Row() {
        Text('今日复习').fontSize(this.palette.sectionTitle).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).layoutWeight(1)
        Text(`${this.deck.reviewed_today}/${this.deck.reviewed_today + this.deck.due_count}`)
          .fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium).fontColor(this.palette.secondary)
      }.width('100%')
      Progress({ value: recallSessionProgress(this.deck) * 100, total: 100, type: ProgressType.Linear })
        .width('100%').height(4).color(this.palette.accent).backgroundColor(this.palette.field)
      if (this.currentCard() !== null) {
        Stack() {
          if (!this.flipped) { this.Front(this.currentCard()!) } else { this.Back(this.currentCard()!) }
        }.width('100%').height(236).padding(20).backgroundColor(this.palette.surface).borderRadius(24)
          .border({ width: 0.5, color: this.palette.line })
          .shadow({ radius: 20, color: this.palette.shadowRaised, offsetX: 0, offsetY: 6 })
          .clickEffect({ level: ClickEffectLevel.LIGHT, scale: 0.98 })
          .accessibilityText(this.flipped ? `答案：${this.currentCard()!.answer || '未填写'}` : `问题：${this.currentCard()!.prompt}，点按查看答案`)
          .onClick(() => this.flip())
        if (!this.flipped) {
          Button('显示答案').width('100%').constraintSize({ minHeight: 48 }).fontSize(this.palette.bodySize)
            .fontWeight(FontWeight.Medium).fontColor(this.palette.ink).backgroundColor(this.palette.field)
            .borderRadius(this.palette.controlRadius).enabled(!this.busy).onClick(() => this.flip())
        } else {
          Row({ space: 8 }) {
            ForEach(RECALL_GRADES, (option: ToolkitOption) => {
              Button({ type: ButtonType.Normal }) {
                Column({ space: 2 }) {
                  Text(option.label).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.gradeTone(option.value))
                  Text(dayCountLabel(recallNextDays(this.currentCard()!.stage, option.value)))
                    .fontSize(12).fontColor(this.palette.secondary)
                }
              }.layoutWeight(1).constraintSize({ minHeight: 56 }).backgroundColor(this.gradeSoft(option.value))
                .borderRadius(this.palette.controlRadius).enabled(!this.busy)
                .clickEffect({ level: ClickEffectLevel.LIGHT, scale: 0.94 })
                .accessibilityText(`${option.label}，${dayCountLabel(recallNextDays(this.currentCard()!.stage, option.value))}再复习`)
                .onClick(() => this.grade(option.value))
            }, (option: ToolkitOption) => option.value)
          }.width('100%')
          .transition(TransitionEffect.OPACITY.combine(TransitionEffect.translate({ y: 8 }))
            .animation({ duration: AppTheme.motion(200), curve: Curve.FastOutSlowIn }))
        }
      } else {
        Column({ space: 8 }) {
          Row() {
            AppIcon({ name: 'check', iconSize: 26, color: this.palette.success })
          }.width(56).height(56).justifyContent(FlexAlign.Center).backgroundColor(this.palette.successSoft).borderRadius(28)
          Text(`今天的 ${this.deck.reviewed_today} 张都复习完了`).fontSize(this.palette.sectionTitle).fontWeight(FontWeight.Medium)
            .fontColor(this.palette.ink)
          Text(this.nextDueLabel()).fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
        }.width('100%').padding(24).backgroundColor(this.palette.surface).borderRadius(24)
          .border({ width: 0.5, color: this.palette.line })
          .transition(TransitionEffect.scale({ x: 0.92, y: 0.92 }).combine(TransitionEffect.OPACITY)
            .animation({ duration: AppTheme.motion(260), curve: Curve.FastOutSlowIn }))
      }
    }.width('100%')
  }

  @Builder
  private Form() {
    Column({ space: 10 }) {
      Text(this.editingId.length > 0 ? '编辑回忆卡' : '记一张回忆卡').fontSize(this.palette.sectionTitle)
        .fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      if (this.courseChoices.length > 0) {
        Scroll() {
          Row({ space: 6 }) {
            ForEach(this.courseChoices, (name: string) => {
              Button(name).constraintSize({ minHeight: 34 }).padding({ left: 12, right: 12 }).fontSize(this.palette.metaSize)
                .fontColor(this.draftCourse === name ? this.palette.onAccent : this.palette.ink)
                .backgroundColor(this.draftCourse === name ? this.palette.accent : this.palette.field).borderRadius(17)
                .clickEffect({ level: ClickEffectLevel.LIGHT, scale: 0.94 })
                .accessibilityText(`课程 ${name}${this.draftCourse === name ? '，已选中' : ''}`)
                .onClick(() => { this.draftCourse = this.draftCourse === name ? '' : name; })
            }, (name: string) => name)
          }
        }.scrollable(ScrollDirection.Horizontal).scrollBar(BarState.Off).width('100%').align(Alignment.Start)
      }
      TextInput({ text: this.draftCourse, placeholder: '课程（选填）' }).maxLength(40)
        .width('100%').constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
        .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText('课程，可留空')
        .onChange((value: string) => { this.draftCourse = value; })
      TextArea({ text: this.draftPrompt, placeholder: '这节课最该记住的一个问题' }).maxLength(200)
        .width('100%').constraintSize({ minHeight: 72, maxHeight: 140 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
        .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText('问题')
        .onChange((value: string) => { this.draftPrompt = value; })
      TextArea({ text: this.draftAnswer, placeholder: '答案或要点（选填，翻面时显示）' }).maxLength(500)
        .width('100%').constraintSize({ minHeight: 72, maxHeight: 160 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
        .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText('答案，可留空')
        .onChange((value: string) => { this.draftAnswer = value; })
      if (this.formError.length > 0) {
        Text(this.formError).fontSize(this.palette.metaSize).fontColor(this.palette.danger).width('100%')
          .wordBreak(WordBreak.BREAK_WORD)
      }
      Button(this.busy ? '正在保存…' : (this.editingId.length > 0 ? '保存修改' : '记下'))
        .width('100%').constraintSize({ minHeight: 48 }).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
        .fontColor(this.palette.onAccent).backgroundColor(this.palette.accent).borderRadius(this.palette.controlRadius)
        .enabled(!this.busy).onClick(() => this.submit())
    }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset)
      .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
      .border({ width: 0.5, color: this.palette.line })
      .shadow({ radius: 16, color: this.palette.shadowSoft, offsetX: 0, offsetY: 4 })
      .transition(TransitionEffect.OPACITY.combine(TransitionEffect.translate({ y: -10 }))
        .animation({ duration: AppTheme.motion(220), curve: Curve.FastOutSlowIn }))
  }

  @Builder
  private CardList() {
    Column({ space: 8 }) {
      AppSectionHeader({ title: `全部卡片 ${this.deck.total}`, actionLabel: this.listOpen ? '收起' : '展开',
        onAction: () => { this.listOpen = !this.listOpen; this.expandedId = ''; this.confirmDeleteId = ''; } })
      if (this.listOpen) {
        Column() {
          ForEach(this.deck.cards, (card: RecallCard, index: number) => {
            Column() {
              Button({ type: ButtonType.Normal }) {
                Row({ space: 12 }) {
                  Column({ space: 3 }) {
                    Text(card.prompt).fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%')
                      .maxLines(2).textOverflow({ overflow: TextOverflow.Ellipsis })
                    Text(`${card.course.length > 0 ? card.course + ' · ' : ''}${recallStageLabel(card)}`)
                      .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
                  }.layoutWeight(1).alignItems(HorizontalAlign.Start)
                  Text(dayCountLabel(card.due_in_days)).fontSize(this.palette.metaSize)
                    .fontColor(card.due_in_days <= 0 ? this.palette.accent : this.palette.secondary)
                }.width('100%')
              }.width('100%').constraintSize({ minHeight: 60 }).padding({ left: 16, right: 16, top: 10, bottom: 10 })
                .backgroundColor(Color.Transparent).borderRadius(0)
                .accessibilityText(`${card.prompt}，${dayCountLabel(card.due_in_days)}复习，${this.expandedId === card.card_id ? '收起操作' : '展开操作'}`)
                .onClick(() => this.toggleExpanded(card.card_id))
              if (this.expandedId === card.card_id) {
                Row({ space: 8 }) {
                  Button('编辑').layoutWeight(1).constraintSize({ minHeight: 40 }).fontSize(this.palette.metaSize)
                    .fontColor(this.palette.ink).backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
                    .enabled(!this.busy).onClick(() => this.startEdit(card))
                  Button(this.confirmDeleteId === card.card_id ? '确认删除' : '删除').layoutWeight(1).constraintSize({ minHeight: 40 })
                    .fontSize(this.palette.metaSize)
                    .fontColor(this.confirmDeleteId === card.card_id ? this.palette.onAccent : this.palette.danger)
                    .backgroundColor(this.confirmDeleteId === card.card_id ? this.palette.danger : this.palette.dangerSoft)
                    .borderRadius(this.palette.controlRadius).enabled(!this.busy).onClick(() => this.remove(card))
                }.width('100%').padding({ left: 16, right: 16, bottom: 12 })
                .transition(TransitionEffect.OPACITY.animation({ duration: AppTheme.motion(180) }))
              }
              if (index < this.deck.cards.length - 1) { Divider().color(this.palette.line).strokeWidth(0.5).margin({ left: 16 }) }
            }.width('100%')
          }, (card: RecallCard) => `${card.card_id}-${card.stage}-${card.due_on}-${card.prompt}-${card.answer}-${card.course}`)
        }.width('100%').backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
          .border({ width: 0.5, color: this.palette.line }).clip(true)
      }
    }.width('100%')
  }

  build() {
    Column() {
      AppPageHeader({ title: '回忆卡', subtitle: '下课记一问，按遗忘曲线回来考你',
        actionLabel: this.formOpen ? '收起' : '记一张', actionIcon: this.formOpen ? '' : 'plus', busy: this.busy && this.formOpen,
        onBack: () => this.onBack(), onAction: () => this.toggleForm() })
      Refresh({ refreshing: $$this.pulling }) {
        Scroll() {
          Column({ space: 16 }) {
            if (this.formOpen) { this.Form() }
            if (this.loading && !this.loaded) {
              AppSkeleton({ hero: true, rows: 2, label: '正在读取回忆卡' })
            }
            if (this.errorText.length > 0) {
              FeedbackPanel({ kind: 'error', title: '回忆卡未更新', message: this.errorText, actionLabel: '重新读取',
                busy: this.loading || this.busy, onAction: () => this.reload() })
            } else if (this.message.length > 0) {
              FeedbackPanel({ kind: 'success', title: '已完成', message: this.message, autoHideMs: 2600,
                onHidden: () => { this.message = ''; } })
            }
            if (this.loaded && (this.deck.due_count > 0 || this.deck.reviewed_today > 0)) { this.Review() }
            if (this.loaded && this.deck.total > 0) {
              Row({ space: 8 }) {
                this.Stat('全部', `${this.deck.total}`)
                this.Stat('待复习', `${this.deck.due_count}`)
                this.Stat('已掌握', `${this.deck.mastered}`)
              }.width('100%').padding(this.palette.cardInset + 2).backgroundColor(this.palette.surface)
                .borderRadius(this.palette.cardRadius).border({ width: 0.5, color: this.palette.line })
              if (this.deck.due_count === 0 && this.deck.reviewed_today === 0) {
                Text(this.nextDueLabel()).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
              }
              this.CardList()
            }
            Text('间隔依次为 1、2、4、7、15、30、60 天：记得就往后推，忘了明天再来。').fontSize(this.palette.metaSize)
              .fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
          }.width('100%').padding({ left: this.palette.pageInset, right: this.palette.pageInset, top: 16, bottom: 28 })
        }.width('100%').height('100%').align(Alignment.TopStart).scrollBar(BarState.Off)
      }.layoutWeight(1).width('100%').onRefreshing(() => { this.pullRefresh(); })
    }.width('100%').height('100%').backgroundColor(this.palette.canvas)
  }
}
