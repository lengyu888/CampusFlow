import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { test } from 'node:test';

// Offline checks for after-class recall cards: request paths, the schedule mirror, course
// suggestions, the review page and the home flip card with a fake API. No ArkUI rendering.
const read = path => readFileSync(new URL(`../entry/src/main/ets/${path}.ets`, import.meta.url), 'utf8');
const noImports = source => source.replace(/^import [^\n]+;\r?\n/gm, '');
const load = async path => import(`data:text/javascript;base64,${Buffer.from(stripTypeScriptTypes(noImports(read(path)))).toString('base64')}`);
const toolkit = await load('utils/StudyToolkit');
const feedback = await load('utils/AgentFeedback');
const agenda = await load('utils/DailyAgenda');
const { CampusFlowRequestError } = feedback;
const settle = async () => { for (let index = 0; index < 8; index++) await new Promise(resolve => setImmediate(resolve)); };

// Animation globals used by controller code; the callback runs at once so state is observable.
globalThis.animateTo = (_options, change) => change();
globalThis.AppTheme = { motion: duration => duration };
globalThis.Curve = { FastOutSlowIn: 'FastOutSlowIn', EaseOut: 'EaseOut' };

// ---------------------------------------------------------------- request layer

const apiSource = read('services/CampusFlowApi')
  .replace(/^import http from '@ohos.net.http';\r?\n/m, '')
  .replace(/^import \{[\s\S]*?\} from '\.\.\/model\/ApiModels';\r?\n/m, '')
  .replace(/^import \{[^\n]+\} from '\.\.\/utils\/AgentFeedback';\r?\n/m, '')
  .replace('export class CampusFlowApi', 'class CampusFlowApi');
const createApi = new Function('http', 'CampusFlowRequestError', 'localRequestFailure', 'requestFailure',
  stripTypeScriptTypes(noImports(apiSource)) + '\nreturn CampusFlowApi;');
function httpFixture(response = { responseCode: 200, result: '{}' }) {
  const calls = [];
  const http = { RequestMethod: { GET: 'GET', POST: 'POST', PUT: 'PUT', DELETE: 'DELETE' }, HttpDataType: { STRING: 'STRING' },
    createHttp: () => ({ async request(url, options) { calls.push({ url, options }); return response; }, destroy() {} }) };
  const Api = createApi(http, CampusFlowRequestError, feedback.localRequestFailure, feedback.requestFailure);
  return { api: new Api('https://fixture.invalid/', 'test-token'), calls };
}

test('recall requests use authenticated routes, exact bodies and escaped card IDs', async () => {
  const f = httpFixture();
  const draft = { course: '数据结构', prompt: '红黑树插入最多旋转几次？', answer: '2 次' };
  await f.api.recallDeck(); await f.api.createRecallCard(draft); await f.api.updateRecallCard('c/1', draft);
  await f.api.reviewRecallCard('c/1', 'good'); await f.api.deleteRecallCard('c/1');
  assert.deepEqual(f.calls.map(call => [call.options.method, call.url.replace('https://fixture.invalid', '')]), [
    ['GET', '/api/v1/recall'], ['POST', '/api/v1/recall/cards'], ['PATCH', '/api/v1/recall/cards/c%2F1'],
    ['POST', '/api/v1/recall/cards/c%2F1/reviews'], ['DELETE', '/api/v1/recall/cards/c%2F1']]);
  assert.deepEqual(JSON.parse(f.calls[1].options.extraData), draft);
  assert.deepEqual(JSON.parse(f.calls[3].options.extraData), { grade: 'good' });
  assert.equal(f.calls[4].options.extraData, '{}');
  assert.ok(f.calls.every(call => call.options.header.Authorization === 'Bearer test-token'));
  for (const code of ['RECALL_LIMIT', 'RECALL_NOT_DUE']) {
    const failing = httpFixture({ responseCode: 409, result: JSON.stringify({ code, detail: 'private-detail' }) });
    await assert.rejects(failing.api.recallDeck(), error => error.code === code && !error.message.includes('private'));
  }
});

// ---------------------------------------------------------------- pure helpers

