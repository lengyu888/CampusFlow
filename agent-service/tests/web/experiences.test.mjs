import assert from 'node:assert/strict';
import {existsSync, readFileSync} from 'node:fs';
import test from 'node:test';
import {JSDOM} from 'jsdom';

const asset = name => new URL(`../../src/campusflow_agent/web/${name}`, import.meta.url);
const html = readFileSync(asset('index.html'), 'utf8');
const app = readFileSync(asset('app.js'), 'utf8');
const script = existsSync(asset('experiences.js')) ? readFileSync(asset('experiences.js'), 'utf8') : '';
const memoryScript = readFileSync(asset('memories.js'), 'utf8');
const source = (overrides = {}) => ({record_id: 'record-one', task_id: 'task-one', task_title: '学习代数',
  record_revision: 4, task_version: 7, target_minutes: 25, ended_at: '2026-12-05T08:00:00Z', ...overrides});
const item = (overrides = {}) => ({experience_id: 'experience-one', scope_id: 'plan-one', scope_label: '数学计划',
  target_minutes: 25, sample_count: 3, suitable_count: 2, too_long_count: 1, too_short_count: 0,
  unknown_count: 0, day_count: 2, status: 'candidate', summary: '三个独立任务中两次时长合适',
  updated_at: '2026-12-05T08:00:00Z', expires_at: '2027-01-04T08:00:00Z', ...overrides});
const observation = (overrides = {}) => ({observation_id: 'observation-one', experience_id: 'experience-one',
  record_id: 'record-one', task_id: 'task-one', task_title: '学习代数', target_minutes: 25,
  feedback: 'suitable', observed_at: '2026-12-05T08:00:00Z', ...overrides});
const snapshot = (overrides = {}) => ({enabled: true, memory_enabled: true, revision: 3,
  items: [], observations: [], sources: [source()], ...overrides});
const settle = async () => { for (let i = 0; i < 5; i++) await new Promise(resolve => setTimeout(resolve, 0)); };
const deferred = () => { let resolve; const promise = new Promise(done => {resolve = done;}); return {promise, resolve}; };

function environment(responder = () => snapshot(), {memories = false, platform = 'web'} = {}) {
  const dom = new JSDOM(html, {url: 'https://campus.example/', runScripts: 'outside-only', pretendToBeVisual: true});
  const {window} = dom;
  if (platform === 'windows') window.document.documentElement.dataset.platform = platform;
  const calls = [], confirmations = [], timeouts = [];
  const timeout = window.setTimeout.bind(window);
  window.setTimeout = (fn, delay, ...args) => {
    if (delay === 10000) timeouts.push(fn);
    return timeout(fn, delay, ...args);
  };
  window.confirm = message => { confirmations.push(message); return true; };
  window.fetch = async (path, options = {}) => {
    const call = {path: String(path), method: options.method ?? 'GET', raw: options.body,
      body: options.body ? JSON.parse(options.body) : null, signal: options.signal};
    calls.push(call);
    const result = await responder(call, calls.length);
    if (result instanceof Error) throw result;
    const response = {ok: !result?.errorStatus, status: result?.errorStatus ?? 200,
      json: async () => result?.errorStatus ? {code: 'rejected', detail: '服务器拒绝请求'} : result};
    response.clone = () => response;
    return response;
  };
  window.eval(`${app.replace(/initialize\(\);\s*$/, '')}
    state.user = {user_id: 'owner'};
    state.settingsTab = 'memories';
    elements.authView.hidden = true;
    elements.appView.hidden = true;
    elements.settingsView.hidden = false;
    document.querySelector('[data-settings-panel="memories"]')?.removeAttribute('hidden');
    window.fixture = {
      user: id => {state.user = id ? {user_id: id} : null; window.CampusFlowExperiences?.sync();},
      hide: () => showOnly('app'),
      show: () => {switchSettingsTab('memories'); showOnly('settings');},
      tab: tab => switchSettingsTab(tab),
      sync: () => window.CampusFlowExperiences?.sync(),
    };`);
  if (memories) window.eval(memoryScript);
  window.eval(script);
  const find = id => window.document.getElementById(id);
  const select = (id, value) => {
    const control = find(id);
    assert.ok(control, `missing ${id}`);
    control.value = value;
    control.dispatchEvent(new window.Event('change', {bubbles: true}));
  };
  const submit = (feedback = 'suitable', record = 'record-one') => {
    select('experienceSource', record);
    select('experienceFeedback', feedback);
    find('experienceFeedbackForm').dispatchEvent(new window.Event('submit', {bubbles: true, cancelable: true}));
  };
  return {dom, window, document: window.document, calls, confirmations, timeouts, find, select, submit,
    status: () => find('experiencesStatus')?.textContent ?? '',
    operations: () => calls.filter(call => call.path.endsWith('/experiences/operations'))};
}

