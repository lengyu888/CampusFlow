import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { JSDOM } from "jsdom";

const source = readFileSync(new URL("../../src/campusflow_agent/web/desktop-campus.js", import.meta.url), "utf8");
const morning = Date.UTC(2026, 11, 4, 1);
const iso = value => new Date(value).toISOString();
const settle = async () => { for (let turn = 0; turn < 12; turn++) await Promise.resolve(); };

function forecast(date, now, expires = now + 900_000) {
  return {
    date, available: true, location_label: "杭州城市级预报", condition: "晴",
    temperature_min_c: 12, temperature_max_c: 21, precipitation_probability: 15,
    evidence: [{ kind: "remote", status: "fresh", updated_at: iso(now), expires_at: iso(expires),
      label: "Open-Meteo 天气预报" }]
  };
}

function unavailable(date, status) {
  return {
    date, available: false, location_label: "杭州城市级预报",
    evidence: [{ kind: "remote", status, label: "Open-Meteo 天气预报" }]
  };
}

function environment(t, respond, { start = morning, platform = "windows" } = {}) {
  const dom = new JSDOM(`<html data-platform="${platform}"><div id="appView">
    <section data-app-surface="campus"><main id="windowsCampusRoot"></main></section></div></html>`,
  { url: "http://localhost:8000/", runScripts: "outside-only", pretendToBeVisual: true });
  const { window } = dom;
  const { document } = window;
  t.after(() => window.close());
  let now = start;
  let timerId = 0;
  const timers = new Map();
  const requests = [];
  window.Date.now = () => now;
  window.setTimeout = (run, delay) => {
    timers.set(++timerId, { at: now + delay, run });
    return timerId;
  };
  window.clearTimeout = id => timers.delete(id);
  window.CampusFlowWindows = {
    user: () => ({ user_id: "weather-fixture" }),
    async api(path, options) {
      const requestUrl = new URL(path, window.location.origin);
      if (requestUrl.pathname !== "/api/v1/weather") return { items: [] };
      const date = requestUrl.searchParams.get("date");
      requests.push({ date, signal: options.signal, cache: options.cache });
      return respond(date, now, requests.length);
    }
  };
  window.eval(source);
  function click(label) {
    const button = [...document.querySelectorAll("button")].find(item => item.textContent === label);
    assert.ok(button, `button ${label}`);
    button.click();
  }
  async function advance(milliseconds) {
    const until = now + milliseconds;
    for (;;) {
      const next = [...timers].sort((first, second) => first[1].at - second[1].at)[0];
      if (!next || next[1].at > until) break;
      now = next[1].at;
      timers.delete(next[0]);
      next[1].run();
      await settle();
    }
    now = until;
  }
  function hidden(value) {
    Object.defineProperty(document, "hidden", { value, configurable: true });
    document.dispatchEvent(new window.Event("visibilitychange"));
  }
  return { click, advance, hidden, requests, root: document.getElementById("windowsCampusRoot") };
}

test("an unavailable forecast and a transport failure recover with bounded retries", async t => {
  const f = environment(t, (date, now, attempt) => {
    if (attempt === 1) return unavailable(date, "error");
    if (attempt === 2) throw Error("Failed to fetch");
    return forecast(date, now);
  });
  f.click("今日天气");
  await settle();
  assert.match(f.root.textContent, /预报读取失败/);
  await f.advance(59_999);
  assert.equal(f.requests.length, 1);
  await f.advance(1);
  assert.match(f.root.textContent, /服务暂时无法连接/);
  await f.advance(119_999);
  assert.equal(f.requests.length, 2);
  await f.advance(1);
  assert.deepEqual(f.requests.map(item => item.cache), ["no-store", "no-store", "no-store"]);
  assert.match(f.root.textContent, /12 °C 至 21 °C/);
  assert.match(f.root.textContent, /Open-Meteo 天气预报/);
});

