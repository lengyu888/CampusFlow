import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const asset = name => new URL(`../../src/campusflow_agent/web/${name}`, import.meta.url);
const html = readFileSync(asset('index.html'), 'utf8');
const app = readFileSync(asset('app.js'), 'utf8');
const memories = readFileSync(asset('memories.js'), 'utf8');
const proposals = existsSync(asset('memory-proposals.js')) ? readFileSync(asset('memory-proposals.js'), 'utf8') : '';
const proposal = (overrides = {}) => ({proposal_id: 'proposal-one', action: 'update', memory_id: 'memory-one',
  key: 'preferred_period', before: 'evening', after: 'morning', reason: '与已确认记忆冲突',
  source_session_id: 'chat-one', base_revision: 1, ...overrides});
const snapshot = (overrides = {}) => ({enabled: true, revision: 3, items: [], proposals: [proposal()], ...overrides});
const settle = async () => { for (let i = 0; i < 6; i++) await new Promise(resolve => setTimeout(resolve, 0)); };
const deferred = () => { let resolve; const promise = new Promise(done => { resolve = done; }); return {promise, resolve}; };

function environment(responder = () => snapshot(), {platform = 'web', mode = 'manager', withManager = false} = {}) {
  const dom = new JSDOM(html, {url: 'https://campus.example/', runScripts: 'outside-only', pretendToBeVisual: true});
  const {window} = dom;
  window.document.documentElement.dataset.platform = platform;
  const calls = [], confirmations = [];
  window.confirm = message => { confirmations.push(message); return true; };
  window.fetch = async (path, options = {}) => {
    const call = {path: String(path), method: options.method ?? 'GET', body: options.body ? JSON.parse(options.body) : null};
    calls.push(call);
    const result = await responder(call, calls.length);
    if (result instanceof Error) throw result;
    return {ok: !result?.errorStatus, status: result?.errorStatus ?? 200,
      json: async () => result?.errorStatus ? {detail: '服务器拒绝请求'} : result};
  };
  window.eval(`${app.replace(/initialize\(\);\s*$/, '')}
    state.user = {user_id: 'owner'};
    state.sessionId = 'chat-one';
    state.appTab = 'agent';
    state.settingsTab = 'memories';
    elements.authView.hidden = true;
    elements.appView.hidden = ${mode === 'manager'};
    elements.settingsView.hidden = ${mode !== 'manager'};
    document.querySelector('[data-settings-panel="memories"]')?.removeAttribute('hidden');
    window.fixture = {
      user: id => { state.user = id ? {user_id: id} : null; window.CampusFlowMemoryProposals?.sync(); },
      session: id => { state.sessionId = id; setSessionId(); },
      manager: () => { switchSettingsTab('memories'); showOnly('settings'); },
      chat: () => { state.appTab = 'agent'; showOnly('app'); },
      hide: () => switchSettingsTab('profile'),
      sync: () => window.CampusFlowMemoryProposals?.sync(),
      complete: () => renderChatResponse({message: '完成', tool_traces: []}, {owner: state.user?.user_id, sessionId: state.sessionId}),
      cancelled: () => renderDesktopRun({status: 'cancelled', partial_answer: '已取消回答'}, {owner: state.user?.user_id, sessionId: state.sessionId}),
    };`);
  if (withManager) window.eval(memories);
  window.eval(proposals);
  const document = window.document;
  return {dom, window, document, calls, confirmations,
    host: () => document.getElementById(mode === 'manager' ? 'memoryProposals' : 'chatMemoryProposals'),
    click: decision => document.querySelector(`[data-memory-decision="${decision}"]`)?.click(),
    operations: () => calls.filter(call => call.method === 'POST')};
}

