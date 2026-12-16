import './helpers/theme-fixture.mjs';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripThemeTypeScriptTypes as stripTypes } from './helpers/theme-fixture.mjs';
import { test } from 'node:test';

const read = name => readFileSync(new URL(`../entry/src/main/ets/utils/${name}.ets`, import.meta.url), 'utf8').replace(/^import [^\n]+;\r?\n/gm, '');
const feedback = await import(`data:text/javascript;base64,${Buffer.from(stripTypes(read('AgentFeedback'))).toString('base64')}`);
const names = ['LongTermMemoryController', 'defaultMemoryState', 'validMemorySnapshot', 'memoryDraftIssues', 'memoryOperationId', 'memoryKeyLabel', 'memoryDisplayValue', 'memoryLifecycleLabel', 'memoryCardKey'];
const api = new Function('CampusFlowRequestError', stripTypes(read('LongTermMemory')).replace(/^export /gm, '') + `\nreturn {${names.join(',')}};`)(feedback.CampusFlowRequestError);
const stamp = '2026-11-29T08:00:00Z';
const item = (extra = {}) => ({ memory_id: 'm1', key: 'session_minutes', value: '50', status: 'active', source_excerpt: '我通常学50分钟', source_session_id: 'session1', origin: 'auto', updated_at: stamp, ...extra });
const snapshot = (extra = {}) => ({ enabled: false, revision: 0, items: [], ...extra });
const uuid = '11111111-1111-4111-8111-111111111111';
const tick = () => new Promise(resolve => setImmediate(resolve));
const deferred = () => { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b; }); return { promise, resolve, reject }; };
function setup(hooks = {}) {
  const calls = [], states = []; let latest = hooks.initial ?? snapshot(), ids = 0;
  const gateway = {
    async memories() { calls.push(['get']); return hooks.get ? hooks.get() : latest; },
    async memoryGoalMerges() { calls.push(['merge-preview']); return hooks.preview ? hooks.preview() : mergePreview(); },
    async mergeMemoryGoals(payload) { calls.push(['merge', structuredClone(payload)]); return hooks.merge ? hooks.merge(payload) : snapshot({revision: 4, items: [goal('g1')]}); },
    async operateMemory(payload) {
      calls.push(['write', structuredClone(payload)]);
      if (hooks.write) return hooks.write(payload);
      let items = latest.items.map(value => ({ ...value }));
      if (payload.action === 'save') {
        items = items.filter(value => value.memory_id !== payload.memory_id);
        items.push(item({ memory_id: payload.memory_id ?? 'manual1', key: payload.key, value: payload.value, origin: 'manual', source_session_id: null, source_excerpt: '', status: 'active' }));
      } else if (payload.action === 'confirm') items = items.map(value => value.memory_id === payload.memory_id ? { ...value, status: 'active' } : value);
      else if (payload.action === 'delete') items = items.filter(value => value.memory_id !== payload.memory_id);
      else if (payload.action === 'clear') items = [];
      latest = snapshot({ enabled: payload.action === 'settings' ? payload.enabled : latest.enabled, revision: payload.base_revision + 1, items });
      return latest;
    }
  };
  const c = new api.LongTermMemoryController(gateway, state => states.push(state), () => { ids++; return uuid; });
  c.configure('server|a', gateway); c.setActive(true);
  return { c, calls, states, gateway, ids: () => ids, setLatest: value => latest = value };
}
const draft = (key = 'long_term_goal', value = '学好数据结构', memoryId = '') => ({ memoryId, key, value });
const goal = (id, extra = {}) => item({memory_id: id, key: 'long_term_goal', value: '2027年考上浙江大学', source_excerpt: `${id}完整原文`, ...extra});
const mergePreview = (extra = {}) => ({revision: 3, groups: [{memory_ids: ['g1', 'g2'], items: [goal('g1'), goal('g2')], canonical_value: '2027年考上浙江大学', can_merge: true, reason_code: 'SAME_GOAL'}], ...extra});

