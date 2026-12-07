import { MemoryGateway, MemorySnapshot, MemoryProposal, MemoryProposalDecision } from '../model/MemoryModels';
import { CampusFlowRequestError } from './AgentFeedback';
import { validMemorySnapshot, memoryOperationId, memoryDisplayValue } from './LongTermMemory';

export interface MemoryChangesState {
  phase: string;
  snapshot: MemorySnapshot | null;
  proposals: MemoryProposal[];
  message: string;
  canRetry: boolean;
}
interface RetainedMemoryDecision { proposalId: string; payload: MemoryProposalDecision; }
interface SessionMemoryDecision { sessionId: string; operation: RetainedMemoryDecision; }
export function defaultMemoryChangesState(): MemoryChangesState {
  return { phase: 'idle', snapshot: null, proposals: [], message: '', canRetry: false };
}
function copyProposal(value: MemoryProposal): MemoryProposal {
  return { proposal_id: value.proposal_id, action: value.action, memory_id: value.memory_id, key: value.key,
    before: value.before, after: value.after, reason: value.reason, source_session_id: value.source_session_id, base_revision: value.base_revision };
}
function copyDecision(value: MemoryProposalDecision): MemoryProposalDecision {
  return { operation_id: value.operation_id, base_revision: value.base_revision, decision: value.decision };
}
function sameProposal(left: MemoryProposal, right: MemoryProposal): boolean {
  return left.proposal_id === right.proposal_id && left.action === right.action && left.memory_id === right.memory_id &&
    left.key === right.key && left.before === right.before && left.after === right.after && left.reason === right.reason &&
    left.source_session_id === right.source_session_id;
}
export function memoryProposalActionLabel(action: string): string {
  return action === 'create' ? '新增' : action === 'update' ? '修改' : action === 'delete' ? '删除' : '清空';
}
export function memoryProposalValue(proposal: MemoryProposal, after: boolean): string {
  const value = after ? proposal.after : proposal.before;
  if (value === null) { return after ? '无（删除后不再使用）' : '无'; }
  return proposal.key === null ? value : memoryDisplayValue(proposal.key, value);
}

