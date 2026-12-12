import './helpers/theme-fixture.mjs';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { stripThemeTypeScriptTypes as stripTypes } from './helpers/theme-fixture.mjs';
import test from 'node:test';

const read = name => readFileSync(new URL(`../entry/src/main/ets/${name}.ets`, import.meta.url), 'utf8').replace(/^import [^\n]+;\r?\n/gm, '');
const feedback = await import(`data:text/javascript;base64,${Buffer.from(stripTypes(read('utils/AgentFeedback'))).toString('base64')}`);
const memory = new Function('CampusFlowRequestError', stripTypes(read('utils/LongTermMemory')).replace(/^export /gm, '') + '\nreturn { validMemorySnapshot, memoryOperationId, memoryKeyLabel, memoryDisplayValue };')(feedback.CampusFlowRequestError);
const path = new URL('../entry/src/main/ets/utils/MemoryChanges.ets', import.meta.url);
const changes = existsSync(path) ? new Function('CampusFlowRequestError', ...Object.keys(memory), stripTypes(read('utils/MemoryChanges')).replace(/^export /gm, '') + '\nreturn { MemoryChangesController, defaultMemoryChangesState, memoryProposalActionLabel, memoryProposalValue };')(feedback.CampusFlowRequestError, ...Object.values(memory)) : {};
const proposal = extra => ({ proposal_id: 'p1', action: 'update', memory_id: 'm1', key: 'preferred_period', before: 'evening', after: 'morning', reason: '与已确认偏好冲突', source_session_id: 'session1', base_revision: 2, ...extra });
const snapshot = extra => ({ enabled: true, revision: 3, items: [], proposals: [proposal()], ...extra });
const uuid = '11111111-1111-4111-8111-111111111111';
const tick = () => new Promise(resolve => setImmediate(resolve));
const deferred = () => { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b; }); return { promise, resolve, reject }; };
function setup(hooks = {}, session = 'session1') {
  assert.equal(typeof changes.MemoryChangesController, 'function', 'proposal controller must implement safe decisions');
  let latest = hooks.initial ?? snapshot(), ids = 0; const calls = [], states = [];
  const gateway = {
    async memories() { calls.push(['get']); return hooks.get ? hooks.get() : latest; },
    async resolveMemoryProposal(id, payload) { calls.push(['resolve', id, structuredClone(payload)]); return hooks.resolve ? hooks.resolve(id, payload) : snapshot({ revision: payload.base_revision + 1, proposals: [] }); }
  };
  const c = new changes.MemoryChangesController(gateway, state => states.push(state), () => { ids++; return uuid; });
  c.configure('server|account', gateway, session); c.setActive(true);
  return { c, calls, states, gateway, ids: () => ids, setLatest: value => latest = value };
}

test('proposal snapshots reject malformed actions, controlled values and duplicate proposal IDs', () => {
  assert.equal(memory.validMemorySnapshot(snapshot()), true);
  assert.equal(memory.validMemorySnapshot({ enabled: false, revision: 0, items: [] }), true);
  for (const proposals of [null, [proposal({ action: 'save' })], [proposal({ after: 'night' })], [proposal({ base_revision: -1 })],
    [proposal({ memory_id: 1 })], [proposal({ source_session_id: null })], [proposal(), proposal()], [proposal({ key: 'password' })]]) {
    assert.equal(memory.validMemorySnapshot(snapshot({ proposals })), false, JSON.stringify(proposals));
  }
});

test('chat filters source session while manager shows all pending changes and translates before/after', async () => {
  const initial = snapshot({ proposals: [proposal(), proposal({ proposal_id: 'p2', source_session_id: 'other' }), proposal({ proposal_id: 'legacy', source_session_id: '' })] });
  const chat = setup({ initial }); const manager = setup({ initial }, ''); await tick();
  assert.deepEqual(chat.c.snapshot().proposals.map(value => value.proposal_id), ['p1']);
  assert.equal(manager.c.snapshot().proposals.length, 3);
  assert.equal(changes.memoryProposalValue(proposal(), false), '晚上'); assert.equal(changes.memoryProposalValue(proposal(), true), '上午');
  assert.equal(changes.memoryProposalActionLabel('delete'), '删除');
  chat.c.snapshot().proposals[0].after = 'afternoon'; assert.equal(chat.c.snapshot().proposals[0].after, 'morning');
});