test('the client schedule mirrors the server: 1, 2, 4, 7, 15, 30, 60 days', () => {
  assert.deepEqual(toolkit.RECALL_INTERVALS, [1, 2, 4, 7, 15, 30, 60]);
  assert.equal(toolkit.recallNextDays(0, 'again'), 1);
  assert.equal(toolkit.recallNextDays(0, 'good'), 2);
  assert.equal(toolkit.recallNextDays(1, 'easy'), 7);
  assert.equal(toolkit.recallNextDays(3, 'hard'), 7);
  assert.equal(toolkit.recallNextDays(6, 'easy'), 60, 'the last interval is a ceiling');
  assert.deepEqual(toolkit.RECALL_GRADES.map(option => option.value), ['again', 'hard', 'good', 'easy']);
  assert.equal(toolkit.dayCountLabel(0), '今天');
  assert.equal(toolkit.dayCountLabel(1), '明天');
  assert.equal(toolkit.dayCountLabel(15), '15 天后');
  assert.equal(toolkit.recallStageLabel({ stage: 0, reviews: 0 }), '新卡');
  assert.equal(toolkit.recallStageLabel({ stage: 4, reviews: 3 }), '已掌握');
  assert.match(toolkit.recallDraftError('   ', '', ''), /问题/);
  assert.equal(toolkit.recallDraftError('什么是页表？', '', ''), '');
});

test('course suggestions put the class that just ended first, then later classes, then used names', () => {
  const entry = (title, date, start_time, end_time) => ({ title, date, start_time, end_time, location: '', teacher: '' });
  const entries = [entry('高等数学', '2026-11-18', '08:00', '09:40'), entry('数据结构', '2026-11-18', '10:00', '11:40'),
    entry('大学英语', '2026-11-18', '14:00', '15:40'), entry('体育', '2026-11-19', '08:00', '09:40')];
  const choices = toolkit.recallCourseChoices(entries, '2026-11-18', '12:05', ['线性代数', '高等数学']);
  assert.deepEqual(choices.slice(0, 3), ['数据结构', '高等数学', '大学英语']);
  assert.ok(choices.includes('线性代数'));
  assert.equal(new Set(choices).size, choices.length, 'no duplicates');
  assert.ok(!choices.includes('体育'), 'other days are not suggested');
  assert.ok(choices.length <= 6);
  assert.deepEqual(toolkit.recentRecallCourses([{ course: '高数', created_at: '1' }, { course: '', created_at: '4' },
    { course: '英语', created_at: '3' }]), ['英语', '高数'], 'newest first, blanks dropped');
});

const card = (overrides = {}) => ({ card_id: 'c1', course: '操作系统', prompt: '什么是页表？', answer: '虚拟页到物理页的映射',
  stage: 0, due_on: '2026-11-18', due_in_days: 0, reviews: 0, lapses: 0, last_reviewed_on: null, created_at: '', ...overrides });
const deck = (due = [card()], cards = due, extra = {}) => ({ today: '2026-11-18', due, cards, total: cards.length,
  due_count: due.length, reviewed_today: 0, mastered: 0, ...extra });

test('a review moves the card out of today, counts it once and keeps the list sorted by due day', () => {
  const second = card({ card_id: 'c2', prompt: 'TLB 是什么？' });
  const later = card({ card_id: 'c3', due_on: '2026-11-20', due_in_days: 2 });
  const before = deck([card(), second], [card(), second, later]);
  const after = toolkit.applyRecallReview(before, card({ stage: 1, due_on: '2026-11-20', due_in_days: 2, reviews: 1, last_reviewed_on: '2026-11-18' }));
  assert.deepEqual(after.due.map(item => item.card_id), ['c2']);
  assert.equal(after.due_count, 1);
  assert.equal(after.reviewed_today, 1);
  assert.deepEqual(after.cards.map(item => item.card_id), ['c2', 'c1', 'c3']);
  assert.equal(toolkit.recallSessionProgress(after), 0.5);
  assert.equal(toolkit.recallSessionProgress(deck([], [])), 0);
  assert.equal(before.due.length, 2, 'the input deck is not mutated');
});

test('countdown elapsed share runs from creation day to the target day', () => {
  assert.equal(toolkit.countdownElapsed('2026-11-01T02:00:00Z', '2026-11-21', 10), 0.5);
  assert.equal(toolkit.countdownElapsed('2026-11-01T02:00:00Z', '2026-11-21', 25), 0, 'clamped at 0');
  assert.equal(toolkit.countdownElapsed('', '2026-11-21', 10), 0, 'unknown creation day shows nothing');
  assert.equal(toolkit.countdownElapsed('2026-11-21T00:00:00Z', '2026-11-21', 0), 1);
});

