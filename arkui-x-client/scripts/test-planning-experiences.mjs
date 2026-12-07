import './helpers/theme-fixture.mjs';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { stripThemeTypeScriptTypes as stripTypes } from './helpers/theme-fixture.mjs';
import { test } from 'node:test';

const read = name => readFileSync(new URL(`../entry/src/main/ets/${name}.ets`, import.meta.url), 'utf8');
const clean = source => stripTypes(source.replace(/^import [\s\S]*? from '[^']+';\r?\n/gm, '')).replace(/^export /gm, '');
const feedbackApi = new Function(clean(read('utils/AgentFeedback')) + '\nreturn { CampusFlowRequestError };')();
const memoryApi = new Function('CampusFlowRequestError', clean(read('utils/LongTermMemory')) + '\nreturn { memoryOperationId };')(feedbackApi.CampusFlowRequestError);
const controllerPath = new URL('../entry/src/main/ets/utils/PlanningExperiences.ets', import.meta.url);
const names = ['PlanningExperiencesController', 'defaultExperienceState', 'validExperienceSnapshot', 'experienceFeedbackLabel', 'experienceStatusLabel'];
const api = existsSync(controllerPath) ? new Function('CampusFlowRequestError', 'memoryOperationId', clean(read('utils/PlanningExperiences')) + `\nreturn {${names.join(',')}};`)(feedbackApi.CampusFlowRequestError, memoryApi.memoryOperationId) : {};
const stamp = '2026-12-05T08:00:00Z';
const uuid = '11111111-1111-4111-8111-111111111111';
const source = (extra = {}) => ({ record_id: 'record1', task_id: 'task1', task_title: '复习数据结构', record_revision: 2, task_version: 3, target_minutes: 30, ended_at: stamp, ...extra });
const item = (extra = {}) => ({ experience_id: 'e1', scope_id: 'plan:1', scope_label: '数据结构计划', target_minutes: 30, sample_count: 3, suitable_count: 1, too_long_count: 1, too_short_count: 0, unknown_count: 1, day_count: 2, status: 'candidate', summary: '30分钟反馈分布', updated_at: stamp, expires_at: '2099-01-01T00:00:00Z', ...extra });
const observation = (extra = {}) => ({ observation_id: 'o1', experience_id: 'e1', record_id: 'record1', task_id: 'task1', task_title: '复习数据结构', target_minutes: 30, feedback: 'suitable', observed_at: stamp, ...extra });
const snapshot = (extra = {}) => ({ enabled: false, memory_enabled: true, revision: 0, items: [], observations: [], sources: [source()], ...extra });
const tick = () => new Promise(resolve => setImmediate(resolve));
const deferred = () => { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b; }); return { promise, resolve, reject }; };
function setup(hooks = {}) {
  assert.equal(typeof api.PlanningExperiencesController, 'function', 'native experience controller is required');
  const calls = [], states = []; let latest = hooks.initial ?? snapshot(), ids = 0;
  const gateway = {
    async experiences() { calls.push(['get']); return hooks.get ? hooks.get() : latest; },
    async operateExperience(payload) {
      calls.push(['write', structuredClone(payload)]); if (hooks.write) return hooks.write(payload);
      let items = latest.items.map(x => ({ ...x })), observations = latest.observations.map(x => ({ ...x }));
      if (payload.action === 'feedback') observations = [...observations.filter(x => x.record_id !== payload.record_id), observation({ feedback: payload.feedback })];
      if (payload.action === 'delete_feedback') observations = observations.filter(x => x.observation_id !== payload.observation_id);
      if (payload.action === 'confirm') items = items.map(x => x.experience_id === payload.experience_id ? { ...x, status: 'confirmed' } : x);
      if (payload.action === 'delete') { items = items.filter(x => x.experience_id !== payload.experience_id); observations = observations.filter(x => x.experience_id !== payload.experience_id); }
      if (payload.action === 'clear') { items = []; observations = []; }
      latest = { ...latest, enabled: payload.action === 'settings' ? payload.enabled : latest.enabled, revision: payload.base_revision + 1, items, observations };
      return latest;
    }
  };
  const c = new api.PlanningExperiencesController(gateway, state => states.push(state), () => { ids++; return uuid; });
  c.configure('server|owner|token', gateway); c.setActive(true);
  return { c, calls, gateway, states, ids: () => ids, setLatest: value => latest = value };
}

