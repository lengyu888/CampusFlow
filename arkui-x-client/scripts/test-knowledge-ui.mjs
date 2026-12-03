import './helpers/theme-fixture.mjs';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripThemeTypeScriptTypes as stripTypeScriptTypes } from './helpers/theme-fixture.mjs';
import { test } from 'node:test';
const read=path=>readFileSync(new URL(`../entry/src/main/ets/${path}.ets`,import.meta.url),'utf8');
const strip=source=>source.replace(/^import [^\n]+;\r?\n/gm,'');
const evidence=await import(`data:text/javascript;base64,${Buffer.from(stripTypeScriptTypes(strip(read('utils/EvidencePresentation')))).toString('base64')}`);
const helpers=new Function('publicSourceUrl',stripTypeScriptTypes(strip(read('utils/KnowledgePresentation'))).replace(/^export /gm,'')+'\nreturn {validKnowledgeHit,validKnowledgeSearch,validKnowledgeCatalog,knowledgeEvidence};')(evidence.publicSourceUrl);
const source=read('components/CampusKnowledgePanel');
const code=strip(source.slice(0,source.indexOf('\n  @Builder'))).replace(/^@Component\r?\n/gm,'').replace(/@(State|Prop)\s+|@Watch\('[^']+'\)\s*/g,'').replace('export struct CampusKnowledgePanel','class CampusKnowledgePanel')+'\n}';
const make=new Function('CampusFlowApi','CampusFlowRequestError',...Object.keys(helpers),stripTypeScriptTypes(code)+'\nreturn CampusKnowledgePanel;');
const hit=(extra={})=>({source_id:'hdu.library.remote',title:'校外访问',section:'数据库',url:'https://tsg.hdu.edu.cn/xwfw/list.htm',excerpt:'原文短摘录',summary:'介绍校外访问入口。',reviewed_at:'2026-10-18',school:'杭州电子科技大学',campus:'下沙校区',...extra});
const result=(query='图书馆',extra={})=>({query,status:'found',message:'已收录参考资料',hits:[hit()],evidence:helpers.knowledgeEvidence(hit()),...extra});
const catalog=(extra={})=>({status:'available',groups:[{category_id:'library',title:'图书馆',sources:[hit()]}],...extra});
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return{promise,resolve,reject};};
class RequestError extends Error { constructor(statusCode) { super('request failed'); this.statusCode=statusCode; } }
function fixture(hooks={}){
 const calls=[];class Api{async searchKnowledge(q){calls.push(['search',q]);return hooks.search?hooks.search(q):result(q);}async knowledgeSource(id){calls.push(['source',id]);return hooks.source?hooks.source(id):hit({source_id:id});}
 async knowledgeCatalog(){calls.push(['catalog']);return hooks.catalog?hooks.catalog():catalog();}}
 const Page=make(Api,RequestError,...Object.values(helpers));const page=new Page();page.baseUrl='server';page.token='token';page.campusScope='a|school|campus';page.mode='query';page.aboutToAppear();page.query='图书馆';return{page,calls};
}
test('knowledge validation rejects invented source shapes and distinguishes reviewed references from live data',()=>{
 assert.equal(helpers.validKnowledgeSearch(result(),'图书馆'),true);
 for(const bad of [hit({url:'javascript:alert(1)'}),hit({url:'https://example.com/?token=x'}),hit({reviewed_at:'2026-02-30'}),hit({title:''})])assert.equal(helpers.validKnowledgeHit(bad),false);
 for(const bad of [result('wrong'),result('图书馆',{status:'missing'}),result('图书馆',{hits:[hit(),hit()]}),result('图书馆',{evidence:null})])assert.equal(helpers.validKnowledgeSearch(bad,'图书馆'),false);
 const sources=helpers.knowledgeEvidence(hit());assert.equal(sources[0].kind,'reference');assert.equal(evidence.hasFreshEvidence(sources),false);assert.match(sources[0].note,/核对日期不等于原文发布日期/);
 assert.equal(evidence.evidenceStatus(sources[0]),'reviewed');
 assert.equal(evidence.evidenceSummary(sources),'1 项来源 · 已核对');
});
test('direct knowledge query needs no model request and missing/unsupported are explicit empty results',async()=>{
 for(const status of ['found','missing','unsupported']){
 const f=fixture({search:q=>result(q,{status,hits:status==='found'?[hit()]:[]})});await f.page.search();
 assert.equal(f.page.result.status,status);assert.deepEqual(f.calls,[['search','图书馆']]);assert.equal(f.page.loading,false);
 }
});
test('catalogue accepts an attached PDF citation with no public URL',()=>{
 const pdf=hit({source_id:'hdu-curriculum-2024-se',document_name:'2024级培养方案.pdf',url:null,section:'PDF 第29页'});
 assert.equal(helpers.validKnowledgeHit(hit({document_name:null})),true);
 assert.equal(helpers.validKnowledgeCatalog(catalog({groups:[{category_id:'curriculum',title:'培养方案',sources:[pdf]}]})),true);
 assert.equal(helpers.validKnowledgeHit({...pdf,document_name:'../record.pdf'}),false);
 assert.equal(helpers.validKnowledgeHit({...pdf,document_name:undefined}),false);
 const citations=helpers.knowledgeEvidence(pdf);
 assert.equal(citations[0].url,null);
 assert.match(citations[0].note,/2024级培养方案\.pdf.*PDF 第29页/);
 assert.equal(evidence.evidenceSummary(citations),'1 项来源 · 已核对');
});
test('blank and excessive Unicode queries retain the draft and never query; network failure is not no-hit',async()=>{
 const f=fixture({search:()=>{throw Error('raw private diagnostic');}});
 for(const text of ['   ','🙂'.repeat(201)]){f.page.query=text;await f.page.search();assert.equal(f.page.query,text);assert.equal(f.calls.length,0);}
 f.page.query='🙂'.repeat(200);await f.page.search();assert.equal(f.calls.length,1);assert.equal(f.page.result,null);assert.match(f.page.message,/不能当作没有/);assert.doesNotMatch(f.page.message,/private/);
});
test('hidden or changed-campus query response cannot reappear on return',async()=>{
 const old=deferred(),f=fixture({search:()=>old.promise});const query=f.page.search();f.page.active=false;f.page.activityChanged();f.page.active=true;
 old.resolve(result());await query;assert.equal(f.page.result,null);assert.equal(f.page.loading,false);
 const pending=deferred(),g=fixture({search:()=>pending.promise});const loading=g.page.search();g.page.campusScope='b';g.page.scopeChanged();pending.resolve(result());await loading;
 assert.equal(g.page.result,null);assert.equal(g.page.query,'');
});
test('source detail must match a current exact source ID; stale source fetch never replaces a later query',async()=>{
 const old=deferred(),f=fixture({source:()=>old.promise});await f.page.search();const detail=f.page.openSource(hit().source_id);
 f.page.query='新的查询';await f.page.search();old.resolve(hit());await detail;assert.equal(f.page.source,null);
 const wrong=fixture({source:()=>hit({source_id:'other'})});await wrong.page.search();await wrong.page.openSource(hit().source_id);
 assert.equal(wrong.page.source,null);assert.match(wrong.page.sourceMessage,/已收录的出处暂未读取/);
 const good=fixture();await good.page.search();await good.page.openSource(hit().source_id);assert.equal(good.page.source.source_id,hit().source_id);
 good.page.closeSource();assert.equal(good.page.source,null);await good.page.openSource('not-in-results');assert.equal(good.calls.length,2);
});
test('source lookup replacement, close and disposal invalidate in-flight reads while preserving query text',async()=>{
 const pending=deferred(),f=fixture({source:()=>pending.promise});await f.page.search();const loading=f.page.openSource(hit().source_id);f.page.closeSource();pending.resolve(hit());await loading;assert.equal(f.page.source,null);
 const read=deferred(),g=fixture({search:()=>read.promise});const search=g.page.search();g.page.aboutToDisappear();read.resolve(result());await search;assert.equal(g.page.result,null);assert.equal(g.page.query,'图书馆');
});
test('Campus and Agent use the shared evidence component without claiming live university page checks',()=>{
 assert.match(read('pages/CampusPage'),/CampusKnowledgePanel\(\{ baseUrl: this.baseUrl, token: this.token, campusScope: this.campusIdentity\(\), active: this.active && this.knowledgeExpanded \}\)/);
 assert.match(source,/查看摘录与出处/);assert.match(source,/EvidencePanel\(\{ evidence: this.result.evidence/);
 assert.match(read('pages/AgentPage'),/ReplyToolDetails\(\{ tools:/);
 assert.match(read('components/ReplyToolDetails'),/EvidencePanel\(\{ evidence: item.evidence \?\? \[\], active: this.active/);
});


test('examples never send automatically and preserve an existing query until explicit replacement',()=>{
 const f=fixture();f.page.query='我的原问题';f.page.chooseExample('校外怎么访问图书馆数据库');assert.equal(f.page.query,'我的原问题');assert.equal(f.calls.length,0);
 f.page.applyExample();assert.equal(f.page.query,'校外怎么访问图书馆数据库');assert.equal(f.calls.length,0);assert.equal(f.page.pendingExample,'');
 f.page.chooseExample('校园网络资源使用说明');f.page.scopeChanged();assert.equal(f.page.pendingExample,'');assert.equal(f.page.query,'');
});

test('reviewed draft attachment retains its version and Word chapter in campus and reply evidence',()=>{
 const draft=hit({source_id:'hdu-cs-assessment-draft-weights',title:'计算机学院综测征求意见稿',url:null,
   document_name:'计算机学院综测征求意见稿.docx',section:'2026 年 11 月征求意见稿 · 第四章'});
 assert.equal(helpers.validKnowledgeHit(draft),true);
 assert.equal(helpers.validKnowledgeHit({...draft,document_name:'../征求意见稿.docx'}),false);
 const [source]=helpers.knowledgeEvidence(draft);
 assert.match(source.note,/本地 DOCX 附件：计算机学院综测征求意见稿\.docx；原文分节：.*第四章/);
 assert.equal(evidence.evidenceStatus(source),'reviewed');
 assert.equal(evidence.evidenceStatus({...source,note:source.note.replace('DOCX','PDF')}),'unverified');
});

test('source details distinguish reviewed date from unknown publication date and live validity',()=>{
 assert.match(source,/整理核对日期/);assert.match(source,/原文发布日期：资料未提供/);assert.match(source,/不代表实时状态/);
});

test('catalog validation accepts supported empty coverage and rejects duplicate IDs and unsafe source URLs',()=>{
 const group=catalog().groups[0];
 assert.equal(helpers.validKnowledgeCatalog(catalog()),true);
 assert.equal(helpers.validKnowledgeCatalog(catalog({groups:[]})),true);
 assert.equal(helpers.validKnowledgeCatalog(catalog({status:'unsupported',groups:[]})),true);
 for(const bad of [catalog({status:'unsupported'}),catalog({groups:[group,group]}),
   catalog({groups:[group,{...group,category_id:'network'}]}),catalog({groups:[{...group,sources:[hit({url:'http://tsg.hdu.edu.cn/'})]}]})]) {
   assert.equal(helpers.validKnowledgeCatalog(bad),false);
 }
});

test('catalog opens the first group, displays selected sources and keeps search drafts across modes',async()=>{
 const {page,calls}=fixture();
 await page.loadCatalog();assert.equal(page.openCategory,'library');
 assert.equal(page.catalogSize(),1);assert.deepEqual(calls,[['catalog']]);
 page.switchMode('catalog');page.chooseCatalogSource(hit());assert.equal(page.source.source_id,hit().source_id);
 page.chooseCatalogSource(hit());assert.equal(page.source,null);
 page.toggleCategory('library');assert.equal(page.openCategory,'');
 page.switchMode('query');assert.equal(page.query,'图书馆');assert.equal(page.source,null);
});

test('catalog ignores a hidden-scope response and an older backend still supports question search',async()=>{
 const pending=deferred(),f=fixture({catalog:()=>pending.promise});
 const read=f.page.loadCatalog();f.page.active=false;f.page.activityChanged();pending.resolve(catalog());await read;
 assert.equal(f.page.catalog,null);assert.equal(f.page.catalogLoading,false);
 const older=fixture({catalog:()=>{throw new RequestError(404);}});await older.page.loadCatalog();
 assert.match(older.page.catalogMessage,/尚未提供目录/);
 await older.page.search();assert.equal(older.page.result.status,'found');
});
