import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { test } from 'node:test';

// Offline checks for the study toolkit (countdowns, habits, grades): the request layer, the
// pure presentation helpers and the real page controllers with a fake API. No ArkUI rendering.
const read = path => readFileSync(new URL(`../entry/src/main/ets/${path}.ets`, import.meta.url), 'utf8');
const noImports = source => source.replace(/^import [^\n]+;\r?\n/gm, '');
const load = async path => import(`data:text/javascript;base64,${Buffer.from(stripTypeScriptTypes(noImports(read(path)))).toString('base64')}`);
const toolkit = await load('utils/StudyToolkit');
const feedback = await load('utils/AgentFeedback');
const { CampusFlowRequestError } = feedback;

const settle = async () => { for (let index = 0; index < 8; index++) await new Promise(resolve => setImmediate(resolve)); };
function deferred() { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b; }); return { promise, resolve, reject }; }

// ---------------------------------------------------------------- request layer

const apiSource = read('services/CampusFlowApi')
  .replace(/^import http from '@ohos.net.http';\r?\n/m, '')
  .replace(/^import \{[\s\S]*?\} from '\.\.\/model\/ApiModels';\r?\n/m, '')
  .replace(/^import \{[^\n]+\} from '\.\.\/utils\/AgentFeedback';\r?\n/m, '')
  .replace('export class CampusFlowApi', 'class CampusFlowApi');
const createApi = new Function('http', 'CampusFlowRequestError', 'localRequestFailure', 'requestFailure',
  stripTypeScriptTypes(apiSource) + '\nreturn CampusFlowApi;');
function httpFixture(response = { responseCode: 200, result: '{}' }) {
  const calls = []; let destroyed = 0;
  const http = { RequestMethod: { GET: 'GET', POST: 'POST', PUT: 'PUT', DELETE: 'DELETE' }, HttpDataType: { STRING: 'STRING' },
    createHttp: () => ({ async request(url, options) { calls.push({ url, options }); return response; }, destroy() { destroyed++; } }) };
  const Api = createApi(http, CampusFlowRequestError, feedback.localRequestFailure, feedback.requestFailure);
  return { api: new Api('https://fixture.invalid/', 'test-token'), calls, closed: () => destroyed };
}

test('toolkit requests use authenticated routes, exact bodies, escaped IDs and the chosen GPA scale', async () => {
  const f = httpFixture();
  const countdown = { title: '英语四级', target_date: '2026-12-12', category: 'exam', note: '', pinned: false };
  const grade = { semester: '大一上', title: '高数', credit: 5, score: 90, counted: true };
  await f.api.countdowns(); await f.api.createCountdown(countdown); await f.api.updateCountdown('cd/1', countdown);
  await f.api.pinCountdown('cd/1', true); await f.api.deleteCountdown('cd/1');
  await f.api.habitBoard(); await f.api.createHabit({ title: '背单词', hue: 2, weekly_target: 5 });
  await f.api.setHabitCheckin('hb 1', '2026-11-18', true); await f.api.deleteHabit('hb 1');
  await f.api.gradeBook('pku4'); await f.api.createGrade(grade, 'standard4'); await f.api.updateGrade('g?1', grade, 'five');
  await f.api.deleteGrade('g?1');
  assert.deepEqual(f.calls.map(call => [call.options.method, call.url.replace('https://fixture.invalid', '')]), [
    ['GET', '/api/v1/toolkit/countdowns'], ['POST', '/api/v1/toolkit/countdowns'], ['PATCH', '/api/v1/toolkit/countdowns/cd%2F1'],
    ['PATCH', '/api/v1/toolkit/countdowns/cd%2F1'], ['DELETE', '/api/v1/toolkit/countdowns/cd%2F1'],
    ['GET', '/api/v1/toolkit/habits'], ['POST', '/api/v1/toolkit/habits'], ['PUT', '/api/v1/toolkit/habits/hb%201/checkins/2026-11-18'],
    ['DELETE', '/api/v1/toolkit/habits/hb%201'],
    ['GET', '/api/v1/toolkit/grades?scale=pku4'], ['POST', '/api/v1/toolkit/grades?scale=standard4'],
    ['PATCH', '/api/v1/toolkit/grades/g%3F1?scale=five'], ['DELETE', '/api/v1/toolkit/grades/g%3F1']]);
  assert.deepEqual(JSON.parse(f.calls[1].options.extraData), countdown);
  assert.deepEqual(JSON.parse(f.calls[3].options.extraData), { pinned: true });
  assert.deepEqual(JSON.parse(f.calls[7].options.extraData), { done: true });
  assert.deepEqual(JSON.parse(f.calls[10].options.extraData), grade);
  // HarmonyOS may drop an empty DELETE body, so deletes always send '{}'.
  for (const index of [4, 8, 12]) assert.equal(f.calls[index].options.extraData, '{}');
  assert.ok(f.calls.every(call => call.options.header.Authorization === 'Bearer test-token'));
  assert.equal(f.closed(), f.calls.length);
});