for (const platform of ['web', 'windows']) {
  test(`${platform}: experience panel shows safe evidence, counts and explicit feedback`, async t => {
    const hostile = '<img src=x onerror=alert(1)>学习';
    const f = environment(() => snapshot({items: [item({scope_label: hostile, suitable_count: 1, too_long_count: 0, unknown_count: 2})],
      observations: [observation({task_title: hostile})], sources: [source({task_title: hostile})]}), {platform});
    t.after(() => f.window.close()); await settle();
    assert.ok(f.find('experiencesPanel'), 'memory settings need the independent experience panel');
    assert.ok(f.find('experiencesList').textContent.includes(hostile));
    assert.ok(f.find('experiencesList').textContent.includes('3 个独立任务'));
    assert.ok(f.find('experiencesList').textContent.includes('2 天'));
    assert.ok(f.find('experiencesList').textContent.includes('合适 1'));
    assert.ok(f.find('experiencesList').textContent.includes('未知 2'));
    assert.equal(f.find('experiencesPanel').querySelector('img,script'), null);
    assert.equal(f.find('experienceEnabled').disabled, false);
    assert.deepEqual(Array.from(f.find('experienceFeedback').options, option => option.value),
      ['', 'suitable', 'too_long', 'too_short', 'unknown']);
    assert.equal(f.find('experienceFeedback').value, '', 'feedback must be explicitly chosen');
    assert.equal(f.calls[0].path, '/api/v1/experiences');
  });
}

test('feedback sends only selected authoritative record versions and has no implicit vote', async t => {
  const f = environment(call => call.method === 'POST' ? snapshot({revision: 4,
    items: [item({status: 'observing', sample_count: 1, suitable_count: 0, too_long_count: 0,
      unknown_count: 1, day_count: 1})], observations: [observation({feedback: 'unknown'})]}) : snapshot());
  t.after(() => f.window.close()); await settle();
  f.select('experienceSource', 'record-one');
  f.find('experienceFeedbackForm').dispatchEvent(new f.window.Event('submit', {cancelable: true}));
  await settle(); assert.equal(f.operations().length, 0);
  f.find('experienceSource').options[1].dataset.taskVersion = '999';
  f.submit('unknown'); await settle();
  assert.deepEqual({...f.operations()[0].body, operation_id: 'id'}, {operation_id: 'id', base_revision: 3,
    action: 'feedback', record_id: 'record-one', expected_record_revision: 4, expected_task_version: 7, feedback: 'unknown'});
  assert.match(f.operations()[0].body.operation_id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i);
  assert.equal(f.find('experienceFeedback').value, '');
  assert.ok(f.find('experienceObservations').textContent.includes('未知'));
});

test('source changes during refresh require selecting the updated evidence and feedback again', async t => {
  let current = snapshot();
  const f = environment(() => current);
  t.after(() => f.window.close()); await settle();
  f.select('experienceSource', 'record-one'); f.select('experienceFeedback', 'too_long');
  current = snapshot({revision: 4, sources: [source({record_revision: 5, task_version: 8,
    task_title: '另一项安排', target_minutes: 40})]});
  f.find('experiencesReload').click(); await settle();
  assert.equal(f.find('experienceSource').value, '');
  assert.equal(f.find('experienceFeedback').value, '');
  f.find('experienceFeedbackForm').dispatchEvent(new f.window.Event('submit', {cancelable: true}));
  await settle(); assert.equal(f.operations().length, 0);
});