for (const platform of ['web', 'windows']) {
  test(`${platform} manager renders every pending change, translates values and treats content as text`, async t => {
    const f = environment(() => snapshot({proposals: [proposal(), proposal({proposal_id: 'other', action: 'create',
      memory_id: null, key: 'health', before: null, after: '<img src=x onerror=alert(1)>眼部不适', source_session_id: 'other-chat'})]}), {platform});
    t.after(() => f.window.close()); await settle();
    assert.ok(f.host()?.textContent.includes('上午'), 'proposal preview should use the memory value label');
    assert.ok(f.host().textContent.includes('晚上'));
    assert.ok(f.host().textContent.includes('眼部不适'));
    assert.equal(f.host().querySelector('img,script'), null);
    assert.equal(f.host().querySelectorAll('[data-memory-decision="accept"]').length, 2);
  });
}

for (const decision of ['accept', 'reject']) {
  test(`${decision} fetches a fresh preview and resolves the proposal with the current snapshot revision`, async t => {
    let reads = 0;
    const f = environment(call => call.method === 'GET' ? snapshot({revision: ++reads === 1 ? 3 : 10,
      proposals: [proposal({proposal_id: 'proposal/one', after: reads === 1 ? 'morning' : 'afternoon'})]}) : snapshot({revision: 11, proposals: []}));
    t.after(() => f.window.close()); await settle();
    f.click(decision); await settle();
    assert.equal(reads, 2, 'confirmation must read the current snapshot again');
    assert.equal(f.operations().length, 1);
    assert.equal(f.operations()[0].path, '/api/v1/memories/proposals/proposal%2Fone/resolve');
    assert.deepEqual({...f.operations()[0].body, operation_id: 'id'}, {operation_id: 'id', base_revision: 10, decision});
    assert.match(f.operations()[0].body.operation_id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i);
    assert.ok(f.confirmations[0].includes('下午'), 'explicit confirmation must present the fresh proposed value');
    assert.equal(f.host().querySelectorAll('[data-memory-decision]').length, 0);
  });
}

test('a 409 refreshes cards and requires a new explicit confirmation without automatic resubmission', async t => {
  let revision = 3;
  const f = environment(call => call.method === 'GET' ? snapshot({revision: revision++}) :
    f.operations().length === 1 ? {errorStatus: 409} : snapshot({revision: 9, proposals: []}));
  t.after(() => f.window.close()); await settle();
  f.click('accept'); await settle();
  assert.equal(f.operations().length, 1);
  assert.equal(f.confirmations.length, 1);
  assert.ok(f.host().textContent.includes('重新确认'));
  f.click('accept'); await settle();
  assert.equal(f.operations().length, 2);
  assert.equal(f.confirmations.length, 2);
  assert.equal(f.operations()[1].body.base_revision, 6);
  assert.notEqual(f.operations()[0].body.operation_id, f.operations()[1].body.operation_id);
});

test('an unknown result retries the exact proposal and payload while a new draft survives refresh', async t => {
  let reads = 0;
  const f = environment(call => call.method === 'GET' ? snapshot({revision: ++reads + 3}) :
    f.operations().length === 1 ? new Error('lost receipt') : snapshot({revision: 20, proposals: []}));
  t.after(() => f.window.close()); await settle();
  const draft = f.document.getElementById('memoryKey'); draft.value = 'health';
  f.click('reject'); await settle();
  const first = f.operations()[0];
  assert.ok(f.host().querySelector('[data-memory-proposal-retry]'), 'unknown outcomes need an explicit retry');
  f.window.CampusFlowMemoryProposals.refresh(); await settle();
  f.host().querySelector('[data-memory-proposal-retry]').click(); await settle();
  assert.deepEqual(f.operations()[1], first);
  assert.equal(draft.value, 'health');
});

test('a resolved proposal found during the fresh read cannot be confirmed from its old card', async t => {
  let reads = 0;
  const f = environment(() => snapshot({proposals: ++reads === 1 ? [proposal()] : []}));
  t.after(() => f.window.close()); await settle();
  f.click('accept'); await settle();
  assert.equal(reads, 2);
  assert.equal(f.confirmations.length, 0);
  assert.equal(f.operations().length, 0);
});