test('toolkit errors keep their typed code and never show the raw server body', async () => {
  for (const [code, pattern] of [['COUNTDOWN_LIMIT', /100/], ['HABIT_LIMIT', /30/], ['GRADE_LIMIT', /300/],
    ['CHECKIN_FUTURE', /未来/], ['CHECKIN_TOO_OLD', /35/]]) {
    const f = httpFixture({ responseCode: code.startsWith('CHECKIN') ? 422 : 409, result: JSON.stringify({ code, detail: 'private-token-url' }) });
    await assert.rejects(f.api.countdowns(), error => error.code === code && pattern.test(error.message) && !error.message.includes('private'));
  }
  const f = httpFixture({ responseCode: 500, result: 'raw internal stack' });
  await assert.rejects(f.api.gradeBook(), error => error.code === 'HTTP_ERROR' && !error.message.includes('raw'));
});

// ---------------------------------------------------------------- pure helpers

test('habit calendar is five Monday-first weeks; future days and days before the window are not editable', () => {
  const board = { today: '2026-11-18', window_start: '2026-10-15', habits: [] };
  const habit = { habit_id: 'hb', recent: ['2026-11-16', '2026-11-17'], weekly_target: 7, week_done: 2 };
  const weeks = toolkit.habitWeeks(board, habit);
  assert.equal(weeks.length, 5);
  assert.ok(weeks.every(week => week.length === 7));
  assert.equal(weeks[0][0].day, '2026-10-19', 'grid starts on a Monday four weeks before this week');
  const cells = weeks.flat();
  assert.equal(cells.filter(cell => cell.editable).length, 31);
  assert.equal(cells.filter(cell => cell.future).length, 4);
  assert.equal(cells.filter(cell => cell.done).length, 2);
  assert.equal(cells.find(cell => cell.today).day, '2026-11-18');
  const narrow = toolkit.habitWeeks({ ...board, window_start: '2026-11-01' }, habit).flat();
  assert.equal(narrow.find(cell => cell.day === '2026-10-31').editable, false);
  assert.equal(narrow.find(cell => cell.day === '2026-11-01').editable, true);
});

test('countdown helpers pick the nearest upcoming date and validate real calendar days', () => {
  const items = [
    { countdown_id: 'pin', days_left: 40, pinned: true }, { countdown_id: 'soon', days_left: 3, pinned: false },
    { countdown_id: 'past', days_left: -5, pinned: false }];
  assert.equal(toolkit.nearestCountdown(items).countdown_id, 'soon');
  assert.equal(toolkit.heroCountdown(items).countdown_id, 'pin', 'the page hero follows server order (pinned first)');
  assert.equal(toolkit.nearestCountdown([items[2]]), null);
  assert.equal(toolkit.countdownPhrase(3), '还有 3 天');
  assert.equal(toolkit.countdownPhrase(0), '就是今天');
  assert.equal(toolkit.countdownPhrase(-78), '已过 78 天');
  assert.equal(toolkit.countdownFigure(-78), '78');
  assert.equal(toolkit.countdownDraftError('考试', '2026-02-30', ''), '请填写有效日期，例如 2027-01-10。');
  assert.equal(toolkit.countdownDraftError('  ', '2026-12-01', ''), '请填写名称。');
  assert.equal(toolkit.countdownDraftError('考试', '2026-12-01', ''), '');
  assert.equal(toolkit.weekdayLabel('2026-11-18'), '周三');
});

