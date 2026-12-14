import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

// Offline source/wiring contracts ONLY. These checks do not execute Objective-C,
// compile against an Apple/ArkUI-X SDK, grant permissions or prove device delivery.
const native = new URL('../.arkui-x/ios/', import.meta.url);
const read = (file) => readFileSync(new URL(file, native), 'utf8');
const bridge = read('app/CFPlatformBridge.m');
const protocol = read('app/CFNativeProtocol.m');
const project = read('app.xcodeproj/project.pbxproj');
const controller = read('app/EntryEntryAbilityViewController.m');
const plist = read('app/Info.plist');

// Extract actual method text through the next Objective-C method, not duplicated JS logic.
function method(source, name) {
  const lines = source.split('\n');
  const start = lines.findIndex((line) => /^[+-] \(/.test(line) && line.includes(name));
  assert.notEqual(start, -1, `missing native method ${name}`);
  let end = start + 1;
  while (end < lines.length && !/^[+-] \(/.test(lines[end]) && lines[end] !== '@end') end++;
  return lines.slice(start, end).join('\n');
}
function ordered(source, ...pieces) {
  let offset = 0;
  for (const piece of pieces) {
    const found = source.indexOf(piece, offset);
    assert.notEqual(found, -1, `missing/out-of-order ${piece}`);
    offset = found + piece.length;
  }
}

test('iOS registers API 11 BridgeManager JSON channel before mounting the ArkUI view', () => {
  assert.match(bridge, /initBridgePlugin:@"CampusFlowPlatform" bridgeManager:manager bridgeType:JSON_TYPE/);
  assert.doesNotMatch(bridge, /initBridgePlugin:[^;]*instanceId:/);
  assert.match(controller, /initWithInstanceName[\s\S]*initWithManager:\[self getBridgeManager\]/);
  assert.match(bridge, /initMethodWithName:@"onEvent" parameter:@\[json\]/);
  assert.match(read('app/CFPlatformBridge.h'), /NSString \*\)dispatch:\(NSString \*\)commandJSON/);
});

test('wire rejects nonnumeric/boolean version, malformed IDs, unknown ops and oversized text before execution', () => {
  assert.match(protocol, /CFBooleanGetTypeID/);
  assert.match(protocol, /CFNativeNumber\(command\[@"v"\]\)/);
  assert.match(protocol, /doubleValue\] != 1/);
  assert.match(protocol, /CFNativeIdentifier\(command\[@"request_id"\], 128\)/);
  assert.match(protocol, /CFNativeIdentifier\(command\[@"operation_id"\], 128\)/);
  assert.match(protocol, /\[ops containsObject:op\]/);
  assert.match(protocol, /\[text length\] > 32000/);
  ordered(method(bridge, 'dispatch:'), 'CFNativeCommand(', 'dispatch_async(dispatch_get_main_queue()', '[self handleVoice:command]');
});

test('only voice and clock commands remain, legacy cleanup never requests permission or schedules', () => {
  const launch = read('app/AppDelegate.m');
  assert.doesNotMatch(protocol + bridge + project, /reminders\.|CFReminderService|CFNativeReminderBatch/);
  assert.match(launch, /removePendingNotificationRequestsWithIdentifiers:items\.allKeys/);
  assert.match(launch, /removeDeliveredNotificationsWithIdentifiers:items\.allKeys/);
  ordered(launch, 'removePendingNotificationRequestsWithIdentifiers:items.allKeys', 'getPendingNotificationRequestsWithCompletionHandler:', 'if (items[request.identifier]) return;', 'removeItemAtURL:file');
  assert.doesNotMatch(launch + bridge, /requestAuthorizationWithOptions|addNotificationRequest|removeAllPending/);
});

