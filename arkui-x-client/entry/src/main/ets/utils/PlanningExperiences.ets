import { ExperienceGateway, ExperienceItem, ExperienceObservation, ExperienceSource, ExperienceSnapshot, ExperienceOperation } from '../model/ExperienceModels';
import { CampusFlowRequestError } from './AgentFeedback';
import { memoryOperationId } from './LongTermMemory';

export interface ExperienceDraft { source: ExperienceSource | null; feedback: string; }
export interface ExperienceState {
  phase: string;
  snapshot: ExperienceSnapshot | null;
  draft: ExperienceDraft;
  message: string;
  canRetry: boolean;
  confirmId: string;
  confirmDeleteId: string;
  confirmDeleteFeedbackId: string;
  confirmClear: boolean;
}
interface RetainedExperienceOperation { payload: ExperienceOperation; enabledAtStart: boolean; }

export function defaultExperienceState(): ExperienceState {
  return { phase: 'idle', snapshot: null, draft: { source: null, feedback: '' }, message: '', canRetry: false,
    confirmId: '', confirmDeleteId: '', confirmDeleteFeedbackId: '', confirmClear: false };
}
function copySource(value: ExperienceSource): ExperienceSource {
  return { record_id: value.record_id, task_id: value.task_id, task_title: value.task_title, record_revision: value.record_revision,
    task_version: value.task_version, target_minutes: value.target_minutes, ended_at: value.ended_at };
}
function copyItem(value: ExperienceItem): ExperienceItem {
  return { experience_id: value.experience_id, scope_id: value.scope_id, scope_label: value.scope_label, target_minutes: value.target_minutes,
    sample_count: value.sample_count, suitable_count: value.suitable_count, too_long_count: value.too_long_count,
    too_short_count: value.too_short_count, unknown_count: value.unknown_count, day_count: value.day_count,
    status: value.status, summary: value.summary, updated_at: value.updated_at, expires_at: value.expires_at };
}
function copyObservation(value: ExperienceObservation): ExperienceObservation {
  return { observation_id: value.observation_id, experience_id: value.experience_id, record_id: value.record_id, task_id: value.task_id,
    task_title: value.task_title, target_minutes: value.target_minutes, feedback: value.feedback, observed_at: value.observed_at };
}
function copySnapshot(value: ExperienceSnapshot): ExperienceSnapshot {
  return { enabled: value.enabled, memory_enabled: value.memory_enabled, revision: value.revision,
    items: value.items.map((item: ExperienceItem): ExperienceItem => copyItem(item)),
    observations: value.observations.map((item: ExperienceObservation): ExperienceObservation => copyObservation(item)),
    sources: value.sources.map((item: ExperienceSource): ExperienceSource => copySource(item)) };
}
function copyOperation(value: ExperienceOperation): ExperienceOperation {
  const result: ExperienceOperation = { operation_id: value.operation_id, base_revision: value.base_revision, action: value.action };
  if (value.enabled !== undefined) { result.enabled = value.enabled; }
  if (value.record_id !== undefined) { result.record_id = value.record_id; }
  if (value.expected_record_revision !== undefined) { result.expected_record_revision = value.expected_record_revision; }
  if (value.expected_task_version !== undefined) { result.expected_task_version = value.expected_task_version; }
  if (value.feedback !== undefined) { result.feedback = value.feedback; }
  if (value.session_id !== undefined) { result.session_id = value.session_id; }
  if (value.observation_id !== undefined) { result.observation_id = value.observation_id; }
  if (value.experience_id !== undefined) { result.experience_id = value.experience_id; }
  return result;
}
function text(value: string, max: number = 4096): boolean { return typeof value === 'string' && value.length > 0 && value.length <= max; }
function time(value: string): boolean { return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(value) && Number.isFinite(Date.parse(value)); }
function count(value: number): boolean { return Number.isSafeInteger(value) && value >= 0; }
function minutes(value: number): boolean { return Number.isSafeInteger(value) && value >= 1 && value <= 1440; }
function feedback(value: string): boolean { return ['suitable', 'too_long', 'too_short', 'unknown'].includes(value); }
function validItem(value: ExperienceItem): boolean {
  return value !== null && typeof value === 'object' && text(value.experience_id, 128) && text(value.scope_id, 256) && text(value.scope_label) &&
    minutes(value.target_minutes) && count(value.sample_count) && count(value.suitable_count) && count(value.too_long_count) &&
    count(value.too_short_count) && count(value.unknown_count) && count(value.day_count) && value.day_count <= value.sample_count &&
    value.sample_count === value.suitable_count + value.too_long_count + value.too_short_count + value.unknown_count &&
    ['observing', 'candidate', 'confirmed', 'needs_review'].includes(value.status) && text(value.summary) && time(value.updated_at) && time(value.expires_at);
}
function validSource(value: ExperienceSource): boolean {
  return value !== null && typeof value === 'object' && text(value.record_id, 128) && text(value.task_id, 128) && text(value.task_title) &&
    count(value.record_revision) && value.record_revision > 0 && count(value.task_version) && value.task_version > 0 && minutes(value.target_minutes) && time(value.ended_at);
}
function validObservation(value: ExperienceObservation): boolean {
  return value !== null && typeof value === 'object' && text(value.observation_id, 128) && text(value.experience_id, 128) && text(value.record_id, 128) &&
    text(value.task_id, 128) && text(value.task_title) && minutes(value.target_minutes) && feedback(value.feedback) && time(value.observed_at);
}
export function validExperienceSnapshot(value: ExperienceSnapshot): boolean {
  if (value === null || typeof value !== 'object' || typeof value.enabled !== 'boolean' || typeof value.memory_enabled !== 'boolean' ||
    !count(value.revision) || !Array.isArray(value.items) || !Array.isArray(value.observations) || !Array.isArray(value.sources)) { return false; }
  const itemIds: string[] = []; const observationIds: string[] = []; const recordIds: string[] = []; const sourceIds: string[] = [];
  for (let index = 0; index < value.items.length; index++) {
    const item = value.items[index]; if (!validItem(item) || itemIds.includes(item.experience_id)) { return false; } itemIds.push(item.experience_id);
  }
  for (let index = 0; index < value.observations.length; index++) {
    const item = value.observations[index];
    if (!validObservation(item) || observationIds.includes(item.observation_id) || recordIds.includes(item.record_id)) { return false; }
    observationIds.push(item.observation_id); recordIds.push(item.record_id);
  }
  for (let index = 0; index < value.sources.length; index++) {
    const item = value.sources[index]; if (!validSource(item) || sourceIds.includes(item.record_id)) { return false; } sourceIds.push(item.record_id);
  }
  return true;
}
export function experienceFeedbackLabel(value: string): string {
  if (value === 'suitable') { return '合适'; } if (value === 'too_long') { return '太长'; }
  return value === 'too_short' ? '太短' : '不确定';
}
export function experienceStatusLabel(value: string): string {
  if (value === 'candidate') { return '候选，待本人确认'; } if (value === 'confirmed') { return '已确认当前证据'; }
  return value === 'needs_review' ? '证据变化，待重新核对' : '观察中，证据尚不足';
}

