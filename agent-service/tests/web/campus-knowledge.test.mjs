import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const source = readFileSync(new URL('../../src/campusflow_agent/web/desktop-campus.js', import.meta.url), 'utf8');
const origin = 'https://tsg.hdu.edu.cn';
const library = {
  source_id: 'hdu-test-library', title: '电子资源使用手册', section: '校外访问',
  summary: '使用学校身份认证后进入校外访问平台。', excerpt: '使用学校身份认证。',
  school: '杭州电子科技大学', campus: '下沙校区', reviewed_at: '2026-10-31',
  document_name: '校外访问手册.pdf', url: `${origin}/reference.pdf`
};
const rules = {
  ...library, source_id: 'hdu-test-rules', title: '教学资料', section: '课程管理',
  document_name: '课程管理引用.docx', url: 'https://jwc.hdu.edu.cn/reference.htm'
};
const catalog = {
  status: 'available', groups: [
    {category_id: 'library', title: '图书馆', sources: [library]},
    {category_id: 'study', title: '教务', sources: [rules]}
  ]
};
const catalogPath = '/api/v1/knowledge/catalog';
const detailPath = id => `/api/v1/knowledge/sources/${id}`;
const settle = () => new Promise(resolve => setImmediate(resolve));
const deferred = () => {
  let resolve;
  const promise = new Promise(done => { resolve = done; });
  return {promise, resolve};
};

function environment(t, onRequest = () => catalog, platform = 'windows') {
  const dom = new JSDOM(`<html data-platform="${platform}"><main id="appView"><section data-app-surface>
    <div id="windowsCampusRoot">Original web content</div></section></main></html>`,
  {url: 'https://fixture.example.test', runScripts: 'outside-only', pretendToBeVisual: true});
  t.after(() => dom.window.close());
  const {window} = dom;
  const {document} = window;
  const user = {user_id: 'fixture-account', school: library.school, campus: library.campus};
  const calls = [], opened = [];
  window.CampusFlowWorkspace = {
    user: () => user,
    api: (path, options) => {
      if (!path.startsWith('/api/v1/knowledge/')) return Promise.resolve({items: []});
      calls.push({path, options});
      return onRequest(path);
    },
    toast() {}
  };
  window.campusFlowDesktop = {
    openKnowledgeSource: async url => { opened.push(url); return true; }
  };
  window.eval(source);
  const select = selector => document.querySelector(selector);
  const click = (text, selector = 'button') => {
    const item = [...document.querySelectorAll(selector)].find(control => control.textContent.includes(text));
    assert.ok(item, `could not find action: ${text}`);
    item.click();
  };
  const search = value => {
    select('.win-knowledge-query input').value = value;
    select('.win-knowledge-search').dispatchEvent(new window.Event('submit', {cancelable: true}));
  };
  if (platform === 'windows') click('办事指南', '.win-campus-tabs button');
  return {document, user, calls, opened, select, click, search};
}

test('Windows browses the catalog, opens details and focuses the selected document', async t => {
  const f = environment(t, path => path === catalogPath ? catalog : library);
  await settle();
  assert.deepEqual(f.calls.map(item => item.path), [catalogPath]);
  assert.match(f.select('.win-knowledge-scope').textContent, /2 个分类 · 2 份资料/);
  f.click('教务', '.win-knowledge-category');
  assert.equal(f.select('.win-knowledge-category[aria-pressed="true"] span').textContent, '教务');
  assert.match(f.select('.win-knowledge-list').textContent, /教学资料/);
  assert.doesNotMatch(f.select('.win-knowledge-list').textContent, /电子资源/);
  f.click('图书馆', '.win-knowledge-category');
  f.click(library.title, '.win-knowledge-item');
  await settle();
  const detail = f.select('.win-knowledge-detail');
  assert.equal(f.calls.at(-1).path, detailPath(library.source_id));
  assert.equal(f.document.activeElement, detail.querySelector('h3'));
  assert.match(detail.textContent, /学校身份认证后进入校外访问平台/);
  assert.match(detail.textContent, /核对日期2026-10-31/);
  assert.match(detail.textContent, /校外访问手册\.pdf/);
  f.click('打开公开附件', '.win-knowledge-detail button');
  assert.deepEqual(f.opened, [library.url]);
  f.click('返回资料列表');
  assert.equal(f.document.activeElement, f.select('.win-knowledge-item'));
});

test('known authority outside the desktop allowlist and attachment references stay readable', async t => {
  const fake = {...rules, url: 'file:///C:/secret.pdf'};
  const reply = [rules, fake];
  const f = environment(t, path => path === catalogPath ? catalog : reply.shift());
  await settle();
  f.click('教务', '.win-knowledge-category');
  f.click(rules.title, '.win-knowledge-item');
  await settle();
  assert.equal(f.select('.win-knowledge-source-url').textContent, rules.url);
  assert.match(f.select('.win-knowledge-attachments').textContent, /课程管理引用\.docx/);
  f.click(rules.title, '.win-knowledge-item');
  await settle();
  const detail = f.select('.win-knowledge-detail');
  assert.match(detail.textContent, /提供附件引用/);
  assert.doesNotMatch(detail.textContent, /file:|打开公开附件|打开官方原文/);
  assert.equal(detail.querySelector('a'), null);
  assert.deepEqual(f.opened, []);
});

