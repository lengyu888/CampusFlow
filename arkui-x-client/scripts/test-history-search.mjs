import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { test } from 'node:test';

// Offline checks for history search and favourites: the pure filter, the request, and the real
// HistoryPage star controller with a fake API. No ArkUI rendering or device verification.
const read = path => readFileSync(new URL(`../entry/src/main/ets/${path}.ets`, import.meta.url), 'utf8');
const noImports = source => source.replace(/^import [^\n]+;\r?\n/gm, '');
const load = async path => import(`data:text/javascript;base64,${Buffer.from(stripTypeScriptTypes(noImports(read(path)))).toString('base64')}`);
const filter = await load('utils/HistoryFilter');
const feedback = await load('utils/AgentFeedback');
const { CampusFlowRequestError } = feedback;

const session = (id, overrides = {}) => ({ session_id: id, title: `会话 ${id}`, model_name: 'deepseek-flash',
  last_message: '已保存的回答', message_count: 2, created_at: '2026-11-18T09:00:00+08:00',
  updated_at: '2026-11-18T09:01:00+08:00', ...overrides });

// ---------------------------------------------------------------- pure filter

test('search matches title or latest message, ignores case and needs every word', () => {
  const plan = session('a', { title: '期末复习计划', last_message: '先复习 Linear Algebra 第三章' });
  assert.equal(filter.sessionMatches(plan, ''), true);
  assert.equal(filter.sessionMatches(plan, '  期末 '), true);
  assert.equal(filter.sessionMatches(plan, 'linear'), true, 'case-insensitive');
  assert.equal(filter.sessionMatches(plan, '期末 algebra'), true, 'words may come from title and message');
  assert.equal(filter.sessionMatches(plan, '期末 高数'), false, 'every word must match');
  assert.equal(filter.normalizedHistoryQuery('x'.repeat(60)).length, filter.MAX_HISTORY_QUERY);
});

test('favourites lead and both parts keep the server order; labels follow the search', () => {
  const list = [session('new'), session('mid', { starred: true }), session('old', { updated_at: '2026-11-17T08:00:00+08:00' }),
    session('fav-old', { starred: true, updated_at: '2026-11-10T08:00:00+08:00' })];
  const all = filter.historySections(list, '');
  assert.deepEqual(all.starred.map(item => item.session_id), ['mid', 'fav-old']);
  assert.deepEqual(all.others.map(item => item.session_id), ['new', 'old']);
  assert.equal(filter.historyCountLabel(4, 4, ''), '4 段对话');
  assert.equal(filter.historyCountLabel(4, 1, '复习'), '找到 1 段对话');
  assert.equal(filter.historyCountLabel(4, 0, '复习'), '', 'the empty state speaks instead');
  assert.equal(filter.historyDayHeading(all.others, 0), '2026-11-18');
  assert.equal(filter.historyDayHeading(all.others, 1), '2026-11-17');
  assert.equal(filter.historyDayHeading([session('a'), session('b')], 1), '', 'same day: one heading');
  assert.equal(filter.historyDayHeading(all.others, 9), '');
  const replaced = filter.replaceSessionSummary(list, session('new', { starred: true }));
  assert.equal(replaced[0].starred, true);
  assert.equal(list[0].starred, undefined, 'the input list is not mutated');
});

// ---------------------------------------------------------------- request

test('starring sends one authenticated PUT with an exact boolean body', async () => {
  const source = read('services/CampusFlowApi')
    .replace(/^import http from '@ohos.net.http';\r?\n/m, '')
    .replace(/^import \{[\s\S]*?\} from '\.\.\/model\/ApiModels';\r?\n/m, '')
    .replace(/^import \{[^\n]+\} from '\.\.\/utils\/AgentFeedback';\r?\n/m, '')
    .replace('export class CampusFlowApi', 'class CampusFlowApi');
  const Api = new Function('http', 'CampusFlowRequestError', 'localRequestFailure', 'requestFailure',
    stripTypeScriptTypes(noImports(source)) + '\nreturn CampusFlowApi;');
  const calls = [];
  const http = { RequestMethod: { GET: 'GET', POST: 'POST', PUT: 'PUT', DELETE: 'DELETE' }, HttpDataType: { STRING: 'STRING' },
    createHttp: () => ({ async request(url, options) { calls.push({ url, options }); return { responseCode: 200, result: '{}' }; }, destroy() {} }) };
  const api = new (Api(http, CampusFlowRequestError, feedback.localRequestFailure, feedback.requestFailure))('https://fixture.invalid/', 'test-token');
  await api.starSession('s/1', true);
  assert.equal(calls[0].options.method, 'PUT');
  assert.equal(calls[0].url, 'https://fixture.invalid/api/v1/sessions/s%2F1/star');
  assert.deepEqual(JSON.parse(calls[0].options.extraData), { starred: true });
  assert.equal(calls[0].options.header.Authorization, 'Bearer test-token');
});

// ---------------------------------------------------------------- page controller