export class PlanningExperiencesController {
  private api: ExperienceGateway;
  private notify: (state: ExperienceState) => void;
  private idFactory: () => string;
  private state: ExperienceState = defaultExperienceState();
  private operation: RetainedExperienceOperation | null = null;
  private scope: string = '';
  private generation: number = 0;
  private request: number = 0;
  private active: boolean = false;
  private disposed: boolean = false;
  private writing: boolean = false;
  private needsRefresh: boolean = false;
  private reloadRequested: boolean = false;
  constructor(api: ExperienceGateway, notify: (state: ExperienceState) => void, idFactory: () => string = memoryOperationId) {
    this.api = api; this.notify = notify; this.idFactory = idFactory;
  }
  snapshot(): ExperienceState {
    return { phase: this.state.phase, snapshot: this.state.snapshot === null ? null : copySnapshot(this.state.snapshot),
      draft: { source: this.state.draft.source === null ? null : copySource(this.state.draft.source), feedback: this.state.draft.feedback },
      message: this.state.message, canRetry: this.state.canRetry, confirmId: this.state.confirmId, confirmDeleteId: this.state.confirmDeleteId,
      confirmDeleteFeedbackId: this.state.confirmDeleteFeedbackId, confirmClear: this.state.confirmClear };
  }
  private publish(): void { this.state.canRetry = this.operation !== null && !this.writing; if (!this.disposed) { this.notify(this.snapshot()); } }
  configure(scope: string, api: ExperienceGateway): void {
    if (this.disposed) { return; } if (scope === this.scope) { this.api = api; return; }
    this.generation++; this.request++; this.scope = scope; this.api = api; this.operation = null; this.writing = false; this.needsRefresh = false; this.reloadRequested = false;
    this.state = defaultExperienceState(); this.publish(); if (this.active) { this.load(); }
  }
  setActive(active: boolean): void {
    if (this.disposed || this.active === active) { return; } this.active = active; this.request++;
    if (!active) {
      this.resetConfirmations();
      if (this.operation !== null) { this.state.phase = 'unknown'; this.state.message = '原操作结果待核对，返回后可使用原操作重试。'; }
      else if (this.state.phase === 'loading') { this.state.phase = this.needsRefresh ? 'stale' : 'idle'; }
      this.publish();
    } else if (this.operation === null) { this.load(); }
  }
  editable(): boolean {
    return !this.disposed && this.active && !this.needsRefresh && this.operation === null && !this.writing &&
      this.state.snapshot !== null && !['loading', 'stale'].includes(this.state.phase);
  }
  canFeedback(): boolean { return this.editable() && this.state.snapshot?.enabled === true && this.state.snapshot?.memory_enabled === true; }
  private find(id: string): ExperienceItem | undefined { return this.state.snapshot?.items.find((item: ExperienceItem) => item.experience_id === id); }
  private findSource(id: string): ExperienceSource | undefined { return this.state.snapshot?.sources.find((item: ExperienceSource) => item.record_id === id); }
  private findObservation(id: string): ExperienceObservation | undefined { return this.state.snapshot?.observations.find((item: ExperienceObservation) => item.observation_id === id); }
  private resetConfirmations(): void { this.state.confirmId = ''; this.state.confirmDeleteId = ''; this.state.confirmDeleteFeedbackId = ''; this.state.confirmClear = false; }
  cancelConfirmations(): void { this.resetConfirmations(); this.publish(); }
  selectSource(id: string): void {
    const source = this.findSource(id); if (!this.canFeedback() || source === undefined) { return; }
    this.state.draft.source = copySource(source); this.resetConfirmations(); this.state.message = ''; this.publish();
  }
  selectFeedback(value: string): void {
    if (!this.canFeedback() || !feedback(value)) { return; } this.state.draft.feedback = value; this.resetConfirmations(); this.state.message = ''; this.publish();
  }
  startCorrection(id: string): void {
    const observation = this.findObservation(id); if (!this.canFeedback() || observation === undefined) { return; }
    const source = this.findSource(observation.record_id);
    if (source === undefined) { this.state.message = '原专注记录当前不可反馈，可刷新核对或移除这条反馈。'; this.publish(); return; }
    this.state.draft = { source: copySource(source), feedback: observation.feedback }; this.resetConfirmations();
    this.state.message = '已选择原专注记录，修改感受后保存会替换原反馈，不增加独立任务数。'; this.publish();
  }
  async load(): Promise<void> {
    if (this.disposed || !this.active) { return; }
    if (this.writing || this.state.phase === 'loading') { this.reloadRequested = true; return; }
    this.reloadRequested = false; this.needsRefresh = true;
    const previousPhase = this.state.phase; const request = ++this.request; const generation = this.generation;
    this.resetConfirmations(); this.state.phase = 'loading'; this.state.message = '正在读取规划经验与可反馈记录。'; this.publish();
    try {
      const result = await this.api.experiences(); if (!this.current(request, generation)) { return; }
      if (!validExperienceSnapshot(result) || this.state.snapshot !== null && result.revision < this.state.snapshot.revision) { throw new Error('INVALID_EXPERIENCE_SNAPSHOT'); }
      this.state.snapshot = copySnapshot(result); this.needsRefresh = false; this.state.phase = this.operation === null ? 'editing' : 'unknown';
      this.state.message = this.operation === null ? '已读取当前经验。已选记录保留原版本，来源变化后须重新选择。' : '已读取当前状态；原操作仍待核对，请使用原操作重试。';
    } catch {
      if (this.current(request, generation)) { this.state.phase = this.operation !== null ? 'unknown' : previousPhase === 'stale' ? 'stale' : 'error'; this.state.message = '读取未完成，请检查连接后刷新。原反馈选择已保留。'; }
    } finally { if (this.current(request, generation)) { this.publish(); if (this.reloadRequested) { this.load(); } } }
  }
  private begin(action: string): ExperienceOperation {
    const snapshot = this.state.snapshot as ExperienceSnapshot;
    const payload: ExperienceOperation = { operation_id: this.idFactory(), base_revision: snapshot.revision, action: action };
    this.operation = { payload: payload, enabledAtStart: snapshot.enabled }; this.resetConfirmations(); return payload;
  }
  async setEnabled(enabled: boolean): Promise<void> {
    if (!this.editable() || typeof enabled !== 'boolean' || this.state.snapshot?.enabled === enabled || enabled && !this.state.snapshot?.memory_enabled) { return; }
    this.begin('settings').enabled = enabled; await this.execute();
  }
  async saveFeedback(): Promise<void> {
    if (!this.canFeedback()) { return; }
    const chosen = this.state.draft.source; const current = chosen === null ? undefined : this.findSource(chosen.record_id);
    if (chosen === null || current === undefined || current.record_revision !== chosen.record_revision || current.task_version !== chosen.task_version ||
      current.task_id !== chosen.task_id || current.target_minutes !== chosen.target_minutes || !feedback(this.state.draft.feedback)) {
      this.state.message = '请选择当前可反馈记录和感受；来源已变化时须重新选择，不能沿用旧版本。'; this.publish(); return;
    }
    const payload = this.begin('feedback'); payload.record_id = chosen.record_id; payload.expected_record_revision = chosen.record_revision;
    payload.expected_task_version = chosen.task_version; payload.feedback = this.state.draft.feedback; await this.execute();
  }
  private confirmable(id: string): boolean {
    const item = this.find(id); return this.canFeedback() && item !== undefined && ['candidate', 'needs_review'].includes(item.status) &&
      item.sample_count >= 3 && item.day_count >= 2 && Date.parse(item.expires_at) > Date.now();
  }
  askConfirm(id: string): void { if (this.confirmable(id)) { this.resetConfirmations(); this.state.confirmId = id; this.publish(); } }
  async confirm(): Promise<void> {
    const id = this.state.confirmId; if (!this.confirmable(id)) { return; } this.begin('confirm').experience_id = id; await this.execute();
  }
  askDelete(id: string): void { if (this.editable() && this.find(id) !== undefined) { this.resetConfirmations(); this.state.confirmDeleteId = id; this.publish(); } }
  async delete(): Promise<void> {
    const id = this.state.confirmDeleteId; if (!this.editable() || this.find(id) === undefined) { return; } this.begin('delete').experience_id = id; await this.execute();
  }
  askDeleteFeedback(id: string): void { if (this.editable() && this.findObservation(id) !== undefined) { this.resetConfirmations(); this.state.confirmDeleteFeedbackId = id; this.publish(); } }
  async deleteFeedback(): Promise<void> {
    const id = this.state.confirmDeleteFeedbackId; if (!this.editable() || this.findObservation(id) === undefined) { return; }
    this.begin('delete_feedback').observation_id = id; await this.execute();
  }
  askClear(): void { if (this.editable()) { this.resetConfirmations(); this.state.confirmClear = true; this.publish(); } }
  async clear(): Promise<void> { if (!this.editable() || !this.state.confirmClear) { return; } this.begin('clear'); await this.execute(); }
  async retry(): Promise<void> { if (!this.disposed && this.active && this.operation !== null && !this.writing) { await this.execute(); } }
  private current(request: number, generation: number): boolean { return !this.disposed && this.active && request === this.request && generation === this.generation; }
  private matches(result: ExperienceSnapshot, operation: RetainedExperienceOperation): boolean {
    const payload = operation.payload;
    if (payload.action === 'settings') { return result.enabled === payload.enabled; }
    if (payload.action === 'clear') { return result.items.length === 0 && result.observations.length === 0 && result.enabled === operation.enabledAtStart; }
    if (payload.action === 'feedback') { return result.observations.some((item: ExperienceObservation) => item.record_id === payload.record_id && item.feedback === payload.feedback); }
    if (payload.action === 'delete_feedback') { return !result.observations.some((item: ExperienceObservation) => item.observation_id === payload.observation_id); }
    const selected = result.items.find((item: ExperienceItem) => item.experience_id === payload.experience_id);
    return payload.action === 'delete' ? selected === undefined : selected !== undefined && selected.status === 'confirmed';
  }
  private async execute(): Promise<void> {
    if (this.operation === null || this.writing || this.disposed || !this.active) { return; }
    const operation = this.operation; const request = ++this.request; const generation = this.generation;
    this.writing = true; this.state.phase = 'saving'; this.state.message = '正在更新规划经验。'; this.publish();
    try {
      const result = await this.api.operateExperience(copyOperation(operation.payload)); if (!this.current(request, generation)) { return; }
      if (!validExperienceSnapshot(result) || result.revision <= operation.payload.base_revision || this.state.snapshot !== null && result.revision < this.state.snapshot.revision) { throw new Error('INVALID_EXPERIENCE_RECEIPT'); }
      const matches = this.matches(result, operation); this.state.snapshot = copySnapshot(result); this.needsRefresh = false; this.operation = null; this.state.phase = 'applied';
      if (matches && ['feedback', 'clear'].includes(operation.payload.action)) { this.state.draft = { source: null, feedback: '' }; }
      this.state.message = matches ? operation.payload.action === 'clear' ? '已清空经验与反馈，启停状态保持不变。' : '操作已核对。只有有效、已确认且与当前规划相关的经验才会作为建议。' :
        '原操作已核对，但随后已有其他修改。当前显示最新状态，请核对保留的选择。';
    } catch (error) {
      if (!this.current(request, generation)) { return; }
      if (error instanceof CampusFlowRequestError && error.statusCode === 409) {
        this.operation = null; this.needsRefresh = true; this.state.phase = 'stale'; this.state.message = '证据或经验版本已变化。请先刷新并重新核对来源后再提交。';
      } else if (error instanceof CampusFlowRequestError && [400, 401, 403, 404, 422].includes(error.statusCode)) {
        this.operation = null; this.state.phase = 'error'; this.state.message = '本次操作未被接受，请核对登录、当前记录和输入。反馈选择仍保留。';
      } else { this.state.phase = 'unknown'; this.state.message = '无法确认操作结果。请使用原操作重试核对；确认前暂不能发起新操作。'; }
    } finally {
      if (generation === this.generation) {
        this.writing = false;
        if (!this.disposed) { this.publish(); if (this.active && this.reloadRequested) { this.load(); } }
      }
    }
  }
  dispose(): void { this.disposed = true; this.generation++; this.request++; this.operation = null; }
}
