import { Countdown, CountdownWrite } from '../model/ToolkitModels';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { CampusFlowRequestError } from '../utils/AgentFeedback';
import { COUNTDOWN_CATEGORIES, countdownCaption, countdownCategoryLabel, countdownDraftError, countdownElapsed, countdownFigure, countdownPhrase, heroCountdown, validDay, weekdayLabel } from '../utils/StudyToolkit';
import { AppPageHeader } from '../components/AppPageHeader';
import { AppIcon } from '../components/AppIcon';
import { FeedbackPanel } from '../components/FeedbackPanel';
import { AppSegmented } from '../components/AppSegmented';
import { AppSkeleton } from '../components/AppSkeleton';
import { AppTheme } from '../theme/AppTheme';
import { ThemePalette, themePalette } from '../theme/ThemePalette';

// Countdown days: the nearest date leads as a large light numeral; one header action opens the form.
@Component
export struct CountdownPage {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('connectionChanged') @Prop baseUrl: string;
  @Watch('connectionChanged') @Prop token: string;
  @Watch('activeChanged') @Prop active: boolean = true;
  onBack: () => void = () => {};
  @State private items: Countdown[] = [];
  @State private loading: boolean = false;
  @State private pulling: boolean = false;
  @State private loaded: boolean = false;
  @State private busy: boolean = false;
  @State private errorText: string = '';
  @State private message: string = '';
  @State private formOpen: boolean = false;
  @State private formError: string = '';
  @State private editingId: string = '';
  @State private draftTitle: string = '';
  @State private draftDate: string = '';
  @State private draftCategory: string = 'exam';
  @State private draftNote: string = '';
  @State private draftPinned: boolean = false;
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
    if (this.active && this.pageActive && !this.busy) { this.reload(); }
  }

  private connectionChanged(): void {
    this.requestRevision++;
    this.items = []; this.loaded = false; this.loading = false; this.busy = false;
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
    if (!this.pageActive || !this.active || this.loading || this.busy || this.token.length === 0) { return; }
    const revision = ++this.requestRevision;
    this.loading = true;
    this.errorText = '';
    try {
      const items = await new CampusFlowApi(this.baseUrl, this.token).countdowns();
      if (!this.current(revision)) { return; }
      this.items = items;
      this.loaded = true;
      // An empty list opens the form as the first step instead of adding another button.
      if (items.length === 0 && !this.formOpen) { this.openForm(); }
    } catch (error) {
      if (this.current(revision)) { this.errorText = this.failure(error as Error); }
    } finally {
      if (this.current(revision)) { this.loading = false; }
    }
  }

  private hero(): Countdown | null { return heroCountdown(this.items); }

  private openForm(): void {
    this.formOpen = true; this.formError = ''; this.editingId = '';
    this.draftTitle = ''; this.draftDate = ''; this.draftCategory = 'exam'; this.draftNote = ''; this.draftPinned = false;
  }

  private closeForm(): void {
    this.formOpen = false; this.formError = ''; this.editingId = '';
    this.draftTitle = ''; this.draftDate = ''; this.draftNote = ''; this.draftPinned = false;
  }

  private toggleForm(): void {
    if (this.busy) { return; }
    this.message = '';
    if (this.formOpen) { this.closeForm(); } else { this.openForm(); }
  }

  private startEdit(item: Countdown): void {
    if (this.busy) { return; }
    this.formOpen = true; this.formError = ''; this.message = ''; this.editingId = item.countdown_id;
    this.draftTitle = item.title; this.draftDate = item.target_date; this.draftCategory = item.category;
    this.draftNote = item.note; this.draftPinned = item.pinned; this.confirmDeleteId = '';
  }

  private toggleExpanded(id: string): void {
    this.expandedId = this.expandedId === id ? '' : id;
    this.confirmDeleteId = '';
  }

  private draft(): CountdownWrite {
    return { title: this.draftTitle.trim(), target_date: this.draftDate.trim(), category: this.draftCategory,
      note: this.draftNote.trim(), pinned: this.draftPinned };
  }

  private async submit(): Promise<void> {
    if (!this.pageActive || !this.active || this.busy) { return; }
    const problem = countdownDraftError(this.draftTitle, this.draftDate, this.draftNote);
    if (problem.length > 0) { this.formError = problem; return; }
    const payload = this.draft();
    const editing = this.editingId;
    await this.write(async (api: CampusFlowApi) => {
      const saved = editing.length > 0 ? await api.updateCountdown(editing, payload) : await api.createCountdown(payload);
      if (saved.countdown_id.length === 0 || saved.title !== payload.title || saved.target_date !== payload.target_date) {
        throw new Error('mismatch');
      }
      this.closeForm();
      return editing.length > 0 ? `已更新「${saved.title}」。` : `已添加「${saved.title}」，${countdownPhrase(saved.days_left)}。`;
    }, true);
  }

  private async togglePin(item: Countdown): Promise<void> {
    await this.write(async (api: CampusFlowApi) => {
      const saved = await api.pinCountdown(item.countdown_id, !item.pinned);
      return saved.pinned ? `已置顶「${saved.title}」。` : `已取消置顶「${saved.title}」。`;
    }, false);
  }

  private async remove(item: Countdown): Promise<void> {
    if (this.busy) { return; }
    // Deleting needs a second tap on the same row; nothing leaves the list on the first tap.
    if (this.confirmDeleteId !== item.countdown_id) { this.confirmDeleteId = item.countdown_id; return; }
    await this.write(async (api: CampusFlowApi) => {
      await api.deleteCountdown(item.countdown_id);
      if (this.editingId === item.countdown_id) { this.closeForm(); }
      this.expandedId = '';
      return `已删除「${item.title}」。`;
    }, false);
  }

  private async write(operation: (api: CampusFlowApi) => Promise<string>, fromForm: boolean): Promise<void> {
    if (!this.pageActive || !this.active || this.busy) { return; }
    const revision = ++this.requestRevision;
    this.busy = true; this.loading = false; this.errorText = ''; this.message = ''; this.formError = '';
    let succeeded = false;
    try {
      const result = await operation(new CampusFlowApi(this.baseUrl, this.token));
      if (this.current(revision)) { this.message = result; }
      succeeded = true;
    } catch (error) {
      if (this.current(revision)) {
        const text = (error as Error).message === 'mismatch' ? '服务返回的内容与提交不一致，请刷新核对。' : this.failure(error as Error);
        if (fromForm && this.formOpen) { this.formError = text; } else { this.errorText = text; }
      }
    } finally {
      this.confirmDeleteId = '';
      if (this.pageActive) {
        this.busy = false;
        // The server owns ordering and day counts, so every settled write is followed by a fresh read.
        if (this.active && (succeeded || !this.current(revision))) { this.reload(); }
      }
    }
  }

  private dateLine(item: Countdown): string {
    return `${item.target_date} ${weekdayLabel(item.target_date)} · ${countdownCategoryLabel(item.category)}${item.pinned ? ' · 置顶' : ''}`;
  }

  private pickerDate(value: string): Date {
    const parts = value.split('-'); const date = new Date(0);
    date.setFullYear(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2])); date.setHours(12, 0, 0, 0);
    return date;
  }

  private openDatePicker(): void {
    if (!this.formOpen || this.busy) { return; }
    const today = new Date(Date.now() + 8 * 60 * 60 * 1000).toISOString().slice(0, 10);
    const value = validDay(this.draftDate.trim()) ? this.draftDate.trim() : today;
    try {
      this.getUIContext().showDatePickerDialog({ selected: this.pickerDate(value),
        start: this.pickerDate('2000-01-01'), end: this.pickerDate('2100-12-31'),
        onAccept: (result: DatePickerResult) => {
          if (!this.formOpen || result.year === undefined || result.month === undefined || result.day === undefined) { return; }
          const next = `${result.year.toString().padStart(4, '0')}-${(result.month + 1).toString().padStart(2, '0')}-${result.day.toString().padStart(2, '0')}`;
          if (validDay(next)) { this.draftDate = next; this.formError = ''; }
        } });
    } catch { this.formError = '日期选择器暂不可用，可直接输入 YYYY-MM-DD。'; }
  }

  @Builder
  private Hero(item: Countdown) {
    Column({ space: 6 }) {
      Text(countdownCategoryLabel(item.category)).fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium)
        .fontColor(this.palette.accent).padding({ left: 9, right: 9, top: 3, bottom: 3 })
        .backgroundColor(this.palette.accentSoft).borderRadius(99)
      Text(item.title).fontSize(this.palette.sectionTitle).fontWeight(FontWeight.Medium).fontColor(this.palette.ink)
        .width('100%').wordBreak(WordBreak.BREAK_WORD).margin({ top: 4 })
      Row({ space: 6 }) {
        if (item.days_left !== 0) {
          Text(countdownCaption(item.days_left)).fontSize(this.palette.bodySize).fontColor(this.palette.secondary)
            .margin({ bottom: 12 })
        }
        Text(countdownFigure(item.days_left)).fontSize(item.days_left === 0 ? 48 : 72).fontWeight(FontWeight.Lighter)
          .fontColor(item.days_left < 0 ? this.palette.secondary : this.palette.ink).maxLines(1)
        if (item.days_left !== 0) {
          Text('天').fontSize(this.palette.bodySize).fontColor(this.palette.secondary).margin({ bottom: 12 })
        }
      }.alignItems(VerticalAlign.Bottom)
      Text(`${item.target_date} ${weekdayLabel(item.target_date)}${item.note.length > 0 ? ` · ${item.note}` : ''}`)
        .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
      if (item.days_left > 0 && countdownElapsed(item.created_at, item.target_date, item.days_left) > 0) {
        Row({ space: 10 }) {
          Progress({ value: countdownElapsed(item.created_at, item.target_date, item.days_left) * 100, total: 100,
            type: ProgressType.Linear }).layoutWeight(1).height(4).color(this.palette.accent).backgroundColor(this.palette.field)
          Text(`已走过 ${Math.round(countdownElapsed(item.created_at, item.target_date, item.days_left) * 100)}%`)
            .fontSize(12).fontColor(this.palette.secondary)
        }.width('100%').margin({ top: 8 })
      }
    }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset + 4)
      .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
      .border({ width: 0.5, color: this.palette.line })
      .shadow({ radius: 16, color: this.palette.shadowSoft, offsetX: 0, offsetY: 4 })
      .accessibilityGroup(true).accessibilityText(`${item.title}，${countdownPhrase(item.days_left)}，${item.target_date}`)
  }

  @Builder
  private Field(label: string) {
    Text(label).fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium).fontColor(this.palette.secondary).width('100%')
  }

  @Builder
  private Form() {
    Column({ space: 10 }) {
      Text(this.editingId.length > 0 ? '编辑倒数日' : '新建倒数日').fontSize(this.palette.sectionTitle)
        .fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      this.Field('名称')
      TextInput({ text: this.draftTitle, placeholder: '例如 英语四级' }).maxLength(60)
        .width('100%').constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
        .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText('倒数日名称')
        .onChange((value: string) => { this.draftTitle = value; })
      this.Field('日期')
      Row({ space: 8 }) {
        TextInput({ text: this.draftDate, placeholder: 'YYYY-MM-DD' }).maxLength(10).layoutWeight(1)
          .constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
          .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText('目标日期')
          .onChange((value: string) => { this.draftDate = value; })
        Button({ type: ButtonType.Normal }) {
          AppIcon({ name: 'calendar', iconSize: 19, color: this.palette.accent })
        }.width(44).height(44).backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius)
          .accessibilityText('从日历选择日期').onClick(() => this.openDatePicker())
      }.width('100%')
      this.Field('类型')
      AppSegmented({ options: COUNTDOWN_CATEGORIES, selected: this.draftCategory, label: '类型',
        onSelect: (value: string) => { this.draftCategory = value; } })
      this.Field('备注（选填）')
      TextInput({ text: this.draftNote, placeholder: '地点、范围或提醒' }).maxLength(200)
        .width('100%').constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
        .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText('备注，可留空')
        .onChange((value: string) => { this.draftNote = value; })
      Row({ space: 8 }) {
        Text('置顶显示').fontSize(this.palette.bodySize).fontColor(this.palette.ink).layoutWeight(1)
        Toggle({ type: ToggleType.Switch, isOn: this.draftPinned }).selectedColor(this.palette.accent)
          .accessibilityText('置顶显示').onChange((isOn: boolean) => { this.draftPinned = isOn; })
      }.width('100%').constraintSize({ minHeight: 44 })
      if (this.formError.length > 0) {
        Text(this.formError).fontSize(this.palette.metaSize).fontColor(this.palette.danger).width('100%')
          .wordBreak(WordBreak.BREAK_WORD)
      }
      Button(this.busy ? '正在保存…' : (this.editingId.length > 0 ? '保存修改' : '添加'))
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
  private RowActions(item: Countdown) {
    Row({ space: 8 }) {
      Button(item.pinned ? '取消置顶' : '置顶').layoutWeight(1).constraintSize({ minHeight: 40 })
        .fontSize(this.palette.metaSize).fontColor(this.palette.ink).backgroundColor(this.palette.field)
        .borderRadius(this.palette.controlRadius).enabled(!this.busy).onClick(() => this.togglePin(item))
      Button('编辑').layoutWeight(1).constraintSize({ minHeight: 40 })
        .fontSize(this.palette.metaSize).fontColor(this.palette.ink).backgroundColor(this.palette.field)
        .borderRadius(this.palette.controlRadius).enabled(!this.busy).onClick(() => this.startEdit(item))
      Button(this.confirmDeleteId === item.countdown_id ? '确认删除' : '删除').layoutWeight(1).constraintSize({ minHeight: 40 })
        .fontSize(this.palette.metaSize)
        .fontColor(this.confirmDeleteId === item.countdown_id ? this.palette.onAccent : this.palette.danger)
        .backgroundColor(this.confirmDeleteId === item.countdown_id ? this.palette.danger : this.palette.dangerSoft)
        .borderRadius(this.palette.controlRadius).enabled(!this.busy).onClick(() => this.remove(item))
    }.width('100%').padding({ left: 16, right: 16, bottom: 12 })
  }

  build() {
    Column() {
      AppPageHeader({ title: '倒数日', subtitle: '考试、截止和重要日子还有几天',
        actionLabel: this.formOpen ? '收起' : '新建', actionIcon: this.formOpen ? '' : 'plus', busy: this.busy,
        onBack: () => this.onBack(), onAction: () => this.toggleForm() })
      Refresh({ refreshing: $$this.pulling }) {
        Scroll() {
          Column({ space: 14 }) {
            if (this.formOpen) { this.Form() }
            if (this.loading && !this.loaded) {
              AppSkeleton({ hero: true, rows: 3, label: '正在读取倒数日' })
            }
            if (this.errorText.length > 0) {
              FeedbackPanel({ kind: 'error', title: '倒数日未更新', message: this.errorText, actionLabel: '重新读取',
                busy: this.loading || this.busy, onAction: () => this.reload() })
            } else if (this.message.length > 0) {
              FeedbackPanel({ kind: 'success', title: '已保存', message: this.message, autoHideMs: 2600,
                onHidden: () => { this.message = ''; } })
            }
            if (this.hero() !== null) { this.Hero(this.hero()!) }
            if (this.items.length > 0) {
              Column() {
                ForEach(this.items, (item: Countdown, index: number) => {
                  Column() {
                    Button({ type: ButtonType.Normal }) {
                      Row({ space: 12 }) {
                        Column({ space: 3 }) {
                          Text(item.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
                            .fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
                          Text(this.dateLine(item)).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
                        }.layoutWeight(1).alignItems(HorizontalAlign.Start)
                        Text(countdownPhrase(item.days_left)).fontSize(this.palette.bodySize)
                          .fontColor(item.days_left < 0 ? this.palette.secondary : (item.days_left <= 7 ? this.palette.warning : this.palette.ink))
                      }.width('100%')
                    }.width('100%').constraintSize({ minHeight: 60 }).padding({ left: 16, right: 16, top: 10, bottom: 10 })
                      .backgroundColor(Color.Transparent).borderRadius(0)
                      .accessibilityText(`${item.title}，${countdownPhrase(item.days_left)}，${this.expandedId === item.countdown_id ? '收起操作' : '展开操作'}`)
                      .onClick(() => this.toggleExpanded(item.countdown_id))
                    if (this.expandedId === item.countdown_id) {
                      Column() { this.RowActions(item) }.width('100%')
                        .transition(TransitionEffect.OPACITY.animation({ duration: AppTheme.motion(180) }))
                    }
                    if (index < this.items.length - 1) { Divider().color(this.palette.line).strokeWidth(0.5).margin({ left: 16 }) }
                  }.width('100%').opacity(item.days_left < 0 ? 0.6 : 1)
                }, (item: Countdown) => `${item.countdown_id}-${item.updated_at}-${item.days_left}-${item.pinned}`)
              }.width('100%').backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
                .border({ width: 0.5, color: this.palette.line }).clip(true)
            }
          }.width('100%').padding({ left: this.palette.pageInset, right: this.palette.pageInset, top: 16, bottom: 28 })
        }.width('100%').height('100%').align(Alignment.TopStart).scrollBar(BarState.Off)
      }.layoutWeight(1).width('100%').onRefreshing(() => { this.pullRefresh(); })
    }.width('100%').height('100%').backgroundColor(this.palette.canvas)
  }
}