test('native experience snapshot rejects malformed values, duplicate identities and invalid counts', () => {
  assert.equal(typeof api.validExperienceSnapshot, 'function', 'snapshot validator is required');
  assert.equal(api.validExperienceSnapshot(snapshot({ items: [item()], observations: [observation()] })), true);
  for (const value of [null, snapshot({ enabled: 'false' }), snapshot({ memory_enabled: 1 }), snapshot({ revision: -1 }),
    snapshot({ sources: [null] }), snapshot({ sources: [source({ task_version: 0 })] }), snapshot({ sources: [source({ ended_at: 'bad' })] }),
    snapshot({ sources: [source(), source()] }), snapshot({ items: [item({ status: 'active' })] }), snapshot({ items: [item({ suitable_count: -1 })] }),
    snapshot({ items: [item({ sample_count: 4 })] }), snapshot({ items: [item({ day_count: 4 })] }), snapshot({ observations: [observation({ feedback: 'failed' })] }),
    snapshot({ observations: [observation(), observation()] }), snapshot({ items: [item({ summary: 123 })] })]) assert.equal(api.validExperienceSnapshot(value), false, JSON.stringify(value));
});

test('experience accumulation remains independent, defaults off and requires memory for enabling or feedback', async () => {
  const f = setup(); await tick(); assert.equal(f.calls.filter(x => x[0] === 'write').length, 0);
  f.c.selectSource('record1'); f.c.selectFeedback('suitable'); await f.c.saveFeedback(); assert.equal(f.ids(), 0);
  await f.c.setEnabled(true); assert.equal(f.c.snapshot().snapshot.enabled, true);
  f.c.selectSource('record1'); f.c.selectFeedback('unknown'); await f.c.saveFeedback(); assert.equal(f.calls.at(-1)[1].feedback, 'unknown');
  const blocked = setup({ initial: snapshot({ memory_enabled: false }) }); await tick(); await blocked.c.setEnabled(true); assert.equal(blocked.ids(), 0);
});

test('feedback binds chosen ended record and task versions and correction replaces the chosen vote', async () => {
  const f = setup({ initial: snapshot({ enabled: true, observations: [observation()] }) }); await tick();
  f.c.startCorrection('o1'); f.c.selectFeedback('too_long'); await f.c.saveFeedback();
  assert.deepEqual(f.calls.at(-1)[1], { operation_id: uuid, base_revision: 0, action: 'feedback', record_id: 'record1', expected_record_revision: 2, expected_task_version: 3, feedback: 'too_long' });
  assert.equal(f.c.snapshot().snapshot.observations.length, 1); assert.equal(f.c.snapshot().snapshot.observations[0].feedback, 'too_long');
  f.c.selectSource('record1'); f.c.selectFeedback('too_short'); f.setLatest(snapshot({ enabled: true, revision: 2, sources: [source({ task_version: 4 })] })); await f.c.load();
  await f.c.saveFeedback(); assert.equal(f.ids(), 1, 'refresh must not silently rebind an old selection to newer task evidence');
  f.c.selectSource('record1'); await f.c.saveFeedback(); assert.equal(f.calls.at(-1)[1].expected_task_version, 4);
});

test('candidate confirmation, observation removal, item deletion and clear require their explicit choices', async () => {
  const f = setup({ initial: snapshot({ enabled: true, items: [item()], observations: [observation()] }) }); await tick();
  await f.c.confirm(); await f.c.deleteFeedback(); await f.c.delete(); await f.c.clear(); assert.equal(f.ids(), 0);
  f.c.askConfirm('e1'); await f.c.confirm(); assert.equal(f.c.snapshot().snapshot.items[0].status, 'confirmed');
  f.c.askDeleteFeedback('o1'); await f.c.deleteFeedback(); assert.equal(f.c.snapshot().snapshot.observations.length, 0);
  f.c.askDelete('e1'); f.c.cancelConfirmations(); await f.c.delete(); assert.equal(f.ids(), 2);
  f.c.askDelete('e1'); await f.c.delete(); assert.equal(f.c.snapshot().snapshot.items.length, 0);
  f.c.askClear(); await f.c.clear(); assert.equal(f.calls.at(-1)[1].action, 'clear'); assert.equal(f.c.snapshot().snapshot.enabled, true);
  const observing = setup({ initial: snapshot({ enabled: true, items: [item({ status: 'observing' })] }) }); await tick(); observing.c.askConfirm('e1'); await observing.c.confirm(); assert.equal(observing.ids(), 0);
});

