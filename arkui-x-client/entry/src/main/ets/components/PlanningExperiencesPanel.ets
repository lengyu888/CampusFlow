import { CampusFlowApi } from '../services/CampusFlowApi';
import { ExperienceItem, ExperienceObservation, ExperienceSource } from '../model/ExperienceModels';
import { PlanningExperiencesController, ExperienceState, defaultExperienceState, experienceFeedbackLabel, experienceStatusLabel } from '../utils/PlanningExperiences';
import { ThemePalette, themePalette } from '../theme/ThemePalette';
import { FeedbackPanel } from './FeedbackPanel';
import { InfoDisclosure } from './InfoDisclosure';
import { formatPlanDateTime } from '../utils/PlanPresentation';

@Component
export struct PlanningExperiencesPanel {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('connectionChanged') @Prop baseUrl: string;
  @Watch('connectionChanged') @Prop token: string;
  @Watch('connectionChanged') @Prop userId: string;
  @Watch('activityChanged') @Prop active: boolean = true;
  @Watch('refreshChanged') @Prop refreshKey: string = '';
  @State private state: ExperienceState = defaultExperienceState();
  private controller: PlanningExperiencesController | null = null;
  private alive: boolean = false;

  aboutToAppear(): void { this.alive = true; this.connectionChanged(); }
  aboutToDisappear(): void { this.alive = false; this.controller?.dispose(); this.controller = null; }
  private instance(): PlanningExperiencesController {
    if (this.controller === null) {
      this.controller = new PlanningExperiencesController(new CampusFlowApi(this.baseUrl, this.token), (state: ExperienceState) => {
        if (this.alive) { this.state = state; }
      });
    }
    return this.controller;
  }
  private connectionChanged(): void {
    if (!this.alive) { return; }
    this.instance().configure(`${this.baseUrl}|${this.userId}|${this.token}`, new CampusFlowApi(this.baseUrl, this.token));
    this.instance().setActive(this.active);
  }
  private activityChanged(): void { if (this.alive) { this.instance().setActive(this.active); } }
  private refreshChanged(): void { if (this.alive && this.active) { this.instance().load(); } }
  private editable(): boolean {
    return this.active && this.state.snapshot !== null && this.controller !== null && this.controller.editable();
  }
  private canFeedback(): boolean {
    return this.active && this.state.snapshot !== null && this.controller !== null && this.controller.canFeedback();
  }
  private busy(): boolean { return this.state.phase === 'loading' || this.state.phase === 'saving'; }
  private items(): ExperienceItem[] { return this.state.snapshot?.items ?? []; }
  private observations(): ExperienceObservation[] { return this.state.snapshot?.observations ?? []; }
  private sources(): ExperienceSource[] { return this.state.snapshot?.sources ?? []; }
  private summary(): string {
    if (this.state.snapshot === null) { return '默认关闭，明确反馈后才积累规划经验'; }
    const snapshot = this.state.snapshot;
    return `${snapshot.enabled ? snapshot.memory_enabled ? '已开启' : '长期记忆已关闭，经验暂停使用与积累' : '已关闭'} · ${snapshot.items.length} 条经验 · ${snapshot.observations.length} 条反馈`;
  }
  private sourceSelected(id: string): boolean { return this.state.draft.source?.record_id === id; }
  private observationEditable(item: ExperienceObservation): boolean {
    return this.canFeedback() && this.sources().some((source: ExperienceSource) => source.record_id === item.record_id);
  }

