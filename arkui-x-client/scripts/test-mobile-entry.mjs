import './helpers/theme-fixture.mjs';
import { focusEntryFixture } from './helpers/focus-entry-fixture.mjs';
import { TaskStatusController, statusIds, statusTask, completeOperation, tick as statusTick } from './helpers/task-status-fixture.mjs';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripThemeTypeScriptTypes as stripTypeScriptTypes } from './helpers/theme-fixture.mjs';
import { test } from 'node:test';
const read = path => readFileSync(new URL(`../entry/src/main/ets/${path}.ets`,import.meta.url),'utf8');
const methods = (source,name) => stripTypeScriptTypes(source.slice(0,source.indexOf('\n  @Builder'))
  .replace(/^import [^\n]+;\r?\n/gm,'').replace(/^@(Entry|Component)\r?\n/gm,'')
  .replace(/@(State|Prop)\s+|@(Watch|StorageLink)\('[^']+'\)\s*/g,'').replace(`export struct ${name}`,`class ${name}`).replace(`struct ${name}`,`class ${name}`)+'\n}\n');
const navigation=await import(`data:text/javascript;base64,${Buffer.from(stripTypeScriptTypes(read('utils/AppNavigation'))).toString('base64')}`);
const names=['createNavigation','currentRoute','selectRoot','openSecondary','backNavigation','isRootRoute','hasBack'];
const {DraftStore}=await import(`data:text/javascript;base64,${Buffer.from(stripTypeScriptTypes(read('utils/DraftStore').replace(/^import \{[\s\S]*?\} from '(?:\.\.\/model\/ApiModels|\.\/OnboardingTimetable)';\r?\n/gm, ''))).toString('base64')}`);
const indexSource=read('pages/Index');
const create=new Function('localHistory','historyScope','CampusFlowApi','AppStorage','AppTheme','Curve','localDrafts','TaskStatusController','timetableOperationId','FocusController','emptyFocusState','localFocus','PlatformFocusClock',...names,
  methods(indexSource,'Index')+'\nreturn Index;');
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return{promise,resolve,reject};};
function setup({activate=async()=>{},statusStart=async(_id,request)=>completeOperation(statusTask(),request,{user_id:'a'})}={}) {
 const calls=[];
 class Api{constructor(base,token){this.base=base;this.token=token;}async planning(){calls.push(['planning',this.base,this.token]);return {tasks:[]};}async logout(){calls.push(['revoke',this.token]);}async startTaskStatus(id,request){calls.push(['status',id,request]);return statusStart(id,request);}}
 const store={activate,clear:async()=>calls.push(['clear-cache']),info:()=>({scope:'cache',displayName:'a',count:0})};
 let draftText;const drafts=new DraftStore({read:async()=>draftText,write:async value=>{draftText=value;},remove:async()=>{draftText=undefined;}});drafts.initialize();
 const Index=create(store,(base,id)=>`${base}|${id}`,Api,{setOrCreate(){}},{motion:()=>0},{EaseOut:0},drafts,TaskStatusController,()=>statusIds.complete,...Object.values(focusEntryFixture().dependencies),...names.map(n=>navigation[n]));
 const page=new Index();page.baseUrl='https://example.test';page.getUIContext=()=>({getHostContext:()=> 'context',animateTo:(_o,f)=>f()});
 return{page,calls};
}
const auth=id=>({access_token:`token-${id}`,user:{user_id:id,display_name:id}});
test('login and foreground changes keep drafts and page updates independent of notification services',async()=>{
 const f=setup({activate:async()=>{throw Error('disk');}});
 await f.page.authenticated(auth('a'));
 assert.equal(f.page.token,'token-a');
 f.page.voiceForeground=false;f.page.foregroundChanged();
 f.page.voiceForeground=true;f.page.foregroundChanged();
 const home=f.page.homeRefresh,plan=f.page.planRefresh;f.page.timetableChanged();
 assert.equal(f.page.homeRefresh,home+1);assert.equal(f.page.planRefresh,plan+1);
 assert.equal(f.calls.some(c=>c[0]==='planning'),false);
});