test('grade helpers filter by semester and estimate the average needed for a target GPA', () => {
  const book = { scale: 'five', courses: [
    { grade_id: 'g1', semester: '大一上', title: '高数', credit: 5, score: 90, counted: true, grade_point: 4 },
    { grade_id: 'g2', semester: '大一下', title: '英语', credit: 2, score: 70, counted: true, grade_point: 2 }],
  overall: { gpa: 3.429, average: 84.29, credits: 7, courses: 2 },
  semesters: [{ semester: '大一下', gpa: 2, average: 70, credits: 2, courses: 1 }, { semester: '大一上', gpa: 4, average: 90, credits: 5, courses: 1 }] };
  assert.deepEqual(toolkit.gradeSemesters(book), ['大一下', '大一上']);
  assert.equal(toolkit.gradeCoursesFor(book, '大一上').length, 1);
  assert.equal(toolkit.gpaText(toolkit.gradeTotalsFor(book, '').gpa), '3.43');
  assert.equal(toolkit.gpaText(toolkit.gradeTotalsFor(book, '大一上').gpa), '4.00');
  assert.equal(toolkit.gpaText(null), '—');
  // (3.8 × 14 − 3.429 × 7) / 7 = 4.171
  const estimate = toolkit.targetEstimate(book.overall, 'five', '3.8', '7');
  assert.equal(estimate.needed.toFixed(2), '4.17');
  assert.match(estimate.message, /4\.17/);
  assert.match(toolkit.targetEstimate(book.overall, 'standard4', '3.9', '1').message, /难以达到/);
  // (2 × 8 − 3.429 × 7) / 1 < 0: the target is already secured.
  assert.match(toolkit.targetEstimate(book.overall, 'five', '2', '1').message, /保持现有成绩/);
  assert.match(toolkit.targetEstimate(book.overall, 'five', '3', '10').message, /2\.70/);
  assert.match(toolkit.targetEstimate(book.overall, 'five', '6', '10').message, /0 到 5/);
  assert.equal(toolkit.gradeDraftError('大一上', '高数', '0', '90'), '学分需大于 0 且不超过 30。');
  assert.match(toolkit.gradeDraftError('大一上', '高数', '4', '101'), /0 到 100/);
  assert.equal(toolkit.gradeDraftError('大一上', '高数', '4.5', '88'), '');
});

// ---------------------------------------------------------------- page controllers

