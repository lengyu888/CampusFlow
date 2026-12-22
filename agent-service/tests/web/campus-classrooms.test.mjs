import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { JSDOM } from "jsdom";

const source = readFileSync(new URL("../../src/campusflow_agent/web/desktop-campus.js", import.meta.url), "utf8");
const rooms = Array.from({ length: 29 }, (_, i) => ({ location_id: String(i), location_name: "教室" + i }));

for (const platform of ["web", "windows"]) {
  for (const [label, items, raw_count, has_more, next] of [
    ["部分过滤", rooms, 30, true, 30],
    ["整页过滤", [], 30, true, 30],
    ["末页", rooms, 30, false, null],
    ["空页", [], 0, true, null],
    ["原始条数为零", rooms, 0, true, null],
    ["旧接口", rooms, undefined, true, 29]
  ]) {
    test(platform + " 空闲教室分页 " + label, async t => {
      const dom = new JSDOM(`<html data-platform="${platform}"><div id="appView">
        <section data-app-surface="campus"><main id="windowsCampusRoot"></main></section></div></html>`,
      { url: "http://localhost/", runScripts: "outside-only" });
      const { window } = dom;
      t.after(() => window.close());
      const offsets = [];
      window.CampusFlowWorkspace = {
        user: () => ({ user_id: "classrooms" }),
        async api(path) {
          offsets.push(Number(new URL(path, window.location.origin).searchParams.get("offset")));
          return offsets.length === 1 ? { items, raw_count, has_more, query_label: "当前" } :
            { items: [{ location_id: "last", location_name: "末页教室" }], raw_count: 1, has_more: false, query_label: "当前" };
        }
      };
      const more = () => [...window.document.querySelectorAll("button")].find(b => b.textContent === "加载更多");
      window.eval(source);
      await new Promise(resolve => setImmediate(resolve));
      assert.deepEqual(offsets, [0]);
      const building = window.document.querySelector("#windowsCampusRoot select");
      assert.deepEqual([...building.options].map(option => option.value),
        ["", "01", "02", "03", "04", "5n", "5s", "6n", "6s", "06", "07", "08", "09", "10", "11", "12"]);
      if (next !== null) {
        assert.doesNotMatch(window.document.body.textContent, /暂无空闲教室/);
        more().click();
        await new Promise(resolve => setImmediate(resolve));
        assert.deepEqual(offsets, [0, next]);
        assert.match(window.document.body.textContent, /末页教室/);
      }
      if (items.length) assert.match(window.document.body.textContent, /教室28/);
      else if (next === null) assert.match(window.document.body.textContent, /暂无空闲教室/);
      assert.equal(more(), undefined);
    });
  }
}
