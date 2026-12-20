import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { test } from 'node:test';

// Wiring assertions below are STATIC. They do not execute Android APIs or prove native compilation.
const root = new URL('../.arkui-x/android/app/', import.meta.url);
const javaRoot = new URL('../../安卓端/src/main/java/com/campusflow/agent/', import.meta.url);
const read = name => readFileSync(new URL(name, javaRoot), 'utf8');
const bridge = read('CampusFlowPlatformBridge.java');
const activity = read('EntryEntryAbilityActivity.java');
const manifest = readFileSync(new URL('src/main/AndroidManifest.xml', root), 'utf8');
const proguard = readFileSync(new URL('proguard-rules.pro', root), 'utf8');

function method(source, signature) {
  const start = source.indexOf(signature);
  assert.notEqual(start, -1, signature);
  const brace = source.indexOf('{', start);
  let depth = 1;
  let end = brace + 1;
  while (depth > 0 && end < source.length) {
    if (source[end] === '{') depth++;
    if (source[end] === '}') depth--;
    end++;
  }
  assert.equal(depth, 0, signature);
  return source.slice(brace + 1, end - 1);
}

test('static: official API11 JSON bridge and reflection name agree with wire v1', () => {
  assert.match(bridge, /super\(activity, "CampusFlowPlatform", manager, BridgeType\.JSON_TYPE\)/);
  assert.match(bridge, /public String dispatch\(String commandJSON\)/);
  assert.match(bridge, /callMethod\("onEvent", event\.toString\(\)\)/);
  assert.match(proguard, /public java\.lang\.String dispatch\(java\.lang\.String\)/);
  assert.ok(activity.indexOf('new CampusFlowPlatformBridge') < activity.indexOf('super.onCreate'));
});

test('static: all frozen operations dispatch through the main looper', () => {
  assert.match(bridge, /new Handler\(Looper\.getMainLooper\(\)\)/);
  assert.match(method(bridge, 'public String dispatch('), /main\.post\(\(\) -> execute\(request\)\)/);
  const operations = [...bridge.matchAll(/case "([^"]+)":/g)].map(match => match[1]);
  assert.deepEqual(operations.sort(), ['capabilities', 'clock.sample', 'recognition.start', 'recognition.finish',
    'recognition.cancel', 'speech.start', 'speech.stop', 'voice.dispose'].sort());
  assert.match(method(bridge, 'private void reply('), /if \(request\.replied\) return;[\s\S]*request\.replied = true/);
});

test('static: manifest keeps microphone and speech visibility without alarm receivers or notification permissions', () => {
  assert.equal((manifest.match(/android\.permission\.RECORD_AUDIO/g) ?? []).length, 1);
  assert.doesNotMatch(manifest, /POST_NOTIFICATIONS|RECEIVE_BOOT_COMPLETED|CampusFlowReminderReceiver/);
  assert.doesNotMatch(bridge, /POST_NOTIFICATIONS|AlarmManager|reminders\./);
  assert.match(manifest, /<queries>[\s\S]*android\.speech\.RecognitionService[\s\S]*android\.intent\.action\.TTS_SERVICE[\s\S]*<\/queries>/);
  assert.match(manifest, /android:name="android.hardware.microphone" android:required="false"/);
  assert.doesNotMatch(manifest, /SCHEDULE_EXACT_ALARM|USE_EXACT_ALARM|FOREGROUND_SERVICE/);
});

test('static: permission results, pause, background and destruction reach native lifecycle', () => {
  for (const hook of ['onPermissionResult(requestCode)', 'onForeground()', 'onPaused()', 'onBackground()', 'onHostDestroy()']) {
    assert.ok(activity.includes(`platformBridge.${hook}`), hook);
  }
  assert.match(method(bridge, 'void onBackground('), /stopVoice\(\)/);
  assert.match(method(bridge, 'void onPermissionResult('), /if \(code != MICROPHONE_PERMISSION\) return;[\s\S]*beginRecognition/);
  assert.match(method(bridge, 'void onForeground('), /recognitionStart != null[\s\S]*permissionRequest == 0/);
  assert.match(method(bridge, 'void onHostDestroy('), /stopVoice\(\);[\s\S]*releaseTts\(\);/);
});

test('static: late voice callbacks and audio-focus loss are generation guarded', () => {
  assert.match(method(bridge, 'private boolean currentRecognition('), /revision == recognitionRevision/);
  assert.match(method(bridge, 'private boolean currentUtterance('), /id\.equals\(utteranceId\)/);
  assert.match(bridge, /revision == focusRevision && change < 0/);
  assert.match(bridge, /if \(request\.operation\.equals\(recognitionId\)\)/);
  assert.match(bridge, /request\.operation\.isEmpty\(\) \|\| request\.operation\.equals\(speechId\)/);
  assert.match(bridge, /revision != speechRevision/);
  assert.match(bridge, /revision != ttsRevision/);
});

test('static: ASR waits for final results; TTS advances all chunks and ends on final onDone', () => {
  assert.match(bridge, /onResults\(Bundle results\)[\s\S]*"recognition_complete"/);
  assert.doesNotMatch(method(bridge, 'public void onEndOfSpeech('), /voice\(/);
  assert.match(bridge, /NativePolicy\.speechChunks\(request\.text, TextToSpeech\.getMaxSpeechInputLength\(\)\)/);
  const done = method(bridge, 'public void onDone(');
  assert.match(done, /chunkIndex\+\+[\s\S]*chunkIndex < chunks\.size\(\)[\s\S]*speakChunk\(\)[\s\S]*"speech_complete"/);
  assert.doesNotMatch(bridge, /FileOutputStream|MediaRecorder|HttpURLConnection|android\.util\.Log/);
});

const javac = spawnSync('javac', ['-version'], { encoding: 'utf8' });
test('pure Java: production NativePolicy bounds and complete Unicode chunking (not Android APIs)', {
  skip: javac.status !== 0 ? 'Existing JDK unavailable; no Java compilation was performed or installed.' : false,
}, () => {
  const temp = mkdtempSync(join(tmpdir(), 'campusflow-native-policy-'));
  try {
    const compile = spawnSync('javac', ['-encoding', 'UTF-8', '-d', temp, fileURLToPath(new URL('NativePolicy.java', javaRoot)),
      fileURLToPath(new URL('fixtures/NativePolicyTest.java', import.meta.url))], { encoding: 'utf8' });
    assert.equal(compile.status, 0, compile.stderr);
    const run = spawnSync('java', ['-cp', temp, 'com.campusflow.agent.NativePolicyTest'], { encoding: 'utf8' });
    assert.equal(run.status, 0, run.stderr);
    assert.match(run.stdout, /assertions passed \(pure Java only\)/);
  } finally { rmSync(temp, { recursive: true, force: true }); }
});
