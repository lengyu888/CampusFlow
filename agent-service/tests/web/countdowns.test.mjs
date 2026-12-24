import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const asset = name => readFileSync(new URL('../../src/campusflow_agent/web/' + name, import.meta.url), 'utf8');
const html = asset('index.html');
const source = asset('countdowns.js');
const path = '/api/v1/toolkit/countdowns';
const sample = { countdown_id: 'id/1', title: '答辩', target_date: '2026-12-21', category: 'event',
  note: '<img src=x>', pinned: false, days_left: 7 };
const settle = () => new Promise(resolve => setImmediate(resolve));

function workspace(t, respond) {
  const dom = new JSDOM(html, { runScripts: 'outside-only', pretendToBeVisual: true, url: 'http://localhost/' });
  const { window } = dom;
  t.after(() => window.close());
  const { document } = window;
  const $ = selector => document.querySelector(selector);
  window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  window.HTMLDialogElement.prototype.close = function () {
    this.open = false;
    this.dispatchEvent(new window.Event('close'));
  };
  let owner = 'test';
  const calls = [];
  function open(tab, userId = owner) {
    owner = userId;
    document.dispatchEvent(new window.CustomEvent('campusflow:desktop-view', { detail: { tab, userId } }));
  }
  window.CampusFlowWorkspace = {
    user: () => owner && ({ user_id: owner }), open, toast() {},
    api(url, options) {
      const call = { url, method: options.method || 'GET', body: options.body && JSON.parse(options.body) };
      calls.push(call);
      return respond(call, options);
    },
  };
  window.eval(source);
  return { window, $, open, calls, form: $('#countdownForm'), dialog: $('#countdownDialog') };
}

test('shared navigation and today preview use the server order, safe labels and day offsets', async t => {
  const past = { ...sample, countdown_id: 'old', title: '旧考试', pinned: true, days_left: -2 };
  const now = { ...sample, countdown_id: 'now', title: '<b>今天</b>', days_left: 0 };
  const { $, open, calls } = workspace(t, () => [past, now, sample]);
  assert.ok($('[data-app-tab="countdowns"]:not(.windows-only)'));
  assert.ok($('[data-desktop-destination="countdowns"]'));
  open('today');
  await settle();
  assert.equal(calls[0].url, path + "?include_exams=true");
  assert.equal($('#todayCountdown strong').textContent, now.title);
  assert.match($('#todayCountdown').textContent, /就是今天/);
  assert.equal($('#countdownList img, #countdownList h2 b'), null);
  $('.cd-link').click();
  await settle();
  $('[data-cd-filter="past"]').click();
  assert.match($('#countdownList').textContent, /已过 2 天/);
  assert.doesNotMatch($('#countdownList').textContent, /答辩/);
  $('[data-cd-filter="upcoming"]').click();
  assert.match($('#countdownList').textContent, /还有 7 天/);
  assert.doesNotMatch($('#countdownList').textContent, /旧考试/);
});

test('quick create validates Unicode, normalizes whitespace, prevents reentry and preserves failed input', async t => {
  let finish;
  const { $, open, calls, form, dialog } = workspace(t, call => call.method === 'GET' ? [] :
    new Promise((resolve, reject) => { finish = reject; }));
  open('today');
  await settle();
  $('.cd-quick').click();
  await settle();
  const title = form.elements.namedItem('title');
  for (const invalid of ['  ', '字'.repeat(61)]) {
    title.value = invalid;
    $('#countdownSave').click();
    assert.ok($('#countdownError').textContent);
  }
  title.value = '  期末   考试 ';
  form.elements.note.value = '🍀'.repeat(201);
  $('#countdownSave').click();
  assert.match($('#countdownError').textContent, /200/);
  form.elements.note.value = '🍀'.repeat(200);
  form.elements.category.value = 'exam';
  form.elements.target_date.value = '2027-01-06';
  $('#countdownSave').click();
  $('#countdownSave').click();
  assert.equal($('#countdownCancel').disabled, true);
  assert.deepEqual(calls.filter(c => c.method !== 'GET'), [
    { method: 'POST', url: path, body: { title: '期末 考试', target_date: '2027-01-06', category: 'exam',
      note: '🍀'.repeat(200), pinned: false } },
  ]);
  finish(Object.assign(Error('请重试'), { status: 503 }));
  await settle();
  assert.equal(dialog.open, true);
  assert.equal($('#countdownSave').disabled, false);
  assert.equal(title.value.trim(), '期末   考试');
  assert.match($('#countdownError').textContent, /请重试/);
});

