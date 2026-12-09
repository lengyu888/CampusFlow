import { GradeBook, GradeCourse, GradeScale, GradeTotals, GradeWrite } from '../model/ToolkitModels';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { CampusFlowRequestError } from '../utils/AgentFeedback';
import { GRADE_LEVELS, GRADE_SCALES, ToolkitOption, averageText, creditText, gpaText, gradeCoursesFor, gradeDraftError, gradeSemesters, gradeTotalsFor, parseNumber, scaleLabel, targetEstimate } from '../utils/StudyToolkit';
import { AppPageHeader } from '../components/AppPageHeader';
import { AppSectionHeader } from '../components/AppSectionHeader';
import { FeedbackPanel } from '../components/FeedbackPanel';
import { AppSegmented } from '../components/AppSegmented';
import { AppSkeleton } from '../components/AppSkeleton';
import { AppTheme } from '../theme/AppTheme';
import { ThemePalette, themePalette } from '../theme/ThemePalette';

// Grades: the credit-weighted GPA leads as a large light numeral; one header action opens entry.
@Component
export struct GradesPage {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('connectionChanged') @Prop baseUrl: string;
  @Watch('connectionChanged') @Prop token: string;
  @Watch('activeChanged') @Prop active: boolean = true;
  onBack: () => void = () => {};
  @State private book: GradeBook = { scale: 'five', courses: [], overall: { gpa: null, average: null, credits: 0, courses: 0 }, semesters: [] };
  @State private scale: GradeScale = 'five';
  @State private semester: string = '';
  @State private loading: boolean = false;
  @State private pulling: boolean = false;
  @State private loaded: boolean = false;
  @State private busy: boolean = false;
  @State private errorText: string = '';
  @State private message: string = '';
  @State private formOpen: boolean = false;
  @State private formError: string = '';
  @State private editingId: string = '';
  @State private draftSemester: string = '';
  @State private draftTitle: string = '';
  @State private draftCredit: string = '';
  @State private draftScore: string = '';
  @State private draftCounted: boolean = true;
  @State private expandedId: string = '';
  @State private confirmDeleteId: string = '';
  @State private targetOpen: boolean = false;
  @State private targetText: string = '';
  @State private futureCreditsText: string = '';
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
    this.book = { scale: this.scale, courses: [], overall: { gpa: null, average: null, credits: 0, courses: 0 }, semesters: [] };
    this.loaded = false; this.loading = false; this.busy = false; this.semester = '';
    this.errorText = ''; this.message = ''; this.expandedId = ''; this.confirmDeleteId = '';
    this.targetText = ''; this.futureCreditsText = '';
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
    const scale = this.scale;
    this.loading = true;
    this.errorText = '';
    try {
      const book = await new CampusFlowApi(this.baseUrl, this.token).gradeBook(scale);
      if (!this.current(revision)) { return; }
      this.book = book;
      this.loaded = true;
      if (this.semester.length > 0 && !gradeSemesters(book).includes(this.semester)) { this.semester = ''; }
      if (book.courses.length === 0 && !this.formOpen) { this.openForm(); }
    } catch (error) {
      if (this.current(revision)) { this.errorText = this.failure(error as Error); }
    } finally {
      if (this.current(revision)) { this.loading = false; }
    }
  }

  private selectScale(value: string): void {
    if (this.busy || value === this.scale || (value !== 'five' && value !== 'standard4' && value !== 'pku4')) { return; }
    this.scale = value as GradeScale;
    this.requestRevision++;
    this.loading = false;
    this.reload();
  }

  private selectSemester(value: string): void { this.semester = value; this.expandedId = ''; this.confirmDeleteId = ''; }

  private totals(): GradeTotals { return gradeTotalsFor(this.book, this.semester); }
  private visibleCourses(): GradeCourse[] { return gradeCoursesFor(this.book, this.semester); }

  private openForm(): void {
    this.formOpen = true; this.formError = ''; this.editingId = '';
    const semesters = gradeSemesters(this.book);
    this.draftSemester = this.semester.length > 0 ? this.semester : (semesters.length > 0 ? semesters[0] : '');
    this.draftTitle = ''; this.draftCredit = ''; this.draftScore = ''; this.draftCounted = true;
  }

  private closeForm(): void {
    this.formOpen = false; this.formError = ''; this.editingId = '';
    this.draftTitle = ''; this.draftCredit = ''; this.draftScore = ''; this.draftCounted = true;
  }

  private toggleForm(): void {
    if (this.busy) { return; }
    this.message = '';
    if (this.formOpen) { this.closeForm(); } else { this.openForm(); }
  }

  private startEdit(course: GradeCourse): void {
    if (this.busy) { return; }
    this.formOpen = true; this.formError = ''; this.message = ''; this.editingId = course.grade_id; this.confirmDeleteId = '';
    this.draftSemester = course.semester; this.draftTitle = course.title;
    this.draftCredit = creditText(course.credit); this.draftScore = `${course.score}`; this.draftCounted = course.counted;
  }

  private toggleExpanded(id: string): void {
    this.expandedId = this.expandedId === id ? '' : id;
    this.confirmDeleteId = '';
  }

  private async submit(): Promise<void> {
    if (!this.pageActive || !this.active || this.busy) { return; }
    const problem = gradeDraftError(this.draftSemester, this.draftTitle, this.draftCredit, this.draftScore);
    if (problem.length > 0) { this.formError = problem; return; }
    const payload: GradeWrite = { semester: this.draftSemester.trim(), title: this.draftTitle.trim(),
      credit: parseNumber(this.draftCredit), score: parseNumber(this.draftScore), counted: this.draftCounted };
    const editing = this.editingId;
    const revision = ++this.requestRevision;
    this.busy = true; this.loading = false; this.formError = ''; this.errorText = ''; this.message = '';
    let saved = false;
    try {
      const api = new CampusFlowApi(this.baseUrl, this.token);
      const course = editing.length > 0 ? await api.updateGrade(editing, payload, this.scale) : await api.createGrade(payload, this.scale);
      saved = true;
      if (!this.current(revision)) { return; }
      if (editing.length > 0) {
        this.closeForm();
        this.message = `已更新「${course.title}」。`;
      } else {
        // Keep the form open with the same semester so a transcript can be entered course by course.
        this.draftTitle = ''; this.draftCredit = ''; this.draftScore = ''; this.draftCounted = true;
        this.message = `已录入「${course.title}」：${course.score} 分，绩点 ${course.grade_point.toFixed(2)}。`;
      }
    } catch (error) {
      if (this.current(revision)) { this.formError = this.failure(error as Error); }
    } finally {
      if (this.pageActive) {
        this.busy = false;
        if (this.active && (saved || !this.current(revision))) { this.reload(); }
      }
    }
  }

  private async remove(course: GradeCourse): Promise<void> {
    if (!this.pageActive || !this.active || this.busy) { return; }
    if (this.confirmDeleteId !== course.grade_id) { this.confirmDeleteId = course.grade_id; return; }
    const revision = ++this.requestRevision;
    this.busy = true; this.errorText = ''; this.message = '';
    let removed = false;
    try {
      await new CampusFlowApi(this.baseUrl, this.token).deleteGrade(course.grade_id);
      removed = true;
      if (!this.current(revision)) { return; }
      if (this.editingId === course.grade_id) { this.closeForm(); }
      this.expandedId = '';
      this.message = `已删除「${course.title}」。`;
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

  private targetMessage(): string {
    return targetEstimate(this.totals(), this.book.scale, this.targetText, this.futureCreditsText).message;
  }

  @Builder
  private Segment(label: string, selected: boolean, action: () => void) {
    Button(label).constraintSize({ minHeight: 36 }).padding({ left: 12, right: 12 }).fontSize(this.palette.metaSize)
      .fontColor(selected ? this.palette.ink : this.palette.secondary)
      .backgroundColor(selected ? this.palette.surface : Color.Transparent).borderRadius(this.palette.controlRadius)
      .accessibilityText(`${label}${selected ? '，已选中' : ''}`).onClick(() => action())
  }

  @Builder
  private Stat(label: string, value: string) {
    Column({ space: 2 }) {
      Text(value).fontSize(20).fontWeight(FontWeight.Regular).fontColor(this.palette.ink).maxLines(1)
      Text(label).fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
    }.layoutWeight(1).alignItems(HorizontalAlign.Start)
  }

  @Builder
  private Hero() {
    Column({ space: 10 }) {
      Text(`${this.semester.length > 0 ? this.semester : '全部学期'} · ${scaleLabel(this.book.scale)} GPA`)
        .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      Text(gpaText(this.totals().gpa)).fontSize(72).fontWeight(FontWeight.Lighter).fontColor(this.palette.ink).maxLines(1)
      Row({ space: 8 }) {
        this.Stat('加权均分', averageText(this.totals().average))
        this.Stat('计入学分', creditText(this.totals().credits))
        this.Stat('课程', `${this.totals().courses}`)
      }.width('100%')
    }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset + 4)
      .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius).border({ width: 0.5, color: this.palette.line })
      .shadow({ radius: 16, color: this.palette.shadowSoft, offsetX: 0, offsetY: 4 })
      .accessibilityGroup(true)
      .accessibilityText(`GPA ${gpaText(this.totals().gpa)}，加权均分 ${averageText(this.totals().average)}，计入 ${creditText(this.totals().credits)} 学分`)
  }

  @Builder
  private Input(text: string, placeholder: string, label: string, onChange: (value: string) => void) {
    TextInput({ text: text, placeholder: placeholder }).maxLength(60).layoutWeight(1)
      .constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
      .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText(label)
      .onChange((value: string) => onChange(value))
  }

  @Builder
  private Form() {
    Column({ space: 10 }) {
      Text(this.editingId.length > 0 ? '编辑成绩' : '录入成绩').fontSize(this.palette.sectionTitle)
        .fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      Row({ space: 8 }) {
        this.Input(this.draftSemester, '学期，如 大一上', '学期', (value: string) => { this.draftSemester = value; })
      }.width('100%')
      Row({ space: 8 }) {
        this.Input(this.draftTitle, '课程名称', '课程名称', (value: string) => { this.draftTitle = value; })
      }.width('100%')
      Row({ space: 8 }) {
        TextInput({ text: this.draftCredit, placeholder: '学分' }).type(InputType.NUMBER_DECIMAL).maxLength(5).layoutWeight(1)
          .constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
          .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText('学分')
          .onChange((value: string) => { this.draftCredit = value; })
        TextInput({ text: this.draftScore, placeholder: '百分制分数' }).type(InputType.NUMBER_DECIMAL).maxLength(5).layoutWeight(1)
          .constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
          .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).accessibilityText('百分制分数')
          .onChange((value: string) => { this.draftScore = value; })
      }.width('100%')
      Row({ space: 4 }) {
        ForEach(GRADE_LEVELS, (level: ToolkitOption) => {
          Button(level.label).layoutWeight(1).constraintSize({ minHeight: 36 }).padding(0).fontSize(this.palette.metaSize)
            .fontColor(this.draftScore === level.value ? this.palette.accent : this.palette.secondary)
            .backgroundColor(this.draftScore === level.value ? this.palette.accentSoft : this.palette.field)
            .borderRadius(this.palette.controlRadius).accessibilityText(`等级 ${level.label}，按 ${level.value} 分计`)
            .onClick(() => { this.draftScore = level.value; })
        }, (level: ToolkitOption) => level.value)
      }.width('100%')
      Row({ space: 8 }) {
        Column({ space: 2 }) {
          Text('计入 GPA').fontSize(this.palette.bodySize).fontColor(this.palette.ink)
          Text('选修或体育不计入时可关闭').fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
        }.layoutWeight(1).alignItems(HorizontalAlign.Start)
        Toggle({ type: ToggleType.Switch, isOn: this.draftCounted }).selectedColor(this.palette.accent)
          .accessibilityText('计入 GPA').onChange((isOn: boolean) => { this.draftCounted = isOn; })
      }.width('100%').constraintSize({ minHeight: 44 })
      if (this.formError.length > 0) {
        Text(this.formError).fontSize(this.palette.metaSize).fontColor(this.palette.danger).width('100%')
          .wordBreak(WordBreak.BREAK_WORD)
      }
      Button(this.busy ? '正在保存…' : (this.editingId.length > 0 ? '保存修改' : '录入'))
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
  private CourseActions(course: GradeCourse) {
    Row({ space: 8 }) {
      Button('编辑').layoutWeight(1).constraintSize({ minHeight: 40 }).fontSize(this.palette.metaSize)
        .fontColor(this.palette.ink).backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
        .enabled(!this.busy).onClick(() => this.startEdit(course))
      Button(this.confirmDeleteId === course.grade_id ? '确认删除' : '删除').layoutWeight(1).constraintSize({ minHeight: 40 })
        .fontSize(this.palette.metaSize)
        .fontColor(this.confirmDeleteId === course.grade_id ? this.palette.onAccent : this.palette.danger)
        .backgroundColor(this.confirmDeleteId === course.grade_id ? this.palette.danger : this.palette.dangerSoft)
        .borderRadius(this.palette.controlRadius).enabled(!this.busy).onClick(() => this.remove(course))
    }.width('100%').padding({ left: 16, right: 16, bottom: 12 })
  }

  @Builder
  private Target() {
    Column({ space: 8 }) {
      AppSectionHeader({ title: '目标测算', actionLabel: this.targetOpen ? '收起' : '展开',
        onAction: () => { this.targetOpen = !this.targetOpen; } })
      if (this.targetOpen) {
        Column({ space: 10 }) {
          Row({ space: 8 }) {
            TextInput({ text: this.targetText, placeholder: `目标 GPA（≤ ${this.book.scale === 'five' ? 5 : 4}）` })
              .type(InputType.NUMBER_DECIMAL).maxLength(4).layoutWeight(1).constraintSize({ minHeight: 44 })
              .fontSize(this.palette.bodySize).fontColor(this.palette.ink).backgroundColor(this.palette.field)
              .borderRadius(this.palette.controlRadius).accessibilityText('目标 GPA')
              .onChange((value: string) => { this.targetText = value; })
            TextInput({ text: this.futureCreditsText, placeholder: '后续学分' })
              .type(InputType.NUMBER_DECIMAL).maxLength(5).layoutWeight(1).constraintSize({ minHeight: 44 })
              .fontSize(this.palette.bodySize).fontColor(this.palette.ink).backgroundColor(this.palette.field)
              .borderRadius(this.palette.controlRadius).accessibilityText('后续还要修的学分')
              .onChange((value: string) => { this.futureCreditsText = value; })
          }.width('100%')
          Text(this.targetMessage()).fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%')
            .wordBreak(WordBreak.BREAK_WORD)
        }.width('100%').padding(this.palette.cardInset).backgroundColor(this.palette.surface)
          .borderRadius(this.palette.cardRadius).border({ width: 0.5, color: this.palette.line })
      }
    }.width('100%')
  }

  build() {
    Column() {
      AppPageHeader({ title: '成绩', subtitle: '按学分加权计算 GPA 与均分',
        actionLabel: this.formOpen ? '收起' : '录入', actionIcon: this.formOpen ? '' : 'plus', busy: this.busy,
        onBack: () => this.onBack(), onAction: () => this.toggleForm() })
      Refresh({ refreshing: $$this.pulling }) {
        Scroll() {
          Column({ space: 14 }) {
            AppSegmented({ options: GRADE_SCALES, selected: this.scale, label: '绩点算法',
              onSelect: (value: string) => this.selectScale(value) })
            if (this.formOpen) { this.Form() }
            if (this.loading && !this.loaded) {
              AppSkeleton({ hero: true, rows: 3, label: '正在读取成绩' })
            }
            if (this.errorText.length > 0) {
              FeedbackPanel({ kind: 'error', title: '成绩未更新', message: this.errorText, actionLabel: '重新读取',
                busy: this.loading || this.busy, onAction: () => this.reload() })
            } else if (this.message.length > 0) {
              FeedbackPanel({ kind: 'success', title: '已保存', message: this.message, autoHideMs: 2600,
                onHidden: () => { this.message = ''; } })
            }
            if (this.book.courses.length > 0) {
              this.Hero()
              if (this.book.semesters.length > 1) {
                Scroll() {
                  Row({ space: 2 }) {
                    this.Segment('全部', this.semester.length === 0, () => this.selectSemester(''))
                    ForEach(gradeSemesters(this.book), (name: string) => {
                      this.Segment(name, this.semester === name, () => this.selectSemester(name))
                    }, (name: string) => name)
                  }.padding(3).backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
                }.scrollable(ScrollDirection.Horizontal).scrollBar(BarState.Off).width('100%').align(Alignment.Start)
              }
              Column() {
                ForEach(this.visibleCourses(), (course: GradeCourse, index: number) => {
                  Column() {
                    Button({ type: ButtonType.Normal }) {
                      Row({ space: 12 }) {
                        Column({ space: 3 }) {
                          Text(course.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
                            .fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
                          Text(`${course.semester} · ${creditText(course.credit)} 学分${course.counted ? '' : ' · 不计入'}`)
                            .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
                        }.layoutWeight(1).alignItems(HorizontalAlign.Start)
                        Column({ space: 2 }) {
                          Text(`${course.score}`).fontSize(this.palette.sectionTitle).fontWeight(FontWeight.Regular)
                            .fontColor(course.score < 60 ? this.palette.danger : this.palette.ink)
                          Text(`绩点 ${course.grade_point.toFixed(2)}`).fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
                        }.alignItems(HorizontalAlign.End)
                      }.width('100%')
                    }.width('100%').constraintSize({ minHeight: 60 }).padding({ left: 16, right: 16, top: 10, bottom: 10 })
                      .backgroundColor(Color.Transparent).borderRadius(0)
                      .accessibilityText(`${course.title}，${course.score} 分，绩点 ${course.grade_point.toFixed(2)}，${this.expandedId === course.grade_id ? '收起操作' : '展开操作'}`)
                      .onClick(() => this.toggleExpanded(course.grade_id))
                    if (this.expandedId === course.grade_id) {
                      Column() { this.CourseActions(course) }.width('100%')
                        .transition(TransitionEffect.OPACITY.animation({ duration: AppTheme.motion(180) }))
                    }
                    if (index < this.visibleCourses().length - 1) { Divider().color(this.palette.line).strokeWidth(0.5).margin({ left: 16 }) }
                  }.width('100%').opacity(course.counted ? 1 : 0.65)
                }, (course: GradeCourse) => `${course.grade_id}-${course.score}-${course.credit}-${course.counted}-${course.grade_point}-${course.semester}-${course.title}`)
              }.width('100%').backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
                .border({ width: 0.5, color: this.palette.line }).clip(true)
              this.Target()
            }
          }.width('100%').alignItems(HorizontalAlign.Start)
            .padding({ left: this.palette.pageInset, right: this.palette.pageInset, top: 16, bottom: 28 })
        }.width('100%').height('100%').align(Alignment.TopStart).scrollBar(BarState.Off)
      }.layoutWeight(1).width('100%').onRefreshing(() => { this.pullRefresh(); })
    }.width('100%').height('100%').backgroundColor(this.palette.canvas)
  }
}
