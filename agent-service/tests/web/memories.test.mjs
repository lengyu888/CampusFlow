import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const asset = name => new URL(`../../src/campusflow_agent/web/${name}`, import.meta.url);
const html = readFileSync(asset('index.html'), 'utf8');
const app = readFileSync(asset('app.js'), 'utf8');
const component = existsSync(asset('memories.js')) ? readFileSync(asset('memories.js'), 'utf8') : '';
const snapshot = (overrides = {}) => ({enabled: false, revision: 3, items: [], ...overrides});
const item = (overrides = {}) => ({memory_id: 'memory-one', key: 'long_term_goal', value: '完成毕业项目',
  status: 'active', source_excerpt: '我计划完成毕业项目', source_session_id: 'chat-one', origin: 'auto',
  updated_at: '2026-11-29T08:00:00Z', ...overrides});
const settle = async () => { for (let i = 0; i < 5; i++) await new Promise(resolve => setTimeout(resolve, 0)); };
const deferred = () => { let resolve; const promise = new Promise(done => { resolve = done; }); return {promise, resolve}; };

function environment(responder = () => snapshot(), platform = 'web') {
  const dom = new JSDOM(html, {url: 'https://campus.example/', runScripts: 'outside-only', pretendToBeVisual: true});
  const {window} = dom;
  if (platform === 'windows') window.document.documentElement.dataset.platform = platform;
  const calls = [];
  const confirmations = [];
  const requestTimeouts = [];
  const originalSetTimeout = window.setTimeout.bind(window);
  window.setTimeout = (callback, delay, ...args) => {
    if (delay === 10000) requestTimeouts.push(callback);
    return originalSetTimeout(callback, delay, ...args);
  };
  window.confirm = message => { confirmations.push(message); return true; };
  window.fetch = async (path, options = {}) => {
    const call = {path: String(path), method: options.method ?? 'GET',
      body: options.body ? JSON.parse(options.body) : null, signal: options.signal};
    calls.push(call);
    const result = await responder(call, calls.length);
    if (result instanceof Error) throw result;
    return {ok: !result?.errorStatus, status: result?.errorStatus ?? 200,
      json: async () => result?.errorStatus ? {detail: '服务器拒绝请求'} : result};
  };
  window.eval(`${app.replace(/initialize\(\);\s*$/, '')}
    state.user = {user_id: 'owner'};
    state.settingsTab = 'memories';
    elements.authView.hidden = true;
    elements.appView.hidden = true;
    elements.settingsView.hidden = false;
    document.querySelector('[data-settings-panel="memories"]')?.removeAttribute('hidden');
    window.fixture = {
      user: id => { state.user = id ? {user_id: id} : null; window.CampusFlowMemories?.sync(); },
      hide: () => showOnly('app'),
      show: () => { switchSettingsTab('memories'); showOnly('settings'); },
      tab: tab => switchSettingsTab(tab),
      sync: () => window.CampusFlowMemories?.sync(),
    };`);
  window.eval(component);
  const document = window.document;
  const find = id => document.getElementById(id);
  const draft = (key, value) => {
    const select = find('memoryKey');
    assert.ok(select, '长期记忆应提供手工新增表单');
    select.value = key;
    select.dispatchEvent(new window.Event('change', {bubbles: true}));
    const input = find('memoryValue');
    input.value = String(value);
    input.dispatchEvent(new window.Event('input', {bubbles: true}));
  };
  const submit = () => find('memoryForm')?.dispatchEvent(new window.Event('submit', {bubbles: true, cancelable: true}));
  return {dom, window, document, find, calls, confirmations, requestTimeouts, draft, submit,
    status: () => find('memoriesStatus')?.textContent ?? '',
    operations: () => calls.filter(call => call.method === 'POST')};
}

const mergePreview = (extra = {}) => ({revision: 3, groups: [{memory_ids: ['memory-one', 'memory-two'],
  items: [item(), item({memory_id: 'memory-two', source_excerpt: '同一个目标的另一句原话', source_session_id: 'chat-two'})],
  canonical_value: '完成毕业项目', can_merge: true, reason_code: 'same_goal', ...extra}]});

