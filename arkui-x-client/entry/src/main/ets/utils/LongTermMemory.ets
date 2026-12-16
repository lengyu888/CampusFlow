import { MemoryGateway, MemoryItem, MemoryOperation, MemorySnapshot, MemoryProposal, MemoryGoalMergePreview, MemoryGoalMergeGroup, MemoryGoalMergeOperation } from '../model/MemoryModels';
import { CampusFlowRequestError } from './AgentFeedback';

export interface MemoryDraft { memoryId: string; key: string; value: string; }
export interface MemoryIssue { field: string; message: string; }
export interface MemoryState {
  phase: string; snapshot: MemorySnapshot | null; draft: MemoryDraft; dirty: boolean;
  message: string; issues: MemoryIssue[]; confirmClear: boolean; confirmDeleteId: string; canRetry: boolean;
  goalMerges: MemoryGoalMergePreview | null; confirmMergeId: string; keepMemoryId: string;
  mergeMessage: string; mergeLoading: boolean; mergeUnknown: boolean;
}
interface RetainedMemoryOperation { payload: MemoryOperation; enabledAtStart: boolean; }

function emptyMemoryDraft(): MemoryDraft { return { memoryId: '', key: 'long_term_goal', value: '' }; }
function copyMemoryDraft(value: MemoryDraft): MemoryDraft { return { memoryId: value.memoryId, key: value.key, value: value.value }; }
export function defaultMemoryState(): MemoryState {
  return { phase: 'idle', snapshot: null, draft: emptyMemoryDraft(), dirty: false, message: '', issues: [],
    confirmClear: false, confirmDeleteId: '', canRetry: false, goalMerges: null, confirmMergeId: '', keepMemoryId: '',
    mergeMessage: '', mergeLoading: false, mergeUnknown: false };
}
function copyMemoryItem(value: MemoryItem): MemoryItem {
  return { memory_id: value.memory_id, key: value.key, value: value.value, status: value.status,
    source_excerpt: value.source_excerpt, source_session_id: value.source_session_id, origin: value.origin, updated_at: value.updated_at,
    approval_status: value.approval_status, lifecycle_status: value.lifecycle_status, review_at: value.review_at, expires_at: value.expires_at };
}
function copyMemorySnapshot(value: MemorySnapshot): MemorySnapshot {
  return { enabled: value.enabled, revision: value.revision, items: value.items.map((item: MemoryItem): MemoryItem => copyMemoryItem(item)),
    proposals: (value.proposals ?? []).map((proposal: MemoryProposal): MemoryProposal => ({ proposal_id: proposal.proposal_id,
      action: proposal.action, memory_id: proposal.memory_id, key: proposal.key, before: proposal.before, after: proposal.after,
      reason: proposal.reason, source_session_id: proposal.source_session_id, base_revision: proposal.base_revision })) };
}
function copyMemoryOperation(value: MemoryOperation): MemoryOperation {
  const copy: MemoryOperation = { operation_id: value.operation_id, base_revision: value.base_revision, action: value.action };
  if (value.enabled !== undefined) { copy.enabled = value.enabled; }
  if (value.memory_id !== undefined) { copy.memory_id = value.memory_id; }
  if (value.key !== undefined) { copy.key = value.key; }
  if (value.value !== undefined) { copy.value = value.value; }
  return copy;
}
function validMemoryValue(key: string, value: string): boolean {
  if (typeof value !== 'string') { return false; }
  if (key === 'session_minutes' || key === 'daily_minutes') { return /^[1-9][0-9]{0,3}$/.test(value) && Number(value) >= 1 && Number(value) <= 1440; }
  if (key === 'preferred_period') { return typeof value === 'string' && ['morning', 'afternoon', 'evening'].includes(value); }
  if (key === 'response_style') { return typeof value === 'string' && ['concise', 'detailed', 'examples_first'].includes(value); }
  return (key === 'long_term_goal' || key === 'health') && typeof value === 'string' && value.trim().length > 0 && value.length <= 240;
}
function validOptionalMemoryTime(value: string | null | undefined): boolean {
  return value === undefined || value === null || typeof value === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(value) && Number.isFinite(Date.parse(value));
}
function validMemoryItem(value: MemoryItem): boolean {
  return value !== null && typeof value === 'object' && typeof value.memory_id === 'string' && value.memory_id.length > 0 && value.memory_id.length <= 128 &&
    typeof value.key === 'string' && validMemoryValue(value.key, value.value) && ['active', 'pending'].includes(value.status) &&
    typeof value.source_excerpt === 'string' && (value.source_session_id === null || typeof value.source_session_id === 'string') &&
    ['auto', 'manual'].includes(value.origin) && typeof value.updated_at === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(value.updated_at) && Number.isFinite(Date.parse(value.updated_at)) &&
    (value.approval_status === undefined || ['accepted', 'pending'].includes(value.approval_status)) &&
    (value.lifecycle_status === undefined || ['active', 'needs_review', 'expired'].includes(value.lifecycle_status)) &&
    validOptionalMemoryTime(value.review_at) && validOptionalMemoryTime(value.expires_at);
}
function validMemoryProposal(value: MemoryProposal): boolean {
  if (value === null || typeof value !== 'object' || typeof value.proposal_id !== 'string' || value.proposal_id.length === 0 ||
    !['create', 'update', 'delete', 'clear'].includes(value.action) || !Number.isSafeInteger(value.base_revision) || value.base_revision < 0 ||
    typeof value.reason !== 'string' || typeof value.source_session_id !== 'string' ||
    !(value.memory_id === null || typeof value.memory_id === 'string' && value.memory_id.length > 0) ||
    !(value.before === null || typeof value.before === 'string') || !(value.after === null || typeof value.after === 'string')) { return false; }
  if (value.action === 'clear') { return value.key === null && value.memory_id === null && value.after === null; }
  if (typeof value.key !== 'string') { return false; }
  if (value.action === 'create') { return value.memory_id === null && value.before === null && value.after !== null && validMemoryValue(value.key, value.after); }
  if (value.memory_id === null || value.before === null || !validMemoryValue(value.key, value.before)) { return false; }
  return value.action === 'delete' ? value.after === null : value.after !== null && validMemoryValue(value.key, value.after);
}
export function validMemorySnapshot(value: MemorySnapshot): boolean {
  if (value === null || typeof value !== 'object' || typeof value.enabled !== 'boolean' || !Number.isSafeInteger(value.revision) || value.revision < 0 || !Array.isArray(value.items)) { return false; }
  const ids: string[] = [];
  for (let index = 0; index < value.items.length; index++) {
    const item = value.items[index];
    if (!validMemoryItem(item) || ids.includes(item.memory_id)) { return false; }
    ids.push(item.memory_id);
  }
  if (value.proposals !== undefined) {
    if (!Array.isArray(value.proposals)) { return false; }
    const proposalIds: string[] = [];
    for (let index = 0; index < value.proposals.length; index++) {
      const proposal = value.proposals[index];
      if (!validMemoryProposal(proposal) || proposalIds.includes(proposal.proposal_id)) { return false; }
      proposalIds.push(proposal.proposal_id);
    }
  }
  return true;
}
export function validMemoryGoalMergePreview(value: MemoryGoalMergePreview): boolean {
  if (value === null || typeof value !== 'object' || !Number.isSafeInteger(value.revision) || value.revision < 0 || !Array.isArray(value.groups)) { return false; }
  return value.groups.every((group: MemoryGoalMergeGroup): boolean => group !== null && typeof group === 'object' &&
    Array.isArray(group.memory_ids) && group.memory_ids.length >= 2 && group.memory_ids.every((id: string): boolean => typeof id === 'string' && id.length > 0) &&
    new Set<string>(group.memory_ids).size === group.memory_ids.length && Array.isArray(group.items) && group.items.length === group.memory_ids.length &&
    group.items.every((item: MemoryItem): boolean => validMemoryItem(item) && item.key === 'long_term_goal' && group.memory_ids.includes(item.memory_id)) &&
    new Set<string>(group.items.map((item: MemoryItem): string => item.memory_id)).size === group.items.length &&
    typeof group.canonical_value === 'string' && group.canonical_value.trim().length > 0 &&
    typeof group.can_merge === 'boolean' && typeof group.reason_code === 'string' && group.reason_code.length > 0);
}
export function memoryDraftIssues(draft: MemoryDraft): MemoryIssue[] {
  const issues: MemoryIssue[] = [];
  if (typeof draft.value !== 'string' || typeof draft.key !== 'string' || typeof draft.memoryId !== 'string') {
    issues.push({ field: 'value', message: '请重新填写记忆内容。' }); return issues;
  }
  const numeric = draft.key === 'session_minutes' || draft.key === 'daily_minutes';
  const value: string = draft.value.trim();
  if (numeric && !/^\d{1,4}$/.test(draft.value) || !validMemoryValue(draft.key, value)) {
    issues.push({ field: 'value', message: numeric ? '请填写 1–1440 分钟的整数。' : draft.key === 'preferred_period' ? '请选择上午、下午或晚上。' :
      draft.key === 'response_style' ? '请选择一种回答风格。' : '请选择记忆类型，并填写 1–240 字的内容。' });
  }
  return issues;
}
export function memoryKeyLabel(key: string): string {
  if (key === 'session_minutes') { return '单次学习时长'; }
  if (key === 'daily_minutes') { return '每日学习时长'; }
  if (key === 'preferred_period') { return '偏好时段'; }
  if (key === 'response_style') { return '回答风格'; }
  return key === 'health' ? '健康信息' : '长期目标';
}
export function memoryDisplayValue(key: string, value: string): string {
  if (key === 'session_minutes' || key === 'daily_minutes') { return `${value} 分钟`; }
  if (key === 'preferred_period') { return value === 'morning' ? '上午' : value === 'afternoon' ? '下午' : '晚上'; }
  if (key === 'response_style') { return value === 'concise' ? '简洁' : value === 'detailed' ? '详细' : '先举例再解释'; }
  return String(value);
}
export function memoryLifecycleLabel(item: MemoryItem): string {
  if (item.status === 'pending' || item.approval_status === 'pending') { return '待确认'; }
  if (item.lifecycle_status === 'needs_review') { return '待复核'; }
  if (item.lifecycle_status === 'expired') { return '已过期'; }
  return item.lifecycle_status === 'active' ? '当前有效' : '已保存（时效未核对）';
}
export function memoryCardKey(item: MemoryItem): string {
  return [item.memory_id, item.key, item.value, item.status, item.approval_status ?? '', item.lifecycle_status ?? '',
    item.updated_at, item.source_excerpt, item.review_at ?? '', item.expires_at ?? ''].join('|');
}
export function memoryOperationId(): string {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (character: string) => {
    const random = Math.floor(Math.random() * 16); return (character === 'x' ? random : (random & 3) | 8).toString(16);
  });
}

