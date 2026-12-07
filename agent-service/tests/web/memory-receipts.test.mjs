import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const asset = name => new URL(`../../src/campusflow_agent/web/${name}`, import.meta.url);
const html = readFileSync(asset('index.html'), 'utf8');
const app = readFileSync(asset('app.js'), 'utf8');
const receipt = extra => ({turn_id: 'turn-one', state: 'processing', revision: 3, outcomes: [], updated_at: '2026-12-06T08:00:00Z', ...extra});
const run = extra => ({run_id: 'run-one', session_id: 'session', status: 'succeeded', result: {message: '业务回答仍保留', pending_actions: []}, ...extra});
const settle = async () => { for (let i = 0; i < 8; i++) await Promise.resolve(); };
function environment(responder = () => receipt({state: 'completed'})) {
  const dom = new JSDOM(html, {url: 'https://campus.example/', runScripts: 'outside-only', pretendToBeVisual: true});
  const {window} = dom, calls = [], timers = new Map(), deadlines = new Map();
  let serial = 0;
  window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  window.HTMLDialogElement.prototype.close = function () { this.open = false; this.dispatchEvent(new window.Event('close')); };
  const originalSetTimeout = window.setTimeout.bind(window), originalClearTimeout = window.clearTimeout.bind(window);
  window.setTimeout = (callback, delay, ...args) => [750, 15000].includes(delay)
    ? ((delay === 750 ? timers : deadlines).set(++serial, callback), serial) : originalSetTimeout(callback, delay, ...args);
  window.clearTimeout = id => timers.delete(id) || deadlines.delete(id) || originalClearTimeout(id);
  window.fetch = async (path, options = {}) => {
    calls.push({path: String(path), method: options.method ?? 'GET', signal: options.signal});
    const value = await responder(calls.at(-1), calls.length);
    if (value instanceof Error) throw value;
    return {ok: true, status: 200, json: async () => value};
  };
  window.eval(`${app.replace(/initialize\(\);\s*$/, '')}
    state.user = {user_id: 'owner'}; state.sessionId = 'session'; state.appTab = 'agent';
    elements.appView.hidden = false; elements.settingsView.hidden = true;
    window.fixture = {
      render: snapshot => renderDesktopRun(snapshot, {owner: 'owner', sessionId: 'session'}),
      hide: () => showOnly('settings'), show: () => showOnly('app'),
      account: () => { state.user = {user_id: 'second'}; showOnly('app'); },
      session: () => { state.sessionId = 'another'; setSessionId(); },
      records: () => openDesktopRuns(),
    };`);
  return {window, dom, calls, timers, document: window.document,
    expire: async () => { const pending = [...deadlines.values()]; deadlines.clear(); pending.forEach(callback => callback()); await settle(); },
    tick: async () => { const pending = [...timers.values()]; timers.clear(); pending.forEach(callback => callback()); await settle(); }};
}

test('terminal chats keep their answer and independently settle actual memory outcomes', async t => {
  const f = environment(() => receipt({state: 'completed', revision: 4, outcomes: [
    {key: 'long_term_goal', state: 'blocked', reason_code: 'unsupported_value', attempt: true},
    {key: 'long_term_goal', state: 'applied', reason_code: 'APPLIED', memory_id: 'memory-one', action: 'create'},
    {key: 'health', state: 'pending', reason_code: 'confirmation_required', proposal_id: 'proposal-one'},
  ]}));
  t.after(() => f.window.close());
  f.window.fixture.render(run({memory_receipt: receipt()}));
  assert.match(f.document.querySelector('#messages').textContent, /业务回答仍保留/);
  assert.ok(f.document.querySelector('[data-memory-receipt]'), 'the server receipt must have its own status');
  assert.match(f.document.querySelector('[data-memory-receipt]').textContent, /处理中/);
  await f.tick();
  const status = f.document.querySelector('[data-memory-receipt]').textContent;
  assert.match(status, /已写入.*1/); assert.match(status, /待确认.*1/);
  assert.doesNotMatch(status, /本轮.*失败|全部.*失败/);
  assert.equal(f.calls.length, 1); assert.equal(f.calls[0].path, '/api/v1/agent-runs/run-one/memory');
  assert.equal(f.calls[0].method, 'GET'); assert.equal(f.timers.size, 0);
});

test('old snapshots preserve replies without inventing a receipt or polling', async t => {
  const f = environment(); t.after(() => f.window.close());
  f.window.fixture.render(run({})); await f.tick();
  assert.equal(f.document.querySelector('[data-memory-receipt]'), null);
  assert.equal(f.calls.length, 0);
});

test('poll budget leaves processing queryable and explicit recovery only reads the original run', async t => {
  const f = environment(() => receipt()); t.after(() => f.window.close());
  f.window.fixture.render(run({memory_receipt: receipt()}));
  for (let i = 0; i < 25; i++) await f.tick();
  assert.equal(f.calls.length, 20); assert.equal(f.timers.size, 0);
  assert.match(f.document.querySelector('[data-memory-receipt]').textContent, /仍在处理|仍为处理中/);
  f.document.querySelector('[data-memory-receipt-query]').click(); await settle();
  assert.equal(f.calls.length, 21); assert.ok(f.calls.every(call => call.method === 'GET' && call.path.endsWith('/run-one/memory')));
});

