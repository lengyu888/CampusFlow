import { ReviewPeriod } from '../model/ReviewModels';
import { PlanningOverview, PlanningTask, PlanSummary, TimetableEntry, UserProfile, DataEvidence } from '../model/ApiModels';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { CampusFlowRequestError } from '../utils/AgentFeedback';
import { AppIcon } from '../components/AppIcon';
import { AppActionRow } from '../components/AppActionRow';
import { AppSectionHeader } from '../components/AppSectionHeader';
import { TodayWeatherBadge } from '../components/TodayWeatherBadge';
import { StudyToolkitCards } from '../components/StudyToolkitCards';
import { AppSkeleton } from '../components/AppSkeleton';
import { InfoDisclosure } from '../components/InfoDisclosure';
import { EvidencePanel } from '../components/EvidencePanel';
import { hasFreshEvidence, evidenceSummary } from '../utils/EvidencePresentation';
import { validateTimetableEntry } from '../utils/OnboardingTimetable';
import { TaskCaptureIntent } from '../utils/TaskCaptureTypes';
import { CourseRouteIntent } from '../utils/CourseRouteIntent';
import { TodayGroups, FreeWindowResult, partitionToday, findFreeWindow } from '../utils/FreeWindows';
import { AppTheme } from '../theme/AppTheme';
import { MobileRootLayout } from '../theme/MobileRootLayout';
import { ThemePalette, themePalette } from '../theme/ThemePalette';
import { AgendaRow, DailyAgenda, TomorrowPreview, buildDailyAgenda, buildTomorrowPreview, courseProgressLabel, isEveningAt, labelNext, shanghaiDate, shanghaiTime } from '../utils/DailyAgenda';

@Component
export struct HomePage {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('connectionChanged') @Prop baseUrl: string;
  @Watch('connectionChanged') @Prop token: string;
  @Prop user: UserProfile;
  @Watch('refreshToday') @Prop refreshKey: number = 0;
  @Watch('activityChanged') @Prop active: boolean = true;
  onOpenGuide: () => void = () => {};
  onOpenAgent: () => void = () => {};
  onOpenPlan: (view: string) => void = () => {};
  onOpenTimetable: () => void = () => {};
  onOpenTaskDetails: (id: string) => void = () => {};
  onOpenPlanDetails: (id: string) => void = () => {};
  onOpenRoute: () => void = () => {};
  onOpenCapture: (intent: TaskCaptureIntent) => void = () => {};
  onOpenCourseRoute: (intent: CourseRouteIntent) => void = () => {};
  onOpenServices: () => void = () => {};
  onOpenProfile: () => void = () => {};
  onPlanningChanged: () => void = () => {};
  @Prop statusLockedTaskIds: string[] = [];
  onTaskStatus: (task: PlanningTask) => void = () => {};
  onOpenStatus: (taskId: string) => void = () => {};
  onOpenFocus: (task: PlanningTask) => void = () => {};
  onOpenReview: (period: ReviewPeriod, anchor: string) => void = () => {};
  onOpenFocusRecords: () => void = () => {};
  @State private courses: TimetableEntry[] = [];
  @State private overview: PlanningOverview = {
    plans: [], tasks: [], total_tasks: 0, completed_tasks: 0, due_today: 0, overdue_tasks: 0, progress: 0
  };
  @State private loading: boolean = true;
  @State private errorText: string = '';
  @State private busyTaskId: string = '';
  @State private nowMs: number = Date.now();
  @State private coursePhase: string = 'idle';
  @State private taskPhase: string = 'idle';
  @State private courseReadAt: number = 0;
  @State private taskReadAt: number = 0;
  @State private timetableRevision: string = '';
  @State private courseEvidence: DataEvidence[] = [];
  @State private sourceExpanded: boolean = false;
  @State private earlierExpanded: boolean = false;
  @State private focusExpanded: boolean = false;
  @State private bufferMinutes: number = 0;
  @State private bufferExpanded: boolean = false;
  @State private gapExpanded: boolean = false;
  @State private gapDismissedDate: string = '';
  @State private dataRevision: number = 0;
  private routeRequest: number = 0;
  private requestRevision: number = 0;
  private taskOperationRevision: number = 0;
  private pageActive: boolean = true;
  private clockTimer: number = -1;
  private scroller: Scroller = new Scroller();

  aboutToAppear(): void {
    this.pageActive = true;
    this.activityChanged();
  }

  aboutToDisappear(): void {
    this.pageActive = false;
    this.requestRevision++;
    this.taskOperationRevision++;
    this.busyTaskId = '';
    this.stopClock();
  }

  private stopClock(): void {
    if (this.clockTimer !== -1) { clearInterval(this.clockTimer); this.clockTimer = -1; }
  }

  private activityChanged(): void {
    this.stopClock();
    this.requestRevision++;
    this.loading = false;
    if (!this.active || !this.pageActive) { return; }
    this.nowMs = Date.now();
    this.clockTimer = setInterval(() => { this.nowMs = Date.now(); }, 30000);
    this.loadToday();
  }

  private refreshToday(): void {
    if (this.active && this.pageActive) { this.loadToday(); }
  }

  private agenda(): DailyAgenda {
    return buildDailyAgenda(this.courses, this.overview.tasks, this.nowMs);
  }

  private dateLabel(): string {
    const date = shanghaiDate(this.nowMs);
    const day = new Date(`${date}T12:00:00+08:00`).getUTCDay();
    return `${Number(date.substring(5, 7))}月${Number(date.substring(8, 10))}日，周${['日', '一', '二', '三', '四', '五', '六'][day]}`;
  }

  private greeting(): string {
    const hour = Number(shanghaiTime(this.nowMs).substring(0, 2));
    return `${hour < 6 ? '你好' : (hour < 12 ? '上午好' : (hour < 18 ? '下午好' : '晚上好'))}，${this.user.display_name}`;
  }

  private todayCourseCount(): string {
    if (this.coursePhase !== 'ready') { return '—'; }
    return `${this.agenda().rows.filter((row: AgendaRow) => row.kind === 'course').length}`;
  }

  private courseMetricLabel(): string {
    return this.coursePhase === 'ready' ? courseProgressLabel(this.agenda().rows, this.nowMs) : '今日课程';
  }

  private tomorrow(): TomorrowPreview { return buildTomorrowPreview(this.courses, this.overview.tasks, this.nowMs); }