  @Builder
  private ExperienceCard(item: ExperienceItem) {
    Column({ space: 10 }) {
      Text(`${item.scope_label} · ${item.target_minutes} 分钟`).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
      Text(experienceStatusLabel(item.status)).fontSize(this.palette.metaSize).fontColor(item.status === 'confirmed' ? this.palette.accent : this.palette.warning).width('100%')
      Text(item.summary).fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
      Text(`证据：${item.sample_count} 个独立任务 · ${item.day_count} 个自然日；合适 ${item.suitable_count} · 太长 ${item.too_long_count} · 太短 ${item.too_short_count} · 不确定 ${item.unknown_count}`)
        .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      Text(`更新于 ${formatPlanDateTime(item.updated_at)} · 证据有效期至 ${formatPlanDateTime(item.expires_at)}`)
        .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      if (item.status === 'candidate' || item.status === 'needs_review') {
        if (this.state.confirmId === item.experience_id) {
          Text('仅确认当前证据。来源修正、删除或过期后会重新核对；不会写入学习偏好或自动更改计划。').fontSize(this.palette.metaSize).fontColor(this.palette.warning).width('100%')
          Button('确认当前证据可作规划建议').width('100%').constraintSize({ minHeight: 48 }).fontColor(this.palette.onAccent).backgroundColor(this.palette.accent)
            .borderRadius(this.palette.controlRadius).enabled(this.canFeedback()).onClick(() => this.instance().confirm())
          Button('暂不确认').constraintSize({ minHeight: 44 }).onClick(() => this.instance().cancelConfirmations())
        } else {
          Button('核对并确认…').width('100%').constraintSize({ minHeight: 44 }).fontColor(this.palette.accent).backgroundColor(this.palette.accentSoft)
            .borderRadius(this.palette.controlRadius).enabled(this.canFeedback() && item.sample_count >= 3 && item.day_count >= 2).onClick(() => this.instance().askConfirm(item.experience_id))
        }
      }
      if (this.state.confirmDeleteId === item.experience_id) {
        Text('将删除这条经验及其反馈证据，停止用于后续规划；原任务和专注记录保留。').fontSize(this.palette.metaSize).fontColor(this.palette.danger).width('100%')
        Button('确认删除这条经验与反馈').width('100%').constraintSize({ minHeight: 48 }).fontColor(this.palette.danger).backgroundColor(this.palette.dangerSoft)
          .enabled(this.editable()).onClick(() => this.instance().delete())
        Button('保留经验').constraintSize({ minHeight: 44 }).onClick(() => this.instance().cancelConfirmations())
      } else {
        Button('删除这条经验…').constraintSize({ minHeight: 44 }).fontColor(this.palette.danger).backgroundColor(Color.Transparent)
          .enabled(this.editable()).onClick(() => this.instance().askDelete(item.experience_id))
      }
    }.width('100%').padding(this.palette.cardInset).alignItems(HorizontalAlign.Start).backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
  }

  @Builder
  private ObservationCard(item: ExperienceObservation) {
    Column({ space: 8 }) {
      Text(item.task_title).fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
      Text(`反馈感受：${experienceFeedbackLabel(item.feedback)} · 目标 ${item.target_minutes} 分钟 · ${formatPlanDateTime(item.observed_at)}`)
        .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      Row({ space: 8 }) {
        Button('修正感受').layoutWeight(1).constraintSize({ minHeight: 44 }).fontColor(this.palette.accent).backgroundColor(this.palette.accentSoft)
          .enabled(this.observationEditable(item)).onClick(() => this.instance().startCorrection(item.observation_id))
        Button('移除反馈…').layoutWeight(1).constraintSize({ minHeight: 44 }).fontColor(this.palette.danger).backgroundColor(this.palette.dangerSoft)
          .enabled(this.editable()).onClick(() => this.instance().askDeleteFeedback(item.observation_id))
      }.width('100%')
      if (this.state.confirmDeleteFeedbackId === item.observation_id) {
        Text('移除这条反馈后，相关经验会重新统计，可能需要重新确认或退出规划建议。').fontSize(this.palette.metaSize).fontColor(this.palette.danger).width('100%')
        Button('确认移除这条反馈').width('100%').constraintSize({ minHeight: 48 }).fontColor(this.palette.danger).backgroundColor(this.palette.dangerSoft)
          .enabled(this.editable()).onClick(() => this.instance().deleteFeedback())
        Button('保留反馈').constraintSize({ minHeight: 44 }).onClick(() => this.instance().cancelConfirmations())
      }
    }.width('100%').padding(this.palette.cardInset).alignItems(HorizontalAlign.Start).backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
  }