for (const decision of ['accept', 'reject']) test(`${decision} checks current pending proposal and submits current snapshot revision`, async () => {
  const f = setup(); await tick(); f.setLatest(snapshot({ revision: 8 })); await f.c.resolve('p1', decision);
  assert.deepEqual(f.calls.at(-1), ['resolve', 'p1', { operation_id: uuid, base_revision: 8, decision }]);
  assert.equal(f.calls.filter(call => call[0] === 'get').length, 2);
  assert.equal(f.c.snapshot().phase, 'applied'); assert.equal(f.c.snapshot().proposals.length, 0);
});

test('changed or retired proposal after fresh read requires renewed explicit review', async () => {
  const f = setup(); await tick(); f.setLatest(snapshot({ revision: 6, proposals: [proposal({ after: 'afternoon' })] }));
  await f.c.resolve('p1', 'accept'); assert.equal(f.ids(), 0); assert.equal(f.c.snapshot().proposals[0].after, 'afternoon');
  f.setLatest(snapshot({ revision: 7, proposals: [] })); await f.c.resolve('p1', 'accept'); assert.equal(f.ids(), 0);
});

test('an unrelated revision changing proposal metadata keeps the unchanged preview actionable', async () => {
  const f = setup(); await tick(); f.setLatest(snapshot({ revision: 9, proposals: [proposal({ base_revision: 9 })] }));
  await f.c.resolve('p1', 'accept');
  assert.deepEqual(f.calls.at(-1), ['resolve', 'p1', { operation_id: uuid, base_revision: 9, decision: 'accept' }]);
});

test('409 refreshes pending changes without automatically replaying confirmation', async () => {
  let reads = 0;
  const f = setup({ get: () => snapshot({ revision: ++reads > 2 ? 9 : 3, proposals: reads > 2 ? [] : [proposal()] }),
    resolve: () => { throw new feedback.CampusFlowRequestError(409, 'HTTP_ERROR', 'private server'); } });
  await tick(); await f.c.resolve('p1', 'accept'); assert.equal(reads, 3); assert.equal(f.c.snapshot().snapshot.revision, 9);
  assert.equal(f.c.snapshot().phase, 'stale'); assert.equal(f.c.snapshot().canRetry, false); assert.equal(f.ids(), 1);
  assert.doesNotMatch(f.c.snapshot().message, /private/);
});

test('unknown decision keeps exact operation and payload on retry and blocks new decisions', async () => {
  let attempts = 0;
  const f = setup({ resolve: () => { if (++attempts === 1) throw Error('offline'); return snapshot({ revision: 8, proposals: [] }); } });
  await tick(); await f.c.resolve('p1', 'reject'); assert.equal(f.c.snapshot().phase, 'unknown'); assert.equal(f.c.snapshot().canRetry, true);
  await f.c.resolve('p1', 'accept'); assert.equal(f.ids(), 1); await f.c.retry();
  const writes = f.calls.filter(call => call[0] === 'resolve'); assert.deepEqual(writes[1], writes[0]); assert.equal(f.ids(), 1);
  assert.equal(f.c.snapshot().phase, 'applied');
});

test('scope switch during fresh confirmation read cannot submit the previous account or session', async () => {
  const f = setup(); await tick(); const waiting = deferred(); f.gateway.memories = () => waiting.promise;
  const deciding = f.c.resolve('p1', 'accept');
  const other = { memories: async () => snapshot({ proposals: [proposal({ source_session_id: 'session2', proposal_id: 'p2' })] }), resolveMemoryProposal: async () => { throw Error('must not send'); } };
  f.c.configure('server|account2|session2', other, 'session2'); await tick(); waiting.resolve(snapshot()); await deciding;
  assert.equal(f.ids(), 0); assert.deepEqual(f.c.snapshot().proposals.map(value => value.proposal_id), ['p2']);
});

test('run completion refresh queued during initial read eventually presents persisted proposals', async () => {
  const waiting = deferred(); let reads = 0;
  const f = setup({ get: () => ++reads === 1 ? waiting.promise : snapshot({ revision: 4 }) });
  await f.c.load(); waiting.resolve(snapshot({ proposals: [] })); await tick();
  assert.equal(reads, 2); assert.equal(f.c.snapshot().proposals.length, 1);
});

