import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const root = new URL('../../src/campusflow_agent/web/', import.meta.url);
const read = file => readFileSync(new URL(file, root), 'utf8');
const repo = new URL('../../../', import.meta.url);
const readRepo = file => readFileSync(new URL(file, repo), 'utf8');
const KEY = 'campusflow.themeId';
const ORDER = [['ios-blue', '清透蓝'], ['paper-green', '纸页绿'], ['night-ink', '夜幕黑']];

function environment({ saved, legacy, dark, matchMedia = true, platform } = {}) {
  const dom = new JSDOM(read('index.html'), { url: 'http://127.0.0.1:8000/', runScripts: 'outside-only' });
  const { window } = dom;
  if (platform) window.document.documentElement.dataset.platform = platform;
  if (saved !== undefined) window.localStorage.setItem(KEY, saved);
  if (legacy !== undefined) window.localStorage.setItem('campusflow.theme', legacy);
  const listeners = [];
  const media = { matches: Boolean(dark), addEventListener: (type, fn) => listeners.push(fn) };
  if (matchMedia) window.matchMedia = query => { assert.equal(query, '(prefers-color-scheme: dark)'); return media; };
  window.eval(read('theme.js'));
  window.document.dispatchEvent(new window.Event('DOMContentLoaded'));
  const setSystemDark = value => { media.matches = value; listeners.forEach(fn => fn({ matches: value })); };
  return Object.assign(dom, { setSystemDark });
}
const themeOf = dom => dom.window.document.documentElement.dataset.theme;
const pressed = dom => [...dom.window.document.querySelectorAll('[data-theme-choice]')]
  .filter(button => button.getAttribute('aria-pressed') === 'true').map(button => button.dataset.themeChoice);

test('the profile page has exactly one theme entry: a three-way segmented control in the phone order', () => {
  const dom = environment(); const { document } = dom.window;
  const settings = document.getElementById('settingsView') || document.querySelector('.settings-view');
  const groups = document.querySelectorAll('.theme-segments');
  assert.equal(groups.length, 1);
  assert.ok(settings.contains(groups[0]), 'theme control lives on the 我的 / 偏好 page');
  assert.equal(groups[0].getAttribute('role'), 'group');
  const buttons = [...document.querySelectorAll('[data-theme-choice]')];
  assert.deepEqual(buttons.map(button => [button.dataset.themeChoice, button.textContent.trim()]), ORDER);
  assert.ok(buttons.every(button => groups[0].contains(button) && button.type === 'button'));
  assert.equal(document.getElementById('sidebarThemeToggle'), null, 'no second, ambiguous light/dark toggle');
  dom.window.close();
});

test('first visit follows the system appearance: dark uses night-ink, light or unknown uses ios-blue', () => {
  for (const [options, wanted] of [[{ dark: true }, 'night-ink'], [{ dark: false }, 'ios-blue'], [{ matchMedia: false }, 'ios-blue']]) {
    const dom = environment(options);
    assert.equal(themeOf(dom), wanted);
    assert.deepEqual(pressed(dom), [wanted]);
    assert.match(dom.window.document.getElementById('themeStatus').textContent, /跟随系统/);
    assert.equal(dom.window.localStorage.getItem(KEY), null, 'following the system writes nothing');
    dom.window.close();
  }
});

test('system appearance changes are followed until the person picks a theme, then ignored', () => {
  const dom = environment({ dark: false });
  dom.setSystemDark(true); assert.equal(themeOf(dom), 'night-ink');
  dom.setSystemDark(false); assert.equal(themeOf(dom), 'ios-blue');
  dom.window.document.querySelector('[data-theme-choice="paper-green"]').click();
  dom.setSystemDark(true);
  assert.equal(themeOf(dom), 'paper-green');
  assert.match(dom.window.document.getElementById('themeStatus').textContent, /纸页绿.*已保存/);
  dom.window.close();
});