  build() {
    Column({ space: 16 }) {
      Text('规划经验').fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      Text(this.summary()).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      InfoDisclosure({ title: '规划经验如何形成？', message: '默认关闭，需先开启长期记忆，再单独开启经验积累。开启不会自动回填历史专注。只统计你对真实已结束专注记录的明确反馈：最近30天、同一计划或里程碑且目标时长相同，至少3个独立任务和2个自然日才形成候选；无计划的任务只在自身范围观察。同一任务多个片段不增加任务数。不确定不代表失败，时长反馈不代表学习质量或因果。候选和待核对经验不用于规划；已确认经验仅在相关规划中作为建议，不写个人偏好、任务或日程。关闭停止使用和积累，仍可移除已存反馈。' })
      if (this.state.message.length > 0) {
        FeedbackPanel({ kind: this.busy() ? 'loading' : this.state.phase === 'unknown' ? 'unknown' : this.state.phase === 'stale' ? 'warning' : this.state.phase === 'error' ? 'error' : 'info',
          title: this.state.phase === 'unknown' ? '经验操作结果待核对' : '规划经验状态', message: this.state.message })
      }
      Row({ space: 12 }) {
        Column({ space: 4 }) {
          Text('积累并使用规划经验').fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%')
          Text(this.state.snapshot?.memory_enabled === true ? '独立开关，切换立即保存' : '请先开启长期记忆，已有经验仍可删除')
            .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
        }.layoutWeight(1).alignItems(HorizontalAlign.Start)
        Toggle({ type: ToggleType.Switch, isOn: this.state.snapshot?.enabled ?? false }).selectedColor(this.palette.accent)
          .enabled(this.editable() && (this.state.snapshot?.memory_enabled === true || this.state.snapshot?.enabled === true))
          .onChange((enabled: boolean) => this.instance().setEnabled(enabled)).accessibilityText('开启或关闭独立规划经验，需先开启长期记忆')
      }.width('100%').constraintSize({ minHeight: 48 })
      Button('刷新经验与可反馈记录').width('100%').constraintSize({ minHeight: 44 }).fontColor(this.palette.accent).backgroundColor(this.palette.accentSoft)
        .borderRadius(this.palette.controlRadius).enabled(!this.busy()).onClick(() => this.instance().load())
      if (this.state.phase === 'unknown' || this.state.canRetry) {
        Button('使用原操作重试核对').width('100%').constraintSize({ minHeight: 48 }).fontColor(this.palette.accent).backgroundColor(this.palette.accentSoft)
          .borderRadius(this.palette.controlRadius).enabled(this.state.canRetry && !this.busy()).onClick(() => this.instance().retry())
      }
      Divider().color(this.palette.line).strokeWidth(0.5)
      Text('对已结束专注反馈').fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      Text('执行事实由任务与已结束专注记录提供；“合适、太长、太短、不确定”是你对目标时长的主观感受。选择记录并保存才会计入反馈。')
        .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      if (this.sources().length === 0) {
        Text('当前没有可反馈的已结束专注记录。开启后完成专注，再刷新查看。').fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      }
      ForEach(this.sources(), (source: ExperienceSource) => {
        Button(`${this.sourceSelected(source.record_id) ? '已选 · ' : ''}${source.task_title} · 目标 ${source.target_minutes} 分钟 · ${formatPlanDateTime(source.ended_at)}`)
          .width('100%').constraintSize({ minHeight: 48 }).fontColor(this.sourceSelected(source.record_id) ? this.palette.accent : this.palette.ink)
          .backgroundColor(this.sourceSelected(source.record_id) ? this.palette.accentSoft : this.palette.field).borderRadius(this.palette.controlRadius)
          .enabled(this.canFeedback()).onClick(() => this.instance().selectSource(source.record_id))
      }, (source: ExperienceSource) => source.record_id)
      Flex({ wrap: FlexWrap.Wrap }) {
        ForEach(['suitable', 'too_long', 'too_short', 'unknown'], (value: string) => {
          Button(`${experienceFeedbackLabel(value)}${this.state.draft.feedback === value ? ' · 已选' : ''}`).constraintSize({ minHeight: 44 })
            .fontColor(this.state.draft.feedback === value ? this.palette.accent : this.palette.secondary)
            .backgroundColor(this.state.draft.feedback === value ? this.palette.accentSoft : this.palette.field)
            .borderRadius(this.palette.controlRadius).margin({ right: 8, bottom: 8 }).enabled(this.canFeedback()).onClick(() => this.instance().selectFeedback(value))
        }, (value: string) => value)
      }.width('100%')
      Button('保存反馈或修正').width('100%').constraintSize({ minHeight: 48 }).fontColor(this.palette.onAccent).backgroundColor(this.palette.accent)
        .borderRadius(this.palette.controlRadius).enabled(this.canFeedback() && this.state.draft.source !== null && this.state.draft.feedback.length > 0)
        .onClick(() => this.instance().saveFeedback())
      Divider().color(this.palette.line).strokeWidth(0.5)
      Text('经验与证据分布').fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      if (this.state.snapshot !== null && this.items().length === 0) {
        Text('还没有经验。反馈达到证据门槛后会显示候选，由你核对确认。').fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      }
      // Keys cover every displayed field so a confirmed or corrected entry is rebuilt (same failure as BUG-09).
      ForEach(this.items(), (item: ExperienceItem) => { this.ExperienceCard(item) }, (item: ExperienceItem) => JSON.stringify(item))
      Text('可修正与撤回的反馈').fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      ForEach(this.observations(), (item: ExperienceObservation) => { this.ObservationCard(item) }, (item: ExperienceObservation) => JSON.stringify(item))
      if (this.state.confirmClear) {
        Text('清空将删除所有规划经验和反馈，保持经验启停状态。原任务、专注记录和个人偏好保留。').fontSize(this.palette.bodySize).fontColor(this.palette.danger).width('100%')
        Button('确认清空全部经验与反馈').width('100%').constraintSize({ minHeight: 48 }).fontColor(this.palette.danger).backgroundColor(this.palette.dangerSoft)
          .enabled(this.editable()).onClick(() => this.instance().clear())
        Button('保留经验与反馈').constraintSize({ minHeight: 44 }).onClick(() => this.instance().cancelConfirmations())
      } else {
        Button('清空全部经验与反馈…').width('100%').constraintSize({ minHeight: 44 }).fontColor(this.palette.danger).backgroundColor(Color.Transparent)
          .enabled(this.editable() && (this.items().length > 0 || this.observations().length > 0)).onClick(() => this.instance().askClear())
      }
    }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset).backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
  }
}