test('replies are correlated and single terminal while native errors stay safe', () => {
  const reply = method(bridge, 'reply:');
  ordered(reply, 'containsObject:requestID', 'removeObject:requestID', '@"kind": @"reply"', '[self emit:event]');
  assert.match(bridge, /@"INVALID_REQUEST"/);
  assert.doesNotMatch(bridge, /NSLog\(|localizedDescription|error\.userInfo|recognitionError\.description/);
});

test('voice capability probes never trigger OS permission prompts', () => {
  const capabilities = method(bridge, 'handleVoice:').split('else if')[0];
  assert.doesNotMatch(capabilities, /requestAuthorization|requestRecordPermission/);
  assert.match(capabilities, /recognizer.available/);
  assert.match(capabilities, /voiceWithLanguage:@"zh-CN"/);
});

test('permission grants are checked against operation+epoch before microphone startup', () => {
  const start = method(bridge, 'startRecognition:');
  ordered(start, 'requestAuthorization:', 'recognitionCurrent:operation epoch:epoch', 'requestRecordPermission:',
    'recognitionCurrent:operation epoch:epoch', '[self beginRecording:operation epoch:epoch]');
  assert.match(method(bridge, 'recognitionCurrent:'), /epoch == self.recognitionEpoch && \[operation isEqualToString:self.recognitionID\]/);
  assert.match(method(bridge, 'releaseRecognition'), /self.recognitionEpoch \+= 1/);
});

test('ASR uses live in-memory buffers with partial text; only actual final emits complete', () => {
  const start = method(bridge, 'beginRecording:');
  assert.match(start, /SFSpeechAudioBufferRecognitionRequest new/);
  assert.match(start, /shouldReportPartialResults = YES/);
  assert.match(start, /appendAudioPCMBuffer:buffer/);
  ordered(start, 'recognitionCurrent:operation epoch:epoch', '@"recognition_result"', 'if (result.isFinal)', '@"recognition_complete"');
  assert.doesNotMatch(bridge, /SFSpeechURLRecognitionRequest|AVAudioRecorder|writeToFile|writeToURL/);
  assert.doesNotMatch(method(bridge, 'finishRecognition'), /@"recognition_complete"/);
});

test('finish/cancel are ID-scoped and release stops audio before cancelling task', () => {
  const handling = method(bridge, 'handleVoice:');
  assert.match(handling, /!\[operation isEqualToString:self.recognitionID\]/);
  assert.match(handling, /if \(\[operation isEqualToString:self.recognitionID\]\) \[self cancelRecognition/);
  ordered(method(bridge, 'releaseRecognition'), 'self.recognitionID = nil', '[self stopRecordingAudio]', '[self.recognitionTask cancel]');
  const stop = method(bridge, 'stopRecordingAudio');
  assert.match(stop, /removeTapOnBus:0/);
  assert.match(stop, /endAudio/);
  assert.match(method(bridge, 'finishRecognition'), /8 \* NSEC_PER_SEC/);
});

test('speech chunks preserve Unicode and only the last real utterance completion finishes playback', () => {
  const chunks = method(bridge, 'chunksForText:');
  assert.match(chunks, /NSStringEnumerationByComposedCharacterSequences/);
  assert.match(chunks, /chunk.length >= 500/);
  assert.doesNotMatch(chunks, /substringToIndex/);
  const complete = method(bridge, 'didFinishSpeechUtterance:');
  ordered(complete, 'synthesizer != self.synthesizer', 'utterance != self.utterance', 'self.speechIndex += 1',
    'self.speechIndex < self.speechChunks.count', '[self speakNext]', '@"speech_complete"');
  ordered(method(bridge, 'releaseSpeech'), 'self.speechID = nil', 'old.delegate = nil', 'stopSpeakingAtBoundary:AVSpeechBoundaryImmediate');
});

test('audio cleanup handles background and interruption', () => {
  assert.match(bridge, /UIApplicationDidEnterBackgroundNotification/);
  assert.doesNotMatch(bridge, /UIApplicationWillResignActiveNotification/); // permission dialogs also resign active
  assert.match(bridge, /AVAudioSessionInterruptionNotification/);
  assert.match(bridge, /AVAudioSessionMediaServicesWereResetNotification/);
  assert.match(controller, /viewDidDisappear[\s\S]*stopVoiceForBackground/);
});

test('Objective-C sources and required system frameworks are wired into Xcode build phases', () => {
  for (const name of ['CFNativeProtocol', 'CFPlatformBridge']) {
    read(`app/${name}.m`); read(`app/${name}.h`);
    assert.match(project, new RegExp(`${name}\\.m in Sources \\*/ = \\{isa = PBXBuildFile;`));
    assert.match(project, new RegExp(`${name}\\.m in Sources \\*/,`));
  }
  for (const name of ['Speech', 'AVFoundation', 'UserNotifications']) {
    assert.match(project, new RegExp(`${name}\\.framework in Frameworks \\*/,`));
    assert.match(project, new RegExp(`System/Library/Frameworks/${name}\\.framework`));
  }
});

test('permission descriptions disclose system speech processing without background recording entitlement', () => {
  assert.match(plist, /NSMicrophoneUsageDescription/);
  assert.match(plist, /NSSpeechRecognitionUsageDescription/);
  assert.match(plist, /系统服务可能联网处理音频/);
  assert.doesNotMatch(plist, /UIBackgroundModes/);
  assert.doesNotMatch(project, /DEVELOPMENT_TEAM\s*=|PROVISIONING_PROFILE_SPECIFIER\s*=|CODE_SIGN_IDENTITY\s*=/);
  assert.equal((project.match(/CODE_SIGN_STYLE = Automatic;/g) ?? []).length, 2);
  assert.match(read('app/AppDelegate.m'), /@available\(iOS 13\.0, \*\)/);
  assert.doesNotMatch(read('app/AppDelegate.m'), /NSLog/);
});

test('available host plist parser validates plist and pbxproj syntax without invoking Xcode', { skip: process.platform !== 'darwin' }, () => {
  for (const path of ['app/Info.plist', 'app.xcodeproj/project.pbxproj']) {
    const result = spawnSync('/usr/bin/plutil', ['-lint', fileURLToPath(new URL(path, native))], { encoding: 'utf8' });
    assert.equal(result.status, 0, result.stdout + result.stderr);
  }
});
