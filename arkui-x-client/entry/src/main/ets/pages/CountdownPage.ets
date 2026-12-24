import { AppActionRow } from '../components/AppActionRow';
import { AppIcon } from '../components/AppIcon';
import { AppPageHeader } from '../components/AppPageHeader';
import { AppSectionHeader } from '../components/AppSectionHeader';
import { FeedbackPanel } from '../components/FeedbackPanel';
import { Countdown, CountdownCategory, CountdownWrite } from '../model/CountdownModels';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { ThemePalette, themePalette } from '../theme/ThemePalette';
import { CampusFlowRequestError } from '../utils/AgentFeedback';
import { COUNTDOWN_CATEGORIES, CountdownCategoryOption, countdownCategoryLabel, countdownDayLabel,
  countdownDraftError, normalizeCountdownDraft } from '../utils/CountdownPresentation';
import { shanghaiDate, validDate } from '../utils/DailyAgenda';

const PICKER_FIRST_DAY: string = '1900-01-31';
const PICKER_LAST_DAY: string = '2100-12-31';

@Component
export struct CountdownPage {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('connectionChanged') @Prop baseUrl: string;
  @Watch('connectionChanged') @Prop token: string;
  @Watch('activeChanged') @Prop active: boolean = true;
  onBack: () => void = () => {};

  @State private items: Countdown[] = [];
  @State private examMessage: string = '';
  @State private canRefreshExams: boolean = false;
  @State private examsOnly: boolean = false;
  @State private loading: boolean = false;
  @State private busy: boolean = false;
  @State private loaded: boolean = false;
  @State private loadError: string = '';
  @State private writeError: string = '';
  @State private notice: string = '';
  @State private expandedId: string = '';
  @State private confirmDeleteId: string = '';
  @State private formOpen: boolean = false;
  @State private formPaused: boolean = false;
  @State private verifySave: boolean = false;
  @State private formError: string = '';
  @State private editingId: string = '';
  @State private titleInput: string = '';
  @State private dateInput: string = '';
  @State private categoryInput: CountdownCategory = 'event';
  @State private noteInput: string = '';
  @State private pinnedInput: boolean = false;

  private mounted: boolean = false;
  private ownerRevision: number = 0;
  private pickerRevision: number = 0;
  private scroller: Scroller = new Scroller();

  aboutToAppear(): void {
    this.mounted = true;
    this.activeChanged();
  }

  aboutToDisappear(): void {
    this.mounted = false;
    this.connectionChanged();
  }

  private activeChanged(): void {
    this.pickerRevision++;
    this.confirmDeleteId = '';
    if (this.active) { this.reload(); }
  }

  private connectionChanged(): void {
    this.ownerRevision++;
    this.items = [];
    this.examMessage = '';
    this.canRefreshExams = false;
    this.examsOnly = false;
    this.loading = false;
    this.busy = false;
    this.loaded = false;
    this.loadError = '';
    this.writeError = '';
    this.notice = '';
    this.expandedId = '';
    this.confirmDeleteId = '';
    this.closeForm();
    if (this.active) { this.reload(); }
  }

  private connected(): boolean {
    return this.baseUrl.length > 0 && this.token.length > 0;
  }

  private ready(): boolean {
    return this.mounted && this.active && this.connected() && !this.loading && !this.busy;
  }

  private current(revision: number): boolean {
    return this.mounted && revision === this.ownerRevision;
  }

  private failure(error: Error, reading: boolean): string {
    if (error instanceof CampusFlowRequestError) {
      if (error.statusCode === 401 || error.statusCode === 403) { return '请重新登录后再试。'; }
      if (reading && error.statusCode === 404) { return '当前服务版本未提供倒数日，请更新后端后重试。'; }
      if (error.statusCode === 409) { return '最多保存 100 个倒数日。'; }
      if (!reading && this.uncertainWrite(error)) {
        return '未能确认操作结果，请先核对列表。';
      }
      return error.message;
    }
    return '暂时无法连接服务，请稍后重试。';
  }

  private uncertainWrite(error: Error): boolean {
    return !(error instanceof CampusFlowRequestError) || error.statusCode === 0 || error.statusCode === 408 ||
      error.statusCode >= 500 || error.code === 'INVALID_RESPONSE';
  }

