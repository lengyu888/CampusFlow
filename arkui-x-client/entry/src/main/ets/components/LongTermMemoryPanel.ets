import { CampusFlowApi } from '../services/CampusFlowApi';
import { MemoryItem, MemoryGoalMergeGroup } from '../model/MemoryModels';
import { LongTermMemoryController, MemoryState, MemoryDraft, MemoryIssue, defaultMemoryState, memoryKeyLabel, memoryDisplayValue, memoryLifecycleLabel, memoryCardKey } from '../utils/LongTermMemory';
import { ThemePalette, themePalette } from '../theme/ThemePalette';
import { FeedbackPanel } from './FeedbackPanel';
import { InfoDisclosure } from './InfoDisclosure';
import { formatPlanDateTime } from '../utils/PlanPresentation';
import { MemoryChangesPanel } from './MemoryChangesPanel';

@Component
export struct LongTermMemoryPanel {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('connectionChanged') @Prop baseUrl: string;
  @Watch('connectionChanged') @Prop token: string;
  @Watch('connectionChanged') @Prop userId: string;
  @Watch('activityChanged') @Prop active: boolean = true;
  onApplied: () => void = () => {};
  @State private state: MemoryState = defaultMemoryState();
  private controller: LongTermMemoryController | null = null;
  private alive: boolean = false;