  /** 晚上，或今天已没有待进行的定时安排时，预告明天。 */
  private showsTomorrow(): boolean {
    if (this.coursePhase !== 'ready' || this.taskPhase !== 'ready') { return false; }
    return isEveningAt(this.nowMs) || this.groups().upcoming.every((row: AgendaRow) => row.done);
  }

  private tomorrowLabel(): string {
    const date = this.tomorrow().date;
    const day = new Date(`${date}T12:00:00+08:00`).getUTCDay();
    return `明天 · ${Number(date.substring(5, 7))}月${Number(date.substring(8, 10))}日 周${['日', '一', '二', '三', '四', '五', '六'][day]}`;
  }

  private todayTaskProgress(): string {
    if (this.taskPhase !== 'ready') { return '—'; }
    const agenda = this.agenda();
    const timed = agenda.rows.filter((row: AgendaRow) => row.kind === 'task' && row.date === agenda.today);
    const done = timed.filter((row: AgendaRow) => row.done).length +
      agenda.allDay.filter((task: PlanningTask) => task.status === 'completed').length;
    return `${done}/${timed.length + agenda.allDay.length}`;
  }

  private overdueCount(): string {
    return this.taskPhase === 'ready' && Number.isInteger(this.overview.overdue_tasks)
      ? `${this.overview.overdue_tasks}` : '—';
  }

  private connectionChanged(): void {
    this.requestRevision++; this.taskOperationRevision++; this.busyTaskId = '';
    this.courses = []; this.overview = { plans: [], tasks: [], total_tasks: 0, completed_tasks: 0,
      due_today: 0, overdue_tasks: 0, progress: 0 };
    this.coursePhase = 'idle'; this.taskPhase = 'idle'; this.courseReadAt = 0; this.taskReadAt = 0;
    this.courseEvidence = []; this.timetableRevision = ''; this.errorText = '';
    this.sourceExpanded = false; this.earlierExpanded = false; this.focusExpanded = false;
    this.gapDismissedDate = ''; this.bufferMinutes = 0; this.bufferExpanded = false;
    this.dataRevision++; this.activityChanged();
  }

  private async loadToday(): Promise<void> {
    if (!this.pageActive || !this.active || this.token.length === 0) { return; }
    const revision = ++this.requestRevision;
    const token = this.token; const baseUrl = this.baseUrl;
    this.loading = true; this.coursePhase = 'loading'; this.taskPhase = 'loading'; this.errorText = '';
    const api = new CampusFlowApi(baseUrl, token);
    // Each source settles independently within the same account/read generation.
    await Promise.all([this.loadCourses(api, revision, token, baseUrl), this.loadTasks(api, revision, token, baseUrl)]);
    if (this.isCurrent(revision, token, baseUrl)) {
      this.loading = false; this.nowMs = Date.now();
      if (this.coursePhase !== 'ready' || this.taskPhase !== 'ready') {
        this.errorText = '部分安排未能更新，标注为旧记录的内容可能不是最新。请重试读取。';
      }
    }
  }

  private async loadCourses(api: CampusFlowApi, revision: number, token: string, baseUrl: string): Promise<void> {
    try {
      const snapshot = await api.timetable();
      if (!this.isCurrent(revision, token, baseUrl)) { return; }
      if (snapshot === null || !Array.isArray(snapshot.entries) || snapshot.entries.length > 500 ||
        !/^[0-9a-f]{64}$/.test(snapshot.revision) || !snapshot.entries.every((course: TimetableEntry) =>
          validateTimetableEntry(course).valid && course.date === course.date.trim() && course.start_time === course.start_time.trim() &&
          course.end_time === course.end_time.trim() && typeof course.location === 'string' && typeof course.teacher === 'string')) {
        throw new Error('invalid timetable');
      }
      this.courses = snapshot.entries; this.timetableRevision = snapshot.revision;
      this.courseEvidence = snapshot.evidence ?? []; this.courseReadAt = Date.now();
      this.coursePhase = 'ready'; this.dataRevision++;
    } catch {
      if (this.isCurrent(revision, token, baseUrl)) { this.coursePhase = this.courseReadAt > 0 ? 'stale' : 'error'; }
    }
  }

  private async loadTasks(api: CampusFlowApi, revision: number, token: string, baseUrl: string): Promise<void> {
    try {
      const overview = await api.planning();
      if (!this.isCurrent(revision, token, baseUrl)) { return; }
      if (overview === null || !Array.isArray(overview.tasks) || !Array.isArray(overview.plans)) { throw new Error('invalid planning'); }
      this.overview = overview; this.taskReadAt = Date.now(); this.taskPhase = 'ready'; this.dataRevision++;
    } catch {
      if (this.isCurrent(revision, token, baseUrl)) { this.taskPhase = this.taskReadAt > 0 ? 'stale' : 'error'; }
    }
  }

  private groups(): TodayGroups { return partitionToday(this.agenda().rows, this.nowMs); }

  private sourceLabel(kind: string): string {
    const phase = kind === 'course' ? this.coursePhase : this.taskPhase;
    const time = kind === 'course' ? this.courseReadAt : this.taskReadAt;
    const name = kind === 'course' ? '课表' : '待办';
    if (phase === 'ready') { return `${name}已读取`; }
    if (phase === 'loading') { return `${name}更新中${time > 0 ? '（显示旧记录）' : ''}`; }
    if (phase === 'stale') { return `${name}未更新（显示旧记录）`; }
    return `${name}尚未读取`;
  }

  private readTime(value: number): string {
    return value > 0 ? `${shanghaiDate(value)} ${shanghaiTime(value)}（北京时间）` : '尚无成功读取';
  }

  private sourcesReady(): boolean {
    return this.active && this.pageActive && !this.loading && this.busyTaskId.length === 0 &&
      this.coursePhase === 'ready' && this.taskPhase === 'ready' && hasFreshEvidence(this.courseEvidence, this.nowMs);
  }

  private freeTime(): FreeWindowResult {
    return findFreeWindow(this.courses, this.overview.tasks, this.nowMs, this.bufferMinutes, this.sourcesReady());
  }

  private openCapture(): void {
    if (!this.active || !this.pageActive || this.token.length === 0) { return; }
    this.nowMs = Date.now();
    this.onOpenCapture({ text: '', date: '', time: '', durationMinutes: null,
      anchorDate: shanghaiDate(this.nowMs), timezone: 'Asia/Shanghai', source: 'home' });
  }

