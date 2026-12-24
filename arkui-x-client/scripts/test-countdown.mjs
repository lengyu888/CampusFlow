import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { test } from 'node:test';

const clean = file => stripTypeScriptTypes(readFileSync(
  new URL(`../entry/src/main/ets/${file}.ets`, import.meta.url), 'utf8'
).replace(/^import[\s\S]*?;\r?\n/gm, '').replace(/^export /gm, ''));
const { countdownDayLabel, countdownDraftError, normalizeCountdownDraft, validCountdown } = new Function(
  clean('utils/DailyAgenda') + '\n' + clean('utils/CountdownPresentation') +
  '\nreturn { countdownDayLabel, countdownDraftError, normalizeCountdownDraft, validCountdown };'
)();
const errorHandling = new Function(clean('utils/AgentFeedback') +
  '\nreturn { CampusFlowRequestError, localRequestFailure, requestFailure };')();
const makeClass = new Function('http', 'validCountdown', 'normalizeCountdownDraft', ...Object.keys(errorHandling),
  clean('services/CampusFlowApi') + '\nreturn CampusFlowApi;');

const draft = { title: '期末考试', target_date: '2028-02-29', category: 'exam', note: '', pinned: false };
const item = { ...draft, countdown_id: 'fixture/countdown', days_left: 2,
  created_at: '2028-02-27T01:00:00+00:00', updated_at: '2028-02-27T01:00:00+00:00' };

function connect(reply) {
  const calls = [];
  const http = {
    RequestMethod: { GET: 'GET', POST: 'POST', DELETE: 'DELETE' }, HttpDataType: { STRING: 'STRING' },
    createHttp: () => ({ request: async (url, options) => { calls.push({ url, options }); return reply(url, options); },
      destroy: () => {} })
  };
  const Api = makeClass(http, validCountdown, normalizeCountdownDraft, ...Object.values(errorHandling));
  return { calls, api: new Api('http://fixture.invalid:18135', 'fixture-token') };
}

test('countdown shows upcoming, today and elapsed days without recomputing the server date', () => {
  assert.equal(countdownDayLabel(2), '还有 2 天');
  assert.equal(countdownDayLabel(0), '就是今天');
  assert.equal(countdownDayLabel(-2), '已过 2 天');
});

test('countdown form rejects invalid calendar dates and validates the backend text limits', () => {
  assert.equal(countdownDraftError(draft), '');
  assert.match(countdownDraftError({ ...draft, title: '' }), /名称/);
  for (const target_date of ['2027-02-29', '0000-01-01', '2028-4-01', '2028-02-31']) {
    assert.match(countdownDraftError({ ...draft, target_date }), /有效日期/);
  }
  assert.equal(countdownDraftError({ ...draft, title: '𠮷'.repeat(60) }), '');
  assert.match(countdownDraftError({ ...draft, title: '𠮷'.repeat(61) }), /60/);
  assert.match(countdownDraftError({ ...draft, note: '注'.repeat(201) }), /200/);
  assert.deepEqual(normalizeCountdownDraft({ ...draft, title: ' 期末\u0085 考试 ', note: ' 备注  原样 \n' }),
    { ...draft, title: '期末 考试', note: '备注  原样' });
});

test('countdown API uses only authenticated CRUD routes and a field-only PATCH for pinning', async () => {
  const { calls, api } = connect((url, options) => {
    if (options.method === 'DELETE') return { responseCode: 204, result: '' };
    if (options.method === 'GET') return { responseCode: 200, result: JSON.stringify([item]) };
    const payload = JSON.parse(options.extraData);
    return { responseCode: options.method === 'POST' ? 201 : 200, result: JSON.stringify({ ...item, ...payload }) };
  });
  assert.deepEqual(await api.countdowns(), [item]);
  assert.deepEqual(await api.createCountdown(draft), item);
  const changes = { ...draft, title: '考试  改期 ', target_date: '2028-03-02' };
  assert.deepEqual(await api.updateCountdown(item.countdown_id, changes), { ...item, ...changes, title: '考试 改期' });
  assert.equal((await api.pinCountdown(item.countdown_id, true)).pinned, true);
  await api.deleteCountdown(item.countdown_id);
  const base = 'http://fixture.invalid:18135/api/v1/toolkit/countdowns';
  const one = `${base}/fixture%2Fcountdown`;
  assert.deepEqual(calls.map(call => [call.url, call.options.method]),
    [[base, 'GET'], [base, 'POST'], [one, 'PATCH'], [one, 'PATCH'], [one, 'DELETE']]);
  assert.deepEqual(JSON.parse(calls[3].options.extraData), { pinned: true });
  assert.ok(calls.every(call => call.options.header.Authorization === 'Bearer fixture-token' &&
    call.options.maxRedirects === 0 && call.options.readTimeout <= 10000));
});

test('countdown API rejects malformed reads and write receipts that cannot establish success', async () => {
  const expectInvalid = error => error.code === 'INVALID_RESPONSE';
  const transport = result => connect(() => ({ responseCode: 200, result: JSON.stringify(result) })).api;
  await assert.rejects(transport([{ ...item, days_left: '2' }]).countdowns(), expectInvalid);
  await assert.rejects(transport({ ...item, target_date: '2028-03-02' }).createCountdown(draft), expectInvalid);
  await assert.rejects(transport({ ...item, countdown_id: 'other' }).updateCountdown(item.countdown_id, draft), expectInvalid);
  await assert.rejects(transport(item).pinCountdown(item.countdown_id, true), expectInvalid);
  await assert.rejects(transport({}).deleteCountdown(item.countdown_id), expectInvalid);
});


test('exam overview accepts manual lists, validates exam details and only syncs on request', async () => {
  const exam = { ...item, countdown_id: 'he-1', source: 'hduhelp', exam_time: '09:00–11:00',
    classroom: '教学楼 201', seat: '08' };
  const overview = { items: [exam, item], exam_message: '1 场考试', can_refresh_exams: true };
  let data = overview;
  const { calls, api } = connect(() => ({ responseCode: 200, result: JSON.stringify(data) }));
  assert.deepEqual(await api.countdownOverview(), overview);
  assert.deepEqual(await api.countdownOverview(true), overview);
  const path = 'http://fixture.invalid:18135/api/v1/toolkit/countdowns';
  assert.deepEqual(calls.map(call => [call.url, call.options.method]), [
    [path + '?include_exams=true', 'GET'], [path + '/refresh-exams', 'POST']
  ]);
  assert.ok(calls.every(call => call.options.header.Authorization === 'Bearer fixture-token'));
  assert.equal(calls[1].options.extraData, '{}');
  data = [item];
  assert.deepEqual(await api.countdownOverview(), { items: [item], exam_message: '', can_refresh_exams: false });
  for (const invalid of [{ ...exam, seat: 3 }, { ...exam, source: 'untrusted' }, { ...exam, category: 'event' }]) {
    data = { ...overview, items: [invalid] };
    await assert.rejects(api.countdownOverview(), error => error.code === 'INVALID_RESPONSE');
  }
});