test('goal merge preview shows every original source and only merges after explicit confirmation', async t => {
  const f = environment(call => call.path.endsWith('/goal-merges') ? call.method === 'GET' ? mergePreview() :
    snapshot({revision: 4, items: [item()]}) : snapshot({items: mergePreview().groups[0].items}));
  t.after(() => f.window.close()); await settle();
  assert.ok(f.find('memoryGoalMergePreview'), 'management should offer a goal duplication preview');
  f.find('memoryGoalMergePreview').click(); await settle();
  const preview = f.find('memoryGoalMerges');
  assert.match(preview.textContent, /我计划完成毕业项目/);
  assert.match(preview.textContent, /同一个目标的另一句原话/);
  assert.match(preview.textContent, /chat-one/); assert.match(preview.textContent, /chat-two/);
  assert.equal(f.operations().length, 0);
  f.window.confirm = () => false;
  preview.querySelector('[data-memory-goal-merge]').click(); await settle();
  assert.equal(f.operations().length, 0, 'cancel must not merge');
  f.window.confirm = () => true;
  preview.querySelector('[data-memory-goal-merge]').click(); await settle();
  assert.equal(f.operations().length, 1);
  assert.equal(f.operations()[0].path, '/api/v1/memories/goal-merges');
  assert.deepEqual({...f.operations()[0].body, operation_id: 'id'}, {operation_id: 'id', base_revision: 3,
    memory_ids: ['memory-one', 'memory-two'], keep_memory_id: 'memory-one'});
  assert.match(f.status(), /已合并/);
});

test('possible goal relations stay review only and never gain a merge action', async t => {
  const f = environment(call => call.path.endsWith('/goal-merges') ? mergePreview({can_merge: false,
    canonical_value: '', reason_code: 'possible'}) : snapshot());
  t.after(() => f.window.close()); await settle();
  assert.ok(f.find('memoryGoalMergePreview'));
  f.find('memoryGoalMergePreview').click(); await settle();
  assert.match(f.find('memoryGoalMerges').textContent, /仅核对|需要核对/);
  assert.equal(f.find('memoryGoalMerges').querySelector('[data-memory-goal-merge]'), null);
  assert.equal(f.operations().length, 0);
});

test('a goal preview cannot cross accounts or survive a revision conflict without a new confirmation', async t => {
  const f = environment(call => call.path.endsWith('/goal-merges') ? call.method === 'POST' ? {errorStatus: 409} : mergePreview() : snapshot());
  t.after(() => f.window.close()); await settle();
  assert.ok(f.find('memoryGoalMergePreview'));
  f.find('memoryGoalMergePreview').click(); await settle();
  const old = f.find('memoryGoalMerges').querySelector('[data-memory-goal-merge]');
  old.click(); await settle();
  assert.equal(f.operations().length, 1);
  old.click(); await settle(); assert.equal(f.operations().length, 1);
  assert.match(f.status(), /刷新|更新/);
  f.window.fixture.user('another'); await settle(); old.click(); await settle();
  assert.equal(f.operations().length, 1);
});

for (const platform of ['web', 'windows']) {
  test(`${platform} settings expose memories and render hostile content as plain text`, async t => {
    const value = '<img src=x onerror=alert(1)>我的目标';
    const f = environment(() => snapshot({items: [item({value, source_excerpt: '<script>danger()</script>'}),
      item({memory_id: 'pending-one', key: 'health', value: '眼部不适', status: 'pending'})]}), platform);
    t.after(() => f.dom.window.close());
    await settle();
    assert.ok(f.document.querySelector('[data-settings-tab="memories"]'));
    assert.ok(f.find('memoriesList')?.textContent.includes(value));
    assert.equal(f.find('memoriesList').querySelector('img,script'), null);
    assert.ok(f.find('memoriesList').textContent.includes('待确认'));
    assert.equal(f.find('memoryEnabled').checked, false);
    assert.equal(f.calls[0].path, '/api/v1/memories');
  });
}

test('manual duration save keeps the backend string value contract in a revisioned operation', async t => {
  const f = environment(call => call.method === 'POST'
    ? snapshot({revision: 4, items: [item({key: 'session_minutes', value: '45', origin: 'manual'})]}) : snapshot());
  t.after(() => f.window.close());
  await settle();
  f.draft('session_minutes', 0); f.submit(); await settle();
  assert.equal(f.operations().length, 0);
  assert.ok(f.status().includes('1') && f.status().includes('1440'));
  f.draft('session_minutes', 45); f.submit(); await settle();
  assert.deepEqual({...f.operations()[0].body, operation_id: 'id'}, {
    operation_id: 'id', base_revision: 3, action: 'save', key: 'session_minutes', value: '45'});
  assert.match(f.operations()[0].body.operation_id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i);
  assert.ok(f.status().includes('已保存'));
  assert.ok(f.find('memoriesList').textContent.includes('45'));
});