test('changing the selected record never carries the previous record feedback forward', async t => {
  const f = environment(() => snapshot({sources: [source(), source({record_id: 'record-two',
    task_id: 'task-two'})]}));
  t.after(() => f.window.close()); await settle();
  f.select('experienceSource', 'record-one'); f.select('experienceFeedback', 'too_long');
  f.select('experienceSource', 'record-two');
  assert.equal(f.find('experienceFeedback').value, '');
});

test('paused parent memory still allows turning the independent experience preference off', async t => {
  const f = environment(call => snapshot({enabled: call.method !== 'POST', memory_enabled: false,
    revision: call.method === 'POST' ? 4 : 3, sources: []}));
  t.after(() => f.window.close()); await settle();
  assert.equal(f.find('experienceEnabled').disabled, false);
  f.find('experienceEnabled').checked = false;
  f.find('experienceEnabled').dispatchEvent(new f.window.Event('change'));
  await settle();
  assert.equal(f.operations().length, 1);
  assert.equal(f.operations()[0].body.action, 'settings');
  assert.equal(f.operations()[0].body.enabled, false);
});

test('unknown outcomes lock new mutations and explicitly retry the exact original bytes', async t => {
  const f = environment(call => call.method !== 'POST' ? snapshot() :
    f.operations().length === 1 ? new Error('connection lost') : snapshot({revision: 4, observations: [observation()], items: [item()]}));
  t.after(() => f.window.close()); await settle();
  f.submit(); await settle();
  assert.equal(f.find('experiencesRetry').hidden, false);
  assert.ok(f.status().includes('无法确认'));
  const original = f.operations()[0].raw;
  f.submit('too_long'); await settle(); assert.equal(f.operations().length, 1);
  f.find('experiencesReload').click(); await settle();
  assert.equal(f.find('experiencesRetry').hidden, false, 'GET cannot prove an uncertain POST was applied');
  f.find('experiencesRetry').click(); await settle();
  assert.equal(f.operations()[1].raw, original);
  assert.equal(f.find('experiencesRetry').hidden, true);
});

test('HTTP rejection has no uncertain retry and conflicts reload before another write', async t => {
  let reads = 0, status = 409;
  const f = environment(call => call.method === 'POST' ? {errorStatus: status} : snapshot({revision: ++reads === 1 ? 3 : 9}));
  t.after(() => f.window.close()); await settle();
  f.submit(); await settle();
  assert.equal(reads, 2);
  assert.equal(f.find('experiencesRetry').hidden, true);
  status = 422; f.submit(); await settle();
  assert.equal(f.operations()[1].body.base_revision, 9);
  assert.equal(f.find('experiencesRetry').hidden, true);
  assert.equal(f.status().includes('已记录'), false);
});

test('memory gating and empty-source explanations prevent unsourced feedback', async t => {
  const f = environment(() => snapshot({enabled: false, memory_enabled: false, sources: []}));
  t.after(() => f.window.close()); await settle();
  assert.equal(f.find('experienceEnabled').disabled, true);
  assert.equal(f.find('experienceSave').disabled, true);
  assert.ok(f.find('experienceSourceHint').textContent.includes('长期记忆'));
  f.find('experienceEnabled').checked = true;
  f.find('experienceEnabled').dispatchEvent(new f.window.Event('change'));
  assert.equal(f.operations().length, 0);
});

test('opt-in starts prospectively and gives a reason when no eligible ended records exist', async t => {
  let current = snapshot({enabled: false, sources: []});
  const f = environment(call => {
    if (call.method === 'POST') current = snapshot({revision: 4, sources: []});
    return current;
  });
  t.after(() => f.window.close()); await settle();
  assert.ok(f.find('experienceSourceHint').textContent.includes('开启'));
  f.find('experienceEnabled').checked = true;
  f.find('experienceEnabled').dispatchEvent(new f.window.Event('change')); await settle();
  assert.deepEqual({...f.operations()[0].body, operation_id: 'id'}, {operation_id: 'id', base_revision: 3, action: 'settings', enabled: true});
  assert.ok(f.find('experienceSourceHint').textContent.includes('结束'));
  assert.ok(f.find('experienceSourceHint').textContent.includes('历史'));
  assert.equal(f.find('experienceSave').disabled, true);
});