  private useFreeTime(): void {
    this.nowMs = Date.now();
    const window = this.freeTime().window;
    if (window === null || this.gapDismissedDate === window.date) { return; }
    this.gapDismissedDate = window.date;
    this.onOpenCapture({ text: '复习', date: window.date, time: window.startTime,
      durationMinutes: 25, anchorDate: window.date, timezone: 'Asia/Shanghai', source: 'gap' });
  }

  private setBuffer(value: number): void {
    if ([0, 5, 10, 15].includes(value)) { this.bufferMinutes = value; }
  }

  private courseFor(row: AgendaRow): TimetableEntry | null {
    if (row.kind !== 'course') { return null; }
    // Resolve the row's source index only within this current snapshot, then verify all displayed facts.
    // The navigation payload is the complete course plus revision; this index is never an identity/ACK.
    const course = this.courses.find((item: TimetableEntry, index: number) =>
      row.id === `course-${index}-${item.date}-${item.start_time}` && row.title === item.title &&
      row.location === item.location && row.startTime === item.start_time && row.endTime === item.end_time);
    return course === undefined ? null : course;
  }

  private isCurrent(revision: number, token: string, baseUrl: string): boolean {
    return this.pageActive && this.active && token.length > 0 && this.token === token && this.baseUrl === baseUrl &&
      revision === this.requestRevision;
  }

  private activePlans(): PlanSummary[] {
    return this.overview.plans.filter((plan: PlanSummary) => plan.status !== 'completed');
  }

  private taskUnscheduledLabel(task: PlanningTask): string {
    if (task.start_at === null || (typeof task.start_at === 'string' && task.start_at.trim().length === 0)) {
      return '尚未安排日期';
    }
    if (typeof task.start_at !== 'string') { return '时间数据异常，请在详情核对。'; }
    return `待核对时间 · ${task.start_at}`;
  }

  private focusCandidates(): PlanningTask[] {
    return this.taskPhase === 'ready' ? this.overview.tasks.filter((task: PlanningTask) => task.status === 'pending').slice(0, 3) : [];
  }
  private focusRequested(task: PlanningTask): void {
    if (!this.active || !this.pageActive || this.taskPhase !== 'ready') { return; }
    const current = this.overview.tasks.find((item: PlanningTask) => item.task_id === task.task_id);
    if (current !== undefined) { this.onOpenFocus(current); }
  }

  private statusLabel(task: PlanningTask): string {
    if (this.statusLockedTaskIds.includes(task.task_id)) { return '状态结果待核对'; }
    if (task.status !== 'completed') { return '标记完成'; }
    return task.completion_operation_id ? '恢复未完成' : '这次完成未保留可恢复凭据';
  }

  private async toggleTask(task: PlanningTask): Promise<void> {
    if (!this.active || !this.pageActive || this.token.length === 0) { return; }
    if (this.statusLockedTaskIds.includes(task.task_id)) { this.onOpenStatus(task.task_id); return; }
    this.onTaskStatus(task);
  }

  private toggleAgendaTask(row: AgendaRow): void {
    const task = this.overview.tasks.find((item: PlanningTask) => item.task_id === row.taskId);
    if (task !== undefined) { this.toggleTask(task); }
  }

  private nextAction(row: AgendaRow): void {
    if (!this.active || !this.pageActive || this.token.length === 0) { return; }
    if (row.taskId !== null) { this.onOpenTaskDetails(row.taskId); }
    else {
      const course = this.courseFor(row);
      if (course === null) { this.errorText = '这节课已变化，请更新日程后再打开路线。'; return; }
      const evidence = JSON.parse(JSON.stringify(this.courseEvidence)) as DataEvidence[];
      if (this.coursePhase !== 'ready') {
        evidence.push({ source_id: 'home-timetable-read', label: '本次课表读取尚未完成', kind: 'reference', status: 'unverified',
          updated_at: null, expires_at: null, url: null, note: '课程来自上次成功读取的记录；当前地点是否变化仍需核对。' });
      }
      this.onOpenCourseRoute({ requestId: ++this.routeRequest, school: this.user.school ?? '', campus: this.user.campus ?? '',
        course: { date: course.date, title: course.title, start_time: course.start_time, end_time: course.end_time,
          location: course.location, teacher: course.teacher }, timetableRevision: this.timetableRevision,
        evidence: evidence });
    }
  }

  private reviewRequested(): void {
    if (this.active) { this.onOpenReview('day', shanghaiDate(this.nowMs)); }
  }