test('lifecycle badges and review keep expired memories out of current use', async t => {
  const f = environment(call => call.method === 'POST'
    ? snapshot({revision: 4, items: [item({approval_status: 'accepted', lifecycle_status: 'active'})]})
    : snapshot({items: [item({approval_status: 'accepted', lifecycle_status: 'needs_review'}),
      item({memory_id: 'expired', approval_status: 'accepted', lifecycle_status: 'expired'})]}));
  t.after(() => f.window.close());
  await settle();
  assert.ok(f.find('memoriesList').textContent.includes('待复核'));
  assert.ok(f.find('memoriesList').textContent.includes('已过期'));
  assert.ok(f.find('memoriesList').textContent.includes('重新明确适用范围'));
  assert.equal(f.document.querySelectorAll('[data-memory-action="review"]').length, 1);
  f.document.querySelector('[data-memory-action="review"]').click(); await settle();
  assert.deepEqual({...f.operations()[0].body, operation_id: 'id'}, {
    operation_id: 'id', base_revision: 3, action: 'review', memory_id: 'memory-one'});
  assert.ok(f.status().includes('已复核'));
});

test('invalid lifecycle metadata rejects a snapshot', async t => {
  const f = environment(() => snapshot({items: [item({lifecycle_status: 'forever'})]}));
  t.after(() => f.window.close()); await settle();
  assert.ok(f.status().includes('读取失败'));
});

test('malformed lifecycle dates cannot become usable snapshots', async t => {
  const f = environment(() => snapshot({items: [item({expires_at: 'invalid-date'})]}));
  t.after(() => f.window.close()); await settle();
  assert.ok(f.status().includes('读取失败'));
});

for (const key of ['session_minutes', 'daily_minutes']) {
  test(`${key} accepts a backend string snapshot and edits using a strict string payload`, async t => {
    const f = environment(call => call.method !== 'POST'
      ? snapshot({items: [item({key, value: '50', origin: 'manual', source_excerpt: '', source_session_id: null})]})
      : typeof call.body.value === 'string' && call.body.value === '60'
        ? snapshot({revision: 4, items: [item({key, value: '60', origin: 'manual', source_excerpt: '', source_session_id: null})]})
        : {errorStatus: 422});
    t.after(() => f.window.close());
    await settle();
    assert.equal(f.find('memoryEnabled').disabled, false);
    assert.ok(f.find('memoriesList').textContent.includes('50 分钟'));
    f.document.querySelector('[data-memory-action="edit"]').click();
    assert.equal(f.find('memoryValue').value, '50');
    f.draft(key, '60'); f.submit(); await settle();
    assert.equal(f.operations()[0].body.value, '60');
    assert.equal(f.operations()[0].body.memory_id, 'memory-one');
    assert.ok(f.status().includes('已保存'));
    assert.ok(f.find('memoriesList').textContent.includes('60 分钟'));
  });

  test(`${key} rejects a malformed numeric snapshot instead of violating the string contract`, async t => {
    const f = environment(() => snapshot({items: [item({key, value: 50})]}));
    t.after(() => f.window.close());
    await settle();
    assert.ok(f.status().includes('读取失败'));
    assert.equal(f.find('memoryEnabled').disabled, true);
    assert.equal(f.find('memoriesList').children.length, 0);
  });
}

test('duration strings follow the backend decimal format and bounds before sending', async t => {
  const f = environment();
  t.after(() => f.window.close());
  await settle();
  for (const value of ['01', '1e2', '1.5', '+50', '-1', '1441', '0']) {
    f.draft('daily_minutes', value); f.submit(); await settle();
    assert.equal(f.operations().length, 0, `invalid duration ${value} must not be sent`);
    assert.ok(f.status().includes('1440'));
  }
});

test('pending confirmation, editing, deletion, clear and enable use dedicated operations', async t => {
  let current = snapshot({items: [item({status: 'pending'})]});
  const f = environment(call => {
    if (call.method !== 'POST') return current;
    const {action, value} = call.body;
    current = snapshot({revision: current.revision + 1, enabled: action === 'settings' ? call.body.enabled : current.enabled,
      items: ['delete', 'clear'].includes(action) ? [] : [item({value: value ?? '完成毕业项目'})]});
    return current;
  });
  t.after(() => f.window.close());
  await settle();
  f.document.querySelector('[data-memory-action="confirm"]').click(); await settle();
  assert.equal(f.operations()[0].body.action, 'confirm');
  assert.equal(f.operations()[0].body.memory_id, 'memory-one');
  f.document.querySelector('[data-memory-action="edit"]').click();
  f.draft('long_term_goal', '完成论文'); f.submit(); await settle();
  assert.equal(f.operations()[1].body.memory_id, 'memory-one');
  assert.equal(f.operations()[1].body.value, '完成论文');
  f.document.querySelector('[data-memory-action="delete"]').click(); await settle();
  assert.equal(f.operations()[2].body.action, 'delete');
  assert.equal(f.confirmations.length, 1);
  f.find('memoryEnabled').checked = true;
  f.find('memoryEnabled').dispatchEvent(new f.window.Event('change', {bubbles: true})); await settle();
  assert.equal(f.operations()[3].body.enabled, true);
  assert.equal(f.operations()[3].body.action, 'settings');
  f.find('memoriesClear').click(); await settle();
  assert.equal(f.operations()[4].body.action, 'clear');
  assert.equal(f.find('memoryEnabled').checked, true);
  assert.equal(f.confirmations.length, 2);
});

