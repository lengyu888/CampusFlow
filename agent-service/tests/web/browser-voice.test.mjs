import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const asset = name => readFileSync(new URL('../../src/campusflow_agent/web/' + name, import.meta.url), 'utf8');

function setup(t, secure, supported) {
  const { window } = new JSDOM(asset('index.html'), { runScripts: 'outside-only', pretendToBeVisual: true });
  t.after(() => window.close());
  const $ = selector => window.document.querySelector(selector);
  $('#appView').hidden = $('[data-app-surface="agent"]').hidden = false;
  let recording;
  window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  window.HTMLDialogElement.prototype.close = function () { this.open = false; };
  window.isSecureContext = secure;
  window.campusFlowDesktop = { voiceStart() { assert.fail('browser cannot use native voice'); } };
  if (supported) window.SpeechRecognition = class {
    start() { recording = this; this.onstart(); }
    abort() { recording = null; }
  };
  window.eval(asset('desktop-voice.js'));
  return { $, mic: () => recording };
}

test('browser hides recognition on insecure origins or without browser support', t => {
  for (const pair of [[false, true], [true, false]]) {
    const { $ } = setup(t, ...pair);
    assert.equal($('.desktop-voice-trigger'), null);
  }
});

test('recognition requires explicit consent and only appends reviewed text to the draft', t => {
  const { $, mic } = setup(t, true, true);
  let sends = 0;
  $('#messageInput').value = '已有内容';
  $('#messageInput').form.onsubmit = e => { e.preventDefault(); sends++; };
  $('.desktop-voice-trigger').click();
  assert.equal(mic(), undefined);
  assert.match($('.windows-voice-status').textContent, /发送给语音识别服务/);
  $('[data-voice="start"]').click();
  mic().onresult({ resultIndex: 0, results: [{ isFinal: true, 0: { transcript: '下午的课程' } }] });
  mic().onend();
  assert.equal($('#messageInput').value, '已有内容');
  $('[data-voice="use"]').click();
  assert.equal($('#messageInput').value, '已有内容\n下午的课程');
  assert.equal(sends, 0);
  $('.desktop-voice-trigger').click();
  $('[data-voice="start"]').click();
  $('[data-voice="close"]').click();
  assert.equal(mic(), null);
});
