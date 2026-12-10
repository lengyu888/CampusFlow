import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { test } from 'node:test';

// 实时识别提示依赖解析器；把两份真实 ArkTS 源码拼成一个模块运行，不模拟界面。
const read = (name) => readFileSync(new URL(`../entry/src/main/ets/utils/${name}`, import.meta.url), 'utf8')
  .replace(/^import [^\n]+;\r?\n/gm, '');
const source = `${read('QuickCaptureParser.ets')}\n${read('QuickCaptureHint.ets')}`;
const moduleUrl = `data:text/javascript;base64,${Buffer.from(stripTypeScriptTypes(source)).toString('base64')}`;
const { quickCaptureHint, quickCaptureSummary, relativeDayLabel, parseQuickCapture } = await import(moduleUrl);
const today = '2026-12-11'; // 周五

test('relative day labels match the iOS wording', () => {
  assert.equal(relativeDayLabel('2026-12-11', today), '今天');
  assert.equal(relativeDayLabel('2026-12-12', today), '明天');
  assert.equal(relativeDayLabel('2026-12-13', today), '后天');
  assert.equal(relativeDayLabel('2026-12-14', today), '12月14日 周一');
  assert.equal(relativeDayLabel('2027-01-01', '2026-12-31'), '明天', 'crosses the year boundary');
  assert.equal(relativeDayLabel('2026-12-10', today), '12月10日 周四', 'past days use the full label');
});

test('a sentence with date, time and duration becomes a tappable summary', () => {
  const hint = quickCaptureHint('明晚八点复习线代一小时', today, today);
  assert.deepEqual(hint, { kind: 'candidate', summary: '识别到 明天 20:00 · 1 小时', detail: '事项：复习线代' });
  assert.equal(quickCaptureSummary(parseQuickCapture('明天早上9点背单词45分钟', today), today), '明天 09:00 · 45 分钟');
});

test('date-only sentences are summarised as all-day, never as a guessed time', () => {
  assert.deepEqual(quickCaptureHint('周日上午取快递', today, today),
    { kind: 'candidate', summary: '识别到 后天 · 全天', detail: '事项：上午取快递' });
});

test('a date without a task title asks for the title', () => {
  assert.equal(quickCaptureHint('明天 20:00', today, today).detail, '补上要做什么后即可保存');
});

test('without a date only the missing piece is explained, using the same codes as iOS', () => {
  assert.deepEqual(quickCaptureHint('下午三点开会', today, today),
    { kind: 'issue', summary: '已有时刻，请补上日期；不会自动当作今天。', detail: '' });
  assert.equal(quickCaptureHint('晚上复习', today, today).kind, 'issue');
  assert.equal(quickCaptureHint('复习线代', today, today).kind, 'none', 'plain titles stay quiet');
  assert.equal(quickCaptureHint('八点复习', today, today).kind, 'none', 'clarification-only issues are left to 提取时间');
  assert.deepEqual(quickCaptureHint('   ', today, today), { kind: 'none', summary: '', detail: '' });
});