test("continuous weather failures cap backoff at five minutes and allow manual recovery", async t => {
  let recover = false;
  const f = environment(t, (date, now) => recover ? forecast(date, now) : unavailable(date, "error"));
  f.click("今日天气");
  await settle();
  let count = 1;
  for (const delay of [60_000, 120_000, 240_000, 300_000, 300_000]) {
    await f.advance(delay - 1);
    assert.equal(f.requests.length, count);
    await f.advance(1);
    assert.equal(f.requests.length, ++count);
  }
  recover = true;
  f.click("刷新预报");
  await settle();
  assert.equal(f.requests.length, count + 1);
  assert.match(f.root.textContent, /12 °C 至 21 °C/);
});

test("the expiring forecast is removed before loading and never revived by stale evidence", async t => {
  let finish;
  const f = environment(t, (date, now, attempt) => {
    if (attempt === 1) return forecast(date, now, now + 1_000);
    if (attempt === 2) return new Promise(resolve => { finish = () => resolve(unavailable(date, "stale")); });
    return forecast(date, now);
  });
  f.click("今日天气");
  await settle();
  assert.match(f.root.textContent, /预报有效至/);
  await f.advance(1_000);
  assert.doesNotMatch(f.root.textContent, /12 °C|预报有效至/);
  assert.match(f.root.textContent, /正在读取/);
  finish();
  await settle();
  assert.match(f.root.textContent, /暂无当前有效预报/);
  await f.advance(60_000);
  assert.equal(f.requests.length, 3);
  assert.match(f.root.textContent, /12 °C 至 21 °C/);
});

test("a missing location waits until the Shanghai date changes", async t => {
  const beforeMidnight = Date.UTC(2026, 11, 4, 15, 58);
  const f = environment(t, (date, now, attempt) => attempt === 1
    ? unavailable(date, "missing") : forecast(date, now), { start: beforeMidnight });
  f.click("今日天气");
  await settle();
  assert.match(f.root.textContent, /暂无可用预报/);
  await f.advance(119_999);
  assert.deepEqual(f.requests.map(item => item.date), ["2026-12-04"]);
  await f.advance(1);
  assert.deepEqual(f.requests.map(item => item.date), ["2026-12-04", "2026-12-05"]);
});

test("a forecast spanning midnight is replaced even when its expiry is later", async t => {
  const f = environment(t, (date, now) => forecast(date, now), {
    start: Date.UTC(2026, 11, 4, 15, 59, 59)
  });
  f.click("今日天气");
  await settle();
  await f.advance(1_000);
  assert.deepEqual(f.requests.map(item => item.date), ["2026-12-04", "2026-12-05"]);
  assert.match(f.root.textContent, /2026-12-05/);
});

test("authentication rejection permits manual refresh without automatic polling", async t => {
  const f = environment(t, (date, now, attempt) => {
    if (attempt === 1) throw Object.assign(Error("not authenticated"), { status: 401 });
    return forecast(date, now);
  });
  f.click("今日天气");
  await settle();
  assert.match(f.root.textContent, /请重新登录/);
  await f.advance(300_000);
  assert.equal(f.requests.length, 1);
  f.click("刷新预报");
  await settle();
  assert.equal(f.requests.length, 2);
  assert.match(f.root.textContent, /12 °C 至 21 °C/);
});

test("hiding pauses automatic retry and leaving aborts the resumed request", async t => {
  let finish;
  const f = environment(t, (date, now, attempt) => attempt === 1 ? unavailable(date, "error")
    : new Promise(resolve => { finish = () => resolve(forecast(date, now)); }));
  f.click("今日天气");
  await settle();
  f.hidden(true);
  await f.advance(180_000);
  assert.equal(f.requests.length, 1);
  f.hidden(false);
  await f.advance(0);
  assert.equal(f.requests.length, 2);
  f.click("空闲教室");
  assert.equal(f.requests[1].signal.aborted, true);
  finish();
  await settle();
  await f.advance(900_000);
  assert.equal(f.requests.length, 2);
  assert.doesNotMatch(f.root.textContent, /12 °C|Open-Meteo/);
});

// The Web page shares the campus panel; the weather card waits for its own tab before fetching.
test("the Web page mounts the shared campus panel without fetching weather on its own", t => {
  const f = environment(t, () => assert.fail("unexpected weather request"), { platform: "web" });
  assert.ok(f.root.childElementCount > 0);
  assert.deepEqual(f.requests, []);
});