  aboutToAppear(): void { this.alive = true; this.connectionChanged(); }
  aboutToDisappear(): void { this.alive = false; this.controller?.dispose(); this.controller = null; }
  private instance(): LongTermMemoryController {
    if (this.controller === null) {
      this.controller = new LongTermMemoryController(new CampusFlowApi(this.baseUrl, this.token), (state: MemoryState) => {
        if (this.alive) {
          const applied = state.phase === 'applied' && this.state.phase !== 'applied';
          this.state = state; if (applied) { this.onApplied(); }
        }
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
  private editable(): boolean {
    // Subscribe each control to the published snapshot, even before the first load.
    return this.active && this.state.snapshot !== null && this.controller !== null && this.controller.editable();
  }
  private busy(): boolean { return this.state.phase === 'loading' || this.state.phase === 'saving' || this.state.mergeLoading; }
  private items(): MemoryItem[] { return this.state.snapshot?.items ?? []; }
  private summary(): string {
    if (this.state.snapshot === null) { return '默认关闭，开启后可记住稳定的个人偏好'; }
    return `${this.state.snapshot.enabled ? '已开启' : '已关闭'} · ${this.state.snapshot.items.length} 条记忆`;
  }
  private editField(field: string, value: string): void {
    const draft: MemoryDraft = { memoryId: this.state.draft.memoryId, key: this.state.draft.key, value: this.state.draft.value };
    if (field === 'key') {
      draft.key = value;
      draft.value = value === 'session_minutes' ? '50' : value === 'daily_minutes' ? '120' : value === 'preferred_period' ? 'morning' : value === 'response_style' ? 'concise' : '';
    } else {
      if (draft.value === value) { return; }
      draft.value = value;
    }
    this.instance().edit(draft);
  }
  private choices(): string[] { return this.state.draft.key === 'preferred_period' ? ['morning', 'afternoon', 'evening'] : ['concise', 'detailed', 'examples_first']; }

  @Builder
  private GoalMergeCard(group: MemoryGoalMergeGroup) {
    Column({ space: 10 }) {
      Text(group.can_merge ? '可核对后合并' : '疑似相关，仅供核对').fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      Text(group.canonical_value).fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
      ForEach(group.items, (item: MemoryItem) => {
        Column({ space: 6 }) {
          Text(item.value).fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
          Text(`记录 ${item.memory_id} · ${memoryLifecycleLabel(item)}`).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
          Text(`来源：${item.origin === 'manual' ? '手动保存' : item.source_session_id ?? '原对话'}\n原文：${item.source_excerpt || '无对话原文'}`)
            .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
          if (item.review_at || item.expires_at) {
            Text(`复核：${item.review_at ?? '未设置'} · 到期：${item.expires_at ?? '未设置'}`)
              .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
          }
          if (group.can_merge) {
            Button(`选择保留此记录${this.state.keepMemoryId === item.memory_id ? ' · 已选' : ''}`)
              .constraintSize({ minHeight: 44 }).enabled(this.editable()).onClick(() => this.instance().askGoalMerge(group.memory_ids[0], item.memory_id))
          }
        }.width('100%').alignItems(HorizontalAlign.Start)
      }, (item: MemoryItem) => item.memory_id)
      if (group.can_merge && this.state.confirmMergeId === group.memory_ids[0]) {
        Text(`确认将以上目标合并，并保留记录 ${this.state.keepMemoryId}？全部来源与有效约束由服务器保留。`)
          .fontSize(this.palette.metaSize).fontColor(this.palette.warning).width('100%')
        Button('确认合并这些目标').constraintSize({ minHeight: 44 }).enabled(this.editable()).onClick(() => this.instance().confirmGoalMerge())
        Button('暂不合并').constraintSize({ minHeight: 44 }).onClick(() => this.instance().cancelGoalMerge())
      }
    }.width('100%').padding(this.palette.cardInset).alignItems(HorizontalAlign.Start)
      .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
  }

  @Builder
  private MemoryCard(item: MemoryItem) {
    Column({ space: 10 }) {
      Row({ space: 8 }) {
        Text(memoryKeyLabel(item.key)).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).layoutWeight(1)
        Text(memoryLifecycleLabel(item)).fontSize(this.palette.metaSize)
          .fontColor(item.status === 'pending' ? this.palette.warning : this.palette.secondary)
      }.width('100%')
      Text(memoryDisplayValue(item.key, item.value)).fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
      Text(`${item.origin === 'manual' ? '手动保存' : '来自对话'} · ${formatPlanDateTime(item.updated_at)}`)
        .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      if (item.source_excerpt.length > 0) {
        Text(`原文：${item.source_excerpt}`).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
      }
      if (item.status === 'pending') {
        Text('确认后才会用于后续回答；不准确时可修改或删除。').fontSize(this.palette.metaSize).fontColor(this.palette.warning).width('100%')
        Button('确认这条记忆').width('100%').constraintSize({ minHeight: 44 }).fontColor(this.palette.accent)
          .backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius).enabled(this.editable())
          .onClick(() => this.instance().confirm(item.memory_id))
      }
      if (item.status === 'active' && item.approval_status === 'accepted' && item.lifecycle_status === 'needs_review') {
        Text('这条记忆需要本人复核，确认前不会作为确定约束。').fontSize(this.palette.metaSize).fontColor(this.palette.warning).width('100%')
        Button('确认仍然有效').width('100%').constraintSize({ minHeight: 44 }).fontColor(this.palette.accent)
          .backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius).enabled(this.editable())
          .onClick(() => this.instance().review(item.memory_id))
      }
      if (item.lifecycle_status === 'expired') {
        Text('已停止用于回答或规划。需要重新明确适用范围，复核不会自动续期。').fontSize(this.palette.metaSize).fontColor(this.palette.warning).width('100%')
      }
      Row({ space: 10 }) {
        Button('修改').layoutWeight(1).constraintSize({ minHeight: 44 }).fontColor(this.palette.accent)
          .backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius).enabled(this.editable()).onClick(() => this.instance().startEdit(item.memory_id))
        Button('删除…').layoutWeight(1).constraintSize({ minHeight: 44 }).fontColor(this.palette.danger)
          .backgroundColor(this.palette.dangerSoft).borderRadius(this.palette.controlRadius).enabled(this.editable()).onClick(() => this.instance().askDelete(item.memory_id))
      }.width('100%')
      if (this.state.confirmDeleteId === item.memory_id) {
        Text('删除后这条记忆不再使用；未来的新对话仍可形成新的记忆。').fontSize(this.palette.metaSize).fontColor(this.palette.danger).width('100%')
        Button('确认删除这条记忆').width('100%').constraintSize({ minHeight: 48 }).fontColor(this.palette.danger)
          .backgroundColor(this.palette.dangerSoft).enabled(this.editable()).onClick(() => this.instance().delete())
        Button('保留').constraintSize({ minHeight: 44 }).onClick(() => this.instance().cancelDelete())
      }
    }.width('100%').padding(this.palette.cardInset).alignItems(HorizontalAlign.Start)
      .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
  }