test('goal merge preview retains every source and sends nothing until an explicit second confirmation', async () => {
  const f = setup({initial: snapshot({revision: 3, items: [goal('g1'), goal('g2')]})}); await tick();
  assert.equal(typeof f.c.loadGoalMerges, 'function', 'the real controller exposes safe goal preview');
  await f.c.loadGoalMerges();
  assert.equal(f.calls.filter(call => call[0] === 'merge').length, 0);
  assert.deepEqual(f.c.snapshot().goalMerges.groups[0].items.map(value => value.source_excerpt), ['g1完整原文', 'g2完整原文']);
  f.c.askGoalMerge('g1', 'g2'); assert.equal(f.c.snapshot().confirmMergeId, 'g1');
  assert.equal(f.calls.filter(call => call[0] === 'merge').length, 0);
  await f.c.confirmGoalMerge();
  assert.deepEqual(f.calls.at(-1), ['merge', {operation_id: uuid, base_revision: 3, memory_ids: ['g1', 'g2'], keep_memory_id: 'g2'}]);
  assert.equal(f.c.snapshot().snapshot.items[0].memory_id, 'g1');
  assert.equal(f.c.snapshot().goalMerges, null);
});

test('clearing, deleting or refreshing never keeps previous goal text in merge previews', async () => {
  for (const change of ['clear', 'delete', 'refresh']) {
    const f = setup({initial: snapshot({revision: 3, items: [goal('g1'), goal('g2')]})});
    await tick(); await f.c.loadGoalMerges();
    assert.equal(f.c.snapshot().goalMerges.groups[0].items.length, 2);
    if (change === 'clear') { f.c.askClear(); await f.c.clear(); }
    if (change === 'delete') { f.c.askDelete('g1'); await f.c.delete(); }
    if (change === 'refresh') { f.setLatest(snapshot({revision: 4})); await f.c.load(); }
    assert.equal(f.c.snapshot().goalMerges, null);
    assert.equal(f.c.snapshot().mergeMessage, '');
    assert.doesNotMatch(JSON.stringify(f.c.snapshot()), /g1完整原文/);
  }
});

test('possible goals and malformed or stale previews never enable merging', async () => {
  for (const preview of [mergePreview({groups: [{...mergePreview().groups[0], can_merge: false}]}),
    mergePreview({revision: 2}), mergePreview({groups: [{...mergePreview().groups[0], memory_ids: ['g1', 'g1']}]}),
    mergePreview({groups: [{...mergePreview().groups[0], items: [goal('other'), goal('g2')]}]})]) {
    const f = setup({initial: snapshot({revision: 3}), preview: () => preview}); await tick();
    assert.equal(typeof f.c.loadGoalMerges, 'function', 'the real controller exposes safe goal preview');
    await f.c.loadGoalMerges(); f.c.askGoalMerge('g1', 'g1'); await f.c.confirmGoalMerge();
    assert.equal(f.calls.filter(call => call[0] === 'merge').length, 0);
  }
});

test('scope changes discard late previews and hidden merge results; unknown merges retain the original operation', async () => {
  const late = deferred(); const f = setup({initial: snapshot({revision: 3}), preview: () => late.promise}); await tick();
  assert.equal(typeof f.c.loadGoalMerges, 'function', 'the real controller exposes safe goal preview');
  const loading = f.c.loadGoalMerges(); f.c.configure('server|other', f.gateway); late.resolve(mergePreview()); await loading;
  assert.equal(f.c.snapshot().goalMerges, null);
  let attempts = 0; const g = setup({initial: snapshot({revision: 3}), merge: () => { if (++attempts === 1) throw Error('transport'); return snapshot({revision: 4, items: [goal('g1')]}); }});
  await tick(); await g.c.loadGoalMerges(); g.c.askGoalMerge('g1', 'g1'); await g.c.confirmGoalMerge();
  assert.equal(g.c.snapshot().mergeUnknown, true); assert.equal(g.c.editable(), false);
  g.c.setActive(false); g.c.setActive(true); await tick();
  assert.equal(g.calls.filter(call => call[0] === 'merge').length, 1);
  await g.c.retryGoalMerge();
  assert.deepEqual(g.calls.filter(call => call[0] === 'merge')[1], g.calls.filter(call => call[0] === 'merge')[0]);
  assert.equal(g.ids(), 1); assert.equal(g.c.snapshot().mergeUnknown, false);
});

