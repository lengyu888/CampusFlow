import assert from 'node:assert/strict';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
const script=fileURLToPath(new URL('./build-native.mjs',import.meta.url));
for(const [platform,target] of [['harmony','hap'],['android','apk'],['ios','ios']]){
 test(`${platform} default is dry-run and never invokes configured fake CLI`,()=>{
  const result=spawnSync(process.execPath,[script,platform],{encoding:'utf8',env:{...process.env,CAMPUSFLOW_ACE_BIN:'/missing-native-cli'}});
  assert.equal(result.status,0);assert.match(result.stdout,new RegExp(`ace build ${target} --debug`));assert.match(result.stdout,/未调用任何原生工具/);
  if(platform==='android')assert.match(result.stdout,/--target-platform arm64,arm,x86_64/);
  if(platform==='ios')assert.match(result.stdout,/--nosign/);
 });
}
test('invalid target and unsupported options fail before any tool execution',()=>{
 for(const args of [['deploy'],['android','--install'],['ios','--device']]){
  const result=spawnSync(process.execPath,[script,...args],{encoding:'utf8'});assert.equal(result.status,2);
 }
});
test('explicit execute with missing preconfigured CLI fails without installing anything',()=>{
 const result=spawnSync(process.execPath,[script,'android','--execute'],{encoding:'utf8',env:{...process.env,CAMPUSFLOW_ACE_BIN:'/missing-native-cli'}});
 assert.equal(result.status,2);assert.match(result.stderr,/现有工具不存在/);
});

test('Android requires ACE success and a nonempty APK before recording a build', t => {
 const root = mkdtempSync(join(tmpdir(), 'campusflow-android-build-'));
 t.after(() => rmSync(root, {recursive:true, force:true}));
 for (const path of ['scripts/build-native.mjs', 'scripts/helpers/host-command.mjs',
  'build-profile.json5', 'entry/src/main/module.json5', '.arkui-x/arkui-x-config.json5']) {
  const destination = join(root, path);
  mkdirSync(dirname(destination), {recursive:true});
  copyFileSync(join(dirname(script), '..', path), destination);
 }
 const cli = join(root, process.platform === 'win32' ? 'ace.cmd' : 'ace');
 const apk = '.arkui-x/android/app/build/outputs/apk/debug/app-debug.apk';
 const receipt = join(root, '.native-build-android.local.json');
 const run = message => {
  writeFileSync(cli, process.platform === 'win32'
   ? `@echo off\r\nif "%~1"=="--version" (echo synthetic-ace&exit /b 0)\r\necho ${message}\r\n`
   : `#!/bin/sh\nif [ "$1" = --version ]; then echo synthetic-ace; exit 0; fi\necho '${message}'\n`,
  {mode:0o755});
  return spawnSync(process.execPath, [join(root, 'scripts/build-native.mjs'), 'android', '--execute'], {
   encoding:'utf8', env:{...process.env, CAMPUSFLOW_ACE_BIN:cli}
  });
 };
 assert.equal(run('APK file built successfully.').status, 1);
 mkdirSync(dirname(join(root, apk)), {recursive:true});
 writeFileSync(join(root, apk), 'fixture only');
 assert.equal(run('Build apk failed.').status, 1);
 assert.equal(run('APK file built successfully.').status, 0);
 assert.equal(JSON.parse(readFileSync(receipt, 'utf8')).artifact, apk);
});