// ---------------------------------------------------------------- page controllers

function controller(path, name, Api) {
  const source = read(path);
  const body = noImports(source.slice(0, source.indexOf('\n  @Builder')))
    .replace(/^\/\/[^\n]*\n/gm, '')
    .replace(/^export function [\s\S]*?\n}\n/gm, '')
    .replace(/^@Component\r?\n/m, '')
    .replace(/@(Prop|State)\s+|@(Watch|StorageLink)\('[^']+'\)\s*/g, '')
    .replace(`export struct ${name}`, `class ${name}`) + '\n}\n';
  const injected = { ...toolkit, shanghaiDate: agenda.shanghaiDate, shanghaiTime: agenda.shanghaiTime };
  const names = Object.keys(injected);
  const Page = new Function('CampusFlowApi', 'CampusFlowRequestError', 'themePalette', ...names,
    stripTypeScriptTypes(body) + `\nreturn ${name};`)(Api, CampusFlowRequestError, () => ({}), ...names.map(key => injected[key]));
  const page = new Page();
  page.baseUrl = 'http://fixture.invalid'; page.token = 'fixture-token'; page.active = true; page.pageActive = true;
  return page;
}

function fakeApi(handlers) {
  const calls = [];
  const Api = class { constructor(baseUrl, token) { this.token = token; } };
  for (const [method, handler] of Object.entries(handlers)) {
    Api.prototype[method] = function (...args) { calls.push([method, ...args]); return handler(...args); };
  }
  return { Api, calls };
}

test('recall page: an empty deck opens the form with a timetable course; blank prompts send nothing', async () => {
  let current = deck([], []);
  const f = fakeApi({ recallDeck: async () => current, timetable: async () => ({ entries: [] }),
    createRecallCard: async payload => card({ ...payload, card_id: 'c-new', due_on: '2026-11-19', due_in_days: 1 }) });
  const page = controller('pages/RecallPage', 'RecallPage', f.Api);
  await page.reload();
  assert.equal(page.loaded, true);
  assert.equal(page.formOpen, true, 'an empty deck leads with the form');
  page.draftPrompt = '   ';
  await page.submit();
  assert.equal(f.calls.filter(call => call[0] === 'createRecallCard').length, 0);
  assert.match(page.formError, /问题/);
  page.draftCourse = ' 操作系统 '; page.draftPrompt = ' 什么是页表？ '; page.draftAnswer = '';
  current = deck([], [card({ card_id: 'c-new', due_on: '2026-11-19', due_in_days: 1 })]);
  await page.submit(); await settle();
  assert.deepEqual(f.calls.find(call => call[0] === 'createRecallCard')[1], { course: '操作系统', prompt: '什么是页表？', answer: '' });
  assert.equal(page.formOpen, false);
  assert.match(page.message, /明天回来考你/);
  assert.equal(page.deck.total, 1);
});

test('recall page: grading needs a flip first, applies the server copy and rejects a stale reply', async () => {
  let reply = card({ stage: 1, due_on: '2026-11-20', due_in_days: 2, reviews: 1, last_reviewed_on: '2026-11-18' });
  const f = fakeApi({ recallDeck: async () => deck([card(), card({ card_id: 'c2' })]), timetable: async () => { throw new Error('offline'); },
    reviewRecallCard: async () => reply });
  const page = controller('pages/RecallPage', 'RecallPage', f.Api);
  await page.reload();
  assert.equal(page.loaded, true, 'a failed timetable read does not block the deck');
  assert.equal(page.formOpen, false);
  await page.grade('good');
  assert.equal(f.calls.filter(call => call[0] === 'reviewRecallCard').length, 0, 'no grade before the answer is shown');
  page.flip();
  assert.equal(page.flipped, true);
  await page.grade('good');
  assert.deepEqual(f.calls.at(-1), ['reviewRecallCard', 'c1', 'good']);
  assert.equal(page.flipped, false, 'the next card starts on its question');
  assert.deepEqual(page.deck.due.map(item => item.card_id), ['c2']);
  assert.equal(page.deck.reviewed_today, 1);
  reply = card({ card_id: 'c2', due_in_days: 0 });
  page.flip();
  await page.grade('easy'); await settle();
  assert.match(page.errorText, /不一致/);
});

