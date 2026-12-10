// 核对 iOS（Core/QuickCapture.swift）与鸿蒙/安卓（utils/QuickCaptureParser.ets）的快速记录解析结果逐字段一致。
// 用法（仓库根目录）：node ios-client/scripts/check-quick-capture-parity.mjs
// 需要 Node 22.6+（stripTypeScriptTypes）和 Xcode 命令行工具（swiftc）。
import { readFileSync, mkdtempSync, writeFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const root = new URL('../../', import.meta.url);
const etsSource = readFileSync(new URL('arkui-x-client/entry/src/main/ets/utils/QuickCaptureParser.ets', root), 'utf8');
const { parseQuickCapture, captureEndAt } = await import(
  `data:text/javascript;base64,${Buffer.from(stripTypeScriptTypes(etsSource)).toString('base64')}`);

// 语料：ArkUI 单元测试里出现过的全部句子 + 常见学生说法与边界写法。
const testSource = readFileSync(new URL('arkui-x-client/scripts/test-quick-capture-parser.mjs', root), 'utf8');
const fromTests = [...testSource.matchAll(/parse\('((?:[^'\\]|\\.)*)'/g)].map(m => m[1].replace(/\\n/g, '\n'));
const extra = [
  '明晚八点复习一小时', '明天 20:00 复习 1 小时', '今晚 21:30 背单词 30 分钟', '后天下午三点半交实验报告',
  '周五下午交报告', '下周一 08:00 高数课前预习', '本周日整理笔记', '星期天上午十点 社团例会 两小时',
  '2026-12-24 19:00 平安夜聚餐', '2026-02-30 交作业', '12:00 吃饭', '明天中午十二点 取快递', '今晚十二点 睡觉',
  '明早七点跑步 半小时', '凌晨一点 看球', '凌晨 1:00 看球', '晚上 9:00 复习', '下午 20:00 复习', '上午 13:00 开会',
  '每周三 19:00 健身', '下课后去图书馆', '八九点复习', '3到5点 自习', '明天 20:00 复习 然后 洗衣服',
  '明天 20:00 复习 1.5 小时', '明天 20:00 复习 约 30 分钟', '明天 20:00 复习 30 分钟左右', '明天 20:00左右 复习',
  '明天 第3点', '明天 20:00 20:30 复习', '今天 明天 复习', '复习线性代数第三章', '  ，明天 20:00 复习，  ',
  '明天 23:59 交作业', '明天 23:59 交作业 10 分钟', '明天 23:30 复习 2 小时', '明天 20:00 复习 25 小时',
  '明天 十点 复习', '明天 十三点 复习', '明天 零点 复习', '明天 二十三点五十九分 复习', '明天 两点 复习',
  '明天 下午两点 复习', '明天 晚上十二点 复习', '明天 中午十一点 复习', '周天 复习', '这周三 复习', '下周日 复习',
  '明天20:00复习一个小时', '明天 20:00 复习 两个小时', '明天 20:00 复习 十分钟', '明天 20:00 复习 百分钟',
  '😀 明天 20:00 复习 😀', '明天　20:00　复习', 'x'.repeat(2049), '复'.repeat(121), '明天 20:00 ' + '复'.repeat(121),
  '', '   ', '明天', '20:00', '明天 20:00', '1 小时', '-明天 20:00 复习', '2026-12-24-01 复习', '12026-12-24 复习'
];
const anchors = ['2026-10-18', '2026-12-31', '2026-12-11', '2028-02-28', '2024-02-29', '1988-06-15', '1500-03-01',
  '0001-01-01', '9999-12-31', '2026-02-30', 'bad'];
const inputs = [];
for (const text of [...new Set([...fromTests, ...extra])]) for (const anchor of anchors) inputs.push({ text, anchor });

const expected = inputs.map(({ text, anchor }) => {
  const c = parseQuickCapture(text, anchor);
  return { candidate: { ...c, durationMinutes: c.durationMinutes ?? undefined }, endAt: captureEndAt(c.date, c.time, c.durationMinutes) ?? undefined };
});

const dir = mkdtempSync(join(tmpdir(), 'quick-capture-parity-'));
const binary = join(dir, 'parity');
execFileSync('swiftc', ['-O', '-o', binary,
  new URL('ios-client/CampusFlow/Core/QuickCapture.swift', root).pathname,
  new URL('ios-client/scripts/quick-capture-parity/main.swift', root).pathname], { stdio: 'inherit' });
writeFileSync(join(dir, 'inputs.json'), JSON.stringify(inputs));
const actual = JSON.parse(execFileSync(binary, { input: JSON.stringify(inputs), maxBuffer: 256 * 1024 * 1024 }).toString('utf8'));

// 规范化：去掉 null/undefined，按键名排序后再比较，只比较取值。
const canonical = value => Array.isArray(value) ? value.map(canonical) :
  value !== null && typeof value === 'object' ? Object.fromEntries(Object.keys(value).sort()
    .filter(key => value[key] !== null && value[key] !== undefined).map(key => [key, canonical(value[key])])) : value;
const normalize = value => JSON.stringify(canonical(value));
let failures = 0;
inputs.forEach((input, index) => {
  const a = normalize(expected[index]); const b = normalize(actual[index]);
  if (a !== b) {
    failures++;
    if (failures <= 10) {
      console.error(`不一致：${JSON.stringify(input).slice(0, 120)}\n  ArkUI: ${a.slice(0, 600)}\n  iOS  : ${b.slice(0, 600)}`);
    }
  }
});
console.log(`快速记录解析一致性：${inputs.length - failures}/${inputs.length} 一致（${new Set(inputs.map(i => i.text)).size} 句 × ${anchors.length} 个基准日）`);
process.exit(failures === 0 ? 0 : 1);