  private async reload(syncExams: boolean = false): Promise<void> {
    if (!this.ready()) { return; }
    const revision = this.ownerRevision;
    this.loading = true;
    this.loadError = '';
    try {
      const overview = await new CampusFlowApi(this.baseUrl, this.token).countdownOverview(syncExams);
      if (!this.current(revision)) { return; }
      this.items = overview.items;
      this.examMessage = overview.exam_message;
      this.canRefreshExams = overview.can_refresh_exams;
      this.loaded = true;
    } catch (error) {
      if (this.current(revision)) { this.loadError = this.failure(error as Error, true); }
    } finally {
      if (this.current(revision)) { this.loading = false; }
    }
  }

  private openForm(item?: Countdown): void {
    if (!this.ready()) { return; }
    this.pickerRevision++;
    this.editingId = item?.countdown_id ?? '';
    this.titleInput = item?.title ?? '';
    this.dateInput = item?.target_date ?? '';
    this.categoryInput = item?.category ?? 'event';
    this.noteInput = item?.note ?? '';
    this.pinnedInput = item?.pinned ?? false;
    this.formError = '';
    this.verifySave = false;
    this.writeError = '';
    this.notice = '';
    this.confirmDeleteId = '';
    this.formOpen = true;
    this.scroller.scrollEdge(Edge.Top);
  }

  private closeForm(): void {
    this.pickerRevision++;
    this.formOpen = false;
    this.formPaused = false;
    this.verifySave = false;
    this.formError = '';
    this.editingId = '';
    this.titleInput = '';
    this.dateInput = '';
    this.categoryInput = 'event';
    this.noteInput = '';
    this.pinnedInput = false;
  }

  private checkList(): void {
    this.pickerRevision++;
    this.formPaused = true;
    this.formOpen = false;
    this.scroller.scrollEdge(Edge.Top);
    this.reload();
  }

  private listAction(): void {
    if (!this.ready()) { return; }
    if (!this.formPaused) { this.openForm(); return; }
    this.formPaused = false;
    this.formOpen = true;
    this.scroller.scrollEdge(Edge.Top);
  }

  private formTitle(): string {
    return this.editingId.length > 0 ? '编辑倒数日' : '新增倒数日';
  }

  private pickerDate(value: string): Date {
    const date = new Date(0);
    date.setFullYear(Number(value.substring(0, 4)), Number(value.substring(5, 7)) - 1, Number(value.substring(8, 10)));
    date.setHours(12, 0, 0, 0);
    return date;
  }

  private openDatePicker(): void {
    if (!this.ready() || !this.formOpen) { return; }
    const input = this.dateInput.trim();
    const selected = validDate(input) ? input : shanghaiDate(Date.now());
    if (selected < PICKER_FIRST_DAY || selected > PICKER_LAST_DAY) {
      this.formError = '请手动输入超出日历范围的日期。';
      return;
    }
    const revision = ++this.pickerRevision;
    try {
      this.getUIContext().showDatePickerDialog({
        selected: this.pickerDate(selected), start: this.pickerDate(PICKER_FIRST_DAY), end: this.pickerDate(PICKER_LAST_DAY),
        onAccept: (result: DatePickerResult) => {
          if (revision !== this.pickerRevision || !this.formOpen || !this.ready()) { return; }
          if (result.year === undefined || result.month === undefined || result.day === undefined ||
            !Number.isInteger(result.year) || !Number.isInteger(result.month) || !Number.isInteger(result.day) ||
            result.month < 0 || result.month > 11) {
            this.formError = '请手动输入完整日期。';
            return;
          }
          const year = result.year.toString().padStart(4, '0');
          const month = (result.month + 1).toString().padStart(2, '0');
          const day = `${year}-${month}-${result.day.toString().padStart(2, '0')}`;
          if (validDate(day)) { this.dateInput = day; this.formError = ''; }
        }
      });
    } catch {
      this.formError = '日期选择器暂不可用，可直接输入完整日期。';
    }
  }

  private putItem(item: Countdown): void {
    const exists = this.items.some((entry: Countdown) => entry.countdown_id === item.countdown_id);
    this.items = exists ? this.items.map((entry: Countdown) => entry.countdown_id === item.countdown_id ? item : entry) :
      [item, ...this.items];
  }

  private async save(): Promise<void> {
    if (!this.ready() || !this.formOpen) { return; }
    const payload = normalizeCountdownDraft({ title: this.titleInput, target_date: this.dateInput,
      category: this.categoryInput, note: this.noteInput, pinned: this.pinnedInput });
    const problem = countdownDraftError(payload);
    if (problem.length > 0) { this.formError = problem; return; }
    const id = this.editingId;
    await this.persist<Countdown>((api: CampusFlowApi) => id.length > 0 ? api.updateCountdown(id, payload) : api.createCountdown(payload),
      (item: Countdown) => {
        this.putItem(item);
        this.examsOnly = false;
        this.closeForm();
        this.expandedId = '';
        this.notice = id.length > 0 ? '倒数日已更新。' : '倒数日已添加。';
      }, true);
  }