test('recall page: delete needs a second tap on the same card', async () => {
  const f = fakeApi({ recallDeck: async () => deck(), timetable: async () => ({ entries: [] }), deleteRecallCard: async () => undefined });
  const page = controller('pages/RecallPage', 'RecallPage', f.Api);
  await page.reload();
  await page.remove(page.deck.cards[0]);
  assert.equal(f.calls.filter(call => call[0] === 'deleteRecallCard').length, 0);
  assert.equal(page.confirmDeleteId, 'c1');
  await page.remove(page.deck.cards[0]); await settle();
  assert.deepEqual(f.calls.find(call => call[0] === 'deleteRecallCard'), ['deleteRecallCard', 'c1']);
  assert.match(page.message, /已删除/);
  assert.equal(page.confirmDeleteId, '');
});

test('home recall card flips and grades in place, then shows the next due card', async () => {
  const f = fakeApi({ countdowns: async () => [], habitBoard: async () => ({ today: '2026-11-18', window_start: '', habits: [] }),
    recallDeck: async () => deck([card(), card({ card_id: 'c2' })]),
    reviewRecallCard: async () => card({ stage: 0, due_on: '2026-11-19', due_in_days: 1, lapses: 1, last_reviewed_on: '2026-11-18' }) });
  const cards = controller('components/StudyToolkitCards', 'StudyToolkitCards', f.Api);
  await cards.load();
  assert.equal(cards.dueCard().card_id, 'c1');
  await cards.review('again');
  assert.equal(f.calls.filter(call => call[0] === 'reviewRecallCard').length, 0, 'the answer must be seen first');
  cards.flipRecall();
  await cards.review('again');
  assert.deepEqual(f.calls.at(-1), ['reviewRecallCard', 'c1', 'again']);
  assert.equal(cards.dueCard().card_id, 'c2');
  assert.equal(cards.recallFlipped, false);
});

// ---------------------------------------------------------------- wiring and visual contract

test('the campus entry opens route 14 and Index renders the recall page there alone', () => {
  const campus = read('pages/CampusPage');
  assert.match(campus, /title: '回忆卡'[^\n]*onAction: \(\) => this\.onOpenRecall\(\)/);
  assert.equal(campus.split('this.onOpenRecall()').length - 1, 1);
  const index = read('pages/Index');
  assert.match(index, /onOpenRecall: \(\) => this\.selectTab\(14\)/);
  assert.match(index, /if \(this\.activeTab === 14\) \{\n\s+RecallPage\(\{[^\n]*onBack: \(\) => this\.goBack\(\) \}\)/);
  const page = read('pages/RecallPage');
  const headers = page.match(/AppPageHeader\(\{[\s\S]*?\}\)/g);
  assert.equal(headers.length, 1);
  assert.match(headers[0], /title: '回忆卡', subtitle: '[^']+'/);
  assert.doesNotMatch(page, /'#[0-9A-Fa-f]{3,8}'/);
  assert.match(page, /@StorageLink\('campusflowThemePalette'\)/);
  assert.match(page, /TransitionEffect\.rotate\(\{ y: 1/, 'the review card flips');
});

test('success notices fade on their own; errors stay; toolkit pages support pull-to-refresh', () => {
  const panel = read('components/FeedbackPanel');
  const autoHides = new Function(stripTypeScriptTypes(panel.match(/export function feedbackAutoHides[\s\S]*?\n}\n/)[0]
    .replace('export ', '')) + '\nreturn feedbackAutoHides;')();
  assert.equal(autoHides('success', 2600), true);
  assert.equal(autoHides('error', 2600), false);
  assert.equal(autoHides('success', 0), false);
  assert.match(panel, /clearTimeout\(this\.timer\)/);
  assert.match(panel, /aboutToDisappear\(\): void \{ this\.clearTimer\(\); \}/);
  for (const path of ['pages/CountdownPage', 'pages/HabitsPage', 'pages/GradesPage', 'pages/RecallPage']) {
    const source = read(path);
    assert.match(source, /Refresh\(\{ refreshing: \$\$this\.pulling \}\)/, `${path} pulls to refresh`);
    assert.match(source, /try \{ await this\.reload\(\); \} finally \{ this\.pulling = false; \}/);
    assert.match(source, /kind: 'success'[^\n]*autoHideMs: 2600,\n\s+onHidden: \(\) => \{ this\.message = ''; \}/);
    assert.doesNotMatch(source, /kind: 'error'[^\n]*autoHideMs/);
  }
});