test('unknown POST retries the immutable original operation and a refresh cannot clear its uncertainty', async () => {
  const pending = deferred(), f = setup({ initial: snapshot({ enabled: true }), write: payload => { payload.operation_id = 'injected'; payload.feedback = 'unknown'; return pending.promise; } }); await tick();
  f.c.selectSource('record1'); f.c.selectFeedback('suitable'); const saving = f.c.saveFeedback(); await f.c.saveFeedback(); assert.equal(f.ids(), 1);
  pending.reject(Error('offline')); await saving; assert.equal(f.c.snapshot().phase, 'unknown');
  f.setLatest(snapshot({ enabled: true, revision: 2 })); await f.c.load(); assert.equal(f.c.snapshot().canRetry, true);
  f.gateway.operateExperience = async payload => { f.calls.push(['retry', payload]); return snapshot({ enabled: true, revision: 3, observations: [observation()] }); };
  await f.c.retry(); assert.equal(f.calls.at(-1)[1].operation_id, uuid); assert.equal(f.calls.at(-1)[1].feedback, 'suitable');
  assert.equal(f.c.snapshot().phase, 'applied'); assert.equal(f.c.snapshot().canRetry, false);
});

test('malformed and backward receipts remain uncertain while stale source conflicts require successful refresh', async () => {
  for (const result of [null, snapshot(), snapshot({ revision: 1, observations: [observation({ feedback: 'bad' })] })]) {
    const f = setup({ write: () => result }); await tick(); await f.c.setEnabled(true); assert.equal(f.c.snapshot().phase, 'unknown'); assert.equal(f.c.snapshot().canRetry, true);
  }
  const f = setup({ initial: snapshot({ enabled: true }), write: () => { throw new feedbackApi.CampusFlowRequestError(409, 'EXPERIENCES_CHANGED', 'private detail'); } }); await tick();
  f.c.selectSource('record1'); f.c.selectFeedback('suitable'); await f.c.saveFeedback(); assert.equal(f.c.editable(), false); assert.equal(f.c.snapshot().phase, 'stale');
  f.gateway.experiences = async () => { throw Error('offline'); }; await f.c.load(); f.c.setActive(false); f.c.setActive(true); assert.equal(f.c.editable(), false);
  assert.doesNotMatch(f.c.snapshot().message, /private/); await tick(); f.gateway.experiences = async () => snapshot({ enabled: true, revision: 4 }); await f.c.load(); assert.equal(f.c.editable(), true);
});

test('account and server changes discard private state and late read/write responses', async () => {
  const pending = deferred(), f = setup({ initial: snapshot({ enabled: true }), write: () => pending.promise }); await tick();
  f.c.selectSource('record1'); f.c.selectFeedback('too_long'); const saving = f.c.saveFeedback();
  const other = { experiences: async () => snapshot({ revision: 4, sources: [] }), operateExperience: async () => snapshot({ revision: 5 }) };
  f.c.configure('other|owner2|token2', other); await tick(); pending.resolve(snapshot({ revision: 99, observations: [observation()] })); await saving;
  assert.equal(f.c.snapshot().snapshot.revision, 4); assert.equal(f.c.snapshot().draft.source, null); assert.equal(f.c.snapshot().canRetry, false);
  const reading = deferred(); f.c.configure('third|owner2|token2', { ...other, experiences: () => reading.promise }); f.c.setActive(false); reading.resolve(snapshot({ revision: 99 })); await tick(); assert.equal(f.c.snapshot().snapshot, null);
});

