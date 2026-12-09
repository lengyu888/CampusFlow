import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { test } from 'node:test';
import { createThemeFixture } from './helpers/theme-fixture.mjs';

// Offline contract for the texture layer: theme tokens, segmented control geometry, skeleton
// rows and the sliding tab indicator. Native rendering and animation feel still need a device.
const read = path => readFileSync(new URL(`../entry/src/main/ets/${path}.ets`, import.meta.url), 'utf8');
const noImports = source => source.replace(/^import [^\n]+;\r?\n/gm, '');
const alpha = color => parseInt(color.slice(1, 3), 16);

test('all three themes define texture tokens as ARGB, with deeper shadows on the dark theme', () => {
  const fixture = createThemeFixture();
  const themes = ['paper-green', 'ios-blue', 'night-ink'].map(id => fixture.themePalette(id));
  for (const palette of themes) {
    for (const key of ['shadowSoft', 'shadowRaised', 'barSurface', 'skeleton', 'hairline']) {
      assert.match(palette[key], /^#([0-9A-F]{6}|[0-9A-F]{8})$/, `${palette.id}.${key}`);
    }
    assert.ok(alpha(palette.shadowRaised) > alpha(palette.shadowSoft), `${palette.id} raised shadow is stronger`);
    assert.ok(alpha(palette.barSurface) >= 0xE6, `${palette.id} bar stays legible over content`);
  }
  const [paper, blue, night] = themes;
  assert.ok(alpha(night.shadowSoft) > alpha(paper.shadowSoft) && alpha(night.shadowSoft) > alpha(blue.shadowSoft));
  assert.notEqual(night.skeleton, paper.skeleton);
});

test('no page or component hard-codes a shadow color; elevation always follows the active theme', () => {
  for (const directory of ['pages', 'components']) {
    for (const file of readdirSync(new URL(`../entry/src/main/ets/${directory}/`, import.meta.url)).filter(name => name.endsWith('.ets'))) {
      const source = read(`${directory}/${file.replace(/\.ets$/, '')}`);
      assert.doesNotMatch(source, /shadow\(\{[^}]*color: '#/, `${directory}/${file}`);
    }
  }
});

function segmented(options, selected, trackWidth) {
  const source = read('components/AppSegmented');
  const body = noImports(source.slice(0, source.indexOf('\n  build()')))
    .replace(/^export interface[\s\S]*?\n}\n/m, '').replace(/^@Component\r?\n/m, '')
    .replace(/@(Prop|State)\s+|@StorageLink\('[^']+'\)\s*/g, '')
    .replace('export struct AppSegmented', 'class AppSegmented') + '\n}\n';
  const Segmented = new Function('themePalette', stripTypeScriptTypes(body) + '\nreturn AppSegmented;')(() => ({}));
  return Object.assign(new Segmented(), { options, selected, trackWidth });
}

test('segmented thumb width and position follow the selected option; unknown values fall back to the first', () => {
  const options = [{ value: 'five', label: '五分制' }, { value: 'standard4', label: '标准 4.0' }, { value: 'pku4', label: '北大 4.0' }];
  const control = segmented(options, 'pku4', 306);
  assert.equal(control.segmentWidth(), 100);
  assert.equal(control.selectedIndex() * control.segmentWidth(), 200);
  control.selected = 'missing';
  assert.equal(control.selectedIndex(), 0);
  assert.equal(segmented([], '', 306).segmentWidth(), 0);
  assert.equal(segmented(options, 'five', 0).segmentWidth(), 0, 'no thumb before the track is measured');
  const changes = [];
  control.onSelect = value => changes.push(value);
  assert.match(read('components/AppSegmented'), /if \(option\.value !== this\.selected\) \{ this\.onSelect\(option\.value\); \}/);
  assert.match(read('components/AppSegmented'), /AppTheme\.motion\(260\)/, 'thumb motion respects reduced motion');
});

test('skeleton rows are clamped and the pulse is skipped under reduced motion', async () => {
  const source = read('components/AppSkeleton');
  const helper = await import(`data:text/javascript;base64,${Buffer.from(stripTypeScriptTypes(
    noImports(source.slice(0, source.indexOf('\n// Placeholder'))))).toString('base64')}`);
  assert.deepEqual(helper.skeletonRows(3), [0, 1, 2]);
  assert.deepEqual(helper.skeletonRows(-2), []);
  assert.equal(helper.skeletonRows(40).length, 8);
  assert.match(source, /if \(AppTheme\.motion\(1\) > 0\)/);
  assert.match(source, /accessibilityText\(this\.label\)/);
});

test('the tab bar uses one sliding capsule whose offset tracks the selected root', () => {
  const source = read('pages/Index');
  const start = source.indexOf('  private navIndicatorWidth(): number {');
  const end = source.indexOf('  private selectedTab(): number {');
  const Harness = new Function(stripTypeScriptTypes(`class Harness {${source.slice(start, end)}}`) + '\nreturn Harness;')();
  const bar = new Harness();
  bar.navBarWidth = 358;
  for (const [root, index] of [[0, 0], [1, 1], [2, 2], [8, 3]]) {
    bar.selectedTab = () => root;
    assert.equal(bar.navIndicatorWidth(), 82.5);
    assert.equal(bar.navIndicatorOffset(), index * 88.5);
  }
  assert.match(source, /\.translate\(\{ x: this\.navIndicatorOffset\(\) \}\)\s*\n\s*\.animation\(\{ duration: AppTheme\.motion\(320\)/);
  assert.doesNotMatch(source.slice(source.indexOf('private navItem('), start), /accentSoft/, 'items no longer paint their own fill');
});

test('toolkit forms, filters and loading states use the shared texture components', () => {
  for (const path of ['pages/CountdownPage', 'pages/HabitsPage', 'pages/GradesPage', 'pages/SkillsPage']) {
    const source = read(path);
    assert.match(source, /AppSegmented\(\{/, `${path} uses the segmented control`);
    assert.match(source, /AppSkeleton\(\{/, `${path} shows a content-shaped skeleton while loading`);
  }
  for (const path of ['pages/CountdownPage', 'pages/HabitsPage', 'pages/GradesPage']) {
    assert.match(read(path), /\.transition\(TransitionEffect\.OPACITY\.combine\(TransitionEffect\.translate\(\{ y: -10 \}\)\)/,
      `${path} form eases in`);
  }
  assert.match(read('pages/HabitsPage'), /clickEffect\(\{ level: ClickEffectLevel\.MIDDLE, scale: 0\.88 \}\)/);
  assert.match(read('pages/HabitsPage'), /TransitionEffect\.scale\(\{ x: 0\.3, y: 0\.3 \}\)/, 'check mark pops in');
});
