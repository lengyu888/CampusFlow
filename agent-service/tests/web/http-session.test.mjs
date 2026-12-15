import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const root = new URL('../../src/campusflow_agent/web/', import.meta.url);
const read = file => readFileSync(new URL(file, root), 'utf8');
const key = 'campusflow.http.session';
const token = 'synthetic_session_for_http_web_12345';
const user = { user_id: 'fixture', display_name: 'Test', onboarding_complete: false };
const me = '/api/v1/me';
const settle = () => new Promise(resolve => setImmediate(resolve));
const response = (status, data) => ({ status, ok: status < 400, json: async () => data });

async function open(t, { url = 'http://campus.example:8000/', saved, windows, blocked, handler } = {}) {
  const dom = new JSDOM(read('index.html'), { url, runScripts: 'outside-only', pretendToBeVisual: true });
  const { window } = dom;
  t.after(() => window.close());
  window.scrollTo = () => {};
  if (windows) window.document.documentElement.dataset.platform = 'windows';
  if (saved) window.sessionStorage.setItem(key, saved);
  if (blocked) Object.defineProperty(window, 'sessionStorage', { get() { throw Error('disabled'); } });
  const calls = [];
  window.fetch = async (path, options) => {
    const auth = new Headers(options.headers).get('authorization');
    calls.push({ path, options, auth });
    if (path === '/health') return response(200, {});
    if (handler) return handler(path, options, auth);
    if (path === me) return auth ? response(200, user) : response(401, { code: 'LOGIN_REQUIRED' });
    if (path === '/api/v1/auth/logout') return response(204);
    if (path.startsWith('/api/v1/auth/')) return response(200, { access_token: token, user });
    return response(200, []);
  };
  window.eval(read('app.js'));
  await settle();
  const submit = async (kind = 'login') => {
    const form = window.document.getElementById(kind + 'Form');
    form.elements.email.value = 'sample@example.invalid';
    form.elements.password.value = 'synthetic-password';
    if (kind === 'register') form.elements.display_name.value = 'Test';
    form.dispatchEvent(new window.Event('submit', { cancelable: true }));
    await settle();
  };
  return { window, calls, submit, api: window.CampusFlowWorkspace.api };
}

for (const kind of ['register', 'login']) {
  test('public HTTP ' + kind + ' restores an authenticated tab and revokes the correct token', async t => {
    const f = await open(t);
    assert.equal(f.window.document.querySelector('#httpLoginNotice').hidden, false);
    await f.submit(kind);
    const submitted = f.calls.find(c => c.path === '/api/v1/auth/' + kind);
    assert.equal(submitted.auth, null);
    assert.equal(submitted.options.credentials, 'omit');
    assert.equal(f.window.sessionStorage.getItem(key), token);
    assert.ok(!JSON.stringify(f.window.localStorage).includes(token));
    assert.ok(!JSON.stringify(f.window.sessionStorage).includes('synthetic-password'));
    const restored = await open(t, { saved: f.window.sessionStorage.getItem(key) });
    assert.equal(restored.calls.find(c => c.path === me).auth, 'Bearer ' + token);
    assert.equal(restored.window.document.querySelector('#onboardingView').hidden, false);
    restored.window.document.querySelector('#setupLogoutButton').click();
    await settle();
    assert.equal(restored.calls.find(c => c.path === '/api/v1/auth/logout').auth, 'Bearer ' + token);
    assert.equal(restored.window.sessionStorage.getItem(key), null);
    assert.equal(restored.window.document.querySelector('#authView').hidden, false);
    await restored.api(me).catch(() => {});
    assert.equal(restored.calls.at(-1).auth, null);
  });
}

test('only same-origin API calls carry the session and existing request settings survive', async t => {
  const { api, calls } = await open(t, { saved: token });
  const controller = new AbortController();
  await api('/api/v1/toolkit/countdowns', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}', signal: controller.signal,
  });
  const { options, auth } = calls.at(-1);
  assert.equal(auth, 'Bearer ' + token);
  assert.equal(options.headers.get('Content-Type'), 'application/json');
  assert.equal(options.method, 'POST');
  assert.equal(options.body, '{}');
  assert.equal(options.signal, controller.signal);
  assert.equal(options.credentials, 'omit');
  assert.equal(options.redirect, 'error');
  assert.equal(options.mode, 'same-origin');
  for (const path of ['/health', '/static/app.js', '/api/v1/../../asset', '//other.example/api/v1/me',
    'http://campus.example:8001/api/v1/me', 'https://campus.example:8000/api/v1/me',
    '/api/v1/auth/login?test', '/api/v1/auth/register']) {
    await api(path);
    assert.equal(calls.at(-1).auth, null, path);
  }
});

test('a failed logout still clears the tab and an old response cannot expire a new login', async t => {
  let finish;
  const f = await open(t, { saved: token, handler(path) {
    if (path === me) return response(200, user);
    if (path === '/api/v1/auth/logout') throw Error('offline');
    if (path === '/api/v1/auth/login') return response(200, { user, access_token: token + '_new' });
    return new Promise(resolve => { finish = resolve; });
  } });
  const late = f.api('/api/v1/planning');
  f.window.document.querySelector('#setupLogoutButton').click();
  await settle();
  assert.equal(f.window.sessionStorage.getItem(key), null);
  await f.submit();
  finish(response(401, { code: 'LOGIN_REQUIRED' }));
  await assert.rejects(late, { name: 'AbortError' });
  assert.equal(f.window.sessionStorage.getItem(key), token + '_new');
});

test('expired and malformed tokens are cleared, provider errors preserve login', async t => {
  const invalid = await open(t, { saved: token + '\r\ninvalid' });
  assert.equal(invalid.calls.find(c => c.path === me).auth, null);
  assert.equal(invalid.window.sessionStorage.getItem(key), null);
  const expired = await open(t, { saved: token, handler: () => response(401, { code: 'LOGIN_REQUIRED' }) });
  assert.equal(expired.window.sessionStorage.getItem(key), null);
  assert.equal(expired.window.document.querySelector('#authView').hidden, false);
  const f = await open(t, { saved: token, handler: path => path === me
    ? response(200, user) : response(401, { code: 'MODEL_AUTH_INVALID' }) });
  await assert.rejects(f.api('/api/v1/chat'), { code: 'MODEL_AUTH_INVALID' });
  assert.equal(f.window.sessionStorage.getItem(key), token);
});

test('disabled storage falls back to memory, missing credentials do not open the workspace', async t => {
  const f = await open(t, { blocked: true });
  await f.submit();
  await f.api(me);
  assert.equal(f.calls.at(-1).auth, 'Bearer ' + token);
  assert.match(f.window.document.querySelector('#toast').textContent, /刷新后需重新登录/);
  const g = await open(t, { handler: path => path === me ? response(401, {}) : response(200, { user }) });
  await g.submit();
  assert.equal(g.window.document.querySelector('#authView').hidden, false);
  assert.equal(g.window.sessionStorage.getItem(key), null);
});

test('HTTPS, loopback and Electron retain their own credential mechanisms', async t => {
  for (const config of [{ url: 'https://campus.example/' }, { url: 'http://127.0.0.1:8000/' },
    { url: 'http://localhost/' }, { url: 'http://[::1]/' }, { windows: true }]) {
    const f = await open(t, { ...config, saved: token });
    const call = f.calls.find(c => c.path === me);
    assert.equal(call.auth, null);
    assert.equal(call.options.credentials, undefined);
    assert.equal(f.window.document.querySelector('#httpLoginNotice').hidden, true);
  }
});