  private async changePin(item: Countdown): Promise<void> {
    await this.persist<Countdown>((api: CampusFlowApi) => api.pinCountdown(item.countdown_id, !item.pinned),
      (saved: Countdown) => { this.putItem(saved); this.notice = saved.pinned ? '已置顶。' : '已取消置顶。'; }, false);
  }

  private async remove(item: Countdown): Promise<void> {
    if (this.confirmDeleteId !== item.countdown_id) { return; }
    await this.persist<void>((api: CampusFlowApi) => api.deleteCountdown(item.countdown_id), () => {
      this.items = this.items.filter((entry: Countdown) => entry.countdown_id !== item.countdown_id);
      this.expandedId = '';
      this.notice = '倒数日已删除。';
    }, false);
  }

  private async persist<T>(request: (api: CampusFlowApi) => Promise<T>, apply: (result: T) => void,
    fromForm: boolean): Promise<void> {
    if (!this.ready()) { return; }
    const revision = this.ownerRevision;
    this.busy = true;
    this.notice = '';
    this.writeError = '';
    this.formError = '';
    this.verifySave = false;
    let succeeded = false;
    try {
      const result = await request(new CampusFlowApi(this.baseUrl, this.token));
      if (!this.current(revision)) { return; }
      apply(result);
      succeeded = true;
    } catch (error) {
      if (!this.current(revision)) { return; }
      const message = this.failure(error as Error, false);
      if (fromForm) {
        this.formError = message;
        this.verifySave = this.uncertainWrite(error as Error);
      } else { this.writeError = message; }
    } finally {
      if (this.current(revision)) {
        this.busy = false;
        this.confirmDeleteId = '';
        if (succeeded) { this.reload(); }
      }
    }
  }

  private toggleDetails(item: Countdown): void {
    this.expandedId = this.expandedId === item.countdown_id ? '' : item.countdown_id;
    this.confirmDeleteId = '';
    this.writeError = '';
  }

  private dateLine(item: Countdown): string {
    return `${item.target_date} · ${countdownCategoryLabel(item.category)}${item.pinned ? ' · 置顶' : ''}`;
  }

