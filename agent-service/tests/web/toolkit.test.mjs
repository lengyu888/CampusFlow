import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const root = new URL('../../src/campusflow_agent/web/', import.meta.url);
const read = file => readFileSync(new URL(file, root), 'utf8');
const settle = async () => { for (let i = 0; i < 6; i += 1) await new Promise(resolve => setImmediate(resolve)); };

const countdowns = [
  { countdown_id: 'cd-1', title: '实验报告', target_date: '2026-11-21', category: 'deadline', note: '', pinned: false, days_left: 3, created_at: '', updated_at: '' },
  { countdown_id: 'cd-2', title: '英语四级', target_date: '2026-12-12', category: 'exam', note: '一教', pinned: false, days_left: 24, created_at: '', updated_at: '' },
  { countdown_id: 'cd-3', title: '开学', target_date: '2026-09-01', category: 'event', note: '', pinned: false, days_left: -78, created_at: '', updated_at: '' },
];
const habit = (done) => ({
  habit_id: 'hb-1', title: '背单词', hue: 2, weekly_target: 7, done_today: done, streak: done ? 3 : 2,
  best_streak: 3, week_done: done ? 3 : 2, total_done: 5, recent: done ? ['2026-11-16', '2026-11-17', '2026-11-18'] : ['2026-11-16', '2026-11-17'], created_at: '',
});
const gradeBook = {
  scale: 'five',
  courses: [
    { grade_id: 'g1', semester: '大一上', title: '高数', credit: 5, score: 90, counted: true, grade_point: 4, created_at: '' },
    { grade_id: 'g2', semester: '大一下', title: '英语', credit: 2, score: 70, counted: true, grade_point: 2, created_at: '' },
  ],
  overall: { gpa: 3.429, average: 84.29, credits: 7, courses: 2 },
  semesters: [
    { semester: '大一下', gpa: 2, average: 70, credits: 2, courses: 1 },
    { semester: '大一上', gpa: 4, average: 90, credits: 5, courses: 1 },
  ],
};

async function openApp(t, { platform } = {}) {
  const html = platform ? read('index.html').replace('<html lang="zh-CN">', `<html lang="zh-CN" data-platform="${platform}">`) : read('index.html');
  const dom = new JSDOM(html, { url: 'http://127.0.0.1:8000/', runScripts: 'outside-only', pretendToBeVisual: true });
  t.after(() => dom.window.close());
  const { window } = dom;
  const fixed = Date.parse('2026-11-18T02:00:00Z');
  window.Date = class extends window.Date {
    constructor(...args) { super(...(args.length ? args : [fixed])); }
    static now() { return fixed; }
  };
  window.confirm = () => true;
  window.HTMLElement.prototype.scrollTo = () => {};
  const calls = [];
  let checked = false;
  window.fetch = async (path, options = {}) => {
    const method = options.method ?? 'GET';
    calls.push([method, path, options.body ? JSON.parse(options.body) : undefined]);
    let body = null;
    let status = 200;
    if (path === '/health') body = { supported_models: [] };
    else if (path === '/api/v1/me') body = { user_id: 'fixture', display_name: '验收', campus: '下沙校区', semester: '大一下', onboarding_complete: true };
    else if (path === '/api/v1/me/context') body = { timetable: [], campus_map: {} };
    else if (path === '/api/v1/sessions') body = [];
    else if (path === '/api/v1/planning') body = { progress: 0, total_tasks: 0, due_today: 0, completed_tasks: 0, tasks: [], plans: [] };
    else if (path === '/api/v1/toolkit/countdowns') body = countdowns;
    else if (path === '/api/v1/toolkit/habits' ) body = { today: '2026-11-18', window_start: '2026-10-15', habits: [habit(checked)] };
    else if (path.startsWith('/api/v1/toolkit/habits/hb-1/checkins/')) { checked = JSON.parse(options.body).done; body = habit(checked); }
    else if (path.startsWith('/api/v1/toolkit/grades')) body = gradeBook;
    else { status = 404; body = { detail: 'Not Found' }; }
    return { ok: status < 400, status, json: async () => body, clone() { return this; } };
  };
  window.eval(read('app.js'));
  window.eval(read('toolkit.js'));
  await settle();
  return { window, document: window.document, calls };
}

const click = async (document, selector) => { document.querySelector(selector).click(); await settle(); };