  @Builder
  private PlanProgressCard(plan: PlanSummary) {
    Column({ space: 8 }) {
      Row({ space: 12 }) {
        Column({ space: 4 }) {
          Text(plan.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
            .fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
          Text(plan.target_date === null ? '持续计划' : `目标 ${plan.target_date}`)
            .fontSize(this.palette.metaSize).fontColor(this.palette.quiet).width('100%')
        }.alignItems(HorizontalAlign.Start).layoutWeight(1)
        Column({ space: 4 }) {
          Text(`${plan.progress}%`).fontSize(18).fontWeight(FontWeight.Bold).fontColor(this.palette.accent)
            .padding({ left: 9, right: 9, top: 3, bottom: 3 }).borderRadius(99).backgroundColor(this.palette.accentSoft)
          Text(plan.status === 'overdue' ? '已逾期' : '进行中').fontSize(this.palette.metaSize)
            .fontColor(plan.status === 'overdue' ? this.palette.danger : this.palette.quiet)
        }.alignItems(HorizontalAlign.End)
      }.width('100%').alignItems(VerticalAlign.Top)
      Row() {
        Row().height(6).width(`${plan.progress}%`).backgroundColor(this.palette.accent).borderRadius(3)
      }.width('100%').height(6).backgroundColor(this.palette.line).borderRadius(3)
      Row({ space: 12 }) {
        Text(`${plan.completed_count}/${plan.task_count} 项完成`)
          .fontSize(this.palette.metaSize).fontColor(this.palette.quiet).layoutWeight(1)
        Button({ type: ButtonType.Normal }) {
          Text('查看计划').fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium).fontColor(this.palette.accent).wordBreak(WordBreak.BREAK_WORD)
        }.constraintSize({ minHeight: 48, minWidth: 80 }).padding({ left: 8, right: 8, top: 8, bottom: 8 })
          .backgroundColor(Color.Transparent).borderRadius(this.palette.controlRadius)
          .onClick(() => this.onOpenPlanDetails(plan.plan_id))
      }.width('100%')
    }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset)
      .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
      .border({ width: 0.5, color: this.palette.line })
  }

  @Builder
  private TaskRow(task: PlanningTask, subtitle: string) {
    Row({ space: 4 }) {
      Button({ type: ButtonType.Normal }) {
        Stack() {
          Circle().width(22).height(22).fill(task.status === 'completed' ? this.palette.accent : Color.Transparent)
            .stroke(task.status === 'completed' ? this.palette.accent : this.palette.quiet).strokeWidth(1.5)
          if (task.status === 'completed') { AppIcon({ name: 'check', iconSize: 14, color: this.palette.onAccent }) }
        }.width(24).height(24)
      }.width(48).height(48).backgroundColor(Color.Transparent).enabled(this.active && this.pageActive)
        .accessibilityText(`${this.statusLabel(task)}：${task.title}`)
        .onClick(() => this.toggleTask(task))
      Button({ type: ButtonType.Normal }) {
        Column({ space: 5 }) {
          Text(task.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
            .fontColor(task.status === 'completed' ? this.palette.quiet : this.palette.ink)
            .width('100%').wordBreak(WordBreak.BREAK_WORD)
          Text(subtitle).fontSize(this.palette.metaSize).fontColor(this.palette.quiet).width('100%')
            .wordBreak(WordBreak.BREAK_WORD)
          if (this.statusLockedTaskIds.includes(task.task_id)) {
            Text(this.statusLabel(task)).fontSize(this.palette.metaSize).fontColor(this.palette.accent).width('100%')
              .wordBreak(WordBreak.BREAK_WORD)
          }
        }.width('100%').alignItems(HorizontalAlign.Start)
      }.layoutWeight(1).constraintSize({ minHeight: 60 }).padding({ top: 12, bottom: 12, right: 12 })
        .backgroundColor(Color.Transparent).onClick(() => this.onOpenTaskDetails(task.task_id))
    }.width('100%').padding({ left: 4 })
  }

  @Builder
  private NextCard(row: () => AgendaRow | null) {
    if (row() !== null) {
      Button({ type: ButtonType.Normal }) {
        Column({ space: 9 }) {
          Row({ space: 8 }) {
            Row({ space: 5 }) {
              AppIcon({ name: row()!.kind === 'course' ? 'book' : 'tasks', iconSize: 15, color: '#FFFFFF' })
              Text(`${row()!.startMs <= this.nowMs ? '当前' : '接下来'} · ${row()!.kind === 'course' ? '课程' : '待办'}`).fontSize(12)
                .fontWeight(FontWeight.Medium).fontColor('#FFFFFF')
            }.padding({ top: 4, bottom: 4, left: 9, right: 10 }).backgroundColor('#26FFFFFF').borderRadius(99)
            Blank()
            Text(labelNext(row()!, this.nowMs)).fontSize(12).fontWeight(FontWeight.Bold).fontColor(this.palette.courseInk)
              .padding({ top: 5, bottom: 5, left: 10, right: 10 }).backgroundColor('#FFFFFF').borderRadius(99)
          }.width('100%')
          Text(row()!.title).fontSize(23).fontWeight(FontWeight.Bold).fontColor('#FFFFFF')
            .width('100%').textAlign(TextAlign.Start).wordBreak(WordBreak.BREAK_WORD)
          Row({ space: 7 }) {
            AppIcon({ name: 'clock', iconSize: 15, color: '#E8FFFFFF' })
            Text(`${row()!.date !== this.agenda().today ? row()!.date.substring(5) + ' ' : ''}${row()!.startTime}${row()!.endTime.length > 0
              ? '–' + (row()!.endDate !== row()!.date ? row()!.endDate.substring(5) + ' ' : '') + row()!.endTime : ''}`)
              .fontSize(this.palette.metaSize).fontColor('#F2FFFFFF').layoutWeight(1).textAlign(TextAlign.Start)
            Row({ space: 3 }) {
              Text(row()!.kind === 'course' ? '上课路线' : '任务详情').fontSize(12).fontWeight(FontWeight.Medium).fontColor('#FFFFFF')
              AppIcon({ name: 'chevron', iconSize: 13, color: '#FFFFFF' })
            }.padding({ top: 4, bottom: 4, left: 9, right: 7 }).backgroundColor('#22FFFFFF').borderRadius(99)
          }.width('100%')
          if (row()!.location.length > 0) {
            Text(row()!.location).fontSize(13).fontColor('#E0FFFFFF')
              .width('100%').textAlign(TextAlign.Start).wordBreak(WordBreak.BREAK_WORD)
          }
        }.width('100%').alignItems(HorizontalAlign.Start)
      }.width('100%').padding(17).borderRadius(24)
        .linearGradient({ angle: 118, colors: [[this.palette.spotlightStart, 0], [this.palette.spotlightEnd, 1]] })
        .shadow({ radius: 20, color: this.palette.shadowRaised, offsetX: 0, offsetY: 6 })
        .clickEffect({ level: ClickEffectLevel.LIGHT, scale: 0.98 })
        .onClick(() => {
          const current = row(); if (current !== null) { this.nextAction(current); }
        })
    }
  }

  @Builder
  private TimelineRow(row: AgendaRow) {
    Row({ space: 10 }) {
      Column({ space: 5 }) {
        Text(row.startTime).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink)
        if (row.date !== this.agenda().today) {
          Text(row.date.substring(5)).fontSize(this.palette.metaSize).fontColor(this.palette.quiet)
        }
        if (row.endTime.length > 0) {
          Text(`${row.endDate !== row.date ? row.endDate.substring(5) + ' ' : ''}${row.endTime}`)
            .fontSize(this.palette.metaSize).fontColor(this.palette.quiet).wordBreak(WordBreak.BREAK_WORD)
        }
      }.width(54).alignItems(HorizontalAlign.Start).padding({ top: 14 })
      Row().width(4).height(34).borderRadius(2).backgroundColor(row.kind === 'course' ? this.palette.courseInk :
        row.done ? this.palette.success : this.palette.accent).margin({ top: 15 })
      if (row.taskId !== null) {
        Button({ type: ButtonType.Normal }) {
          Column({ space: 5 }) {
            Text(row.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
              .fontColor(row.done ? this.palette.quiet : this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
            if (row.endMs === null && !row.done) {
              Text('待核对结束时间').fontSize(this.palette.metaSize).fontColor(this.palette.warning).width('100%')
            }
            if (row.location.length > 0) {
              Text(row.location).fontSize(this.palette.metaSize).fontColor(this.palette.quiet).width('100%')
                .wordBreak(WordBreak.BREAK_WORD)
            }
          }.width('100%').alignItems(HorizontalAlign.Start)
        }.layoutWeight(1).constraintSize({ minHeight: 64 }).padding({ top: 12, bottom: 12 })
          .backgroundColor(Color.Transparent).onClick(() => this.onOpenTaskDetails(row.taskId ?? ''))
        Button({ type: ButtonType.Normal }) {
          if (this.statusLockedTaskIds.includes(row.taskId ?? '')) {
            Text('核对').fontSize(this.palette.metaSize).fontColor(this.palette.accent)
          } else {
            Stack() {
              Circle().width(22).height(22).fill(row.done ? this.palette.accent : Color.Transparent)
                .stroke(row.done ? this.palette.accent : this.palette.quiet).strokeWidth(1.5)
              if (row.done) { AppIcon({ name: 'check', iconSize: 14, color: this.palette.onAccent }) }
            }.width(24).height(24)
          }
        }.width(48).constraintSize({ minHeight: 48 }).backgroundColor(Color.Transparent).enabled(this.active && this.pageActive)
          .accessibilityText(`${row.done ? '核对恢复未完成' : '标记完成'}：${row.title}`).onClick(() => this.toggleAgendaTask(row))
      } else {
        Button({ type: ButtonType.Normal }) {
        Column({ space: 5 }) {
          Text(row.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink)
            .width('100%').wordBreak(WordBreak.BREAK_WORD)
          Row({ space: 6 }) {
            Text('课程').fontSize(12).fontWeight(FontWeight.Medium).fontColor(this.palette.courseInk)
              .padding({ top: 2, bottom: 2, left: 6, right: 6 })
              .borderRadius(8).backgroundColor(this.palette.courseSoft)
            if (row.location.length > 0) {
              Text(row.location).fontSize(13).fontColor(this.palette.secondary)
                .layoutWeight(1).textAlign(TextAlign.Start).wordBreak(WordBreak.BREAK_WORD)
            }
          }.width('100%')
        }.width('100%').alignItems(HorizontalAlign.Start)
        }.layoutWeight(1).constraintSize({ minHeight: 64 }).padding({ top: 12, bottom: 12, right: 8 })
          .backgroundColor(Color.Transparent).onClick(() => this.nextAction(row))
      }
    }.width('100%').alignItems(VerticalAlign.Top).padding({ left: 16, right: 8 })
  }

  @Builder
  private TimelineList(rows: () => AgendaRow[]) {
    Column() {
      ForEach(rows(), (row: AgendaRow, index: number) => {
        this.TimelineRow(row)
        if (index < rows().length - 1) { Divider().color(this.palette.line).margin({ left: 86, right: 16 }) }
      }, (row: AgendaRow) => `${row.id}-${row.done}-${this.dataRevision}`)
    }.width('100%').backgroundColor(this.palette.surface).borderRadius(MobileRootLayout.surfaceRadius)
      .border({ width: 0.5, color: this.palette.line })
      .shadow({ radius: 12, color: this.palette.shadowSoft, offsetX: 0, offsetY: 2 }).clip(true)
  }

  @Builder
  private Sources() {
    Column({ space: 8 }) {
      Button({ type: ButtonType.Normal }) {
        Row({ space: 8 }) {
          Text(`${this.sourceLabel('course')} · ${this.sourceLabel('task')}`)
            .fontSize(this.palette.metaSize).fontColor(this.palette.quiet).layoutWeight(1).wordBreak(WordBreak.BREAK_WORD)
          Text(this.sourceExpanded ? '收起' : '来源').fontSize(this.palette.metaSize).fontColor(this.palette.accent)
        }.width('100%')
      }.width('100%').constraintSize({ minHeight: 48 }).padding(0).backgroundColor(Color.Transparent)
        .accessibilityText('展开或收起今日安排的数据来源').onClick(() => this.sourceExpanded = !this.sourceExpanded)
      if (this.sourceExpanded) {
        Text(`课表读取：${this.readTime(this.courseReadAt)}\n待办读取：${this.readTime(this.taskReadAt)}`)
          .fontSize(this.palette.metaSize).fontColor(this.palette.quiet).width('100%').wordBreak(WordBreak.BREAK_WORD)
        Text('读取时间不等于原始资料更新时间。两项分别读取，最终保存仍会核对最新安排。')
          .fontSize(this.palette.metaSize).fontColor(this.palette.quiet).width('100%')
        EvidencePanel({ evidence: this.courseEvidence, active: this.active && this.sourceExpanded })
      } else if (this.courseReadAt > 0 && !hasFreshEvidence(this.courseEvidence, this.nowMs)) {
        Text(`课表${evidenceSummary(this.courseEvidence, this.nowMs)}；暂不建议空档。`)
          .fontSize(this.palette.metaSize).fontColor(this.palette.warning).width('100%').wordBreak(WordBreak.BREAK_WORD)
      }
    }.width('100%').alignItems(HorizontalAlign.Start)
  }

  @Builder
  private BufferChoice(value: number) {
    Button(`${value}`).constraintSize({ minHeight: 44 }).layoutWeight(1).padding({ left: 4, right: 4 })
      .fontSize(this.palette.metaSize).fontColor(this.bufferMinutes === value ? this.palette.onAccent : this.palette.ink)
      .backgroundColor(this.bufferMinutes === value ? this.palette.pressed : this.palette.field)
      .borderRadius(this.palette.controlRadius).accessibilityText(`在定时安排前后预留 ${value} 分钟${this.bufferMinutes === value ? '，已选中' : ''}`)
      .onClick(() => this.setBuffer(value))
  }

  @Builder
  private FreeTimeHint() {
    if (this.sourcesReady() && this.gapDismissedDate !== this.agenda().today) {
      Column({ space: 12 }) {
        AppSectionHeader({ title: '找一段学习时间', actionLabel: this.gapExpanded ? '收起' : '查看空档',
          onAction: () => animateTo({ duration: AppTheme.motion(160) }, () => this.gapExpanded = !this.gapExpanded) })
        if (this.gapExpanded) {
          if (this.freeTime().window !== null) {
            Column({ space: 5 }) {
              Text(`${this.freeTime().window!.startTime}–${this.freeTime().window!.endTime}`)
                .fontSize(24).fontWeight(FontWeight.Bold).fontColor(this.palette.ink).width('100%')
                .accessibilityText(`今日空档 ${this.freeTime().window!.startTime} 至 ${this.freeTime().window!.endTime}`)
              Text(this.freeTime().untimedCount > 0
                ? `未计入临时安排及 ${this.freeTime().untimedCount} 项未定时待办` : '未计入临时安排')
                .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
            }.width('100%').alignItems(HorizontalAlign.Start)
            Column({ space: 6 }) {
              Button('留 25 分钟复习').width('100%').constraintSize({ minHeight: 48 }).padding(10)
                .fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
                .fontColor(this.palette.onAccent).backgroundColor(this.palette.pressed)
                .borderRadius(this.palette.controlRadius).onClick(() => this.useFreeTime())
            }.width('100%').alignItems(HorizontalAlign.Start)
          } else {
            Text(this.freeTime().reason).fontSize(this.palette.metaSize).fontColor(this.palette.quiet)
              .width('100%').wordBreak(WordBreak.BREAK_WORD)
          }
          Divider().color(this.palette.line)
          Row({ space: 8 }) {
            Button(this.bufferExpanded ? '收起缓冲' : this.bufferMinutes === 0 ? '预留缓冲' : `缓冲 ${this.bufferMinutes} 分钟`)
              .constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
              .fontColor(this.palette.accent).backgroundColor(Color.Transparent).padding({ left: 0, right: 8 })
              .onClick(() => this.bufferExpanded = !this.bufferExpanded)
            Button('今天不再提示').constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
              .fontColor(this.palette.quiet).backgroundColor(Color.Transparent).padding({ left: 8, right: 0 })
              .onClick(() => this.gapDismissedDate = this.agenda().today)
          }.width('100%').justifyContent(FlexAlign.SpaceBetween)
          if (this.bufferExpanded) {
            Column({ space: 8 }) {
              Text('每项定时安排前后预留').fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%')
              Row({ space: 6 }) {
                this.BufferChoice(0)
                this.BufferChoice(5)
                this.BufferChoice(10)
                this.BufferChoice(15)
              }.width('100%')
              Text('通勤时间另计。')
                .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
            }.width('100%').alignItems(HorizontalAlign.Start)
          }
        }
      }.width('100%').padding(this.palette.cardInset).alignItems(HorizontalAlign.Start)
        .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius).border({ width: 1, color: this.palette.line })
    }
  }

  @Builder
  private SectionTitle(title: string, link: string = '', view: string = 'agenda') {
    AppSectionHeader({ title: title, actionLabel: link, onAction: () => this.onOpenPlan(view) })
  }

  @Builder
  private FocusEntry() {
    Column({ space: 8 }) {
      AppSectionHeader({ title: '专注与回顾' })
      Column() {
        AppActionRow({ icon: 'clock', title: '开始专注', subtitle: '选择待办并计时',
          iconTint: this.palette.success, iconBackground: this.palette.successSoft,
          detail: this.focusExpanded ? '收起' : '', chevron: !this.focusExpanded, divider: true,
          onAction: () => animateTo({ duration: AppTheme.motion(180), curve: Curve.EaseInOut }, () => {
            this.focusExpanded = !this.focusExpanded;
          }) })
        if (this.focusExpanded) {
        ForEach(this.focusCandidates(), (task: PlanningTask, index: number) => {
          Button({ type: ButtonType.Normal }) {
            Row({ space: 12 }) {
              Text(task.title).fontSize(this.palette.bodySize).fontColor(this.palette.ink)
                .layoutWeight(1).wordBreak(WordBreak.BREAK_WORD)
              Text('去专注').fontSize(this.palette.metaSize).fontColor(this.palette.accent)
            }.width('100%')
          }.width('100%').constraintSize({ minHeight: 52 }).padding({ left: 52, right: 16, top: 12, bottom: 12 })
            .backgroundColor(Color.Transparent).borderRadius(0).onClick(() => this.focusRequested(task))
          Divider().color(this.palette.line).strokeWidth(0.5).margin({ left: 52, right: 16 })
        }, (task: PlanningTask) => `${task.task_id}-${this.refreshKey}`)
        if (this.taskPhase === 'ready' && this.focusCandidates().length === 0) {
          AppActionRow({ title: '前往全部待办', subtitle: '选择或添加一项任务后开始',
            onAction: () => this.onOpenPlan('tasks') })
        }
        if (this.taskPhase !== 'ready') {
          Text('待办未读取，可查看已有记录。').fontSize(this.palette.metaSize).fontColor(this.palette.warning)
            .width('100%').padding(16)
        }
        AppActionRow({ icon: 'history', title: '专注记录', divider: true, onAction: () => this.onOpenFocusRecords() })
        }
        AppActionRow({ icon: 'history', title: '日 / 周回顾', subtitle: '查看完成情况和专注时长',
          iconTint: this.palette.courseInk, iconBackground: this.palette.courseSoft,
          onAction: () => this.reviewRequested() })
      }.width('100%').backgroundColor(this.palette.surface).borderRadius(MobileRootLayout.surfaceRadius)
        .border({ width: 0.5, color: this.palette.line }).clip(true)
    }.width('100%').alignItems(HorizontalAlign.Start)
  }

  @Builder
  private Metric(name: () => string, value: () => string, icon: string, tone: () => string, action: () => void) {
    Button({ type: ButtonType.Normal }) {
      Column({ space: 8 }) {
        Row() {
          AppIcon({ name: icon, iconSize: 18, color: tone() })
        }.width(34).height(34).justifyContent(FlexAlign.Center).borderRadius(11)
          .backgroundColor(icon === 'book' ? this.palette.courseSoft : icon === 'clock' ? this.palette.successSoft : this.palette.accentSoft)
        Text(value()).fontSize(28).fontWeight(FontWeight.Regular).fontColor(this.palette.ink)
          .maxLines(1).minFontSize(18).maxFontSize(28)
        Text(name()).fontSize(13).fontWeight(FontWeight.Medium).fontColor(this.palette.secondary).width('100%').textAlign(TextAlign.Start)
          .maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis })
      }.width('100%').alignItems(HorizontalAlign.Start)
    }.layoutWeight(1).constraintSize({ minHeight: 100 }).padding({ left: 13, right: 11, top: 12, bottom: 12 })
      .borderRadius(20).backgroundColor(this.palette.surface)
      .border({ width: 0.5, color: this.palette.line })
      .shadow({ radius: 12, color: this.palette.shadowSoft, offsetX: 0, offsetY: 3 })
      .clickEffect({ level: ClickEffectLevel.LIGHT, scale: 0.96 })
      .accessibilityText(`${name()}，${value() === '—' ? '尚未读取' : value()}`).onClick(() => action())
  }

  private tomorrowLeadCaption(): string {
    const location = this.tomorrow().leadTask?.location ?? '';
    return location.length > 0 ? `明天没有课 · ${location}` : '明天没有课';
  }

  private tomorrowLeadSpeech(): string {
    const preview = this.tomorrow();
    if (preview.courses.length > 0) { return `，第一节 ${preview.courses[0].startTime} ${preview.courses[0].title}`; }
    if (preview.leadTask !== null) { return `，明天没有课，第一项 ${preview.leadTask.time} ${preview.leadTask.title}`; }
    return '';
  }

  @Builder
  private TomorrowCard() {
    Button({ type: ButtonType.Normal }) {
      Column({ space: 10 }) {
        Row({ space: 8 }) {
          AppIcon({ name: 'sun', iconSize: 18, color: this.palette.warning })
          Text(this.tomorrowLabel()).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
            .fontColor(this.palette.ink).layoutWeight(1).maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis })
          Text(this.tomorrow().summary).fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
          AppIcon({ name: 'chevron', iconSize: 13, color: this.palette.muted })
        }.width('100%')
        if (this.tomorrow().courses.length > 0) {
          Row({ space: 12 }) {
            Text(this.tomorrow().courses[0].startTime).fontSize(20).fontWeight(FontWeight.Bold).fontColor(this.palette.courseInk)
            Column({ space: 2 }) {
              Text(this.tomorrow().courses[0].title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
                .fontColor(this.palette.ink).width('100%').maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis })
              Text(this.tomorrow().courses[0].location.length > 0 ? `第一节 · ${this.tomorrow().courses[0].location}` : '第一节')
                .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
                .maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis })
            }.layoutWeight(1).alignItems(HorizontalAlign.Start)
          }.width('100%')
        } else if (this.tomorrow().leadTask !== null) {
          // 明天没有课：直接展示第一项待办，与 iOS 明日预告一致。
          Row({ space: 12 }) {
            Text(this.tomorrow().leadTask?.time ?? '').fontSize(20).fontWeight(FontWeight.Bold).fontColor(this.palette.accent)
            Column({ space: 2 }) {
              Text(this.tomorrow().leadTask?.title ?? '').fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium)
                .fontColor(this.palette.ink).width('100%').maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis })
              Text(this.tomorrowLeadCaption()).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
                .maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis })
            }.layoutWeight(1).alignItems(HorizontalAlign.Start)
          }.width('100%')
        } else {
          Text('明天没有课，也没有定时待办，可以提前安排复习。')
            .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
        }
      }.width('100%').alignItems(HorizontalAlign.Start)
    }.width('100%').padding(this.palette.cardInset).backgroundColor(this.palette.surface)
      .borderRadius(this.palette.cardRadius).border({ width: 0.5, color: this.palette.line })
      .accessibilityText(`${this.tomorrowLabel()}，${this.tomorrow().summary}${this.tomorrowLeadSpeech()}，打开计划`)
      .onClick(() => this.onOpenPlan('tomorrow'))
  }

  build() {
    Scroll(this.scroller) {
      Column({ space: MobileRootLayout.sectionGap }) {
        Column({ space: 6 }) {
          Text(this.greeting()).fontSize(15).fontWeight(FontWeight.Medium).fontColor(this.palette.accent)
            .width('100%').maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis })
          Row({ space: 9 }) {
            Text('今日').fontSize(MobileRootLayout.titleSize).fontWeight(FontWeight.Bold).fontColor(this.palette.ink)
              .layoutWeight(1).accessibilityGroup(true)
            Button({ type: ButtonType.Circle }) {
              AppIcon({ name: 'plus', iconSize: 22, color: this.palette.accent })
            }.width(MobileRootLayout.controlHeight).height(MobileRootLayout.controlHeight).backgroundColor(this.palette.surface)
              .border({ width: 0.5, color: this.palette.line })
              .shadow({ radius: 10, color: this.palette.shadowSoft, offsetX: 0, offsetY: 2 })
              .accessibilityText('添加待办，记一件事').onClick(() => this.openCapture())
            Button({ type: ButtonType.Circle }) {
              Text(Array.from(this.user.display_name.trim())[0] ?? '我')
                .fontSize(17).fontWeight(FontWeight.Bold).fontColor(this.palette.onAccent)
            }.width(MobileRootLayout.controlHeight).height(MobileRootLayout.controlHeight).backgroundColor(this.palette.rootPrimary)
              .shadow({ radius: 12, color: this.palette.shadowRaised, offsetX: 0, offsetY: 3 })
              .accessibilityText('打开个人设置').onClick(() => this.onOpenProfile())
          }.width('100%')
          Flex({ wrap: FlexWrap.Wrap, alignItems: ItemAlign.Center }) {
            Text(this.dateLabel()).fontSize(16).fontColor(this.palette.secondary).margin({ right: 9 })
            TodayWeatherBadge({ baseUrl: this.baseUrl, token: this.token, active: this.active, nowMs: this.nowMs,
              accountScope: `${this.user.user_id}|${this.user.school ?? ''}|${this.user.campus ?? ''}` })
          }.width('100%')
        }.width('100%').alignItems(HorizontalAlign.Start)
        Row({ space: 8 }) {
          this.Metric(() => this.courseMetricLabel(), () => this.todayCourseCount(), 'book', () => this.palette.courseInk, () => this.onOpenTimetable())
          this.Metric(() => '今日待办', () => this.todayTaskProgress(), 'tasks', () => this.palette.accent, () => this.onOpenPlan('today-tasks'))
          this.Metric(() => '已逾期', () => this.overdueCount(), 'clock',
            () => this.overdueCount() === '0' ? this.palette.success : this.palette.warning, () => this.onOpenPlan('overdue-tasks'))
        }.width('100%')
        if (this.coursePhase !== 'ready' || this.taskPhase !== 'ready' ||
          (this.courseReadAt > 0 && !hasFreshEvidence(this.courseEvidence, this.nowMs))) { this.Sources() }
        if (this.errorText.length > 0) {
          Column({ space: 8 }) {
            Text(this.errorText).fontSize(this.palette.metaSize).fontColor(this.palette.danger).width('100%')
              .wordBreak(WordBreak.BREAK_WORD)
            Button(this.loading ? '正在更新…' : '重新加载').fontSize(this.palette.metaSize).fontColor(this.palette.danger)
              .width('100%').constraintSize({ minHeight: 48 }).backgroundColor(Color.Transparent)
              .enabled(!this.loading).onClick(() => this.loadToday())
          }.width('100%').padding(this.palette.cardInset).backgroundColor(this.palette.dangerSoft).borderRadius(this.palette.cardRadius)
        }
        if (this.loading && this.courses.length === 0 && this.overview.tasks.length === 0) {
          AppSkeleton({ rows: 3, label: '正在读取今日安排' })
        } else if (this.agenda().next !== null) {
          this.NextCard(() => this.agenda().next)
        }
        Column({ space: 8 }) {
          this.SectionTitle('今日日程', '查看日历')
          if (this.groups().upcoming.length > 0) {
            this.TimelineList(() => this.groups().upcoming)
          } else {
            Text(this.loading ? '正在更新日程…' : (this.coursePhase !== 'ready' || this.taskPhase !== 'ready' ?
              '日程尚未完整读取，请重试。' : '暂无接下来的定时安排'))
              .fontSize(this.palette.bodySize).fontColor(this.palette.quiet).width('100%').padding(this.palette.cardInset)
              .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
              .wordBreak(WordBreak.BREAK_WORD)
          }
          if (this.groups().overdue.length > 0) {
            Text(`已逾期 ${this.groups().overdue.length} 项`).fontSize(this.palette.bodySize)
              .fontWeight(FontWeight.Medium).fontColor(this.palette.warning).width('100%')
            this.TimelineList(() => this.groups().overdue)
          }
          if (this.groups().earlier.length > 0) {
            Button({ type: ButtonType.Normal }) {
              Row({ space: 8 }) {
                Text(`早些时候 · ${this.groups().earlier.length} 项`).fontSize(this.palette.bodySize).fontColor(this.palette.quiet).layoutWeight(1)
                Text(this.earlierExpanded ? '收起' : '展开').fontSize(this.palette.metaSize).fontColor(this.palette.accent)
              }.width('100%')
            }.width('100%').constraintSize({ minHeight: 48 }).padding(12).backgroundColor(this.palette.surface)
              .borderRadius(this.palette.controlRadius).onClick(() => this.earlierExpanded = !this.earlierExpanded)
            if (this.earlierExpanded) { this.TimelineList(() => this.groups().earlier) }
          }
          if (this.agenda().allDay.length > 0) {
            Text('今天 · 未指定时刻').fontSize(this.palette.metaSize).fontColor(this.palette.quiet).width('100%')
            Column() {
              ForEach(this.agenda().allDay, (task: PlanningTask) => {
                this.TaskRow(task, '全天事项，未占用具体时段')
              }, (task: PlanningTask) => `${task.task_id}-${task.status}`)
            }.width('100%').backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
          }
        }.width('100%')
        if (this.showsTomorrow()) { this.TomorrowCard() }
        StudyToolkitCards({ baseUrl: this.baseUrl, token: this.token, refreshKey: this.refreshKey, active: this.active })
        this.FocusEntry()
        this.FreeTimeHint()
        if (this.agenda().unscheduled.length > 0 || this.taskPhase !== 'ready') {
        Column({ space: 8 }) {
          this.SectionTitle('待安排', '全部待办', 'tasks')
          if (this.agenda().unscheduled.length > 0) {
            Column() {
              ForEach(this.agenda().unscheduled.slice(0, 5), (task: PlanningTask) => {
                this.TaskRow(task, this.taskUnscheduledLabel(task))
              }, (task: PlanningTask) => `${task.task_id}-${task.status}`)
            }.width('100%').backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
            if (this.agenda().unscheduled.length > 5) {
              Text(`还有 ${this.agenda().unscheduled.length - 5} 项，可在全部待办中查看`)
                .fontSize(this.palette.metaSize).fontColor(this.palette.quiet).width('100%')
            }
          } else {
            Text(this.loading ? '正在读取待办…' : (this.taskPhase !== 'ready' ? '待办尚未完整读取，请重试。' : '暂无待安排事项'))
              .fontSize(this.palette.bodySize).fontColor(this.palette.quiet).width('100%').padding(this.palette.cardInset)
              .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
          }
        }.width('100%')
        }
        if (this.activePlans().length > 0 || this.loading || this.taskPhase !== 'ready') {
        Column({ space: 12 }) {
          this.SectionTitle('目标进展', '查看全部', 'goals')
          if (this.activePlans().length > 0) {
            ForEach(this.activePlans().slice(0, 3), (plan: PlanSummary) => {
              this.PlanProgressCard(plan)
            }, (plan: PlanSummary) => `${plan.plan_id}-${plan.status}-${plan.progress}-${plan.completed_count}`)
          } else {
            Text(this.loading ? '正在读取计划…' : '计划尚未读取，请重试。')
              .fontSize(this.palette.bodySize).fontColor(this.palette.quiet).width('100%').padding(this.palette.cardInset)
              .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius).wordBreak(WordBreak.BREAK_WORD)
          }
        }.width('100%')
        }
        if (this.coursePhase === 'ready' && this.taskPhase === 'ready' &&
          hasFreshEvidence(this.courseEvidence, this.nowMs)) { this.Sources() }
      }.width('100%').alignItems(HorizontalAlign.Start)
        .padding({ left: this.palette.pageInset, right: this.palette.pageInset, top: MobileRootLayout.topInset, bottom: 24 })
    }.width('100%').height('100%')
      .linearGradient({ direction: GradientDirection.Bottom,
        colors: [[this.palette.rootWash, 0], [this.palette.canvas, MobileRootLayout.washEnd], [this.palette.canvas, 1]] })
      .scrollBar(BarState.Off).align(Alignment.TopStart)
  }
}