test('candidate confirmation, evidence correction and destructive controls use dedicated operations', async t => {
  let current = snapshot({items: [item()], observations: [observation()]});
  const f = environment(call => {
    if (call.method !== 'POST') return current;
    const {action} = call.body;
    current = {...current, revision: current.revision + 1,
      items: ['delete', 'clear'].includes(action) ? [] : [item({status: action === 'confirm' ? 'confirmed' : 'candidate'})],
      observations: ['delete_feedback', 'delete', 'clear'].includes(action) ? [] : [observation({feedback: call.body.feedback ?? 'suitable'})]};
    return current;
  });
  t.after(() => f.window.close()); await settle();
  f.document.querySelector('[data-experience-action="confirm"]').click(); await settle();
  assert.equal(f.operations()[0].body.experience_id, 'experience-one');
  f.document.querySelector('[data-experience-action="correct"]').click();
  assert.equal(f.find('experienceSource').value, 'record-one');
  f.submit('too_long'); await settle();
  assert.equal(f.operations()[1].body.action, 'feedback');
  assert.equal(f.operations()[1].body.feedback, 'too_long');
  f.window.confirm = message => {f.confirmations.push(message); return false;};
  f.document.querySelector('[data-experience-action="delete_feedback"]').click(); await settle();
  assert.equal(f.operations().length, 2);
  f.window.confirm = message => {f.confirmations.push(message); return true;};
  f.document.querySelector('[data-experience-action="delete_feedback"]').click(); await settle();
  assert.equal(f.operations()[2].body.observation_id, 'observation-one');
  f.document.querySelector('[data-experience-action="delete"]').click(); await settle();
  assert.equal(f.operations()[3].body.action, 'delete');
  f.find('experiencesClear').click(); await settle();
  assert.equal(f.operations()[4].body.action, 'clear');
  assert.equal(f.confirmations.length, 4);
});

for (const invalid of [
  {memory_enabled: 'true'}, {owner: 'another-user'}, {revision: -1},
  {sources: [source({user_id: 'other'})]}, {sources: [source({task_version: '7'})]},
  {sources: [source({task_version: 0})]}, {sources: [source({record_revision: 0})]},
  {sources: [source({record_revision: -1})]}, {sources: [source({ended_at: 'not-a-date'})]},
  {sources: [source({ended_at: '2026-02-30T08:00:00Z'})]},
  {sources: [source(), source()]}, {observations: [observation({feedback: ['suitable']})]},
  {items: [item({status: 'automatic'})]}, {items: [item({sample_count: 7})]},
  {items: [item({expires_at: 'invalid-date'})]}, {items: [item({source_session_id: 'forged'})]},
  {observations: [observation({experience_id: 'missing-experience'})]},
  {items: [item()], observations: [observation({target_minutes: 40})], sources: []},
]) {
  test(`malformed wire snapshot cannot enable mutations: ${JSON.stringify(invalid)}`, async t => {
    const f = environment(() => snapshot(invalid));
    t.after(() => f.window.close()); await settle();
    assert.ok(f.status().includes('读取失败'));
    assert.equal(f.find('experienceEnabled').disabled, true);
    assert.equal(f.find('experiencesList').textContent, '');
  });
}

test('invalid successful mutation response remains uncertain until explicitly reconciled', async t => {
  const f = environment(call => call.method !== 'POST' ? snapshot() : snapshot({revision: 4, owner: 'foreign'}));
  t.after(() => f.window.close()); await settle(); f.submit(); await settle();
  assert.equal(f.find('experiencesRetry').hidden, false);
  assert.equal(f.find('experienceSave').disabled, true);
  assert.equal(f.status().includes('已记录'), false);
});