test('Web exposes every page from one grouped navigation and each button opens exactly one page', async t => {
  const { document } = await openApp(t);
  const tabs = [...document.querySelectorAll('.app-nav [data-app-tab]')].map(button => button.dataset.appTab);
  assert.deepEqual(tabs, ['today', 'agent', 'timetable', 'plans', 'focus', 'review', 'countdown', 'habits', 'grades', 'campus', 'skills', 'more']);
  for (const tab of tabs) {
    const button = document.querySelector(`.app-nav [data-app-tab="${tab}"]`);
    assert.equal(button.classList.contains('windows-only'), false, `${tab} must not be Windows-only`);
    const surface = document.querySelector(`[data-app-surface="${tab}"]`);
    assert.ok(surface, `${tab} has a page`);
    assert.equal(surface.classList.contains('windows-only'), false);
  }
  assert.deepEqual([...document.querySelectorAll('.app-nav [data-nav-primary]')].map(button => button.dataset.appTab),
    ['today', 'agent', 'timetable', 'plans', 'more']);
  await click(document, '[data-app-tab="grades"]');
  assert.deepEqual([...document.querySelectorAll('[data-app-surface]')].filter(surface => !surface.hidden).map(surface => surface.dataset.appSurface), ['grades']);
  await click(document, '[data-app-tab="more"]');
  await click(document, '[data-more-tab="habits"]');
  assert.equal(document.querySelector('[data-app-surface="habits"]').hidden, false);
  assert.equal(document.querySelector('.app-nav [data-app-tab="habits"]').getAttribute('aria-current'), 'page');
  assert.ok(hasSharedBridge(document));
});

function hasSharedBridge(document) {
  const bridge = document.defaultView.CampusFlowApp;
  return bridge && typeof bridge.api === 'function' && bridge === document.defaultView.CampusFlowWindows;
}

test('today shows the nearest upcoming countdown and checks a habit in place', async t => {
  const { document, calls } = await openApp(t);
  const card = document.querySelector('#todayCountdownCard');
  assert.equal(card.hidden, false);
  assert.match(card.textContent, /实验报告/);
  assert.match(card.querySelector('.tk-mini-figure').textContent, /还有\s*3\s*天/);
  const chip = document.querySelector('#todayHabitsCard .tk-chip');
  assert.equal(chip.getAttribute('aria-pressed'), 'false');
  chip.click();
  await settle();
  assert.deepEqual(calls.find(([method]) => method === 'PUT'), ['PUT', '/api/v1/toolkit/habits/hb-1/checkins/2026-11-18', { done: true }]);
  assert.equal(document.querySelector('#todayHabitsCard .tk-chip').getAttribute('aria-pressed'), 'true');
  assert.match(document.querySelector('#todayHabitsCard').textContent, /1\/1/);
});

test('countdown page leads with the next date, lists past items last and keeps the form behind one action', async t => {
  const { document, calls } = await openApp(t);
  await click(document, '[data-app-tab="countdown"]');
  const page = document.querySelector('#countdownRoot');
  assert.match(page.querySelector('.tk-cd-hero').textContent, /实验报告/);
  assert.equal(page.querySelector('.tk-cd-hero .tk-hero-figure b').textContent, '3');
  assert.deepEqual([...page.querySelectorAll('.tk-cd-row strong')].map(node => node.textContent), ['实验报告', '英语四级', '开学']);
  assert.ok(page.querySelector('.tk-cd-row:last-child').classList.contains('is-past'));
  assert.equal(page.querySelector('.tk-form'), null);
  page.querySelector('.tk-head .tk-button').click();
  await settle();
  const form = page.querySelector('.tk-form');
  form.elements.title.value = '期末考试';
  form.elements.target_date.value = '2027-01-10';
  form.requestSubmit();
  await settle();
  const post = calls.find(([method, path]) => method === 'POST' && path === '/api/v1/toolkit/countdowns');
  assert.deepEqual(post[2], { title: '期末考试', target_date: '2027-01-10', category: 'exam', note: '', pinned: false });
});

test('habit page marks today, offers backfill cells and never renders future days as buttons', async t => {
  const { document } = await openApp(t);
  await click(document, '[data-app-tab="habits"]');
  const grid = document.querySelector('#habitsRoot .tk-grid');
  const buttons = grid.querySelectorAll('button.tk-cell');
  assert.equal(grid.querySelector('.is-today').getAttribute('aria-pressed'), 'false');
  // 2026-11-18 is a Wednesday: four full weeks plus Monday–Wednesday are clickable.
  assert.equal(buttons.length, 31);
  assert.equal(grid.querySelectorAll('.tk-cell.is-future').length, 4);
  assert.equal(grid.querySelectorAll('.tk-cell.is-done').length, 2);
});

test('grades page shows weighted GPA, filters by semester and estimates the needed average', async t => {
  const { document } = await openApp(t);
  await click(document, '[data-app-tab="grades"]');
  const page = document.querySelector('#gradesRoot');
  assert.equal(page.querySelector('.tk-gpa-hero .tk-hero-figure b').textContent, '3.43');
  assert.equal(page.querySelectorAll('tbody tr').length, 2);
  [...page.querySelectorAll('.tk-segments button')].find(button => button.textContent === '大一上').click();
  await settle();
  assert.equal(page.querySelectorAll('tbody tr').length, 1);
  assert.equal(page.querySelector('.tk-gpa-hero .tk-hero-figure b').textContent, '4.00');
  const target = page.querySelector('.tk-target');
  target.elements.target.value = '3.8';
  target.elements.credits.value = '7';
  target.dispatchEvent(new document.defaultView.Event('input', { bubbles: true }));
  // (3.8 × 14 − 3.429 × 7) / 7 = 4.171
  assert.match(page.querySelector('.tk-target-result').textContent, /4\.17/);
});