function page(starSession, overrides = {}) {
  const source = read('pages/HistoryPage');
  const body = noImports(source.slice(0, source.indexOf('\n  build()')))
    .replace(/^@Component\r?\n/m, '')
    .replace(/@(Prop|State)\s+|@(Watch|StorageLink)\('[^']+'\)\s*/g, '')
    .replace('export struct HistoryPage', 'class HistoryPage') + '\n}\n';
  const calls = [];
  class Api { starSession(...args) { calls.push(args); return starSession(...args); } }
  const names = Object.keys(filter);
  const Page = new Function('CampusFlowApi', 'localHistory', 'CampusFlowRequestError', 'AppTheme', 'Curve', 'Scroller',
    'copyHistoryMessage', 'themePalette', ...names, stripTypeScriptTypes(body) + '\nreturn HistoryPage;')(
    Api, {}, CampusFlowRequestError, { motion: ms => ms }, { FastOutSlowIn: 'curve', EaseOut: 'curve' }, class {},
    value => value, () => ({}), ...names.map(name => filter[name]));
  const view = new Page();
  Object.assign(view, { baseUrl: 'http://fixture.invalid', token: 'fixture-token', accountRevision: 1, pageActive: true,
    sessions: [session('a'), session('b')], getUIContext: () => ({ animateTo: (_options, change) => change() }) }, overrides);
  return { view, calls };
}

test('a star is shown only after the server confirms it and moves the conversation to the favourites', async () => {
  const { view, calls } = page(async (id, starred) => session(id, { starred }));
  await view.toggleStar(view.sessions[1]);
  assert.deepEqual(calls, [['b', true]]);
  assert.equal(view.sessions[1].starred, true);
  assert.equal(view.starringId, '');
  assert.deepEqual(view.sections().starred.map(item => item.session_id), ['b']);
  await view.toggleStar(view.sessions[1]);
  assert.deepEqual(calls.at(-1), ['b', false], 'a second tap removes the star');
  assert.equal(view.sessions[1].starred, false);
});

test('a mismatched reply, a missing session or a lost connection never flips the star', async () => {
  let reply = async id => session(id, { starred: false });
  const { view } = page((...args) => reply(...args));
  await view.toggleStar(view.sessions[0]);
  assert.equal(view.sessions[0].starred, undefined);
  assert.match(view.errorText, /未能核对/);
  reply = async () => { throw new CampusFlowRequestError(404, 'HTTP_ERROR', '会话不存在。'); };
  await view.toggleStar(view.sessions[0]);
  assert.match(view.errorText, /已不存在/);
  reply = async () => { throw new Error('offline'); };
  await view.toggleStar(view.sessions[0]);
  assert.match(view.errorText, /收藏未保存/);
  assert.equal(view.starringId, '');
});

test('offline copies, renaming, a pending star or an account switch block or discard the star', async () => {
  const offline = page(async () => assert.fail('offline must not call the API'), { offlineOnly: true });
  await offline.view.toggleStar(offline.view.sessions[0]);
  const renaming = page(async () => assert.fail('no star while renaming'), { renameId: 'a' });
  await renaming.view.toggleStar(renaming.view.sessions[0]);
  let release;
  const { view, calls } = page((id, starred) => new Promise(resolve => { release = () => resolve(session(id, { starred })); }));
  const first = view.toggleStar(view.sessions[0]);
  await view.toggleStar(view.sessions[1]);
  assert.equal(calls.length, 1, 'one star request at a time');
  view.accountRevision = 2;
  release(); await first;
  assert.equal(view.sessions[0].starred, undefined, 'a reply for the previous account is dropped');
  assert.equal(view.starringId, '');
});

test('search keeps pending deletion confirmations from pointing at a hidden row', () => {
  const { view } = page(async () => ({}), { pendingDeleteId: 'a' });
  view.changeQuery('会话 b');
  assert.equal(view.query, '会话 b');
  assert.equal(view.pendingDeleteId, '');
  assert.deepEqual(view.sections().others.map(item => item.session_id), ['b']);
});

// ---------------------------------------------------------------- visual contract

test('the history list has one search field, a favourites section and theme-only colours', () => {
  const source = read('pages/HistoryPage');
  assert.equal(source.split('this.SearchField()').length - 1, 1);
  assert.match(source, /placeholder: '搜索标题或最后一条消息'/);
  assert.match(source, /Text\('已收藏'\)/);
  assert.match(source, /name: session\.starred === true \? 'star-filled' : 'star'/);
  assert.match(source, /actionLabel: '清除搜索'/);
  assert.doesNotMatch(source, /'#[0-9A-Fa-f]{3,8}'/);
  const icon = read('components/AppIcon');
  assert.match(icon, /case 'star':\n\s+case 'star-filled':/);
  assert.match(icon, /if \(this\.name === 'star-filled'\) \{\n\s+this\.context\.fillStyle = this\.context\.strokeStyle;\n\s+this\.context\.fill\(\);/);
  assert.match(icon, /case 'search':/);
});