test('mobile entry offers voice without a notification permission, scheduler or task reminder editor',()=>{
 const manifest=readFileSync(new URL('../entry/src/main/module.json5',import.meta.url),'utf8');
 assert.match(manifest,/ohos\.permission\.MICROPHONE/);
 assert.doesNotMatch(manifest,/PUBLISH_AGENT_REMINDER/);
 assert.doesNotMatch(indexSource+read('pages/ProfilePage')+read('pages/PlanCenterPage')+read('components/TaskScheduleDetails'),
   /ReminderCoordinator|PlatformReminderDriver|reminderState|reminderMinutes|请求通知权限|语音与提醒|提前提醒|系统提醒|刷新核对提醒/);
 assert.match(read('pages/ProfilePage'),/groupHeader\('voice', '语音'/);
 assert.match(read('pages/AgentPage'),/开始语音输入，识别后可编辑，不自动发送/);
 assert.match(read('pages/AgentPage'),/播报这条回答正文/);
});
test('service changes require explicit cleanup while retaining the old authenticated service until confirmation',async()=>{
 const f=setup();await f.page.authenticated(auth('a'));
 f.page.baseUrl='https://other.test';f.page.serviceAddressChanged();
 assert.equal(f.page.token,'token-a');
 assert.equal(f.page.baseUrl,'https://example.test');assert.equal(f.page.serviceBaseUrl(),'https://example.test');
 assert.equal(f.page.pendingServiceUrl,'https://other.test');assert.equal(f.page.pendingLogoutConfirm,true);
 await f.page.confirmAccountExit();assert.equal(f.page.token,'');assert.equal(f.page.baseUrl,'https://other.test');
 assert.equal(f.calls.some(c=>c[0]==='planning'&&c[1]==='https://other.test'),false);
});
test('logout disables saved sign-in before clearing cache and revoking the token',async()=>{
 const f=setup();await f.page.authenticated(auth('a'));f.calls.length=0;
 const logout=f.page.logout();assert.equal(f.page.sessionLogoutBusy,true);await logout;
 assert.equal(f.page.token,'');
 assert.ok(f.calls.some(c=>c[0]==='clear-cache'));assert.ok(f.calls.some(c=>c[0]==='revoke'&&c[1]==='token-a'));
});
test('shared status receipt refreshes pages after tab change; unknown writes keep their pointer without optimistic removal',async()=>{
 for(const success of [true,false]){
  const pending=deferred();const f=setup({statusStart:()=>pending.promise});await f.page.authenticated(auth('a'));
  f.calls.length=0;
  const write=f.page.changeTaskStatus(statusTask());await statusTick();f.page.selectTab(2);
  const home=f.page.homeRefresh,plan=f.page.planRefresh;
  assert.equal(f.calls.filter(c=>c[0]==='status').length,1);
  if(success)pending.resolve(completeOperation(statusTask(),{operation_id:statusIds.complete,kind:'complete',expected_revision:1},{user_id:'a'}));else pending.reject(Error('unknown'));
  await write;
  assert.equal(f.page.homeRefresh,home+(success?1:0));assert.equal(f.page.planRefresh,plan+(success?1:0));
  assert.equal(f.page.taskStatusState.pendingCount,success?0:1);
 }
});
test('shared status controller ignores an old-account write after teardown and Index wires all authoritative mutation sources',async()=>{
 const pending=deferred();const f=setup({statusStart:()=>pending.promise});await f.page.authenticated(auth('a'));
 const home=f.page.homeRefresh;const write=f.page.changeTaskStatus(statusTask());await statusTick();f.page.aboutToDisappear();
 pending.resolve(completeOperation(statusTask(),{operation_id:statusIds.complete,kind:'complete',expected_revision:1},{user_id:'a'}));await write;
 assert.equal(f.page.homeRefresh,home);
 for(const component of ['HomePage','AgentPage','PlanCenterPage']){
  const chunk=indexSource.slice(indexSource.indexOf(`${component}({`));
  assert.match(chunk.slice(0,chunk.indexOf('.visibility')),/onPlanningChanged: \(\) => this.timetableChanged\(\)/);
 }
 assert.match(indexSource,/@Watch\('foregroundChanged'\) @StorageLink\('voiceForeground'\)/);
});