test('page hide drops late decision success and retains same payload for explicit retry after return', async () => {
  const waiting = deferred(); const f = setup({ resolve: () => waiting.promise }); await tick();
  const deciding = f.c.resolve('p1', 'accept'); await tick(); f.c.setActive(false); f.c.setActive(true);
  waiting.resolve(snapshot({ revision: 4, proposals: [] })); await deciding;
  assert.equal(f.c.snapshot().phase, 'unknown'); assert.equal(f.c.snapshot().canRetry, true); assert.equal(f.c.snapshot().snapshot.revision, 3);
  f.gateway.resolveMemoryProposal = async (id, payload) => { f.calls.push(['resolve', id, structuredClone(payload)]); return snapshot({ revision: 4, proposals: [] }); };
  await f.c.retry(); const writes = f.calls.filter(call => call[0] === 'resolve'); assert.deepEqual(writes[1], writes[0]);
});

test('scope changes drop late write receipts and remove unknown private decisions', async () => {
  const waiting = deferred(); const f = setup({ resolve: () => waiting.promise }); await tick();
  const deciding = f.c.resolve('p1', 'accept'); await tick();
  const other = { memories: async () => snapshot({ revision: 1, proposals: [] }), resolveMemoryProposal: async () => snapshot({ revision: 2, proposals: [] }) };
  f.c.configure('other-server|other-account|session2', other, 'session2'); await tick(); waiting.resolve(snapshot({ revision: 99, proposals: [] })); await deciding;
  assert.equal(f.c.snapshot().snapshot.revision, 1); assert.equal(f.c.snapshot().canRetry, false); assert.equal(f.c.snapshot().proposals.length, 0);
});

test('returning to a session with unknown outcome retains its exact authorized decision', async () => {
  let attempts = 0;
  const f = setup({ resolve: () => { if (++attempts === 1) throw Error('offline'); return snapshot({ revision: 6, proposals: [] }); } });
  await tick(); await f.c.resolve('p1', 'accept');
  f.c.configure('server|account', f.gateway, 'session2'); await tick();
  assert.equal(f.c.snapshot().canRetry, false); assert.equal(f.c.snapshot().proposals.length, 0);
  f.c.configure('server|account', f.gateway, 'session1'); await tick(); assert.equal(f.c.snapshot().canRetry, true);
  await f.c.retry(); const writes = f.calls.filter(call => call[0] === 'resolve'); assert.deepEqual(writes[1], writes[0]); assert.equal(f.ids(), 1);
});

const panelPath = new URL('../entry/src/main/ets/components/MemoryChangesPanel.ets', import.meta.url);
function panelFixture() {
  assert.ok(existsSync(panelPath), 'native memory changes panel must expose the real controller');
  const source = readFileSync(panelPath, 'utf8');
  const code = source.slice(0, source.indexOf('\n  @Builder')).replace(/^import [^\n]+;\r?\n/gm, '')
    .replace(/^@Component\r?\n/gm, '').replace(/@(State|Prop)\s+|@Watch\('[^']+'\)\s*/g, '')
    .replace('export struct MemoryChangesPanel', 'class MemoryChangesPanel') + '\n}';
  let latest = snapshot(); const calls = []; let applied = 0;
  class Gateway {
    async memories() { calls.push('get'); return latest; }
    async resolveMemoryProposal(id, payload) { calls.push(payload.decision); latest = snapshot({ revision: latest.revision + 1, proposals: [] }); return latest; }
  }
  const Panel = new Function('CampusFlowApi', ...Object.keys(changes), stripTypes(code) + '\nreturn MemoryChangesPanel;')(Gateway, ...Object.values(changes));
  const panel = new Panel(); panel.baseUrl = 'server'; panel.userId = 'account'; panel.token = 'token'; panel.sessionId = 'session1'; panel.active = true;
  panel.onApplied = () => { applied++; }; panel.aboutToAppear();
  return { panel, calls, applied: () => applied, setLatest: value => latest = value };
}
test('native proposal panel refreshes on active changes, filters sessions and reports only verified decisions', async () => {
  const f = panelFixture(); await tick(); assert.equal(f.panel.state.proposals.length, 1);
  await f.panel.instance().resolve('p1', 'reject'); assert.equal(f.applied(), 1);
  f.setLatest(snapshot({ revision: 6, proposals: [proposal({ source_session_id: 'session2', proposal_id: 'p2' })] }));
  f.panel.sessionId = 'session2'; f.panel.connectionChanged(); await tick(); assert.equal(f.panel.state.proposals[0].proposal_id, 'p2');
  f.panel.active = false; f.panel.activityChanged(); f.panel.active = true; f.panel.activityChanged(); await tick();
  assert.ok(f.calls.filter(call => call === 'get').length >= 4); f.panel.aboutToDisappear(); assert.equal(f.panel.controller, null);
});