function controller(path, name, Api) {
  const source = read(path);
  const body = noImports(source.slice(0, source.indexOf('\n  @Builder')))
    .replace(/^@Component\r?\n/m, '')
    .replace(/@(Prop|State)\s+|@(Watch|StorageLink)\('[^']+'\)\s*/g, '')
    .replace(`export struct ${name}`, `class ${name}`) + '\n}\n';
  const names = Object.keys(toolkit);
  const Page = new Function('CampusFlowApi', 'CampusFlowRequestError', 'themePalette', ...names,
    stripTypeScriptTypes(body) + `\nreturn ${name};`)(Api, CampusFlowRequestError, () => ({}), ...names.map(key => toolkit[key]));
  const page = new Page();
  page.baseUrl = 'http://fixture.invalid'; page.token = 'fixture-token'; page.active = true; page.pageActive = true;
  return page;
}

function fakeApi(handlers) {
  const calls = [];
  const Api = class {
    constructor(baseUrl, token) { this.token = token; }
  };
  for (const [method, handler] of Object.entries(handlers)) {
    Api.prototype[method] = function (...args) { calls.push([method, ...args]); return handler(...args); };
  }
  return { Api, calls };
}

const countdown = (overrides = {}) => ({ countdown_id: 'cd-1', title: '英语四级', target_date: '2026-12-12', category: 'exam',
  note: '', pinned: false, days_left: 24, created_at: '', updated_at: 'u1', ...overrides });

test('countdown page: an empty list opens the form; invalid drafts send nothing; a save re-reads server order', async () => {
  let list = [];
  const f = fakeApi({ countdowns: async () => list,
    createCountdown: async payload => countdown({ ...payload, countdown_id: 'cd-new', days_left: 53 }) });
  const page = controller('pages/CountdownPage', 'CountdownPage', f.Api);
  await page.reload();
  assert.equal(page.loaded, true);
  assert.equal(page.formOpen, true, 'empty state leads with the form instead of an extra button');
  page.draftTitle = '期末考试'; page.draftDate = '2027-02-30';
  await page.submit();
  assert.equal(f.calls.filter(call => call[0] === 'createCountdown').length, 0);
  assert.match(page.formError, /有效日期/);
  page.draftDate = '2027-01-10'; page.draftCategory = 'exam';
  list = [countdown({ countdown_id: 'cd-new', title: '期末考试', target_date: '2027-01-10', days_left: 53 })];
  await page.submit(); await settle();
  assert.deepEqual(f.calls.find(call => call[0] === 'createCountdown')[1],
    { title: '期末考试', target_date: '2027-01-10', category: 'exam', note: '', pinned: false });
  assert.equal(page.formOpen, false);
  assert.match(page.message, /还有 53 天/);
  assert.deepEqual(page.items.map(item => item.countdown_id), ['cd-new']);
  assert.deepEqual(f.calls.map(call => call[0]), ['countdowns', 'createCountdown', 'countdowns']);
});

test('countdown page: delete needs a second tap on the same row and writes never overlap', async () => {
  const pending = deferred();
  const f = fakeApi({ countdowns: async () => [countdown()], deleteCountdown: () => pending.promise,
    pinCountdown: async () => countdown({ pinned: true }) });
  const page = controller('pages/CountdownPage', 'CountdownPage', f.Api);
  await page.reload();
  await page.remove(page.items[0]);
  assert.equal(f.calls.filter(call => call[0] === 'deleteCountdown').length, 0);
  assert.equal(page.confirmDeleteId, 'cd-1');
  const removing = page.remove(page.items[0]);
  await page.togglePin(page.items[0]);
  assert.equal(f.calls.filter(call => call[0] === 'pinCountdown').length, 0, 'a second write waits for the first');
  pending.resolve(); await removing; await settle();
  assert.match(page.message, /已删除/);
  assert.equal(page.busy, false);
});

const habit = (overrides = {}) => ({ habit_id: 'hb-1', title: '背单词', hue: 2, weekly_target: 7, done_today: false, streak: 2,
  best_streak: 3, week_done: 2, total_done: 5, recent: ['2026-11-16', '2026-11-17'], created_at: '', ...overrides });
const board = (habits = [habit()]) => ({ today: '2026-11-18', window_start: '2026-10-15', habits });

test('habits page: check-in applies the server copy, rejects a mismatched reply and never sends future days', async () => {
  let reply = habit({ done_today: true, streak: 3, week_done: 3, total_done: 6, recent: ['2026-11-16', '2026-11-17', '2026-11-18'] });
  const f = fakeApi({ habitBoard: async () => board(), setHabitCheckin: async () => reply });
  const page = controller('pages/HabitsPage', 'HabitsPage', f.Api);
  await page.reload();
  assert.equal(page.formOpen, false);
  await page.checkToday(page.board.habits[0]);
  assert.deepEqual(f.calls.at(-1), ['setHabitCheckin', 'hb-1', '2026-11-18', true]);
  assert.equal(page.board.habits[0].streak, 3);
  assert.equal(page.board.habits[0].done_today, true);
  const cells = toolkit.habitWeeks(page.board, page.board.habits[0]).flat();
  const before = f.calls.length;
  await page.toggleCell(page.board.habits[0], cells.find(cell => cell.future));
  assert.equal(f.calls.length, before, 'future cells are inert');
  reply = habit({ recent: [] });
  await page.toggleCell(page.board.habits[0], cells.find(cell => cell.day === '2026-11-10'));
  assert.deepEqual(f.calls.at(-1), ['setHabitCheckin', 'hb-1', '2026-11-10', true]);
  assert.match(page.errorText, /不一致/);
  assert.equal(page.board.habits[0].streak, 3, 'a mismatched reply does not overwrite the board');
});

test('habits page: an empty board opens the form and validates the weekly target before posting', async () => {
  let habits = [];
  const f = fakeApi({ habitBoard: async () => board(habits), createHabit: async payload => habit({ ...payload, habit_id: 'hb-2' }) });
  const page = controller('pages/HabitsPage', 'HabitsPage', f.Api);
  await page.reload();
  assert.equal(page.formOpen, true);
  page.draftTitle = '   ';
  await page.submit();
  assert.equal(f.calls.filter(call => call[0] === 'createHabit').length, 0);
  page.draftTitle = '晨跑'; page.draftTarget = 4; page.draftHue = 3;
  habits = [habit({ habit_id: 'hb-2', title: '晨跑', weekly_target: 4, hue: 3 })];
  await page.submit(); await settle();
  assert.deepEqual(f.calls.find(call => call[0] === 'createHabit')[1], { title: '晨跑', hue: 3, weekly_target: 4 });
  assert.equal(page.formOpen, false);
  assert.equal(page.board.habits.length, 1);
});

const gradeBook = (scale = 'five', courses = [{ grade_id: 'g1', semester: '大一上', title: '高数', credit: 5, score: 90, counted: true, grade_point: 4, created_at: '' }]) => ({
  scale, courses, overall: { gpa: courses.length ? 4 : null, average: courses.length ? 90 : null, credits: courses.length ? 5 : 0, courses: courses.length },
  semesters: courses.length ? [{ semester: '大一上', gpa: 4, average: 90, credits: 5, courses: 1 }] : [] });

test('grades page: switching scale re-reads with that scale; consecutive entry keeps the form and semester', async () => {
  const f = fakeApi({ gradeBook: async scale => gradeBook(scale),
    createGrade: async (payload, scale) => ({ ...payload, grade_id: 'g2', grade_point: 3.5, created_at: '', scale }) });
  const page = controller('pages/GradesPage', 'GradesPage', f.Api);
  await page.reload();
  assert.equal(page.formOpen, false);
  page.selectScale('pku4'); await settle();
  assert.deepEqual(f.calls.filter(call => call[0] === 'gradeBook').map(call => call[1]), ['five', 'pku4']);
  assert.equal(page.book.scale, 'pku4');
  page.selectSemester('大一上');
  page.toggleForm();
  assert.equal(page.draftSemester, '大一上');
  page.draftTitle = '线代'; page.draftCredit = '3'; page.draftScore = '85';
  await page.submit(); await settle();
  assert.deepEqual(f.calls.find(call => call[0] === 'createGrade').slice(1),
    [{ semester: '大一上', title: '线代', credit: 3, score: 85, counted: true }, 'pku4']);
  assert.equal(page.formOpen, true, 'the form stays open for the next course');
  assert.equal(page.draftSemester, '大一上');
  assert.equal(page.draftTitle, '');
  assert.match(page.message, /线代/);
  page.draftTitle = '物理'; page.draftCredit = '3'; page.draftScore = 'A';
  await page.submit();
  assert.equal(f.calls.filter(call => call[0] === 'createGrade').length, 1, 'a non-numeric score is not sent');
});

test('home cards show the nearest countdown and check a habit in place without navigation', async () => {
  const f = fakeApi({ countdowns: async () => [countdown({ countdown_id: 'far', days_left: 40, pinned: true }), countdown({ countdown_id: 'near', days_left: 3 })],
    habitBoard: async () => board(), setHabitCheckin: async () => habit({ done_today: true, streak: 3 }),
    recallDeck: async () => ({ today: '2026-11-18', due: [], cards: [], total: 0, due_count: 0, reviewed_today: 0, mastered: 0 }) });
  const cards = controller('components/StudyToolkitCards', 'StudyToolkitCards', f.Api);
  await cards.load();
  assert.equal(cards.countdown.countdown_id, 'near');
  await cards.toggle(cards.board.habits[0]);
  assert.deepEqual(f.calls.at(-1), ['setHabitCheckin', 'hb-1', '2026-11-18', true]);
  assert.equal(cards.board.habits[0].done_today, true);
  assert.equal(toolkit.habitsTodayLabel(cards.board.habits), '1/1');
  const source = read('components/StudyToolkitCards');
  assert.doesNotMatch(source, /on(Open|Navigate)[A-Z]\w*\s*:/, 'the home cards add no cross-page buttons');
});

// ---------------------------------------------------------------- wiring and visual contract

test('each campus entry opens exactly one toolkit route and Index renders each page on its own route', () => {
  const campus = read('pages/CampusPage');
  for (const [title, callback] of [['倒数日', 'onOpenCountdowns'], ['习惯打卡', 'onOpenHabits'], ['成绩与 GPA', 'onOpenGrades']]) {
    assert.match(campus, new RegExp(`title: '${title}'[^\\n]*\\n?[^\\n]*onAction: \\(\\) => this\\.${callback}\\(\\)`));
    assert.equal(campus.split(`this.${callback}()`).length - 1, 1, `${callback} has a single entry`);
  }
  const index = read('pages/Index');
  assert.match(index, /onOpenCountdowns: \(\) => this\.selectTab\(11\), onOpenHabits: \(\) => this\.selectTab\(12\), onOpenGrades: \(\) => this\.selectTab\(13\)/);
  for (const [route, page] of [[11, 'CountdownPage'], [12, 'HabitsPage'], [13, 'GradesPage']]) {
    assert.match(index, new RegExp(`if \\(this\\.activeTab === ${route}\\) \\{\\n\\s+${page}\\(\\{[^\\n]*onBack: \\(\\) => this\\.goBack\\(\\) \\}\\)`));
  }
  assert.match(read('pages/HomePage'), /StudyToolkitCards\(\{ baseUrl: this\.baseUrl, token: this\.token, refreshKey: this\.refreshKey, active: this\.active \}\)/);
});

test('toolkit pages have a title, one-line description and one header action, and use only palette colors', () => {
  for (const [path, title] of [['pages/CountdownPage', '倒数日'], ['pages/HabitsPage', '习惯'], ['pages/GradesPage', '成绩']]) {
    const source = read(path);
    const headers = source.match(/AppPageHeader\(\{[\s\S]*?\}\)/g);
    assert.equal(headers.length, 1, `${path} has one header`);
    assert.match(headers[0], new RegExp(`title: '${title}', subtitle: '[^']+'`));
    assert.match(headers[0], /actionLabel: this\.formOpen \? '收起' : '(新建|录入)'/);
    assert.match(source, /FontWeight\.Lighter/, `${path} shows its key number as a light numeral`);
  }
  for (const path of ['pages/CountdownPage', 'pages/HabitsPage', 'pages/GradesPage', 'components/StudyToolkitCards']) {
    const source = read(path);
    assert.doesNotMatch(source, /'#[0-9A-Fa-f]{3,8}'/, `${path} must not hard-code colors`);
    assert.match(source, /@StorageLink\('campusflowThemePalette'\)/);
  }
});