test('malformed proposals disable confirmation and legacy snapshots default to no proposals', async t => {
  const f = environment(() => snapshot({proposals: [proposal({base_revision: '3'})]}));
  t.after(() => f.window.close()); await settle();
  assert.equal(f.host()?.querySelectorAll('[data-memory-decision]').length, 0);
  assert.ok(f.host()?.textContent.includes('读取失败'));
  const legacy = environment(() => ({enabled: false, revision: 0, items: []}));
  t.after(() => legacy.window.close()); await settle();
  assert.equal(legacy.host()?.querySelectorAll('[data-memory-decision]').length, 0);
  assert.equal(legacy.host()?.textContent.includes('读取失败'), false);
});

test('chat queries on activation and completed or cancelled runs, showing only the current session', async t => {
  const f = environment(() => snapshot({proposals: [proposal(), proposal({proposal_id: 'other', source_session_id: 'chat-two'})]}), {mode: 'chat'});
  t.after(() => f.window.close()); await settle();
  assert.equal(f.host()?.querySelectorAll('[data-memory-decision="accept"]').length, 1);
  f.window.fixture.complete(); await settle();
  f.window.fixture.cancelled(); await settle();
  assert.equal(f.calls.length, 3, 'both terminal run paths must re-query persisted pending proposals');
  f.window.fixture.session('chat-two'); await settle();
  assert.equal(f.calls.length, 4);
  assert.equal(f.host().querySelector('[data-memory-proposal-id]')?.dataset.memoryProposalId, 'other');
});

for (const change of ['account', 'server', 'session', 'page']) {
  test(`${change} switching drops a late confirmation read and rejects the old card`, async t => {
    const read = deferred();
    const f = environment((call, count) => count === 2 ? read.promise : snapshot(), {mode: 'chat'});
    t.after(() => f.window.close()); await settle();
    const old = f.host()?.querySelector('[data-memory-decision="accept"]');
    assert.ok(old, 'current session should have a proposal card');
    old.click();
    if (change === 'account') f.window.fixture.user('second');
    if (change === 'server') { f.dom.reconfigure({url: 'https://another.example/'}); f.window.fixture.sync(); }
    if (change === 'session') f.window.fixture.session('chat-two');
    if (change === 'page') f.window.fixture.manager();
    read.resolve(snapshot({revision: 7})); await settle();
    old.click(); await settle();
    assert.equal(f.operations().length, 0);
    assert.equal(f.confirmations.length, 0);
  });
}

test('switching account drops a late write receipt and its unknown retry', async t => {
  const write = deferred();
  const f = environment(call => call.method === 'POST' ? write.promise : snapshot());
  t.after(() => f.window.close()); await settle();
  f.click('accept'); await settle();
  assert.equal(f.operations().length, 1);
  f.window.fixture.user('second'); await settle();
  write.resolve(snapshot({revision: 9, proposals: []})); await settle();
  assert.equal(f.host().querySelectorAll('[data-memory-decision="accept"]').length, 1);
  assert.equal(f.host().querySelector('[data-memory-proposal-retry]'), null);
});

test('run completion during an initial read queues a fresh persisted proposal query', async t => {
  const first = deferred();
  const f = environment((call, count) => count === 1 ? first.promise : snapshot(), {mode: 'chat'});
  t.after(() => f.window.close());
  f.window.fixture.complete();
  first.resolve(snapshot({proposals: []})); await settle();
  assert.equal(f.calls.length, 2);
  assert.equal(f.host().querySelectorAll('[data-memory-decision="accept"]').length, 1);
});

for (const malformed of [{key: ['health']}, {action: ['update']}, {proposal_id: ''}, {after: 45}]) {
  test(`malformed proposal ${JSON.stringify(malformed)} cannot be confirmed`, async t => {
    const f = environment(() => snapshot({proposals: [proposal(malformed)]}));
    t.after(() => f.window.close()); await settle();
    assert.equal(f.host().querySelectorAll('[data-memory-decision]').length, 0);
    assert.ok(f.host().textContent.includes('读取失败'));
  });
}