test('lifecycle metadata survives copies and only accepted due records can be reviewed', async () => {
  assert.equal(api.memoryLifecycleLabel(item({lifecycle_status: 'needs_review'})), '待复核');
  assert.equal(api.memoryLifecycleLabel(item({lifecycle_status: 'expired'})), '已过期');
  assert.equal(api.validMemorySnapshot(snapshot({items: [item({lifecycle_status: 'forever'})]})), false);
  assert.equal(api.validMemorySnapshot(snapshot({items: [item({expires_at: 'invalid-date'})]})), false);
  const f = setup({initial: snapshot({items: [item({approval_status: 'accepted', lifecycle_status: 'needs_review'})]}),
    write: payload => snapshot({revision: 1, items: [item({approval_status: 'accepted', lifecycle_status: 'active'})]})});
  await tick();
  assert.equal(f.c.snapshot().snapshot.items[0].lifecycle_status, 'needs_review');
  await f.c.review('m1');
  assert.deepEqual(f.calls.at(-1)[1], {operation_id: uuid, base_revision: 0, action: 'review', memory_id: 'm1'});
  const expired = setup({initial: snapshot({items: [item({approval_status: 'accepted', lifecycle_status: 'expired'})]})});
  await tick(); await expired.c.review('m1'); assert.equal(expired.ids(), 0);
});