  build() {
    Column({ space: 16 }) {
      Text('长期记忆').fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      Text(this.summary()).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      InfoDisclosure({ title: '长期记忆如何使用？', message: '开启后，助手会从成功提交的对话中记住稳定偏好；健康等敏感信息、歧义或与手动设置冲突的内容须先确认。待确认内容不会用于回答。当次要求、手动学习偏好和实际课程安排优先。长期记忆与上方手动学习偏好独立。关闭后停止使用与提炼，已保存内容仍可管理；清空保持启停状态。删除会话会移除来自该会话的自动记忆，手动保存的记忆保留。' })
      if (this.state.message.length > 0) {
        FeedbackPanel({ kind: this.busy() ? 'loading' : this.state.phase === 'unknown' ? 'unknown' : this.state.phase === 'stale' ? 'warning' : this.state.phase === 'error' ? 'error' : 'info',
          title: this.state.phase === 'unknown' ? '记忆操作结果待核对' : '长期记忆状态', message: this.state.message })
      }
      Row({ space: 12 }) {
        Column({ space: 4 }) {
          Text('使用长期记忆').fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%')
          Text('切换后立即保存').fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
        }.layoutWeight(1).alignItems(HorizontalAlign.Start)
        Toggle({ type: ToggleType.Switch, isOn: this.state.snapshot?.enabled ?? false }).selectedColor(this.palette.accent)
          .enabled(this.editable()).onChange((enabled: boolean) => this.instance().setEnabled(enabled)).accessibilityText('开启或关闭长期记忆，切换后立即保存')
      }.width('100%').constraintSize({ minHeight: 48 })
      if (this.state.phase === 'unknown' || this.state.canRetry) {
        Button('使用原操作重试核对').width('100%').constraintSize({ minHeight: 48 }).fontColor(this.palette.accent)
          .backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius).enabled(this.state.canRetry && !this.busy()).onClick(() => this.instance().retry())
      }
      Button('刷新记忆，保留未保存内容').width('100%').constraintSize({ minHeight: 44 }).fontColor(this.palette.accent)
        .backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius).enabled(!this.busy()).onClick(() => this.instance().load())
      MemoryChangesPanel({ baseUrl: this.baseUrl, token: this.token, userId: this.userId, active: this.active,
        refreshKey: `${this.state.snapshot?.revision ?? -1}`, onApplied: () => { this.instance().load(); this.onApplied(); } })
      Button('核对重复目标').constraintSize({ minHeight: 44 }).enabled(this.editable()).onClick(() => this.instance().loadGoalMerges())
      if (this.state.mergeMessage.length > 0) {
        Text(this.state.mergeMessage).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      }
      if (this.state.mergeUnknown) {
        Button('使用原合并操作重试核对').constraintSize({ minHeight: 44 }).enabled(!this.busy()).onClick(() => this.instance().retryGoalMerge())
      }
      if (this.state.goalMerges !== null) {
        ForEach(this.state.goalMerges.groups, (group: MemoryGoalMergeGroup) => { this.GoalMergeCard(group) }, (group: MemoryGoalMergeGroup) => group.memory_ids.join('|'))
      }
      if (this.state.snapshot !== null && this.items().length === 0) {
        Text('还没有长期记忆。可手动保存；开启后也可从后续对话中提炼。').fontSize(this.palette.bodySize).fontColor(this.palette.secondary).width('100%')
      }
      // The key carries every displayed field: a key of memory_id alone lets ArkUI reuse the old card after an edit,
      // so the card kept showing the previous value until restart (BUG-09).
      ForEach(this.items(), (item: MemoryItem) => { this.MemoryCard(item) }, (item: MemoryItem) => memoryCardKey(item))
      Divider().color(this.palette.line).strokeWidth(0.5)
      Text(this.state.draft.memoryId.length > 0 ? '修改记忆' : '手动保存记忆').fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      Flex({ wrap: FlexWrap.Wrap }) {
        ForEach(['long_term_goal', 'session_minutes', 'daily_minutes', 'preferred_period', 'response_style', 'health'], (key: string) => {
          Button(`${memoryKeyLabel(key)}${this.state.draft.key === key ? ' · 已选' : ''}`).constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize)
            .fontColor(this.state.draft.key === key ? this.palette.accent : this.palette.secondary)
            .backgroundColor(this.state.draft.key === key ? this.palette.accentSoft : this.palette.field)
            .borderRadius(this.palette.controlRadius).margin({ right: 8, bottom: 8 }).enabled(this.editable()).onClick(() => this.editField('key', key))
        }, (key: string) => key)
      }.width('100%')
      if (this.state.draft.key === 'preferred_period' || this.state.draft.key === 'response_style') {
        Flex({ wrap: FlexWrap.Wrap }) {
          ForEach(this.choices(), (value: string) => {
            Button(`${memoryDisplayValue(this.state.draft.key, value)}${this.state.draft.value === value ? ' · 已选' : ''}`)
              .constraintSize({ minHeight: 44 }).fontColor(this.state.draft.value === value ? this.palette.accent : this.palette.secondary)
              .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).margin({ right: 8, bottom: 8 })
              .enabled(this.editable()).onClick(() => this.editField('value', value))
          }, (value: string) => value)
        }.width('100%')
      } else if (this.state.draft.key === 'session_minutes' || this.state.draft.key === 'daily_minutes') {
        TextInput({ text: this.state.draft.value, placeholder: '1–1440 分钟' }).type(InputType.Number).constraintSize({ minHeight: 48 })
          .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).fontSize(this.palette.bodySize)
          .enabled(this.editable()).onChange((value: string) => this.editField('value', value)).accessibilityText(`${memoryKeyLabel(this.state.draft.key)}，1至1440分钟`)
      } else {
        TextArea({ text: this.state.draft.value, placeholder: '填写你希望记住的内容，最多240字' }).constraintSize({ minHeight: 96 })
          .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius).fontSize(this.palette.bodySize)
          .enabled(this.editable()).onChange((value: string) => this.editField('value', value)).accessibilityText(memoryKeyLabel(this.state.draft.key))
      }
      if (this.state.draft.key === 'health') {
        Text('健康信息由你主动保存即视为确认；请只填写希望用于后续建议的必要内容。').fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      }
      ForEach(this.state.issues, (issue: MemoryIssue) => {
        Text(issue.message).fontSize(this.palette.metaSize).fontColor(this.palette.danger).width('100%')
      }, (issue: MemoryIssue) => `${issue.field}|${issue.message}`)
      Button(this.state.draft.memoryId.length > 0 ? '保存修改' : '保存这条记忆').width('100%').constraintSize({ minHeight: 48 }).fontSize(this.palette.bodySize)
        .fontColor(this.palette.onAccent).backgroundColor(this.palette.accent).borderRadius(this.palette.controlRadius)
        .enabled(this.editable() && this.state.dirty).onClick(() => this.instance().save())
      if (this.state.dirty || this.state.draft.memoryId.length > 0) {
        Button('取消编辑').constraintSize({ minHeight: 44 }).fontColor(this.palette.secondary).backgroundColor(Color.Transparent)
          .enabled(this.editable()).onClick(() => this.instance().cancelEdit())
      }
      Divider().color(this.palette.line).strokeWidth(0.5)
      if (this.state.confirmClear) {
        Text('清空后所有记忆都会删除，启停状态保持不变。若保持开启，后续对话仍可形成新的记忆。').fontSize(this.palette.bodySize).fontColor(this.palette.danger).width('100%')
        Button('确认清空全部记忆').width('100%').constraintSize({ minHeight: 48 }).fontColor(this.palette.danger)
          .backgroundColor(this.palette.dangerSoft).enabled(this.editable()).onClick(() => this.instance().clear())
        Button('保留记忆').constraintSize({ minHeight: 44 }).onClick(() => this.instance().cancelClear())
      } else {
        Button('清空全部记忆…').width('100%').constraintSize({ minHeight: 44 }).fontColor(this.palette.danger).backgroundColor(Color.Transparent)
          .enabled(this.editable() && this.items().length > 0).onClick(() => this.instance().askClear())
      }
    }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset)
      .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
  }
}