test('proposal conflict refresh and acceptance preserve a real unsaved management draft', async t => {
  let postCount = 0;
  const f = environment(call => call.method === 'GET' ? snapshot({revision: 8}) :
    ++postCount === 1 ? {errorStatus: 409} : snapshot({revision: 9, proposals: []}), {withManager: true});
  t.after(() => f.window.close()); await settle();
  const select = f.document.getElementById('memoryKey');
  select.value = 'long_term_goal'; select.dispatchEvent(new f.window.Event('change', {bubbles: true}));
  const draft = f.document.getElementById('memoryValue');
  draft.value = '尚未保存的新目标'; draft.dispatchEvent(new f.window.Event('input', {bubbles: true}));
  f.click('accept'); await settle();
  assert.equal(draft.value, '尚未保存的新目标');
  assert.equal(f.document.getElementById('memorySave').disabled, false);
  f.click('accept'); await settle();
  assert.equal(f.document.getElementById('memoryValue').value, '尚未保存的新目标');
});

test('declining the fresh confirmation and definite failures never claim a successful change', async t => {
  const f = environment(call => call.method === 'GET' ? snapshot() : {errorStatus: 422});
  t.after(() => f.window.close()); await settle();
  f.window.confirm = () => false;
  f.click('accept'); await settle();
  assert.equal(f.operations().length, 0);
  assert.equal(f.host().textContent.includes('正在'), false, 'a declined confirmation must finish its loading state');
  f.window.confirm = () => true;
  f.click('reject'); await settle();
  assert.equal(f.operations().length, 1);
  assert.equal(f.host().querySelector('[data-memory-proposal-retry]'), null);
  assert.equal(f.host().textContent.includes('已保留'), false);
});

for (const malformed of [
  {after: 'night'}, {before: 'midnight'}, {key: 'session_minutes', before: '45', after: '0'},
  {action: 'create', memory_id: null, before: 'evening'}, {action: 'delete', after: 'morning'},
  {action: 'clear', after: null}, {action: 'update', memory_id: null},
]) {
  test(`invalid action/value proposal ${JSON.stringify(malformed)} cannot be confirmed`, async t => {
    const f = environment(() => snapshot({proposals: [proposal(malformed)]}));
    t.after(() => f.window.close()); await settle();
    assert.equal(f.host().querySelectorAll('[data-memory-decision]').length, 0);
    assert.ok(f.host().textContent.includes('读取失败'));
  });
}

for (const receipt of [snapshot({revision: 3, proposals: []}), snapshot({revision: 8})]) {
  test(`a nonfinal receipt ${JSON.stringify({revision: receipt.revision, pending: receipt.proposals.length})} retains the exact operation for retry`, async t => {
    let writes = 0;
    const f = environment(call => call.method === 'GET' ? snapshot() :
      ++writes === 1 ? receipt : snapshot({revision: 9, proposals: []}));
    t.after(() => f.window.close()); await settle();
    f.click('accept'); await settle();
    assert.ok(f.host().querySelector('[data-memory-proposal-retry]'));
    assert.equal(f.host().textContent.includes('已接受'), false);
    f.host().querySelector('[data-memory-proposal-retry]').click(); await settle();
    assert.deepEqual(f.operations()[1], f.operations()[0]);
  });
}

for (const change of [
  proposal({action: 'delete', after: null}),
  proposal({action: 'clear', key: null, memory_id: null, before: '2条长期记忆', after: null}),
]) {
  test(`a valid ${change.action} proposal remains confirmable`, async t => {
    const f = environment(call => call.method === 'GET' ? snapshot({proposals: [change]}) : snapshot({revision: 4, proposals: []}));
    t.after(() => f.window.close()); await settle();
    f.click('accept'); await settle();
    assert.equal(f.operations().length, 1);
    assert.equal(f.host().textContent.includes('读取失败'), false);
  });
}