test('hiding a pending write discards its late response while retaining exactly one retry intent', async () => {
  const pending = deferred(), f = setup({ write: () => pending.promise }); await tick(); const saving = f.c.setEnabled(true);
  f.c.setActive(false); f.c.setActive(true); assert.equal(f.c.snapshot().canRetry, false); pending.resolve(snapshot({ enabled: true, revision: 1 })); await saving;
  assert.equal(f.c.snapshot().snapshot.revision, 0); assert.equal(f.c.snapshot().phase, 'unknown'); assert.equal(f.c.snapshot().canRetry, true);
  const before = f.states.length; f.c.dispose(); await f.c.retry(); assert.equal(f.states.length, before);
});

test('published experience state cannot mutate retained records or the feedback draft', async () => {
  const f = setup({ initial: snapshot({ enabled: true, items: [item()], observations: [observation()] }) }); await tick(); f.c.selectSource('record1');
  const state = f.c.snapshot(); state.snapshot.items[0].summary = 'injected'; state.snapshot.observations[0].feedback = 'unknown'; state.draft.source.task_version = 99;
  assert.equal(f.c.snapshot().snapshot.items[0].summary, '30分钟反馈分布'); assert.equal(f.c.snapshot().draft.source.task_version, 3); assert.equal(f.c.snapshot().snapshot.observations[0].feedback, 'suitable');
});

test('returning to the panel refreshes memory/source availability before accepting a new operation', async () => {
  const f = setup({ initial: snapshot({ enabled: true }) }); await tick(); f.c.setActive(false);
  const pending = deferred(); f.gateway.experiences = () => pending.promise; f.c.setActive(true);
  assert.equal(f.c.editable(), false); await f.c.setEnabled(false); assert.equal(f.ids(), 0);
  pending.resolve(snapshot({ enabled: true, memory_enabled: false, revision: 1 })); await tick();
  assert.equal(f.c.canFeedback(), false); assert.equal(f.c.snapshot().snapshot.memory_enabled, false);
});

test('external memory refresh arriving during a write is eventually read before further mutations', async () => {
  const pending = deferred(), f = setup({ write: () => pending.promise }); await tick(); const saving = f.c.setEnabled(true);
  f.setLatest(snapshot({ enabled: true, memory_enabled: false, revision: 2 })); await f.c.load();
  pending.resolve(snapshot({ enabled: true, revision: 1 })); await saving; await tick();
  assert.equal(f.c.snapshot().snapshot.memory_enabled, false); assert.equal(f.c.snapshot().snapshot.revision, 2); assert.equal(f.c.canFeedback(), false);
});

test('a failed availability refresh blocks new mutations until a successful current snapshot is read', async () => {
  const f = setup({ initial: snapshot({ enabled: true }) }); await tick(); f.c.setActive(false);
  f.gateway.experiences = async () => { throw Error('offline'); }; f.c.setActive(true); await tick();
  assert.equal(f.c.editable(), false); await f.c.setEnabled(false); assert.equal(f.ids(), 0);
  f.gateway.experiences = async () => snapshot({ enabled: true, revision: 1 }); await f.c.load(); assert.equal(f.c.editable(), true);
});

test('paused experience evidence remains removable while feedback and candidate confirmation are gated by both flags', async () => {
  const f = setup({ initial: snapshot({ enabled: true, memory_enabled: false, items: [item()], observations: [observation()], sources: [] }) }); await tick();
  f.c.askConfirm('e1'); await f.c.confirm(); f.c.startCorrection('o1'); await f.c.saveFeedback(); assert.equal(f.ids(), 0);
  await f.c.setEnabled(false); assert.equal(f.c.snapshot().snapshot.items.length, 1); assert.equal(f.c.snapshot().snapshot.observations.length, 1);
  f.c.askDeleteFeedback('o1'); await f.c.deleteFeedback(); assert.equal(f.c.snapshot().snapshot.observations.length, 0);
  f.c.askDelete('e1'); await f.c.delete(); assert.equal(f.c.snapshot().snapshot.items.length, 0);
});