test('pin, edit, cancel deletion and confirm deletion use the owned item endpoint and reload', async t => {
  let data = [sample];
  const { $, open, calls, form, dialog } = workspace(t, call => {
    if (call.method === 'GET') return data;
    if (call.method === 'DELETE') { data = []; return null; }
    data = [{ ...data[0], ...call.body }];
    return data[0];
  });
  open('countdowns');
  await settle();
  $('[data-pin]').click();
  await settle();
  assert.deepEqual(calls[1], { method: 'PATCH', url: path + '/id%2F1', body: { pinned: true } });
  assert.equal($('[data-pin]').textContent, '取消置顶');
  $('[aria-label="编辑「答辩」"]').click();
  assert.equal(form.elements.pinned.checked, true);
  form.elements.namedItem('title').value = '开题报告';
  $('#countdownSave').click();
  await settle();
  assert.equal(dialog.open, false);
  assert.match($('#todayCountdown').textContent, /开题报告/);
  $('.cd-entry .danger').click();
  $('#countdownCancel').click();
  assert.equal(calls.some(c => c.method === 'DELETE'), false);
  $('.cd-entry .danger').click();
  $('#countdownSave').click();
  await settle();
  assert.deepEqual(calls.at(-2), { method: 'DELETE', url: path + '/id%2F1', body: undefined });
  assert.equal(calls.at(-1).method, 'GET');
  assert.match($('#countdownList').textContent, /还没有倒数日/);
});

test('old service, invalid response, retry and resume never turn a failure into an empty list', async t => {
  let run = 0;
  const { $, open, window } = workspace(t, () => {
    if (++run === 1) throw Object.assign(Error(), { status: 404 });
    if (run === 2) return [{ ...sample, days_left: null }];
    return [{ ...sample, days_left: run === 3 ? 1 : 0 }];
  });
  open('countdowns');
  await settle();
  assert.match($('#countdownStatus').textContent, /尚未支持/);
  $('[data-cd-filter="past"]').click();
  $('#countdownList button').click();
  await settle();
  assert.match($('#countdownStatus').textContent, /暂时无法/);
  $('#countdownList button').click();
  await settle();
  assert.equal($('[data-cd-filter="past"]').disabled, false);
  assert.match($('#countdownList').textContent, /还有 1 天/);
  window.document.dispatchEvent(new window.Event('visibilitychange'));
  await settle();
  assert.match($('#countdownList').textContent, /就是今天/);
});

test('logout closes the editor and ignores a late response from the previous account', async t => {
  let complete;
  const { $, open, dialog } = workspace(t, () => complete ? [] : new Promise(resolve => { complete = resolve; }));
  open('countdowns');
  $('#countdownAdd').click();
  assert.ok(dialog.open);
  open('logout', null);
  assert.equal(dialog.open, false);
  assert.equal($('#todayCountdown').hidden, true);
  open('today', 'other');
  complete([sample]);
  await settle();
  assert.doesNotMatch($('#todayCountdown').textContent + $('#countdownList').textContent, /答辩.*活动/);
  assert.equal($('.cd-entry'), null);
});


test('synced exams are read-only alongside personal dates, safe to render and refreshable', async t => {
  const exam = { ...sample, countdown_id: 'he-1', title: '数据库', category: 'exam', source: 'hduhelp',
    note: '', exam_time: '09:00–11:00', classroom: '<img src=x>', seat: '05' };
  const manual = { ...sample, category: 'exam', countdown_id: 'manual', title: '模拟考' };
  const { $, open, calls } = workspace(t, call => ({
    items: [{ ...exam, seat: call.method === 'GET' ? '05' : '12' }, manual, sample],
    exam_message: '1 场考试', can_refresh_exams: true,
  }));
  open('countdowns');
  await settle();
  assert.match($('#todayCountdown').textContent, /09:00–11:00/);
  assert.equal($('#countdownExams').hidden, false);
  assert.match($('#countdownExamStatus').textContent, /1 场考试/);
  $('[data-cd-filter="exam"]').click();
  assert.match($('#countdownStatus').textContent, /2 项/);
  assert.match($('.cd-exam').textContent, /HDUHelp.*09:00–11:00.*<img src=x>.*座位 05/);
  assert.equal($('.cd-exam button, .cd-exam img'), null);
  assert.ok($('[aria-label="编辑「模拟考」"]'));
  $('#countdownSync').click();
  $('#countdownSync').click();
  await settle();
  assert.equal(calls.length, 2);
  assert.equal(calls[1].url, path + '/refresh-exams');
  assert.equal(calls[1].method, 'POST');
  assert.match($('.cd-exam').textContent, /座位 12/);
  assert.doesNotMatch($('#countdownList').textContent, /答辩/);
  open('today', '');
  assert.equal($('#countdownExams').hidden, true);
  assert.equal($('#countdownList').textContent, '');
  assert.equal($('#todayCountdown').textContent, '');
});

test('failed exam requests keep manual entries and regular refresh never triggers a sync', async t => {
  const { $, open, calls } = workspace(t, call => {
    if (call.method === 'POST') throw Error('offline');
    return { items: [sample], can_refresh_exams: true, exam_message: '尚未同步考试安排。' };
  });
  open('countdowns');
  await settle();
  $('#countdownSync').click();
  await settle();
  assert.match($('#countdownExamStatus').textContent, /同步失败/);
  assert.match($('#countdownList').textContent, /答辩/);
  $('#countdownRefresh').click();
  await settle();
  assert.equal(calls.at(-1).method, 'GET');
  assert.equal($('#countdownSync').disabled, false);
});