  @Builder
  private Field(label: string) {
    Text(label).fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium).fontColor(this.palette.secondary).width('100%')
  }

  @Builder
  private Form() {
    Column({ space: 10 }) {
      this.Field('名称')
      TextInput({ text: this.titleInput, placeholder: '例如 英语四级' }).id('countdown-title')
        .width('100%').constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
        .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText('倒数日名称')
        .enabled(!this.busy).onChange((value: string) => { this.titleInput = value; })
      this.Field('日期')
      Row({ space: 8 }) {
        TextInput({ text: this.dateInput, placeholder: 'YYYY-MM-DD' }).id('countdown-date').maxLength(10).layoutWeight(1)
          .constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
          .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText('目标日期')
          .enabled(!this.busy).onChange((value: string) => { this.dateInput = value; })
        Button({ type: ButtonType.Normal }) {
          AppIcon({ name: 'calendar', iconSize: 20, color: this.palette.accent })
        }.id('countdown-picker').width(44).height(44).padding(0).backgroundColor(this.palette.accentSoft)
          .borderRadius(this.palette.controlRadius).accessibilityText('从日历选择日期').enabled(!this.busy)
          .onClick(() => this.openDatePicker())
      }.width('100%')
      this.Field('分类')
      Row({ space: 6 }) {
        ForEach(COUNTDOWN_CATEGORIES, (option: CountdownCategoryOption) => {
          Button(option.label).layoutWeight(1).constraintSize({ minHeight: 44 }).padding({ left: 4, right: 4 })
            .fontSize(this.palette.metaSize).fontColor(this.categoryInput === option.value ? this.palette.onAccent : this.palette.secondary)
            .backgroundColor(this.categoryInput === option.value ? this.palette.accent : this.palette.field)
            .borderRadius(this.palette.controlRadius).enabled(!this.busy)
            .accessibilityText(this.categoryInput === option.value ? `${option.label}，已选` : option.label)
            .onClick(() => { this.categoryInput = option.value; })
        }, (option: CountdownCategoryOption) => option.value)
      }.width('100%')
      this.Field('备注（选填）')
      TextArea({ text: this.noteInput }).id('countdown-note').width('100%').constraintSize({ minHeight: 66 })
        .fontSize(this.palette.bodySize).fontColor(this.palette.ink).backgroundColor(this.palette.field)
        .borderRadius(this.palette.controlRadius).accessibilityText('倒数日备注').enabled(!this.busy)
        .onChange((value: string) => { this.noteInput = value; })
      Row({ space: 8 }) {
        Text('置顶显示').layoutWeight(1).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
        Toggle({ type: ToggleType.Switch, isOn: this.pinnedInput }).selectedColor(this.palette.accent)
          .accessibilityText('置顶显示').enabled(!this.busy).onChange((value: boolean) => { this.pinnedInput = value; })
      }.width('100%').constraintSize({ minHeight: 44 })
      if (this.formError.length > 0) {
        Text(this.formError).width('100%').fontSize(this.palette.bodySize).fontColor(this.palette.danger)
          .wordBreak(WordBreak.BREAK_WORD)
      }
      if (this.verifySave) {
        Button('查看列表，保留输入').width('100%').constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
          .fontColor(this.palette.accent).backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius)
          .enabled(this.ready()).onClick(() => this.checkList())
      }
      Button(this.busy ? '正在保存…' : (this.editingId.length > 0 ? '保存修改' : '添加倒数日')).id('countdown-save')
        .width('100%').constraintSize({ minHeight: 48 }).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
        .fontColor(this.palette.onAccent).backgroundColor(this.palette.accent).borderRadius(this.palette.controlRadius)
        .enabled(this.ready()).onClick(() => this.save())
    }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset)
      .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
  }

  @Builder
  private Details(item: Countdown) {
    Column({ space: 10 }) {
      if (item.note.length > 0) {
        Text(item.note).fontSize(this.palette.bodySize).fontColor(this.palette.secondary).width('100%')
          .wordBreak(WordBreak.BREAK_WORD)
      }
      if (this.confirmDeleteId === item.countdown_id) {
        Text(`删除「${item.title}」？`).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
          .width('100%').wordBreak(WordBreak.BREAK_WORD)
        Row({ space: 8 }) {
          Button('取消').layoutWeight(1).constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
            .fontColor(this.palette.accent).backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius)
            .enabled(!this.busy).onClick(() => { this.confirmDeleteId = ''; })
          Button('确认删除').layoutWeight(1).constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
            .fontColor(this.palette.onAccent).backgroundColor(this.palette.danger).borderRadius(this.palette.controlRadius)
            .enabled(this.ready()).onClick(() => this.remove(item))
        }.width('100%')
      } else {
        Row({ space: 8 }) {
          Button('编辑').layoutWeight(1).constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
            .fontColor(this.palette.accent).backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius)
            .enabled(this.ready() && !this.formPaused).onClick(() => this.openForm(item))
          Button(item.pinned ? '取消置顶' : '置顶').layoutWeight(1).constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
            .fontColor(this.palette.accent).backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius)
            .enabled(this.ready()).onClick(() => this.changePin(item))
          Button('删除').layoutWeight(1).constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
            .fontColor(this.palette.danger).backgroundColor(this.palette.dangerSoft).borderRadius(this.palette.controlRadius)
            .enabled(this.ready()).onClick(() => { this.confirmDeleteId = item.countdown_id; })
        }.width('100%')
      }
    }.width('100%').padding({ left: 16, right: 16, bottom: 12 })
  }

  private visibleItems(): Countdown[] {
    return this.examsOnly ? this.items.filter((item: Countdown) => item.category === 'exam') : this.items;
  }

  @Builder
  private ExamRow(item: Countdown) {
    Column({ space: 6 }) {
      Row({ space: 8 }) {
        Text(item.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
          .fontColor(this.palette.ink).wordBreak(WordBreak.BREAK_WORD).layoutWeight(1)
        Text(countdownDayLabel(item.days_left)).fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium)
          .fontColor(item.days_left < 0 ? this.palette.secondary : this.palette.accent)
      }.width('100%')
      Text(item.target_date + '  ·  ' + (item.exam_time || '时间待定')).fontSize(this.palette.bodySize)
        .fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
      Row({ space: 8 }) {
        Text('HDUHelp').fontSize(this.palette.metaSize).fontColor(this.palette.accent)
          .backgroundColor(this.palette.accentSoft).borderRadius(6).padding({ left: 6, right: 6, top: 2, bottom: 2 })
        Text((item.classroom || '考场待定') + (item.seat ? ' · 座位 ' + item.seat : ''))
          .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).layoutWeight(1).wordBreak(WordBreak.BREAK_WORD)
      }.width('100%')
    }.width('100%').padding({ left: 16, right: 16, top: 14, bottom: 14 })
  }

  @Builder
  private CountdownList() {
    if (this.visibleItems().length === 0) {
      FeedbackPanel({ title: '暂无考试倒数日', actionLabel: '查看全部', onAction: () => { this.examsOnly = false; } })
    } else {
      Column() {
        ForEach(this.visibleItems(), (item: Countdown, index: number) => {
          Column() {
            if (index > 0) { Divider().color(this.palette.line).strokeWidth(0.5).margin({ left: 16, right: 16 }) }
            if (item.source === 'hduhelp') {
              this.ExamRow(item)
            } else {
              AppActionRow({ title: item.title, subtitle: this.dateLine(item), detail: countdownDayLabel(item.days_left),
                chevron: this.expandedId !== item.countdown_id, actionEnabled: !this.busy,
                onAction: () => this.toggleDetails(item) })
              if (this.expandedId === item.countdown_id) { this.Details(item) }
            }
          }.width('100%')
        }, (item: Countdown, index: number) => [item.countdown_id, item.updated_at, item.days_left, item.pinned, index].join('-'))
      }.width('100%').backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius).clip(true)
    }
  }

  @Builder
  private Collection() {
    if (this.notice.length > 0) {
      Text(this.notice).fontSize(this.palette.metaSize).fontColor(this.palette.success).width('100%')
    }
    if (this.writeError.length > 0) {
      FeedbackPanel({ kind: 'error', title: '操作未完成', message: this.writeError })
    }
    if (this.loadError.length > 0) {
      FeedbackPanel({ kind: 'error', title: '无法读取倒数日', message: this.loadError,
        actionLabel: '重试', busy: this.busy || this.loading, onAction: () => this.reload() })
    }
    if (this.examMessage.length > 0) {
      AppSectionHeader({ title: '考试安排', subtitle: this.examMessage,
        actionLabel: this.canRefreshExams ? '同步考试' : '', actionEnabled: this.ready(), onAction: () => this.reload(true) })
    }
    if (!this.connected()) {
      FeedbackPanel({ title: '请登录后查看倒数日' })
    } else if (this.loading && !this.loaded) {
      FeedbackPanel({ kind: 'loading', title: '正在读取倒数日' })
    } else if (this.loaded && this.items.length === 0 && this.loadError.length === 0) {
      FeedbackPanel({ title: '还没有倒数日', message: '可以记录考试、截止日期或想记住的日子。',
        actionLabel: '刷新', busy: this.loading, onAction: () => this.reload() })
    }
    if (this.items.length > 0) {
      AppSectionHeader({ title: '我的倒数日', actionLabel: this.loading ? '刷新中…' : '刷新',
        actionEnabled: this.ready(), onAction: () => this.reload() })
      Row({ space: 8 }) {
        Text('只看考试').fontSize(this.palette.bodySize).fontColor(this.palette.ink).layoutWeight(1)
        Toggle({ type: ToggleType.Switch, isOn: this.examsOnly }).selectedColor(this.palette.accent)
          .accessibilityText('只看考试').enabled(this.ready()).onChange((value: boolean) => {
            this.examsOnly = value;
            this.confirmDeleteId = '';
            this.expandedId = '';
          })
      }.width('100%').constraintSize({ minHeight: 44 })
      this.CountdownList()
    }
  }

  build() {
    Column() {
      if (this.formOpen) {
        AppPageHeader({ title: this.formTitle(), backLabel: '取消编辑，返回倒数日', backEnabled: !this.busy,
          onBack: () => this.closeForm() })
      } else {
        AppPageHeader({ title: '倒数日', backLabel: '返回今日',
          actionLabel: this.connected() ? (this.formPaused ? '返回编辑' : '新增') : '',
          actionIcon: this.connected() && !this.formPaused ? 'plus' : '', busy: this.busy,
          onBack: () => this.onBack(), onAction: () => this.listAction() })
      }
      Scroll(this.scroller) {
        Column({ space: this.palette.sectionGap }) {
          if (this.formOpen) { this.Form() } else { this.Collection() }
        }.width('100%').alignItems(HorizontalAlign.Start)
          .padding({ left: this.palette.pageInset, right: this.palette.pageInset, top: 14, bottom: 24 })
      }.width('100%').layoutWeight(1).align(Alignment.TopStart)
    }.width('100%').height('100%').backgroundColor(this.palette.canvas).id('countdown-page')
  }
}