for (const change of ['hide', 'account', 'session']) {
  test(`${change} cancels pending memory queries and ignores a late owner scoped receipt`, async t => {
    let resolve;
    const delayed = new Promise(done => { resolve = done; });
    const f = environment(() => delayed); t.after(() => f.window.close());
    f.window.fixture.render(run({memory_receipt: receipt()})); await f.tick();
    f.window.fixture[change]();
    assert.equal(f.calls[0].signal.aborted, true);
    resolve(receipt({state: 'completed', outcomes: [{state: 'applied', key: 'long_term_goal', reason_code: 'saved'}]})); await settle();
    assert.doesNotMatch(f.document.querySelector('[data-memory-receipt]')?.textContent ?? '', /已写入/);
    await f.tick(); assert.equal(f.calls.filter(call => call.path.endsWith('/memory')).length, 1);
    if (change === 'hide') { f.window.fixture.show(); await f.tick(); assert.equal(f.calls.filter(call => call.path.endsWith('/memory')).length, 2); }
  });
}

test('a mismatched turn or malformed receipt cannot replace the last authoritative status', async t => {
  const f = environment(() => receipt({turn_id: 'another-turn', state: 'completed'})); t.after(() => f.window.close());
  f.window.fixture.render(run({memory_receipt: receipt()})); await f.tick();
  assert.match(f.document.querySelector('[data-memory-receipt]').textContent, /尚未核对|无法核对/);
  assert.doesNotMatch(f.document.querySelector('[data-memory-receipt]').textContent, /已完成/);
});

test('reopened run records recover memory results using only reads of their original run IDs', async t => {
  const f = environment(call => call.path.includes('?limit=') ? [run({message: '保存目标', memory_receipt: receipt()})] :
    receipt({state: 'completed', outcomes: [{key: 'long_term_goal', state: 'applied', reason_code: 'APPLIED', action: 'delete'}]}));
  t.after(() => f.window.close());
  await f.window.fixture.records(); await f.tick();
  assert.match(f.document.querySelector('#windowsRunList [data-memory-receipt]').textContent, /已删除.*1/);
  assert.doesNotMatch(f.document.querySelector('#windowsRunList [data-memory-receipt]').textContent, /已写入/);
  assert.ok(f.calls.every(call => call.method === 'GET'));
  assert.equal(f.calls.at(-1).path, '/api/v1/agent-runs/run-one/memory');
});

test('applied outcomes without an action use a generic verdict without claiming a save', t => {
  const f = environment(); t.after(() => f.window.close());
  f.window.fixture.render(run({memory_receipt: receipt({state: 'completed', outcomes: [
    {key: null, state: 'applied', reason_code: 'APPLIED'},
  ]})}));
  assert.match(f.document.querySelector('[data-memory-receipt]').textContent, /已处理.*1/);
  assert.doesNotMatch(f.document.querySelector('[data-memory-receipt]').textContent, /已写入|已保存/);
});

test('the total deadline ends a slow receipt read and ignores its late result', async t => {
  let resolve;
  const delayed = new Promise(done => { resolve = done; });
  const f = environment(() => delayed); t.after(() => f.window.close());
  f.window.fixture.render(run({memory_receipt: receipt()})); await f.tick();
  assert.equal(f.calls.length, 1);
  await f.expire();
  assert.equal(f.calls[0].signal.aborted, true);
  assert.match(f.document.querySelector('[data-memory-receipt]').textContent, /仍在处理/);
  resolve(receipt({state: 'completed'})); await settle(); await f.tick();
  assert.match(f.document.querySelector('[data-memory-receipt]').textContent, /仍在处理/);
  assert.equal(f.calls.length, 1);
});

test('a rejected attempt never makes a successfully applied fact read as a failed turn', t => {
  const f = environment(); t.after(() => f.window.close());
  f.window.fixture.render(run({memory_receipt: receipt({state: 'failed', outcomes: [
    {key: 'long_term_goal', state: 'blocked', reason_code: 'VALUE_NOT_SUPPORTED', attempt: true},
    {key: 'long_term_goal', state: 'applied', reason_code: 'APPLIED', action: 'extract'},
  ]})}));
  assert.match(f.document.querySelector('[data-memory-receipt]').textContent, /已写入.*1/);
  assert.match(f.document.querySelector('[data-memory-receipt]').textContent, /改写不受.*原文支持/);
  assert.doesNotMatch(f.document.querySelector('[data-memory-receipt]').textContent, /本轮长期记忆：处理失败/);
});

test('an old complete run snapshot cannot regress a newer separately queried receipt', async t => {
  const f = environment(() => receipt({state: 'completed', revision: 5, outcomes: [
    {key: 'long_term_goal', state: 'applied', reason_code: 'APPLIED', action: 'extract'},
  ]})); t.after(() => f.window.close());
  f.window.fixture.render(run({memory_receipt: receipt()})); await f.tick();
  for (const revision of [4, 5]) { f.window.fixture.render(run({memory_receipt: receipt({revision})})); await f.tick(); }
  const statuses = [...f.document.querySelectorAll('[data-memory-receipt]')];
  assert.ok(statuses.every(status => /已结束/.test(status.textContent)));
  assert.equal(f.calls.filter(call => call.path.endsWith('/memory')).length, 1);
});

test('changing accounts removes the previous account receipt and its recovery control', t => {
  const f = environment(); t.after(() => f.window.close());
  f.window.fixture.render(run({memory_receipt: receipt()}));
  f.window.fixture.account();
  assert.equal(f.document.querySelector('[data-memory-receipt]'), null);
});