function panelFixture() {
  const path = new URL('../entry/src/main/ets/components/PlanningExperiencesPanel.ets', import.meta.url);
  assert.ok(existsSync(path), 'native experience panel is required');
  const source = readFileSync(path, 'utf8');
  const code = source.slice(0, source.indexOf('\n  @Builder')).replace(/^import [^\n]+;\r?\n/gm, '')
    .replace(/^@Component\r?\n/gm, '').replace(/@(State|Prop)\s+|@Watch\('[^']+'\)\s*/g, '')
    .replace('export struct PlanningExperiencesPanel', 'class PlanningExperiencesPanel') + '\n}';
  const calls = []; let latest = snapshot({ enabled: true, items: [item()], observations: [observation()] });
  class Gateway {
    async experiences() { calls.push(['get']); return latest; }
    async operateExperience(payload) {
      calls.push(['write', payload]); latest = { ...latest, revision: latest.revision + 1,
        observations: payload.action === 'feedback' ? [observation({ feedback: payload.feedback })] : latest.observations };
      return latest;
    }
  }
  const Panel = new Function('CampusFlowApi', ...Object.keys(api), stripTypes(code) + '\nreturn PlanningExperiencesPanel;')(Gateway, ...Object.values(api));
  const page = new Panel(); page.baseUrl = 'server'; page.token = 'token'; page.userId = 'owner'; page.aboutToAppear();
  return { page, calls, setLatest: value => latest = value };
}

test('native panel routes correction and resets private feedback after account, token and memory changes', async () => {
  const f = panelFixture(); await tick(); f.page.instance().startCorrection('o1'); f.page.instance().selectFeedback('too_short');
  await f.page.instance().saveFeedback(); assert.equal(f.calls.at(-1)[1].feedback, 'too_short');
  f.setLatest(snapshot({ enabled: true, memory_enabled: false, revision: 2 })); f.page.refreshKey = 'memory2'; f.page.refreshChanged(); await tick();
  assert.equal(f.page.state.snapshot.memory_enabled, false); assert.equal(f.page.instance().canFeedback(), false);
  f.page.token = 'other'; f.page.userId = 'other'; f.page.connectionChanged(); await tick(); assert.equal(f.page.state.draft.source, null);
  f.page.aboutToDisappear(); assert.equal(f.page.controller, null); assert.equal(f.page.alive, false);
});

test('ProfilePage installs the experience panel and memory-applied refresh callback together', () => {
  const profile = read('pages/ProfilePage');
  assert.match(profile, /PlanningExperiencesPanel\(\{/);
  assert.match(profile, /LongTermMemoryPanel\(\{[^\n]*onApplied:/);
  assert.match(profile, /refreshKey: this\.experienceRefreshKey/);
  assert.match(profile, /LongTermMemoryPanel\(\{[^\n]+\}\)\r?\n\s+\.visibility\(/, 'memory panel must retain its existing section visibility');
});

test('native experience API uses exact authenticated owner-bound routes and versioned bodies', async () => {
  const calls = []; let destroyed = 0;
  const http = { RequestMethod: { GET: 'GET', POST: 'POST', PUT: 'PUT', DELETE: 'DELETE' }, HttpDataType: { STRING: 'STRING' }, createHttp: () => ({ async request(url, options) { calls.push({ url, options }); return { responseCode: 200, result: JSON.stringify(snapshot()) }; }, destroy() { destroyed++; } }) };
  const Api = new Function('http', ...Object.keys(feedbackApi), clean(read('services/CampusFlowApi')) + '\nreturn CampusFlowApi;')(http, ...Object.values(feedbackApi));
  const gateway = new Api('https://fixture.invalid/', 'token'); assert.equal(typeof gateway.experiences, 'function');
  await gateway.experiences(); const payload = { operation_id: uuid, base_revision: 7, action: 'feedback', record_id: 'record1', expected_record_revision: 2, expected_task_version: 3, feedback: 'unknown' }; await gateway.operateExperience(payload);
  assert.deepEqual(calls.map(x => [x.url, x.options.method]), [['https://fixture.invalid/api/v1/experiences', 'GET'], ['https://fixture.invalid/api/v1/experiences/operations', 'POST']]);
  assert.deepEqual(JSON.parse(calls[1].options.extraData), payload); assert.ok(calls.every(x => x.options.header.Authorization === 'Bearer token')); assert.equal(destroyed, 2);
});
