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

// ForEach reuses an item whose key is unchanged, so a list whose rows can change in place must key on content.
test('lists whose rows change in place key on content, not on the bare id', () => {
  const read = file => readFileSync(new URL(file, root), 'utf8');
  const stale = [
    ['components/PlanningExperiencesPanel.ets', '}, (item: ExperienceItem) => item.experience_id)'],
    ['components/PlanningExperiencesPanel.ets', '}, (item: ExperienceObservation) => item.observation_id)'],
    ['components/CampusKnowledgePanel.ets', '}, (hit: KnowledgeHit) => hit.source_id)'],
    ['components/LongTermMemoryPanel.ets', 'this.MemoryCard(item) }, (item: MemoryItem) => item.memory_id'],
    ['pages/ProfilePage.ets', '}, (account: AdminUserSummary) => account.user_id)'],
    ['pages/CampusServicesPage.ets', '}, (room: ClassroomItem) => room.location_id)'],
    ['pages/CampusServicesPage.ets', '}, (item: ElectricityHistoryItem) => item.date)'],
    ['pages/RoutePage.ets', '(place: CampusDataPlace) => place.place_id)\n      }.width'],
  ].filter(([file, pattern]) => read(file).includes(pattern)).map(([file, pattern]) => `${file}: ${pattern.split('\n')[0]}`);
  assert.deepEqual(stale, []);
  assert.match(read('pages/RoutePage.ets'), /=> `\$\{place\.place_id\}-\$\{this\.choosingSelected\(place\)\}`/);
});

// An `if`/`.enabled()` re-renders only on the @State it reads; a helper that consults only a plain controller
// field never refreshes (BUG-06 save footer, learning-preference controls).
test('editable helpers read published state before consulting the plain controller', () => {
  for (const [file, stateRead] of [['pages/TimetablePage.ets', 'this.view.phase'], ['components/LearningPreferencesPanel.ets', 'this.state.snapshot']]) {
    const source = readFileSync(new URL(file, root), 'utf8');
    const body = source.slice(source.indexOf('private editable(): boolean'), source.indexOf('private editable(): boolean') + 700);
    assert.ok(body.indexOf(stateRead) >= 0 && body.indexOf(stateRead) < body.indexOf('this.controller'), file);
  }
});

test('toggle labels and pagers read live state instead of first-render scalar parameters', () => {
  const read = file => readFileSync(new URL(file, root), 'utf8');
  assert.match(read('pages/PlanCenterPage.ets'), /private CoursePermission\(\) \{/);
  assert.match(read('pages/PlanCenterPage.ets'), /onClick\(\(\) => this\.editTaskAllowDuringCourse = !this\.editTaskAllowDuringCourse\)/);
  assert.match(read('components/PlanningConflictsPanel.ets'), /private Pagination\(kind: string\) \{\n\s+if \(this\.paginationCount\(kind\) > 6\)/);
  assert.match(read('pages/ReviewPage.ets'), /private SourceToggle\(label: string, kind: string\) \{\n\s+Button\(`\$\{label\} · \$\{this\.sourceCount\(kind\)\}/);
});
