import { CampusFlowApi } from '../services/CampusFlowApi';
import { MemoryProposal } from '../model/MemoryModels';
import { MemoryChangesController, MemoryChangesState, defaultMemoryChangesState, memoryProposalActionLabel, memoryProposalValue } from '../utils/MemoryChanges';
import { memoryKeyLabel } from '../utils/LongTermMemory';
import { ThemePalette, themePalette } from '../theme/ThemePalette';

@Component
export struct MemoryChangesPanel {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('connectionChanged') @Prop baseUrl: string;
  @Watch('connectionChanged') @Prop token: string;
  @Watch('connectionChanged') @Prop userId: string;
  @Watch('connectionChanged') @Prop sessionId: string = '';
  @Watch('activityChanged') @Prop active: boolean = true;
  @Watch('refreshChanged') @Prop refreshKey: string = '';
  onApplied: () => void = () => {};
  @State private state: MemoryChangesState = defaultMemoryChangesState();
  private controller: MemoryChangesController | null = null;
  private alive: boolean = false;

  aboutToAppear(): void { this.alive = true; this.connectionChanged(); }
  aboutToDisappear(): void { this.alive = false; this.controller?.dispose(); this.controller = null; }
  private instance(): MemoryChangesController {
    if (this.controller === null) {
      this.controller = new MemoryChangesController(new CampusFlowApi(this.baseUrl, this.token), (state: MemoryChangesState) => {
        if (!this.alive) { return; }
        const applied: boolean = state.phase === 'applied' && this.state.phase !== 'applied';
        this.state = state; if (applied) { this.onApplied(); }
      });
    }
    return this.controller;
  }
  private connectionChanged(): void {
    if (!this.alive) { return; }
    this.instance().configure(`${this.baseUrl}|${this.userId}|${this.token}`, new CampusFlowApi(this.baseUrl, this.token), this.sessionId);
    this.instance().setActive(this.active && this.userId.length > 0);
  }
  private activityChanged(): void { if (this.alive) { this.instance().setActive(this.active && this.userId.length > 0); } }
  private refreshChanged(): void { if (this.alive && this.active) { this.instance().load(); } }
  private editable(): boolean {
    return this.active && this.state.snapshot !== null && this.controller !== null && this.controller.editable();
  }

  @Builder
  private ProposalCard(proposal: MemoryProposal) {
    Column({ space: 10 }) {
      Text(`${memoryProposalActionLabel(proposal.action)}${proposal.key === null ? '全部长期记忆' : memoryKeyLabel(proposal.key)}`)
        .fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
      Text(`原内容：${memoryProposalValue(proposal, false)}`).fontSize(this.palette.bodySize).fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
      Text(`变更后：${memoryProposalValue(proposal, true)}`).fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
      Text(proposal.reason).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
      if (proposal.action === 'delete' || proposal.action === 'clear') {
        Text('接受后不再使用这些长期记忆；原始聊天记录仍保留。').fontSize(this.palette.metaSize).fontColor(this.palette.warning).width('100%')
      }
      Row({ space: 10 }) {
        Button('接受变更').layoutWeight(1).constraintSize({ minHeight: 44 }).fontColor(this.palette.onAccent)
          .backgroundColor(this.palette.accent).borderRadius(this.palette.controlRadius).enabled(this.editable())
          .onClick(() => this.instance().resolve(proposal.proposal_id, 'accept'))
        Button('保留原记忆').layoutWeight(1).constraintSize({ minHeight: 44 }).fontColor(this.palette.accent)
          .backgroundColor(this.palette.accentSoft).borderRadius(this.palette.controlRadius).enabled(this.editable())
          .onClick(() => this.instance().resolve(proposal.proposal_id, 'reject'))
      }.width('100%')
    }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset)
      .backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
  }

  build() {
    if (this.state.proposals.length > 0 || this.state.message.length > 0) {
      Column({ space: 12 }) {
        Text('待确认的记忆变更').fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%')
        if (this.state.proposals.length > 0) {
          Text('核对原内容和变更后内容，再选择接受或保留。手动学习偏好独立，仍优先使用。')
            .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
        }
        if (this.state.message.length > 0) {
          Text(this.state.message).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%').wordBreak(WordBreak.BREAK_WORD)
        }
        ForEach(this.state.proposals, (proposal: MemoryProposal) => { this.ProposalCard(proposal) }, (proposal: MemoryProposal) => proposal.proposal_id)
        if (this.state.canRetry) {
          Button('使用原操作重试核对').width('100%').constraintSize({ minHeight: 44 }).fontColor(this.palette.accent)
            .backgroundColor(this.palette.accentSoft).onClick(() => this.instance().retry())
        }
        Button('刷新待确认变更').width('100%').constraintSize({ minHeight: 44 }).fontColor(this.palette.accent)
          .backgroundColor(Color.Transparent).enabled(this.state.phase !== 'loading' && this.state.phase !== 'saving' && !this.state.canRetry)
          .onClick(() => this.instance().load())
      }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset)
        .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
    }
  }
}