test('memory data rejects malformed controlled values and unsafe snapshots before display', () => {
  assert.equal(api.validMemorySnapshot(snapshot({ items: [item()] })), true);
  for (const value of [null, undefined, snapshot({ enabled: 'false' }), snapshot({ revision: -1 }), snapshot({ items: null }), snapshot({ items: [null] }),
    snapshot({ items: [item({ value: 50 })] }), snapshot({ items: [item({ key: 'arbitrary' })] }), snapshot({ items: [item({ status: 'hidden' })] }),
    snapshot({ items: [item({ updated_at: 'bad' })] }), snapshot({ items: [item({ source_session_id: 1 })] }), snapshot({ items: [item(), item()] })]) {
    assert.equal(api.validMemorySnapshot(value), false);
  }
  for (const value of [draft('session_minutes', ''), draft('session_minutes', '1.5'), draft('daily_minutes', '1441'), draft('preferred_period', 'night'),
    draft('response_style', 'secret'), draft('health', 'x'.repeat(241)), draft('long_term_goal', '  '), draft('unknown', 'x')]) assert.ok(api.memoryDraftIssues(value).length > 0);
  for (const value of [draft('session_minutes', '1'), draft('daily_minutes', '1440'), draft('preferred_period', 'evening'), draft('response_style', 'examples_first'), draft('health', '过敏')]) assert.equal(api.memoryDraftIssues(value).length, 0);
  assert.match(api.memoryOperationId(), /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
});

test('settings and manual save use independent typed operations without implicit enabling', async () => {
  const f = setup(); await tick(); assert.equal(f.c.snapshot().snapshot.enabled, false);
  f.c.edit(draft('session_minutes', '60')); await f.c.save();
  assert.deepEqual(f.calls.at(-1), ['write', { operation_id: uuid, base_revision: 0, action: 'save', key: 'session_minutes', value: '60' }]);
  assert.equal(f.c.snapshot().snapshot.enabled, false); assert.equal(f.c.snapshot().dirty, false);
  await f.c.setEnabled(true);
  assert.deepEqual(f.calls.at(-1), ['write', { operation_id: uuid, base_revision: 1, action: 'settings', enabled: true }]);
  assert.equal(f.c.snapshot().snapshot.enabled, true);
});

test('duration memory contract rejects numeric JSON and noncanonical strings before a write', async () => {
  for (const value of [50, '050', '0', '1441', '50.0']) {
    assert.equal(api.validMemorySnapshot(snapshot({ items: [item({ value })] })), false);
  }
  const f = setup(); await tick(); f.c.edit(draft('session_minutes', '050')); await f.c.save();
  assert.equal(f.ids(), 0); assert.equal(f.c.snapshot().issues.length, 1);
});

test('invalid draft remains editable without a request and editing includes only the selected memory', async () => {
  const f = setup({ initial: snapshot({ items: [item()] }) }); await tick();
  f.c.edit(draft('daily_minutes', '1441')); await f.c.save(); assert.equal(f.ids(), 0); assert.equal(f.c.snapshot().issues.length, 1);
  f.c.startEdit('m1'); assert.deepEqual(f.c.snapshot().draft, { memoryId: 'm1', key: 'session_minutes', value: '50' });
  f.c.edit(draft('daily_minutes', '120', 'm1')); await f.c.save();
  assert.deepEqual(f.calls.at(-1)[1], { operation_id: uuid, base_revision: 0, action: 'save', memory_id: 'm1', key: 'daily_minutes', value: '120' });
  assert.equal(f.c.snapshot().snapshot.items[0].origin, 'manual');
});

test('pending confirmation, confirmed deletion and clear preserve enabled settings', async () => {
  const f = setup({ initial: snapshot({ enabled: true, items: [item({ status: 'pending', key: 'health', value: '花粉过敏' })] }) }); await tick();
  await f.c.confirm('missing'); assert.equal(f.ids(), 0); await f.c.confirm('m1');
  assert.deepEqual(f.calls.at(-1)[1], { operation_id: uuid, base_revision: 0, action: 'confirm', memory_id: 'm1' });
  assert.equal(f.c.snapshot().snapshot.items[0].status, 'active');
  await f.c.delete(); assert.equal(f.ids(), 1); f.c.askDelete('m1'); await f.c.delete(); assert.equal(f.c.snapshot().snapshot.items.length, 0);
  await f.c.clear(); assert.equal(f.ids(), 2); f.c.askClear(); await f.c.clear(); assert.equal(f.c.snapshot().snapshot.enabled, true);
  assert.deepEqual(f.calls.at(-1)[1], { operation_id: uuid, base_revision: 2, action: 'clear' });
});

test('refresh keeps a dirty draft and cancels obsolete delete/clear confirmations', async () => {
  const f = setup({ initial: snapshot({ items: [item()] }) }); await tick(); f.c.edit(draft()); f.c.askDelete('m1'); f.c.askClear();
  f.setLatest(snapshot({ revision: 2, enabled: true })); await f.c.load();
  assert.equal(f.c.snapshot().draft.value, '学好数据结构'); assert.equal(f.c.snapshot().dirty, true);
  assert.equal(f.c.snapshot().confirmClear, false); assert.equal(f.c.snapshot().confirmDeleteId, '');
  f.gateway.memories = async () => { throw Error('private transport'); }; await f.c.load(true); assert.equal(f.c.snapshot().draft.value, '学好数据结构');
  assert.doesNotMatch(f.c.snapshot().message, /private/);
  f.gateway.memories = async () => snapshot({ revision: 3 }); await f.c.load(true); assert.equal(f.c.snapshot().dirty, false);
});

test('unknown writes retain the exact operation, block new writes and retry with the same UUID and payload', async () => {
  let attempts = 0;
  const f = setup({ write: payload => { if (++attempts === 1) throw Error('private transport'); return snapshot({ revision: 1, items: [item({ key: payload.key, value: payload.value, origin: 'manual', source_session_id: null, source_excerpt: '' })] }); } });
  await tick(); f.c.edit(draft()); await f.c.save(); assert.equal(f.c.snapshot().phase, 'unknown'); assert.equal(f.c.snapshot().canRetry, true);
  f.c.edit(draft('health', 'new')); await f.c.setEnabled(true); f.c.askClear(); await f.c.clear(); await f.c.save(); assert.equal(f.ids(), 1);
  await f.c.load(); assert.equal(f.c.snapshot().phase, 'unknown'); await f.c.retry();
  const writes = f.calls.filter(call => call[0] === 'write'); assert.deepEqual(writes[1], writes[0]); assert.equal(f.ids(), 1); assert.equal(f.c.snapshot().phase, 'applied');
});

test('double submission sends one operation and defensive copies isolate retained payload and published state', async () => {
  const pending = deferred(); const f = setup({ initial: snapshot({ items: [item()] }), write: payload => { payload.value = 'injected'; payload.operation_id = 'bad'; return pending.promise; } });
  await tick(); const published = f.c.snapshot(); published.snapshot.items[0].value = '999'; assert.equal(f.c.snapshot().snapshot.items[0].value, '50');
  f.c.edit(draft()); const saving = f.c.save(); await f.c.save(); assert.equal(f.ids(), 1); assert.equal(f.calls.filter(call => call[0] === 'write').length, 1);
  pending.reject(Error('offline')); await saving; f.gateway.operateMemory = async payload => { f.calls.push(['retry', payload]); return snapshot({ revision: 1, items: [item({ key: 'long_term_goal', value: '学好数据结构' })] }); };
  await f.c.retry(); assert.equal(f.calls.at(-1)[1].operation_id, uuid); assert.equal(f.calls.at(-1)[1].value, '学好数据结构');
  const copied = f.c.snapshot(); copied.draft.value = 'injected'; copied.snapshot.items.length = 0; assert.equal(f.c.snapshot().snapshot.items.length, 1);
});

test('version conflicts require a successful refresh and preserve the draft across failed refreshes', async () => {
  const f = setup({ write: () => { throw new feedback.CampusFlowRequestError(409, 'HTTP_ERROR', 'private server detail'); } }); await tick(); f.c.edit(draft()); await f.c.save();
  assert.equal(f.c.snapshot().phase, 'stale'); assert.equal(f.c.editable(), false); assert.doesNotMatch(f.c.snapshot().message, /private/);
  f.gateway.memories = async () => { throw Error('offline'); }; await f.c.load(); assert.equal(f.c.snapshot().phase, 'stale'); await f.c.save(); assert.equal(f.ids(), 1);
  f.gateway.memories = async () => snapshot({ revision: 7 }); await f.c.load(); assert.equal(f.c.snapshot().draft.value, '学好数据结构'); assert.equal(f.c.editable(), true);
  await f.c.save(); assert.equal(f.calls.filter(call => call[0] === 'write').at(-1)[1].base_revision, 7);
});

test('hiding an interrupted refresh cannot bypass a revision conflict', async () => {
  const f = setup({ write: () => { throw new feedback.CampusFlowRequestError(409, 'HTTP_ERROR', 'conflict'); } });
  await tick(); f.c.edit(draft()); await f.c.save();
  const waiting = deferred(); f.gateway.memories = () => waiting.promise; const loading = f.c.load();
  f.c.setActive(false); f.c.setActive(true); assert.equal(f.c.editable(), false); await f.c.save(); assert.equal(f.ids(), 1);
  waiting.resolve(snapshot({ revision: 2 })); await loading; assert.equal(f.c.editable(), false);
  f.gateway.memories = async () => snapshot({ revision: 3 }); await f.c.load(); assert.equal(f.c.editable(), true);
});

test('replaying an unknown operation never replaces a newer refreshed revision with an old receipt', async () => {
  let attempts = 0;
  const f = setup({ write: () => { if (++attempts === 1) throw Error('offline'); return snapshot({ revision: 1 }); } });
  await tick(); f.c.edit(draft()); await f.c.save(); f.setLatest(snapshot({ revision: 5 })); await f.c.load(); await f.c.retry();
  assert.equal(f.c.snapshot().snapshot.revision, 5); assert.equal(f.c.snapshot().phase, 'unknown'); assert.equal(f.c.snapshot().canRetry, true);
});

test('malformed or nonadvancing write receipts remain unknown while explicit rejections permit correction', async () => {
  for (const receipt of [null, snapshot(), snapshot({ revision: 1, items: [item({ value: 'bad' })] })]) {
    const f = setup({ write: () => receipt }); await tick(); f.c.edit(draft()); await f.c.save(); assert.equal(f.c.snapshot().phase, 'unknown'); assert.equal(f.c.snapshot().canRetry, true);
  }
  const f = setup({ write: () => { throw new feedback.CampusFlowRequestError(422, 'HTTP_ERROR', 'private server detail'); } }); await tick(); f.c.edit(draft()); await f.c.save();
  assert.equal(f.c.snapshot().phase, 'error'); assert.equal(f.c.editable(), true); assert.equal(f.c.snapshot().draft.value, '学好数据结构'); assert.doesNotMatch(f.c.snapshot().message, /private/);
});

test('a newer replay receipt displays current values without claiming that the older intent is current', async () => {
  const f = setup({ write: () => snapshot({ revision: 8, items: [item({ key: 'long_term_goal', value: '新的目标' })] }) }); await tick(); f.c.edit(draft()); await f.c.save();
  assert.equal(f.c.snapshot().snapshot.items[0].value, '新的目标'); assert.equal(f.c.snapshot().draft.value, '学好数据结构'); assert.equal(f.c.snapshot().dirty, true);
  assert.match(f.c.snapshot().message, /其他修改/);
});

test('hiding a pending write preserves unknown intent and never accepts its late response as success', async () => {
  const pending = deferred(), f = setup({ write: () => pending.promise }); await tick(); f.c.edit(draft()); const saving = f.c.save();
  f.c.setActive(false); f.c.setActive(true); assert.equal(f.c.snapshot().phase, 'unknown'); assert.equal(f.c.snapshot().canRetry, false);
  pending.resolve(snapshot({ revision: 1, items: [item()] })); await saving;
  assert.equal(f.c.snapshot().phase, 'unknown'); assert.equal(f.c.snapshot().canRetry, true); assert.equal(f.c.snapshot().snapshot.revision, 0);
});

test('identity and server changes reset drafts and discard old read/write responses', async () => {
  const pending = deferred(), f = setup({ write: () => pending.promise }); await tick(); f.c.edit(draft()); const saving = f.c.save();
  const other = { memories: async () => snapshot({ revision: 3 }), operateMemory: async () => snapshot({ revision: 4 }) };
  f.c.configure('other-server|b', other); await tick(); pending.resolve(snapshot({ revision: 9, items: [item()] })); await saving;
  assert.equal(f.c.snapshot().snapshot.revision, 3); assert.equal(f.c.snapshot().dirty, false); assert.equal(f.c.snapshot().canRetry, false);
  const waiting = deferred(); f.c.configure('third-server|b', { ...other, memories: () => waiting.promise }); f.c.setActive(false); waiting.resolve(snapshot({ revision: 99 })); await tick();
  assert.equal(f.c.snapshot().snapshot, null); f.c.setActive(true); await tick(); assert.equal(f.c.snapshot().snapshot.revision, 99);
});

test('same active configuration does not invalidate an in-flight read and disposal silences completion', async () => {
  const waiting = deferred(), f = setup({ get: () => waiting.promise }); f.c.setActive(true); waiting.resolve(snapshot({ revision: 2 })); await tick(); assert.equal(f.c.snapshot().snapshot.revision, 2);
  const next = deferred(); f.gateway.memories = () => next.promise; const loading = f.c.load(); const count = f.states.length; f.c.dispose(); next.resolve(snapshot({ revision: 3 })); await loading;
  assert.equal(f.states.length, count); assert.equal(f.c.editable(), false);
});

// Run the component's lifecycle and form handlers with its real controller;
// only the HTTP boundary is replaced, without a native rendering dependency.
const panelSource = readFileSync(new URL('../entry/src/main/ets/components/LongTermMemoryPanel.ets', import.meta.url), 'utf8');
const panelCode = panelSource.slice(0, panelSource.indexOf('\n  @Builder')).replace(/^import [^\n]+;\r?\n/gm, '')
  .replace(/^@Component\r?\n/gm, '').replace(/@(State|Prop)\s+|@Watch\('[^']+'\)\s*/g, '')
  .replace('export struct LongTermMemoryPanel', 'class LongTermMemoryPanel') + '\n}';
function panelFixture() {
  const calls = []; let latest = snapshot();
  class Gateway {
    async memories() { return latest; }
    async operateMemory(payload) { calls.push(payload); latest = snapshot({ enabled: payload.action === 'settings' ? payload.enabled : latest.enabled, revision: latest.revision + 1 }); return latest; }
  }
  const Panel = new Function('CampusFlowApi', ...Object.keys(api), stripTypes(panelCode) + '\nreturn LongTermMemoryPanel;')(Gateway, ...Object.values(api));
  const page = new Panel(); page.baseUrl = 'server'; page.token = 'token'; page.userId = 'a'; page.aboutToAppear();
  return { page, calls };
}
test('returning to settings refreshes assistant changes before allowing a clear', async () => {
  const f = setup(); await tick();
  f.c.setActive(false);
  f.setLatest(snapshot({revision: 1, enabled: true, items: [item()]}));
  f.c.setActive(true);
  assert.equal(f.c.editable(), false);
  await tick();
  assert.equal(f.c.editable(), true);
  assert.equal(f.c.snapshot().snapshot.items.length, 1);
  f.c.askClear();
  assert.equal(f.c.snapshot().confirmClear, true);
  await f.c.clear();
  assert.equal(f.calls.at(-1)[1].base_revision, 1);
  assert.equal(f.c.snapshot().snapshot.items.length, 0);
  assert.equal(f.c.snapshot().snapshot.enabled, true);
});
test('a programmatic text reset does not create a phantom draft or cancel a confirmation', async () => {
  const f = panelFixture(); await tick();
  f.page.editField('value', '合成目标');
  f.page.instance().cancelEdit();
  f.page.instance().askClear();
  f.page.editField('value', '');
  assert.equal(f.page.state.dirty, false);
  assert.equal(f.page.state.confirmClear, true);
  f.page.aboutToDisappear();
});
test('memory panel preserves raw drafts and routes immediate toggle through the validated controller', async () => {
  const f = panelFixture(); await tick(); f.page.editField('key', 'daily_minutes'); f.page.editField('value', '');
  await f.page.instance().save(); assert.equal(f.calls.length, 0); assert.ok(f.page.state.issues.length > 0);
  f.page.editField('value', '120'); f.page.active = false; f.page.activityChanged(); f.page.active = true; f.page.activityChanged();
  await tick();
  assert.equal(f.page.state.draft.value, '120'); await f.page.instance().setEnabled(true); assert.equal(f.calls[0].action, 'settings'); assert.equal(f.page.state.snapshot.enabled, true);
  assert.equal(f.page.state.draft.value, '120'); f.page.aboutToDisappear(); assert.equal(f.page.controller, null);
});
test('memory panel resets private draft for account changes and silences disposed callbacks', async () => {
  const f = panelFixture(); await tick(); f.page.editField('key', 'health'); f.page.editField('value', '敏感草稿');
  f.page.userId = 'b'; f.page.token = 'other'; f.page.connectionChanged(); await tick(); assert.equal(f.page.state.draft.value, ''); assert.equal(f.page.state.dirty, false);
  f.page.aboutToDisappear(); assert.equal(f.page.alive, false);
});

test('memory card key changes whenever a displayed field changes so an edited card is rebuilt', () => {
  const before = item({ key: 'preferred_period', value: 'evening' });
  assert.equal(api.memoryCardKey(before), api.memoryCardKey({ ...before }));
  assert.notEqual(api.memoryCardKey(before), api.memoryCardKey({ ...before, value: 'morning' }), 'same memory_id with a new value must not reuse the old card');
  assert.notEqual(api.memoryCardKey(before), api.memoryCardKey({ ...before, lifecycle_status: 'needs_review' }));
  assert.notEqual(api.memoryCardKey(before), api.memoryCardKey({ ...before, updated_at: '2026-12-16T08:00:00Z' }));
  const panel = readFileSync(new URL('../entry/src/main/ets/components/LongTermMemoryPanel.ets', import.meta.url), 'utf8');
  assert.match(panel, /this\.MemoryCard\(item\) \}, \(item: MemoryItem\) => memoryCardKey\(item\)\)/);
});