test('search uses the backend, discards replaced results, and returns to the remembered catalog category', async t => {
  const pending = deferred();
  const f = environment(t, path => {
    if (path === catalogPath) return catalog;
    if (path === detailPath(library.source_id)) return library;
    return new URL(path, origin).searchParams.get('q') === '过时请求' ? pending.promise :
      {status: 'found', hits: [library]};
  });
  await settle();
  f.click('教务', '.win-knowledge-category');
  const input = f.select('.win-knowledge-query input');
  f.search('过时请求');
  f.search('  身份认证后访问  ');
  await settle();
  const request = f.calls.at(-1);
  assert.equal(new URL(request.path, origin).searchParams.get('q'), '身份认证后访问');
  assert.equal(f.calls[1].options.signal.aborted, true);
  assert.equal(f.select('.win-knowledge-query input'), input);
  assert.match(f.select('.win-knowledge-mode').textContent, /搜索结果/);
  assert.match(f.select('.win-knowledge-list').textContent, /电子资源使用手册/);
  assert.match(f.select('.win-knowledge-list').textContent, /身份认证后进入校外访问平台/);
  pending.resolve({status: 'found', hits: [rules]});
  await settle();
  assert.doesNotMatch(f.select('.win-knowledge-list').textContent, /教学资料/);
  f.click('返回目录');
  assert.match(f.select('.win-knowledge-list').textContent, /教学资料/);
  assert.equal(f.calls.filter(call => call.path === catalogPath).length, 1);
});

test('catalog, query and source failures offer actionable retry and differentiated empty states', async t => {
  let catalogs = 0, searches = 0, sources = 0;
  const f = environment(t, path => {
    if (path === catalogPath) {
      if (++catalogs === 1) throw Object.assign(new Error('private host details'), {status: 404});
      return catalogs === 2 ? {status: 'unsupported', groups: []} : catalog;
    }
    if (path === detailPath(library.source_id)) {
      if (++sources === 1) throw new Error('private network detail');
      return library;
    }
    if (++searches === 1) throw new Error('private query detail');
    return {status: 'missing', hits: []};
  });
  await settle();
  assert.match(f.select('.win-knowledge-list').textContent, /当前服务暂未提供资料目录/);
  assert.equal(f.select('.win-knowledge-detail').childElementCount, 0);
  f.click('重试读取目录');
  await settle();
  assert.match(f.select('.win-knowledge-scope').textContent, /此校区暂无已核对的资料/);
  f.search('校外资料');
  await settle();
  f.click('重试搜索');
  await settle();
  assert.match(f.select('.win-knowledge-list').textContent, /未找到相关资料/);
  assert.equal(f.select('.win-knowledge-detail').childElementCount, 0);
  f.click('返回目录');
  f.click('刷新目录');
  await settle();
  f.click(library.title, '.win-knowledge-item');
  await settle();
  assert.doesNotMatch(f.select('.win-knowledge').textContent, /private/);
  f.click('重试读取详情');
  await settle();
  assert.match(f.select('.win-knowledge-detail').textContent, /核对日期/);
  f.search('😀'.repeat(201));
  assert.match(f.select('.win-knowledge-list').textContent, /请输入 1–200 字/);
  assert.equal(searches, 2);
});

test('switching campus or replacing a pending source cannot display an obsolete detail', async t => {
  const pending = deferred(), another = deferred();
  const f = environment(t, path => path === catalogPath ? catalog :
    path === detailPath(library.source_id) ? pending.promise : another.promise);
  await settle();
  f.click(library.title, '.win-knowledge-item');
  const old = f.calls.at(-1);
  f.click('教务', '.win-knowledge-category');
  f.click(rules.title, '.win-knowledge-item');
  pending.resolve(library);
  await settle();
  assert.equal(old.options.signal.aborted, true);
  assert.doesNotMatch(f.select('.win-knowledge-detail').textContent, /电子资源使用手册/);
  f.user.campus = '另一个校区';
  another.resolve(rules);
  await settle();
  assert.doesNotMatch(f.select('.win-knowledge-detail').textContent, /课程管理引用/);
});

test('Web loads the same guide on demand and opens official files without using Electron', async t => {
  const f = environment(t, path => path === catalogPath ? catalog : library, 'web');
  assert.deepEqual(f.calls, []);
  f.click('办事指南', '.win-campus-tabs button');
  await settle();
  assert.deepEqual(f.calls.map(call => call.path), [catalogPath]);
  f.click('图书馆', '.win-knowledge-category');
  f.click(library.title, '.win-knowledge-item');
  await settle();
  const link = f.select('.win-knowledge-detail a');
  assert.equal(link.href, library.url);
  assert.equal(link.target, '_blank');
  assert.equal(link.rel, 'noopener noreferrer');
  assert.deepEqual(f.opened, []);
});