export class MemoryChangesController {
  private api: MemoryGateway;
  private notify: (state: MemoryChangesState) => void;
  private idFactory: () => string;
  private state: MemoryChangesState = defaultMemoryChangesState();
  private operation: RetainedMemoryDecision | null = null;
  private retained: SessionMemoryDecision[] = [];
  private generation: number = 0;
  private request: number = 0;
  private scope: string = '';
  private sessionId: string = '';
  private active: boolean = false;
  private disposed: boolean = false;
  private writing: boolean = false;
  private refreshPending: boolean = false;
  constructor(api: MemoryGateway, notify: (state: MemoryChangesState) => void, idFactory: () => string = memoryOperationId) {
    this.api = api; this.notify = notify; this.idFactory = idFactory;
  }
  snapshot(): MemoryChangesState {
    return { phase: this.state.phase, snapshot: this.state.snapshot === null ? null : JSON.parse(JSON.stringify(this.state.snapshot)) as MemorySnapshot,
      proposals: this.state.proposals.map((proposal: MemoryProposal): MemoryProposal => copyProposal(proposal)), message: this.state.message, canRetry: this.operation !== null && !this.writing };
  }
  private publish(): void { if (!this.disposed) { this.notify(this.snapshot()); } }
  configure(scope: string, api: MemoryGateway, sessionId: string = ''): void {
    if (this.disposed) { return; }
    this.api = api;
    if (this.scope === scope && this.sessionId === sessionId) { return; }
    if (this.scope !== scope) { this.retained = []; }
    else if (this.operation !== null) {
      this.retained = this.retained.filter((item: SessionMemoryDecision) => item.sessionId !== this.sessionId);
      this.retained.push({ sessionId: this.sessionId, operation: { proposalId: this.operation.proposalId, payload: copyDecision(this.operation.payload) } });
    }
    this.scope = scope; this.sessionId = sessionId; this.generation++; this.request++;
    const retained = this.retained.find((item: SessionMemoryDecision) => item.sessionId === sessionId);
    this.operation = retained === undefined ? null : { proposalId: retained.operation.proposalId, payload: copyDecision(retained.operation.payload) };
    this.writing = false; this.refreshPending = false; this.state = defaultMemoryChangesState();
    if (this.operation !== null) { this.state.phase = 'unknown'; this.state.message = '这段对话的记忆变更结果仍待核对，请使用原操作重试。'; }
    this.publish(); if (this.active && this.operation === null) { this.load(); }
  }
  setActive(active: boolean): void {
    if (this.disposed || this.active === active) { return; }
    this.active = active; this.request++;
    if (!active) {
      this.refreshPending = false;
      if (this.operation !== null) { this.state.phase = 'unknown'; this.state.message = '记忆变更结果待核对，返回后请使用原操作重试。'; }
      else { this.state.phase = 'idle'; }
      this.publish();
    } else if (this.operation === null) { this.load(); } else { this.publish(); }
  }
  editable(): boolean { return !this.disposed && this.active && !this.writing && this.operation === null && this.state.snapshot !== null && this.state.phase !== 'loading'; }
  private current(request: number, generation: number): boolean { return !this.disposed && this.active && this.request === request && this.generation === generation; }
  private apply(value: MemorySnapshot): void {
    if (!validMemorySnapshot(value) || this.state.snapshot !== null && value.revision < this.state.snapshot.revision) { throw new Error('INVALID_MEMORY_SNAPSHOT'); }
    this.state.snapshot = JSON.parse(JSON.stringify(value)) as MemorySnapshot;
    this.state.proposals = (value.proposals ?? []).filter((proposal: MemoryProposal) => this.sessionId.length === 0 || proposal.source_session_id === this.sessionId)
      .map((proposal: MemoryProposal): MemoryProposal => copyProposal(proposal));
  }
  async load(): Promise<void> {
    if (!this.active || this.disposed || this.writing || this.operation !== null) { return; }
    if (this.state.phase === 'loading') { this.refreshPending = true; return; }
    this.refreshPending = false;
    const request = ++this.request; const generation = this.generation; this.state.phase = 'loading'; this.publish();
    try {
      const result = await this.api.memories(); if (!this.current(request, generation)) { return; }
      this.apply(result); this.state.phase = 'ready'; this.state.message = '';
    } catch {
      if (this.current(request, generation)) { this.state.phase = 'error'; this.state.message = '待确认记忆读取失败，请刷新后再核对。'; }
    } finally {
      if (this.current(request, generation)) {
        this.publish();
        if (this.refreshPending) { this.refreshPending = false; this.load(); }
      }
    }
  }
  async resolve(proposalId: string, decision: string): Promise<void> {
    if (!this.editable() || !['accept', 'reject'].includes(decision)) { return; }
    const shown = this.state.proposals.find((proposal: MemoryProposal) => proposal.proposal_id === proposalId);
    if (shown === undefined) { return; }
    const request = ++this.request; const generation = this.generation; this.state.phase = 'loading'; this.publish();
    try {
      const latest = await this.api.memories(); if (!this.current(request, generation)) { return; }
      this.apply(latest);
      const current = this.state.proposals.find((proposal: MemoryProposal) => proposal.proposal_id === proposalId);
      if (current === undefined || !sameProposal(shown, current)) {
        this.state.phase = 'stale'; this.state.message = '待确认内容已变化，请核对最新内容后重新选择。'; this.publish(); return;
      }
      this.operation = { proposalId: proposalId, payload: { operation_id: this.idFactory(), base_revision: latest.revision, decision: decision } };
    } catch {
      if (this.current(request, generation)) { this.state.phase = 'error'; this.state.message = '无法核对最新记忆，本次尚未提交，请刷新后重试。'; this.publish(); }
      return;
    }
    await this.execute();
  }
  async retry(): Promise<void> { if (!this.disposed && this.active && this.operation !== null && !this.writing) { await this.execute(); } }
  private clearOperation(): void {
    this.operation = null;
    this.retained = this.retained.filter((item: SessionMemoryDecision) => item.sessionId !== this.sessionId);
  }
  private async execute(): Promise<void> {
    if (this.operation === null || this.writing || !this.active || this.disposed) { return; }
    const operation = this.operation; const request = ++this.request; const generation = this.generation;
    this.writing = true; this.refreshPending = false; this.state.phase = 'saving'; this.state.message = '正在提交记忆变更选择。'; this.publish();
    let conflict: boolean = false;
    try {
      const result = await this.api.resolveMemoryProposal(operation.proposalId, copyDecision(operation.payload));
      if (!this.current(request, generation)) { return; }
      if (!validMemorySnapshot(result) || result.revision <= operation.payload.base_revision ||
        (result.proposals ?? []).some((proposal: MemoryProposal) => proposal.proposal_id === operation.proposalId)) { throw new Error('INVALID_MEMORY_RECEIPT'); }
      this.apply(result); this.clearOperation(); this.state.phase = 'applied';
      this.state.message = operation.payload.decision === 'accept' ? '记忆变更已确认，当前显示最新记忆。' : '已保留原记忆，不采用这项变更。';
    } catch (error) {
      if (!this.current(request, generation)) { return; }
      if (error instanceof CampusFlowRequestError && error.statusCode === 409) {
        this.clearOperation(); conflict = true; this.state.phase = 'stale';
      } else if (error instanceof CampusFlowRequestError && [400, 401, 403, 404, 422].includes(error.statusCode)) {
        this.clearOperation(); this.state.phase = 'error'; this.state.message = '本次选择未被接受，请刷新并核对当前账号与记忆。';
      } else { this.state.phase = 'unknown'; this.state.message = '未能确认记忆变更结果，请使用原操作重试核对；确认前不能提交其他选择。'; }
    } finally {
      if (generation === this.generation) { this.writing = false; this.publish(); }
    }
    if (conflict && this.current(request, generation)) {
      await this.load();
      if (!this.disposed && this.active && generation === this.generation) {
        this.state.phase = 'stale'; this.state.message = '记忆已变化，本次未确认。已尝试读取最新内容，请重新核对后选择。'; this.publish();
      }
    }
  }
  dispose(): void { this.disposed = true; this.generation++; this.request++; this.operation = null; this.retained = []; }
}