test('a saved choice is restored; unknown values fall back to the system; old Web values migrate', () => {
  const cases = [
    [{ saved: 'paper-green', dark: true }, 'paper-green'],
    [{ saved: 'night-ink' }, 'night-ink'],
    [{ saved: 'ios-blue', dark: true }, 'ios-blue'],
    [{ saved: 'unknown', dark: true }, 'night-ink'],
    [{ legacy: 'ios-blue' }, 'night-ink'], // the old graphite dark look
    [{ legacy: 'paper-green', dark: true }, 'paper-green'],
    [{ legacy: 'unknown', dark: false }, 'ios-blue']
  ];
  for (const [options, wanted] of cases) {
    const dom = environment(options);
    assert.equal(themeOf(dom), wanted, JSON.stringify(options));
    assert.deepEqual(pressed(dom), [wanted]);
    if (options.legacy === 'ios-blue') assert.equal(dom.window.localStorage.getItem(KEY), 'night-ink');
    dom.window.close();
  }
});

test('segments switch immediately, persist, and never replace forms, drafts or navigation', () => {
  const dom = environment({ dark: false }); const { document } = dom.window;
  const form = document.getElementById('settingsForm'), input = document.getElementById('settingsDisplayName');
  const prompt = document.getElementById('messageInput'), app = document.getElementById('appView');
  input.value = '未保存昵称'; prompt.value = '未发送的规划'; app.dataset.currentRoute = 'planning';
  dom.window.fixtureAccount = { user_id: 'synthetic-account' }; const account = dom.window.fixtureAccount;
  for (const [id, name] of [ORDER[2], ORDER[1], ORDER[0]]) {
    document.querySelector(`[data-theme-choice="${id}"]`).click();
    assert.equal(themeOf(dom), id);
    assert.deepEqual(pressed(dom), [id]);
    assert.equal(dom.window.localStorage.getItem(KEY), id);
    assert.match(document.getElementById('themeStatus').textContent, new RegExp(`${name}.*已保存在此设备`));
  }
  assert.equal(document.getElementById('settingsForm'), form); assert.equal(document.getElementById('settingsDisplayName'), input);
  assert.equal(input.value, '未保存昵称'); assert.equal(prompt.value, '未发送的规划');
  assert.equal(app.dataset.currentRoute, 'planning'); assert.equal(dom.window.fixtureAccount, account);
  document.querySelector('[data-theme-choice="night-ink"]').click();
  const restarted = environment({ saved: dom.window.localStorage.getItem(KEY), dark: false });
  assert.equal(themeOf(restarted), 'night-ink');
  dom.window.close(); restarted.window.close();
});

