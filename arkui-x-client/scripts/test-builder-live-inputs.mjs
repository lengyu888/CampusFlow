import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { test } from 'node:test';

// A @Builder parameter is passed by value and captured at first render. When the builder later re-renders
// (loading/busy flips), an input built from that parameter writes the stale text back. This caused the
// profile semester revert (BUG-10); inputs inside builders must read live @State instead.
const root = new URL('../entry/src/main/ets/', import.meta.url);
const files = ['pages', 'components'].flatMap(dir => readdirSync(new URL(`${dir}/`, root))
  .filter(name => name.endsWith('.ets')).map(name => `${dir}/${name}`));

function balanced(source, start, open, close) {
  let depth = 1, index = start;
  while (depth > 0 && index < source.length) { const c = source[index++]; if (c === open) depth++; else if (c === close) depth--; }
  return index;
}
function builderBodies(source) {
  const bodies = [];
  const pattern = /@Builder\s*\n\s*(?:private\s+)?(\w+)\(/g;
  let match;
  while ((match = pattern.exec(source)) !== null) {
    const paramsEnd = balanced(source, pattern.lastIndex, '(', ')');
    const bodyStart = source.indexOf('{', paramsEnd) + 1;
    const bodyEnd = balanced(source, bodyStart, '{', '}');
    bodies.push({ name: match[1], params: source.slice(pattern.lastIndex, paramsEnd - 1), body: source.slice(bodyStart, bodyEnd) });
  }
  return bodies;
}

test('no builder feeds a by-value string parameter into an editable text input', () => {
  const offenders = [];
  for (const file of files) {
    for (const { name, params, body } of builderBodies(readFileSync(new URL(file, root), 'utf8'))) {
      const stringParams = [...params.replace(/\([^)]*\)\s*=>/g, '').matchAll(/(\w+)\s*:\s*string/g)].map(item => item[1]);
      for (const param of stringParams) {
        if (new RegExp(`Text(?:Input|Area)\\(\\{\\s*text:\\s*${param}\\b`).test(body)) { offenders.push(`${file} ${name}(${param})`); }
      }
    }
  }
  assert.deepEqual(offenders, []);
});