export class LongTermMemoryController {
  private api: MemoryGateway;
  private notify: (state: MemoryState) => void;
  private idFactory: () => string;
  private state: MemoryState = defaultMemoryState();
  private operation: RetainedMemoryOperation | null = null;
  private generation: number = 0;
  private request: number = 0;
  private scope: string = '';
  private active: boolean = false;
  private disposed: boolean = false;
  private writing: boolean = false;
  private needsRefresh: boolean = false;
  private mergeOperation: MemoryGoalMergeOperation | null = null;
  private mergeWriting: boolean = false;
  private mergeRequest: number = 0;
  constructor(api: MemoryGateway, onChange: (state: MemoryState) => void, idFactory: () => string = memoryOperationId) {
    this.api = api; this.notify = onChange; this.idFactory = idFactory;
  }
  snapshot(): MemoryState {
    return { phase: this.state.phase, snapshot: this.state.snapshot === null ? null : copyMemorySnapshot(this.state.snapshot),
      draft: copyMemoryDraft(this.state.draft), dirty: this.state.dirty, message: this.state.message,
      issues: this.state.issues.map((item: MemoryIssue): MemoryIssue => ({ field: item.field, message: item.message })),
      confirmClear: this.state.confirmClear, confirmDeleteId: this.state.confirmDeleteId, canRetry: this.state.canRetry,
      goalMerges: this.state.goalMerges === null ? null : JSON.parse(JSON.stringify(this.state.goalMerges)) as MemoryGoalMergePreview,
      confirmMergeId: this.state.confirmMergeId, keepMemoryId: this.state.keepMemoryId, mergeMessage: this.state.mergeMessage,
      mergeLoading: this.state.mergeLoading, mergeUnknown: this.state.mergeUnknown };
  }
  private publish(): void {
    // A preview embeds full goal text. Drop it as soon as its source revision changes.
    if (this.state.goalMerges !== null && this.state.goalMerges.revision !== this.state.snapshot?.revision) {
      this.state.goalMerges = null;
      if (this.mergeOperation === null) { this.state.mergeMessage = ''; }
    }
    this.state.canRetry = this.operation !== null && !this.writing;
    this.state.mergeUnknown = this.mergeOperation !== null && !this.mergeWriting;
    if (!this.disposed) { this.notify(this.snapshot()); }
  }
  configure(scope: string, api: MemoryGateway): void {
    if (this.disposed) { return; }
    if (scope === this.scope) { this.api = api; return; }
    this.generation++; this.request++; this.scope = scope; this.api = api; this.operation = null; this.writing = false; this.needsRefresh = false;
    this.mergeRequest++; this.mergeOperation = null; this.mergeWriting = false;
    this.state = defaultMemoryState(); this.publish(); if (this.active) { this.load(); }
  }
  setActive(active: boolean): void {
    if (this.disposed || this.active === active) { return; }
    this.active = active; this.request++; this.mergeRequest++;
    if (!active) {
      this.cancelConfirmations();
      this.state.mergeLoading = false;
      if (this.mergeOperation !== null) { this.state.mergeMessage = '合并结果待核对，返回后可使用原操作核对；不会自动再次发送。'; }
      if (this.operation !== null) { this.state.phase = 'unknown'; this.state.message = '本次操作结果待核对，原操作内容已保留；请求完成或超时后可重试核对。'; }
      else if (this.state.phase === 'loading') { this.state.phase = this.needsRefresh ? 'stale' : 'idle'; }
      this.publish();
    } else if (this.operation === null && this.mergeOperation === null && !this.needsRefresh) {
      // The assistant may have changed the list while settings were hidden.
      this.load();
    } else { this.publish(); }
  }
  editable(): boolean { return !this.disposed && this.active && !this.needsRefresh && this.operation === null && !this.writing && this.mergeOperation === null && !this.mergeWriting && !this.state.mergeLoading && this.state.snapshot !== null && !['loading', 'stale'].includes(this.state.phase); }
  private find(memoryId: string): MemoryItem | undefined { return this.state.snapshot?.items.find((item: MemoryItem) => item.memory_id === memoryId); }
  private cancelConfirmations(): void { this.state.confirmClear = false; this.state.confirmDeleteId = ''; this.state.confirmMergeId = ''; this.state.keepMemoryId = ''; }
  async loadGoalMerges(): Promise<void> {
    if (!this.editable()) { return; }
    const request = ++this.mergeRequest; const generation = this.generation;
    this.cancelConfirmations(); this.state.mergeLoading = true; this.state.mergeMessage = '正在读取重复目标核对预览。'; this.publish();
    try {
      const preview = await this.api.memoryGoalMerges();
      if (this.disposed || !this.active || generation !== this.generation || request !== this.mergeRequest) { return; }
      if (!validMemoryGoalMergePreview(preview) || preview.revision !== this.state.snapshot?.revision) { throw new Error('INVALID_GOAL_MERGE_PREVIEW'); }
      this.state.goalMerges = JSON.parse(JSON.stringify(preview)) as MemoryGoalMergePreview;
      this.state.mergeMessage = preview.groups.length === 0 ? '没有需要核对的重复目标。' : '请逐条核对内容与全部来源。疑似相关目标只能查看，只有服务器确认可合并的组才能由你确认合并。';
    } catch {
      if (!this.disposed && this.active && generation === this.generation && request === this.mergeRequest) {
        this.state.goalMerges = null; this.state.mergeMessage = '预览未完成或记忆版本已变化，请先刷新记忆后重新核对。';
      }
    } finally {
      if (!this.disposed && this.active && generation === this.generation && request === this.mergeRequest) { this.state.mergeLoading = false; this.publish(); }
    }
  }
  askGoalMerge(groupId: string, keepMemoryId: string): void {
    if (!this.editable() || this.state.goalMerges?.revision !== this.state.snapshot?.revision) { return; }
    const group = this.state.goalMerges?.groups.find((value: MemoryGoalMergeGroup): boolean => value.memory_ids[0] === groupId);
    if (group === undefined || !group.can_merge || !group.memory_ids.includes(keepMemoryId)) { return; }
    this.cancelConfirmations(); this.state.confirmMergeId = groupId; this.state.keepMemoryId = keepMemoryId; this.publish();
  }
  cancelGoalMerge(): void { this.state.confirmMergeId = ''; this.state.keepMemoryId = ''; this.publish(); }
  async confirmGoalMerge(): Promise<void> {
    if (!this.editable() || this.state.goalMerges?.revision !== this.state.snapshot?.revision) { return; }
    const group = this.state.goalMerges?.groups.find((value: MemoryGoalMergeGroup): boolean => value.memory_ids[0] === this.state.confirmMergeId);
    if (group === undefined || !group.can_merge || !group.memory_ids.includes(this.state.keepMemoryId)) { return; }
    this.mergeOperation = { operation_id: this.idFactory(), base_revision: (this.state.goalMerges as MemoryGoalMergePreview).revision,
      memory_ids: group.memory_ids.slice(), keep_memory_id: this.state.keepMemoryId };
    this.cancelConfirmations(); await this.executeGoalMerge();
  }
  async retryGoalMerge(): Promise<void> {
    if (!this.disposed && this.active && this.mergeOperation !== null && !this.mergeWriting) { await this.executeGoalMerge(); }
  }
  private async executeGoalMerge(): Promise<void> {
    if (this.mergeOperation === null || this.mergeWriting) { return; }
    const operation = this.mergeOperation; const generation = this.generation; const request = ++this.request;
    this.mergeWriting = true; this.state.mergeLoading = true; this.state.mergeMessage = '正在核对目标合并结果。'; this.publish();
    try {
      const result = await this.api.mergeMemoryGoals({ operation_id: operation.operation_id, base_revision: operation.base_revision,
        memory_ids: operation.memory_ids.slice(), keep_memory_id: operation.keep_memory_id });
      if (!this.current(request, generation)) { return; }
      if (!validMemorySnapshot(result) || result.revision <= operation.base_revision || result.revision < (this.state.snapshot?.revision ?? 0)) { throw new Error('INVALID_GOAL_MERGE_RECEIPT'); }
      this.state.snapshot = copyMemorySnapshot(result); this.mergeOperation = null; this.state.goalMerges = null;
      this.state.phase = 'applied'; this.state.mergeMessage = '合并操作已由服务器核对，当前显示最新记忆；来源与有效约束由服务器保留。';
    } catch (error) {
      if (!this.current(request, generation)) { return; }
      if (error instanceof CampusFlowRequestError && [400, 401, 403, 404, 409, 422].includes(error.statusCode)) {
        this.mergeOperation = null; this.state.goalMerges = null;
        this.state.mergeMessage = '合并未被接受或预览已失效，请刷新记忆后重新核对。';
        if (error.statusCode === 409) { this.needsRefresh = true; this.state.phase = 'stale'; }
      } else { this.state.mergeMessage = '暂时无法确认合并结果；请使用原操作重试核对，确认前不能发起其他修改。'; }
    } finally {
      if (generation === this.generation) { this.mergeWriting = false; this.state.mergeLoading = false; this.publish(); }
    }
  }
  edit(draft: MemoryDraft): void {
    if (!this.editable()) { return; }
    this.state.draft = copyMemoryDraft(draft); const selected = this.find(draft.memoryId);
    this.state.dirty = selected === undefined ? true : selected.key !== draft.key || String(selected.value) !== draft.value;
    this.state.issues = []; this.cancelConfirmations(); this.state.phase = 'editing'; this.state.message = ''; this.publish();
  }
  startEdit(memoryId: string): void {
    const selected = this.find(memoryId); if (!this.editable() || selected === undefined) { return; }
    this.state.draft = { memoryId: selected.memory_id, key: selected.key, value: String(selected.value) };
    this.state.dirty = false; this.state.issues = []; this.cancelConfirmations(); this.publish();
  }
  cancelEdit(): void { if (this.editable()) { this.state.draft = emptyMemoryDraft(); this.state.dirty = false; this.state.issues = []; this.cancelConfirmations(); this.publish(); } }
  async load(discard: boolean = false): Promise<void> {
    if (this.disposed || !this.active || this.writing || this.mergeWriting || this.state.mergeLoading || this.state.phase === 'loading') { return; }
    const previousPhase = this.state.phase; const request = ++this.request; const generation = this.generation;
    const keep = this.state.dirty && !discard || this.operation !== null;
    this.state.phase = 'loading'; this.state.message = '正在读取长期记忆。'; this.cancelConfirmations(); this.publish();
    try {
      const result = await this.api.memories(); if (!this.current(request, generation)) { return; }
      if (!validMemorySnapshot(result) || this.state.snapshot !== null && result.revision < this.state.snapshot.revision) { throw new Error('INVALID_MEMORY_SNAPSHOT'); }
      this.state.snapshot = copyMemorySnapshot(result); this.needsRefresh = false;
      if (!keep) { this.state.draft = emptyMemoryDraft(); this.state.dirty = false; this.state.issues = []; }
      this.state.phase = this.operation === null ? 'editing' : 'unknown';
      this.state.message = this.operation !== null ? '已读取当前记忆，原操作的结果仍待核对。请使用原操作重试，服务不会重复执行。' :
        this.state.dirty ? '已读取最新记忆，未保存内容仍保留，请核对后保存。' : '已读取当前长期记忆。';
    } catch {
      if (this.current(request, generation)) { this.state.phase = this.operation !== null ? 'unknown' : previousPhase === 'stale' ? 'stale' : 'error'; this.state.message = '长期记忆读取未完成，未保存内容已保留，请检查连接后重试。'; }
    } finally { if (this.current(request, generation)) { this.publish(); } }
  }
  private begin(action: string): MemoryOperation {
    const snapshot = this.state.snapshot as MemorySnapshot;
    const payload: MemoryOperation = { operation_id: this.idFactory(), base_revision: snapshot.revision, action: action };
    this.operation = { payload: payload, enabledAtStart: snapshot.enabled }; this.cancelConfirmations(); return payload;
  }
  async setEnabled(enabled: boolean): Promise<void> {
    if (!this.editable() || typeof enabled !== 'boolean' || this.state.snapshot?.enabled === enabled) { return; }
    this.begin('settings').enabled = enabled; await this.execute();
  }
  async save(): Promise<void> {
    if (!this.editable() || !this.state.dirty) { return; }
    const draft = this.state.draft; this.state.issues = memoryDraftIssues(draft);
    if (draft.memoryId.length > 0 && this.find(draft.memoryId) === undefined) { this.state.issues.push({ field: 'value', message: '这条记忆已不存在，请刷新后重新保存。' }); }
    if (this.state.issues.length > 0) { this.publish(); return; }
    const payload = this.begin('save'); payload.key = draft.key;
    payload.value = draft.value.trim();
    if (draft.memoryId.length > 0) { payload.memory_id = draft.memoryId; } await this.execute();
  }
  async confirm(memoryId: string): Promise<void> {
    if (!this.editable() || this.find(memoryId)?.status !== 'pending') { return; }
    this.begin('confirm').memory_id = memoryId; await this.execute();
  }
  async review(memoryId: string): Promise<void> {
    const selected = this.find(memoryId);
    if (!this.editable() || selected === undefined || selected.status !== 'active' ||
      selected.approval_status !== 'accepted' || selected.lifecycle_status !== 'needs_review') { return; }
    this.begin('review').memory_id = memoryId; await this.execute();
  }
  askDelete(memoryId: string): void { if (this.editable() && this.find(memoryId) !== undefined) { this.cancelConfirmations(); this.state.confirmDeleteId = memoryId; this.publish(); } }
  cancelDelete(): void { this.state.confirmDeleteId = ''; this.publish(); }
  async delete(): Promise<void> {
    const memoryId = this.state.confirmDeleteId; if (!this.editable() || this.find(memoryId) === undefined) { return; }
    this.begin('delete').memory_id = memoryId; await this.execute();
  }
  askClear(): void { if (this.editable()) { this.cancelConfirmations(); this.state.confirmClear = true; this.publish(); } }
  cancelClear(): void { this.state.confirmClear = false; this.publish(); }
  async clear(): Promise<void> { if (!this.editable() || !this.state.confirmClear) { return; } this.begin('clear'); await this.execute(); }
  async retry(): Promise<void> { if (!this.disposed && this.active && this.operation !== null && !this.writing) { await this.execute(); } }
  private current(request: number, generation: number): boolean { return !this.disposed && this.active && request === this.request && generation === this.generation; }
  private matches(result: MemorySnapshot, operation: RetainedMemoryOperation): boolean {
    const payload = operation.payload;
    if (payload.action === 'settings') { return result.enabled === payload.enabled; }
    if (payload.action === 'clear') { return result.items.length === 0 && result.enabled === operation.enabledAtStart; }
    const selected = result.items.find((item: MemoryItem) => item.memory_id === payload.memory_id);
    if (payload.action === 'delete') { return selected === undefined; }
    if (payload.action === 'confirm') { return selected !== undefined && selected.status === 'active'; }
    if (payload.action === 'review') { return selected !== undefined && selected.status === 'active' &&
      selected.approval_status === 'accepted' && selected.lifecycle_status === 'active'; }
    return result.items.some((item: MemoryItem) => (payload.memory_id === undefined || item.memory_id === payload.memory_id) &&
      item.key === payload.key && item.value === payload.value && item.status === 'active' && item.origin === 'manual');
  }
  private async execute(): Promise<void> {
    if (this.operation === null || this.writing || this.disposed || !this.active) { return; }
    const operation = this.operation; const request = ++this.request; const generation = this.generation;
    this.writing = true; this.state.phase = 'saving'; this.state.message = '正在更新长期记忆，请稍候。'; this.publish();
    try {
      const result = await this.api.operateMemory(copyMemoryOperation(operation.payload));
      if (!this.current(request, generation)) { return; }
      if (!validMemorySnapshot(result) || result.revision <= operation.payload.base_revision || this.state.snapshot !== null && result.revision < this.state.snapshot.revision) { throw new Error('INVALID_MEMORY_RECEIPT'); }
      const matches = this.matches(result, operation); this.state.snapshot = copyMemorySnapshot(result); this.operation = null; this.state.phase = 'applied';
      if (matches && (operation.payload.action === 'save' || operation.payload.action === 'clear' || operation.payload.action === 'delete' && operation.payload.memory_id === this.state.draft.memoryId)) {
        this.state.draft = emptyMemoryDraft(); this.state.dirty = false; this.state.issues = [];
      }
      this.state.message = matches ? operation.payload.action === 'clear' ? '已清空长期记忆，启停状态保持不变。开启时，后续对话仍可产生新的记忆。' :
        operation.payload.action === 'settings' && !result.enabled ? '已关闭长期记忆，停止使用与提炼；已保存内容仍可管理。' : '本次记忆操作已核对，从后续请求生效。' :
        '原操作已核对，但随后已有其他修改。当前显示最新记忆，未保存内容仍保留，请重新核对。';
    } catch (error) {
      if (!this.current(request, generation)) { return; }
      if (error instanceof CampusFlowRequestError && error.statusCode === 409) {
        this.operation = null; this.needsRefresh = true; this.state.phase = 'stale'; this.state.message = '记忆已被其他操作修改或原操作已失效。请先刷新，核对保留的内容后再保存。';
      } else if (error instanceof CampusFlowRequestError && [400, 401, 403, 404, 422].includes(error.statusCode)) {
        this.operation = null; this.state.phase = 'error'; this.state.message = '本次操作未被接受，请检查登录、输入或当前记忆。未保存内容仍保留。';
      } else { this.state.phase = 'unknown'; this.state.message = '未能确认本次操作结果。请使用原操作重试核对，确认前暂不能发起新操作。'; }
    } finally {
      if (generation === this.generation) { this.writing = false; if (!this.disposed) { this.publish(); } }
    }
  }
  dispose(): void { this.disposed = true; this.generation++; this.request++; this.mergeRequest++; this.operation = null; this.mergeOperation = null; }
}