test('Windows restores and switches the same three themes as the Web', () => {
  const dom = environment({ platform: 'windows', saved: 'night-ink' }); const { document } = dom.window;
  assert.equal(themeOf(dom), 'night-ink');
  document.querySelector('[data-theme-choice="paper-green"]').click();
  assert.equal(themeOf(dom), 'paper-green');
  assert.equal(dom.window.localStorage.getItem(KEY), 'paper-green');
  // The Windows client serves a fixed copy of the web folder; every asset the page loads must be in it.
  const server = readRepo('desktop-client/server.cjs');
  const packaged = new Set(server.slice(server.indexOf('['), server.indexOf(']') + 1).match(/'[^']+'/g).map(name => name.slice(1, -1)));
  const referenced = [...read('index.html').matchAll(/\/static\/([\w./-]+?)(?:\?v=\d+)?"/g)].map(match => match[1]);
  assert.ok(referenced.includes('theme.js') && referenced.includes('studio.css'));
  for (const file of referenced) assert.ok(packaged.has(file), `${file} missing from desktop-client/server.cjs`);
  dom.window.close();
});

test('blocked localStorage leaves a working theme and explicit nonpersistent feedback', () => {
  const dom = environment();
  Object.defineProperty(dom.window.Storage.prototype, 'setItem', { value() { throw new Error('blocked'); } });
  assert.equal(dom.window.CampusFlowTheme.select('night-ink'), true);
  assert.equal(themeOf(dom), 'night-ink');
  assert.match(dom.window.document.getElementById('themeStatus').textContent, /暂不允许保存/);
  assert.equal(dom.window.CampusFlowTheme.select('invalid'), false);
  assert.equal(themeOf(dom), 'night-ink');
  dom.window.close();
});

test('cross-tab preference updates the same DOM and reduction of motion remains explicit', () => {
  const dom = environment({ dark: true }); const input = dom.window.document.getElementById('settingsSchool'); input.value = '草稿学校';
  dom.window.dispatchEvent(new dom.window.StorageEvent('storage', { key: KEY, newValue: 'paper-green' }));
  assert.equal(themeOf(dom), 'paper-green'); assert.equal(input.value, '草稿学校');
  dom.window.dispatchEvent(new dom.window.StorageEvent('storage', { key: KEY, newValue: null }));
  assert.equal(themeOf(dom), 'night-ink', 'a cleared preference returns to the system appearance');
  assert.match(read('themes.css'), /@media\s*\(prefers-reduced-motion:\s*reduce\)/);
  assert.match(read('themes.css'), /scroll-behavior:\s*auto\s*!important/);
  dom.window.close();
});

test('studio.css palettes use the same colours as the ArkUI-X ThemePalette', () => {
  const palette = readRepo('arkui-x-client/entry/src/main/ets/theme/ThemePalette.ets');
  const appTheme = readRepo('arkui-x-client/entry/src/main/ets/theme/AppTheme.ets');
  const css = read('studio.css');
  const night = palette.slice(palette.indexOf("id: 'night-ink'"), palette.indexOf('const blue'));
  const mobile = (id, token) => {
    if (id === 'night-ink') return night.match(new RegExp(`\\b${token}: '(#[0-9A-F]{6})'`))[1];
    const match = palette.match(new RegExp(`\\b${token}: blue \\? '(#[0-9A-F]{6})' : (?:AppTheme\\.(\\w+)|'(#[0-9A-F]{6})')`));
    if (id === 'ios-blue') return match[1];
    return match[3] || appTheme.match(new RegExp(`static readonly ${match[2]}: string = '(#[0-9A-F]{6})'`))[1];
  };
  const web = (id, variable) => {
    const start = css.indexOf(`[data-theme="${id}"] {`), block = css.slice(start, css.indexOf('}', start));
    return block.match(new RegExp(`${variable}:\\s*(#[0-9a-f]{6});`))[1].toUpperCase();
  };
  const pairs = {
    canvas: '--cf-bg', surface: '--cf-surface', ink: '--cf-ink', secondary: '--cf-muted',
    accent: '--cf-accent', accentSoft: '--cf-accent-soft', success: '--cf-success',
    warning: '--cf-warning', danger: '--cf-danger', skeleton: '--cf-skeleton'
  };
  for (const [id] of ORDER) {
    for (const [token, variable] of Object.entries(pairs)) assert.equal(web(id, variable), mobile(id, token), `${id} ${token}`);
  }
  assert.match(css, /:root\[data-theme="night-ink"\] \{\s*color-scheme: dark;/);
});

test('registration makes the model key optional and omits blank values from the real submit path', async () => {
  const dom = environment(); const form = dom.window.document.getElementById('registerForm');
  assert.equal(form.elements.api_key.required, false);
  const app = read('app.js'), start = app.indexOf('async function submitAuth('), end = app.indexOf('async function logout(');
  dom.window.eval(`const state = {}; function setButtonBusy() {} function showApp() {} function showOnboarding() {}
    function showToast(message) { throw Error(message); }
    async function api(endpoint, options) { window.fixtureRequest = { endpoint, body: JSON.parse(options.body) }; return { user: { onboarding_complete: true } }; }
    ${app.slice(start, end)}`);
  form.elements.email.value = 'synthetic@example.invalid'; form.elements.password.value = 'synthetic-password';
  for (const value of ['', '   ']) {
    form.elements.api_key.value = value; await dom.window.submitAuth(form, '/api/v1/auth/register');
    assert.equal(Object.hasOwn(dom.window.fixtureRequest.body, 'api_key'), false);
    assert.equal(dom.window.fixtureRequest.body.email, 'synthetic@example.invalid');
  }
  form.elements.api_key.value = '  synthetic-only-model-key  ';
  await dom.window.submitAuth(form, '/api/v1/auth/register');
  assert.equal(dom.window.fixtureRequest.body.api_key, 'synthetic-only-model-key');
  dom.window.close();
});