test('unknown mutation results retain the exact original operation while newer draft remains editable', async t => {
  const f = environment(call => call.method !== 'POST' ? snapshot() :
    f.operations().length === 1 ? new Error('connection lost') : snapshot({revision: 4, items: [item()]}));
  t.after(() => f.window.close());
  await settle();
  f.draft('long_term_goal', '完成毕业项目'); f.submit(); await settle();
  assert.equal(f.find('memoriesRetry').hidden, false);
  assert.equal(f.status().includes('已保存'), false);
  const original = JSON.stringify(f.operations()[0].body);
  f.draft('long_term_goal', '新的输入'); f.submit(); await settle();
  assert.equal(f.operations().length, 1);
  f.find('memoriesRetry').click(); await settle();
  assert.equal(JSON.stringify(f.operations()[1].body), original);
  assert.equal(f.find('memoryValue').value, '新的输入');
  assert.equal(f.find('memoriesRetry').hidden, true);
});

test('a conflict refreshes the latest snapshot without overwriting a newer draft', async t => {
  let reads = 0;
  const f = environment(call => call.method === 'POST' ? {errorStatus: 409} :
    snapshot({revision: ++reads === 1 ? 3 : 9, items: reads > 1 ? [item({value: '其他设备的目标'})] : []}));
  t.after(() => f.window.close());
  await settle();
  f.draft('long_term_goal', '保留此草稿'); f.submit(); await settle();
  assert.equal(reads, 2);
  assert.equal(f.find('memoryValue').value, '保留此草稿');
  assert.ok(f.find('memoriesList').textContent.includes('其他设备的目标'));
  assert.equal(f.status().includes('已保存'), false);
  f.submit(); await settle();
  assert.equal(f.operations()[1].body.base_revision, 9);
});

test('account and server changes discard late responses and private drafts', async t => {
  const first = deferred();
  const f = environment((call, count) => count === 1 ? first.promise : snapshot({items: [item({value: '当前账号的目标'})]}));
  t.after(() => f.window.close());
  f.window.fixture.user('second-owner'); await settle();
  first.resolve(snapshot({items: [item({value: '旧账号隐私'})]})); await settle();
  assert.ok(f.find('memoriesList')?.textContent.includes('当前账号的目标'));
  assert.equal(f.find('memoriesList').textContent.includes('旧账号隐私'), false);
  f.draft('long_term_goal', '本服务器草稿');
  f.dom.reconfigure({url: 'https://another.example/'}); f.window.fixture.sync(); await settle();
  assert.equal(f.find('memoryValue').value, '');
  f.window.fixture.user(null);
  assert.equal(f.find('memoriesList').textContent, '');
});

test('hiding the panel invalidates a late mutation and retains its original retry after return', async t => {
  const write = deferred();
  const f = environment(call => call.method === 'POST' ? write.promise : snapshot());
  t.after(() => f.window.close());
  await settle();
  f.draft('long_term_goal', '完成项目'); f.submit();
  f.window.fixture.hide();
  write.resolve(snapshot({revision: 4, items: [item({value: '迟到的回执'})]})); await settle();
  assert.equal(f.status().includes('已保存'), false);
  f.window.fixture.show(); await settle();
  assert.equal(f.find('memoriesRetry').hidden, false);
  f.find('memoriesRetry').click(); await settle();
  assert.deepEqual(f.operations()[1].body, f.operations()[0].body);
});

