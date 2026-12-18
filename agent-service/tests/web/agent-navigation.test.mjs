import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {JSDOM} from 'jsdom';

const asset = name => readFileSync(new URL('../../src/campusflow_agent/web/' + name, import.meta.url), 'utf8');
const app = asset('app.js');
const part = (start, end) => app.slice(app.indexOf(start), app.indexOf(end));
const tick = () => new Promise(resolve => setImmediate(resolve));
const origin = {place_id: 'clinic', name: '校医院', location: {lat: 30.32, lng: 120.34}};
const destination = {place_id: 'south', name: '南大门', location: {lat: 30.31, lng: 120.34}};
const walk = {provider: 'baidu', coordinate_system: 'bd09ll', package_id: 'hdu', package_version: 'v1',
  origin, destination, polyline: [origin.location, destination.location], distance_meters: 724, total_minutes: 11,
  steps: [{instruction: '沿校园道路向南走'}, {instruction: '到达南大门'}]};
const trace = {tool_name: 'plan_campus_route', status: 'success', result: walk, display: {label: '校园路线'}};

function setup(t) {
  const {window} = new JSDOM(asset('index.html'), {runScripts: 'outside-only', url: 'http://localhost/'});
  const {document} = window;
  const root = document.querySelector('#windowsCampusRoot');
  const surface = root.closest('[data-app-surface]');
  document.querySelector('#appView').hidden = false;
  surface.hidden = true;
  const user = {user_id: 'test', school: '杭州电子科技大学', campus: '下沙校区'};
  const snapshot = {places: structuredClone([origin, destination]), package: {package_id: 'hdu', version: 'v1'}};
  const calls = [];
  window.CampusFlowWorkspace = {
    user: () => user,
    open: tab => { assert.equal(tab, 'campus'); surface.hidden = false; },
    api: async path => { calls.push(path); return snapshot; },
  };
  window.speechSynthesis = {speak() {}, cancel() {}};
  window.SpeechSynthesisUtterance = class {};
  window.eval(`
    const state = {user: window.CampusFlowWorkspace.user(), sessionId: 'test'};
    const elements = {messages: document.querySelector('#messages')};
    function clearEmptyState() {} function scrollMessages() {}
    ${part('function appendMessage(', 'function campusRouteMapAllowed(')}
    ${part('const replyToolStates', 'async function confirmAction(')}
    ${part('function renderChatResponse(', 'function resizeComposer(')}
    ${part('function responseError(', 'async function api(')}
  `);
  window.eval(asset('desktop-campus.js'));
  t.after(async () => { surface.hidden = true; await tick(); window.close(); });
  const reply = (item = trace) => window.renderChatResponse(
    {message: '百度地图步行路线已生成', tool_traces: [item]},
    {owner: user.user_id, school: user.school, campus: user.campus, sessionId: 'test'});
  async function campus() {
    surface.hidden = false;
    await tick();
    [...root.querySelectorAll('button')].find(b => b.textContent === '校园导航').click();
    await tick();
  }
  const selected = () => [...root.querySelectorAll('.win-campus-route select')].map(el => el.value);
  return {window, root, surface, snapshot, user, calls, reply, campus, selected};
}

test('current reply opens the same walk from campus or its own accessible shortcut, without another plan request', async t => {
  const {root, calls, reply, campus, selected, surface} = setup(t);
  const message = reply();
  assert.equal(message.querySelector('.meta').getAttribute('aria-label'), '助手');
  assert.match(message.querySelector('.reply-details-button').title, /步行路线与来源 · 1 项/);
  const speak = message.querySelector('.windows-speak');
  // jsdom does not calculate the rendered innerText read by speech synthesis.
  const bubble = message.querySelector('.bubble');
  bubble.innerText = bubble.textContent;
  speak.click();
  assert.equal(speak.getAttribute('aria-label'), '停止朗读');
  speak.click();
  assert.equal(speak.title, '朗读');
  await campus();
  assert.deepEqual(selected(), ['clinic', 'south']);
  assert.match(root.textContent, /约 11 分钟 · 724 米/);
  assert.equal(root.querySelectorAll('.win-campus-steps li').length, 2);
  assert.ok(root.querySelector('iframe.win-campus-map'));
  [...root.querySelectorAll('button')].find(b => b.textContent === '交换').click();
  surface.hidden = true;
  await tick();
  await campus();
  assert.deepEqual(selected(), ['south', 'clinic']);
  assert.equal(root.querySelector('.win-campus-map'), null);
  message.querySelector('[aria-label="查看路线"]').click();
  await tick();
  assert.deepEqual(selected(), ['clinic', 'south']);
  assert.ok(root.querySelector('.win-campus-map'));
  assert.ok(calls.includes('/api/v1/campus-data'));
  assert.equal(calls.some(path => path.startsWith('/api/v1/campus-data/route')), false);
});

test('unusable tool results and failure never reuse a previous route or infer it from prose', async t => {
  const {reply, campus, root} = setup(t);
  reply();
  for (const item of [{...trace, status: 'error'}, {...trace, result: {available: false}},
    {...trace, result: {...walk, polyline: [origin.location, {lat: 95, lng: 12}]}}]) {
    assert.equal(reply(item).querySelector('.view-walk'), null);
  }
  await campus();
  assert.equal(root.querySelector('.win-campus-map'), null);
});

for (const reason of ['version', 'entrance', 'account', 'campus', 'session']) {
  test('agent walk is not drawn after a change of ' + reason, async t => {
    const {reply, campus, user, snapshot, root, window} = setup(t);
    reply();
    if (reason === 'version') snapshot.package.version = 'v2';
    if (reason === 'entrance') snapshot.places[0].selection = {location: destination.location};
    if (reason === 'account') user.user_id = 'other';
    if (reason === 'campus') user.campus = '临安校区';
    if (reason === 'session') window.CampusFlowWorkspace.clearAgentRoute();
    await campus();
    assert.equal(root.querySelector('.win-campus-map'), null);
    if (['version', 'entrance'].includes(reason)) assert.match(root.textContent, /重新规划/);
  });
}

test('unavailable exams and library permission have distinct actionable messages', t => {
  const {window} = setup(t);
  assert.match(window.responseError({}, {detail: {code: 'HDUHELP_NOT_OPEN'}}), /暂未开放/);
  assert.match(window.responseError({}, {code: 'HDUHELP_SERVICE_AUTHORIZATION'}), /服务授权.*图书馆/);
});