test('account/server changes clear private state and pending operation and ignore late receipts', async t => {
  const first = deferred();
  const f = environment((call, count) => count === 1 ? first.promise : snapshot({sources: [source({task_title: '当前账号'})]}));
  t.after(() => f.window.close()); f.window.fixture.user('second'); await settle();
  first.resolve(snapshot({sources: [source({task_title: '旧账号秘密'})]})); await settle();
  assert.ok(f.find('experienceSource').textContent.includes('当前账号'));
  assert.equal(f.find('experienceSource').textContent.includes('旧账号秘密'), false);
  f.dom.reconfigure({url: 'https://other.example/'}); f.window.fixture.sync(); await settle();
  assert.equal(f.calls.length, 3);
  f.window.fixture.user(null);
  assert.equal(f.find('experiencesList').textContent, '');
  assert.equal(f.find('experienceSource').textContent.includes('当前账号'), false);
});

test('identity change discards an old uncertain retry and its selected record', async t => {
  const f = environment(call => call.method === 'POST' ? new Error('lost') : snapshot());
  t.after(() => f.window.close()); await settle(); f.submit(); await settle();
  assert.equal(f.find('experiencesRetry').hidden, false);
  f.window.fixture.user('second'); await settle();
  assert.equal(f.find('experiencesRetry').hidden, true);
  assert.equal(f.find('experienceSource').value, '');
  f.find('experiencesRetry').click(); await settle(); assert.equal(f.operations().length, 1);
});

test('hiding panel invalidates late mutation, refreshes on return and keeps its exact retry', async t => {
  const write = deferred();
  const f = environment(call => call.method === 'POST' ? write.promise : snapshot());
  t.after(() => f.window.close()); await settle(); f.submit(); f.window.fixture.hide();
  write.resolve(snapshot({revision: 4, items: [item({summary: '迟到回执'})]})); await settle();
  assert.equal(f.find('experiencesList').textContent.includes('迟到回执'), false);
  f.window.fixture.show(); await settle();
  assert.equal(f.find('experiencesRetry').hidden, false);
  assert.equal(f.find('experienceSave').disabled, true);
  f.find('experiencesRetry').click(); await settle();
  assert.equal(f.operations()[1].raw, f.operations()[0].raw);
});

test('hidden documents and tabs suspend reads and stale timeout cannot abort a replacement', async t => {
  const first = deferred(), second = deferred();
  const f = environment((call, count) => count === 1 ? first.promise : second.promise);
  t.after(() => f.window.close());
  Object.defineProperty(f.document, 'hidden', {configurable: true, value: true});
  f.document.dispatchEvent(new f.window.Event('visibilitychange'));
  first.resolve(snapshot({items: [item({summary: '后台旧值'})]})); await settle();
  assert.equal(f.find('experiencesList').textContent.includes('后台旧值'), false);
  Object.defineProperty(f.document, 'hidden', {configurable: true, value: false});
  f.document.dispatchEvent(new f.window.Event('visibilitychange'));
  f.timeouts[0](); assert.equal(f.calls[1].signal.aborted, false);
  second.resolve(snapshot()); await settle();
  f.window.fixture.tab('profile'); const count = f.calls.length;
  f.find('experiencesReload').click(); await settle(); assert.equal(f.calls.length, count);
});

test('memory disable/clear marks experience state dirty before writes and refreshes after completion', async t => {
  let memoryEnabled = true, revision = 3;
  const clear = deferred();
  const f = environment(async call => {
    if (call.path.startsWith('/api/v1/memories')) {
      if (call.method === 'POST') {
        if (call.body.action === 'clear') await clear.promise;
        if (call.body.action === 'settings') memoryEnabled = call.body.enabled;
        revision += 1;
      }
      return {enabled: memoryEnabled, revision, items: []};
    }
    return snapshot({memory_enabled: memoryEnabled, revision, items: revision === 3 ? [item()] : []});
  }, {memories: true});
  t.after(() => f.window.close()); await settle();
  f.find('memoriesClear').click();
  f.submit(); await settle(); assert.equal(f.operations().length, 0, 'memory clear must suspend stale experience writes');
  clear.resolve(); await settle();
  assert.equal(f.find('experiencesList').textContent.includes('三个独立任务'), false);
  f.find('memoryEnabled').checked = false;
  f.find('memoryEnabled').dispatchEvent(new f.window.Event('change')); await settle();
  assert.equal(f.find('experienceEnabled').disabled, false, 'saved preference can still be turned off');
  assert.equal(f.find('experienceSave').disabled, true);
});