test('hidden documents and changing settings tabs invalidate reads until visible again', async t => {
  const first = deferred();
  const f = environment((call, count) => count === 1 ? first.promise : snapshot({items: [item({value: '最新值'})]}));
  t.after(() => f.window.close());
  Object.defineProperty(f.document, 'hidden', {configurable: true, value: true});
  f.document.dispatchEvent(new f.window.Event('visibilitychange'));
  first.resolve(snapshot({items: [item({value: '后台旧值'})]})); await settle();
  assert.equal(f.find('memoriesList')?.textContent.includes('后台旧值'), false);
  Object.defineProperty(f.document, 'hidden', {configurable: true, value: false});
  f.document.dispatchEvent(new f.window.Event('visibilitychange')); await settle();
  assert.ok(f.find('memoriesList').textContent.includes('最新值'));
  f.window.fixture.tab('profile');
  const count = f.calls.length;
  f.find('memoriesReload').click(); await settle();
  assert.equal(f.calls.length, count);
});

test('read and definite write failures show errors without success or unknown retry', async t => {
  let failRead = true;
  const f = environment(call => call.method === 'POST' ? {errorStatus: 422} :
    failRead ? new Error('offline') : snapshot());
  t.after(() => f.window.close());
  await settle();
  assert.ok(f.status().includes('读取失败'));
  failRead = false; f.find('memoriesReload').click(); await settle();
  f.draft('long_term_goal', '请保留草稿'); f.submit(); await settle();
  assert.equal(f.status().includes('已保存'), false);
  assert.equal(f.find('memoriesRetry').hidden, true);
  assert.equal(f.find('memoryValue').value, '请保留草稿');
});

test('an old request timeout cannot abort the replacement request after leaving and returning', async t => {
  const first = deferred(), second = deferred();
  const f = environment((call, count) => count === 1 ? first.promise : second.promise);
  t.after(() => f.window.close());
  f.window.fixture.hide();
  f.window.fixture.show();
  assert.equal(f.calls.length, 2);
  f.requestTimeouts[0]();
  assert.equal(f.calls[1].signal.aborted, false);
  first.resolve(snapshot()); second.resolve(snapshot()); await settle();
});

test('a retry showing a later edit keeps the original draft and avoids reporting it as saved', async t => {
  const f = environment(call => call.method !== 'POST' ? snapshot() :
    f.operations().length === 1 ? new Error('lost response') :
      snapshot({revision: 8, items: [item({value: '随后修改的目标', origin: 'manual'})]}));
  t.after(() => f.window.close());
  await settle();
  f.draft('long_term_goal', '原来的目标'); f.submit(); await settle();
  f.find('memoriesRetry').click(); await settle();
  assert.equal(f.find('memoryValue').value, '原来的目标');
  assert.equal(f.status().includes('已保存'), false);
  assert.ok(f.find('memoriesList').textContent.includes('随后修改的目标'));
});

test('logout suspension clears private data and a visibility event cannot reload the exiting account', async t => {
  const f = environment(() => snapshot({items: [item()]}));
  t.after(() => f.window.close());
  await settle();
  f.draft('long_term_goal', '私密草稿');
  f.window.CampusFlowMemories.suspend();
  f.document.dispatchEvent(new f.window.Event('visibilitychange')); await settle();
  assert.equal(f.calls.length, 1);
  assert.equal(f.find('memoriesList').textContent, '');
  assert.equal(f.find('memoryValue').value, '');
  f.window.fixture.user(null); f.window.fixture.user('owner'); await settle();
  assert.equal(f.calls.length, 2);
  assert.ok(f.find('memoriesList').textContent.includes('完成毕业项目'));
});

test('a malformed enum from the server cannot become a usable memory snapshot', async t => {
  const f = environment(() => snapshot({items: [item({key: 'preferred_period', value: ['morning']})]}));
  t.after(() => f.window.close());
  await settle();
  assert.ok(f.status().includes('读取失败'));
  assert.equal(f.find('memoryEnabled').disabled, true);
  assert.equal(f.find('memoriesList').children.length, 0);
});

test('clearing memories while editing retains the text as a new draft that can be saved', async t => {
  let current = snapshot({items: [item({origin: 'manual'})]});
  const f = environment(call => {
    if (call.method !== 'POST') return current;
    current = snapshot({revision: current.revision + 1, items: call.body.action === 'clear' ? [] :
      [item({memory_id: 'new-memory', origin: 'manual', value: call.body.value})]});
    return current;
  });
  t.after(() => f.window.close());
  await settle();
  f.document.querySelector('[data-memory-action="edit"]').click();
  f.draft('long_term_goal', '请保留这项输入');
  f.find('memoriesClear').click(); await settle();
  assert.equal(f.find('memoryValue').value, '请保留这项输入');
  f.submit(); await settle();
  assert.equal(f.operations()[1].body.memory_id, undefined);
  assert.equal(f.operations()[1].body.value, '请保留这项输入');
});
