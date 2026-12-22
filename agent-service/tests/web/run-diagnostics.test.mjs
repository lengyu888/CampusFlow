import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const asset = name => new URL(`../../src/campusflow_agent/web/${name}`, import.meta.url);
const html = readFileSync(asset('index.html'), 'utf8');
const app = readFileSync(asset('app.js'), 'utf8');
const diagnostic = { phase: 'planning', checkpoint: 'before_tools', context_chars: 25010, limit_chars: 24000,
  system_chars: 900, schema_chars: 1100, history_chars: 500, data_chars: 18000, tool_result_chars: 3000,
  argument_chars: 1200, reasoning_chars: 310, before_context_chars: 28500, after_context_chars: 25010,
  arguments: 'private-arguments', reasoning: 'private-reasoning' };
const run = extra => ({ run_id: 'run-one', session_id: 'session', message: '安排复习', status: 'budget_exceeded',
  partial_answer: '', error_code: 'RUN_CONTEXT_LIMIT', error_message: '历史过长，请新建对话 private-provider', ...extra });
const settle = async () => { for (let i = 0; i < 6; i++) await Promise.resolve(); };

function environment(responder = () => []) {
  const dom = new JSDOM(html, { url: 'https://campus.example/', runScripts: 'outside-only', pretendToBeVisual: true });
  const { window } = dom;
  const calls = [];
  window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  window.HTMLDialogElement.prototype.close = function () { this.open = false; };
  window.fetch = async (path, options = {}) => {
    calls.push({ path: String(path), method: options.method ?? 'GET' });
    return { ok: true, status: 200, json: async () => responder(String(path)) };
  };
  window.eval(`${app.replace(/initialize\(\);\s*$/, '')}
    state.user = {user_id: 'owner'}; state.sessionId = 'session'; state.appTab = 'agent';
    window.fixture = {
      render: snapshot => renderDesktopRun(snapshot, {owner: 'owner', sessionId: 'session'}),
      records: () => openDesktopRuns(),
    };`);
  return { window, document: window.document, calls };
}

test('context failures show turn capacity and safe numeric detail while recovering only the live pending proposal', async t => {
  const f = environment(() => ({ proposal_id: 'proposal-one', status: 'pending', kind: 'task', title: '待核对方案' }));
  t.after(() => f.window.close());
  f.window.fixture.render(run({ diagnostics: [diagnostic], prepared_actions: [{ proposal_id: 'proposal-one' }] }));
  await settle();
  const reply = f.document.querySelector('#messages article.message:last-child');
  assert.match(reply.textContent, /本轮.*资料.*工具.*容量/);
  assert.match(reply.textContent, /核对已有提案/);
  assert.match(reply.textContent, /分析.*工具批次前.*25010.*24000/);
  for (const [label, value] of [['系统', 900], ['工具定义', 1100], ['历史', 500], ['资料', 18000],
    ['工具结果', 3000], ['参数', 1200], ['推理', 310]]) assert.ok(reply.textContent.includes(`${label} ${value}`));
  assert.match(reply.textContent, /28500.*25010/);
  assert.match(reply.textContent, /待核对方案/);
  assert.doesNotMatch(reply.textContent, /新建|历史过长|private-/);
  assert.deepEqual(f.calls, [{ path: '/api/v1/actions/proposal-one', method: 'GET' }]);
});

test('legacy runs and invalid diagnostic entries never invent counters or hide the preserved partial answer', t => {
  const f = environment();
  t.after(() => f.window.close());
  for (const diagnostics of [undefined, null, [], {}, [null], [{ phase: 'private-phase', checkpoint: 'private-checkpoint',
    context_chars: 'private-counter', limit_chars: -1, reasoning_chars: 1.5 }],
    [{ phase: 'reading', context_chars: Number.MAX_SAFE_INTEGER + 1 }]]) {
    f.window.fixture.render(run({ diagnostics, partial_answer: '真实读取片段' }));
    const reply = f.document.querySelector('#messages article.message:last-child');
    assert.match(reply.textContent, /真实读取片段/);
    assert.equal(reply.querySelector('.run-diagnostics'), null);
    assert.doesNotMatch(reply.textContent, /private-|NaN|undefined/);
  }
  f.window.fixture.render(run({ diagnostics: [{ phase: 'reading', context_chars: 8000 }] }));
  assert.match(f.document.querySelector('#messages article.message:last-child .run-diagnostics').textContent, /读取.*8000/);
});

test('run records show fixed diagnostics on initial list and latest reads without exposing context error bodies', async t => {
  let latest = run({ diagnostics: [diagnostic] });
  let lists = 0;
  const f = environment(path => path.includes('?limit=') ? (++lists === 1 ? [run({})] : [latest]) : latest);
  t.after(() => f.window.close());
  await f.window.fixture.records();
  const row = f.document.querySelector('#windowsRunList .wf-row');
  assert.doesNotMatch(row.textContent, /新建|private-/);
  row.querySelector('button').click();
  await settle();
  assert.match(row.textContent, /本轮未生成提案.*分步/);
  assert.doesNotMatch(row.textContent, /核对已有提案/);
  assert.match(row.textContent, /工具批次前.*25010.*24000/);
  assert.doesNotMatch(row.textContent, /新建|private-/);
  latest = run({ diagnostics: [diagnostic, { phase: 'finished', context_chars: 0, limit_chars: 0 }] });
  await f.window.fixture.records();
  assert.match(f.document.querySelector('#windowsRunList').textContent, /工具批次前.*25010.*24000/);
});