test('logout suspension clears private experiences until a new identity is established', async t => {
  const f = environment(() => snapshot({items: [item()]}));
  t.after(() => f.window.close()); await settle(); f.window.CampusFlowExperiences.suspend();
  f.document.dispatchEvent(new f.window.Event('visibilitychange')); await settle();
  assert.equal(f.calls.length, 1);
  assert.equal(f.find('experiencesList').textContent, '');
  f.window.fixture.user(null); f.window.fixture.user('owner'); await settle();
  assert.equal(f.calls.length, 2);
});

test('paused experience accumulation preserves viewing and deletion but blocks feedback and confirmation', async t => {
  let current = snapshot({enabled: true, memory_enabled: false, sources: [], items: [item()], observations: [observation()]});
  const f = environment(call => {
    if (call.method === 'POST') current = {...current, revision: 4, items: [], observations: []};
    return current;
  });
  t.after(() => f.window.close()); await settle();
  assert.equal(f.find('experienceEnabled').checked, true, 'independent preference remains saved while parent is off');
  assert.equal(f.find('experienceEnabled').disabled, false, 'paused preference can still be turned off');
  assert.ok(f.find('experiencesList').textContent.includes('数学计划'));
  assert.ok(f.find('experienceObservations').textContent.includes('学习代数'));
  assert.equal(f.document.querySelector('[data-experience-action="confirm"]').disabled, true);
  assert.equal(f.document.querySelector('[data-experience-action="correct"]').disabled, true);
  f.document.querySelector('[data-experience-action="delete_feedback"]').click(); await settle();
  assert.equal(f.operations()[0].body.action, 'delete_feedback');
});

test('reloading parent memory settings refreshes paused experience controls from the server', async t => {
  let memoryEnabled = true;
  const f = environment(call => call.path.startsWith('/api/v1/memories')
    ? {enabled: memoryEnabled, revision: 3, items: []}
    : snapshot({memory_enabled: memoryEnabled, sources: memoryEnabled ? [source()] : []}), {memories: true});
  t.after(() => f.window.close()); await settle();
  memoryEnabled = false;
  f.find('memoriesReload').click(); await settle();
  assert.equal(f.find('experienceEnabled').disabled, false, 'paused preference can still be turned off');
  assert.equal(f.find('experienceSave').disabled, true);
});

test('retry after later removal shows current evidence without claiming the old vote was recorded', async t => {
  const f = environment(call => call.method !== 'POST' ? snapshot() :
    f.operations().length === 1 ? new Error('response lost') : snapshot({revision: 8, sources: []}));
  t.after(() => f.window.close()); await settle(); f.submit(); await settle();
  f.find('experiencesRetry').click(); await settle();
  assert.equal(f.find('experiencesRetry').hidden, true);
  assert.equal(f.status().includes('反馈已记录'), false);
  assert.ok(f.status().includes('当前经验'));
  assert.equal(f.find('experienceSave').disabled, true);
});

test('an old owner memory request cannot block or unlock the replacement account experience state', async t => {
  const oldRead = deferred(), newRead = deferred();
  let memoryReads = 0;
  const f = environment(call => call.path.startsWith('/api/v1/memories')
    ? ++memoryReads === 1 ? {enabled: true, revision: 3, items: []} : memoryReads === 2 ? oldRead.promise : newRead.promise
    : snapshot(), {memories: true});
  t.after(() => f.window.close()); await settle();
  f.find('memoriesReload').click(); await settle();
  f.window.fixture.user('second'); await settle();
  assert.equal(f.find('experienceSave').disabled, false, 'old account request cannot retain a lock');
  f.window.CampusFlowMemories.sync(); await settle();
  f.find('memoriesReload').click(); await settle();
  assert.equal(f.find('experienceSave').disabled, true);
  oldRead.resolve({enabled: false, revision: 4, items: []}); await settle();
  assert.equal(f.find('experienceSave').disabled, true, 'old completion cannot unlock a current memory request');
  newRead.resolve({enabled: true, revision: 3, items: []}); await settle();
  assert.equal(f.find('experienceSave').disabled, false);
});
