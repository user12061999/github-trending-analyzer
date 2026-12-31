// Run with: node --test tests/test_discovery_releases_ui.js
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');

class Element {
  constructor(tag='div'){
    this.tag=tag;this.children=[];this._text='';this.value='';this.hidden=false;this.disabled=false;this.style={};
  }
  set textContent(value){this._text=String(value);this.children=[]}
  get textContent(){return this._text+this.children.map(item=>typeof item==='string'?item:item.textContent).join('')}
  append(...items){this.children.push(...items)}
  prepend(...items){this.children.unshift(...items)}
  replaceChildren(...items){this._text='';this.children=items}
  showModal(){this.open=true}
  close(){this.open=false}
  querySelector(){return null}
}
function nodes(element){
  return [element,...element.children.flatMap(item=>typeof item==='string'?[]:nodes(item))];
}
function button(element,text){
  const result=nodes(element).find(item=>item.tag==='button'&&item.textContent===text);
  assert.ok(result,'Missing button: '+text);return result;
}
function deferred(){
  let resolve,reject;const promise=new Promise((done,fail)=>{resolve=done;reject=fail});return {promise,resolve,reject};
}
function surface(){
  const elements=new Map();
  const $=id=>{if(!elements.has(id))elements.set(id,new Element());return elements.get(id)};
  const context={URL,document:{createElement:tag=>new Element(tag),hidden:false,addEventListener(){}},
    setInterval(){},confirm:()=>true};
  return {$,context};
}
function factory(name,file,context){
  const code=readFileSync(path.join(__dirname,'../src/'+file),'utf8');
  return vm.runInNewContext(code+';'+name,context);
}
const source={id:'S1',url:'https://github.com/team/tool',title:'Tool'};
const release={tag:'v2',name:'Version two',url:'https://github.com/team/tool/releases/tag/v2',published_at:'2026-12-29T00:00:00Z'};
function releaseData(updates={}){
  return {supported:true,repo:'team/tool',watch:null,release,local_only:true,
    trial:{version:'v1',tested_at:'2026-12-20',attempt_id:4},
    comparison:{code:'different_version',message:'Tag khác lần thử đã lưu; cần xem lại kết quả.'},...updates};
}
function statusSetup(respond=async()=>releaseData()){
  const h=surface(), calls=[],messages=[],watches=[];
  h.$('dReleaseStatus').hidden=true;
  const api=factory('createDiscoveryReleaseStatus','discovery_releases.js',h.context)({
    $:h.$,request:async payload=>{calls.push(payload);return respond(payload)},status:text=>messages.push(text),
    tracking:{watchRelease(repo,onAdded){watches.push({repo,onAdded})}},
  });
  return {...h,api,calls,messages,watches,panel:h.$('dReleaseStatus')};
}

test('saved-trial release status reads local data and refreshes after explicit watch consent',async()=>{
  let data=releaseData();
  const h=statusSetup(async()=>data);
  h.$('dVersion').value='unsaved draft version';
  await h.api.show(source,8);
  assert.deepEqual(JSON.parse(JSON.stringify(h.calls)),[{action:'release_status',id:8,sid:'S1'}]);
  assert.match(h.panel.textContent,/không dùng bản nháp đang sửa/);
  assert.match(h.panel.textContent,/không gọi GitHub hoặc AI/);
  assert.match(h.panel.textContent,/v1/);
  assert.doesNotMatch(h.panel.textContent,/unsaved draft version/);
  const link=nodes(h.panel).find(item=>item.tag==='a');
  assert.equal(link.href,release.url);assert.equal(link.rel,'noopener noreferrer');
  button(h.panel,'Theo dõi phiên bản').onclick();
  assert.equal(h.watches[0].repo,'team/tool');
  assert.equal(h.calls.length,1,'Opening consent must not send an API request');
  data=releaseData({watch:{id:10,last_checked:1798500000,last_success:1798500000,paused:true,running:false,warning:'Đang giữ dữ liệu cũ.'}});
  await h.watches[0].onAdded();
  assert.equal(h.calls.length,2);
  assert.match(h.panel.textContent,/đang tạm dừng/);
  assert.match(h.panel.textContent,/Đang giữ dữ liệu cũ/);
  await button(h.panel,'Kiểm tra ngay trên GitHub').onclick();
  assert.equal(h.calls[2].action,'track_check');assert.equal(h.calls[2].id,10);
  assert.equal(h.calls[3].action,'release_status');
});

test('release panel labels the current plan separately from the most recent result',async()=>{
  const data=releaseData({plan:{version:'v2',attempt_id:5}});
  const h=statusSetup(async()=>data);
  await h.api.show(source,8);
  assert.match(h.panel.textContent,/Lần thử gần nhất có kết quả · v1/);
  assert.match(h.panel.textContent,/Kế hoạch đã lưu · v2 · Chưa thử/);
  data.trial={version:'',tested_at:'',attempt_id:0};
  data.comparison={code:'no_result',message:'Chưa có kết quả thử để đối chiếu với release đã lưu.'};
  await h.api.refresh();
  assert.doesNotMatch(h.panel.textContent,/Lần thử gần nhất có kết quả/);
  assert.match(h.panel.textContent,/Kế hoạch đã lưu · v2 · Chưa thử/);
  assert.match(h.panel.textContent,/Chưa có kết quả thử/);
});

test('only direct GitHub repositories qualify and unsaved reports do not trigger a status request',async()=>{
  const h=statusSetup();
  for(const url of ['https://github.com/team/tool/issues/1','https://github.com@evil.test/team/tool',
    'https://evil.test/team/tool','javascript:alert(1)','http://github.com/team/tool','https://github.com:8080/team/tool',
    'https://github.com/team-/tool']){
    await h.api.show({...source,url},8);assert.equal(h.panel.hidden,true,url);
  }
  await h.api.show(undefined,8);assert.equal(h.panel.hidden,true);
  await h.api.show({...source,url:'https://www.github.com/Team/Tool.git/'},null);
  assert.equal(h.panel.hidden,false);assert.match(h.panel.textContent,/Lưu báo cáo/);
  assert.equal(h.calls.length,0);
  button(h.panel,'Theo dõi phiên bản').onclick();assert.equal(h.watches[0].repo,'team/tool');
});

test('old source responses and watch callbacks cannot replace a newer selection or project reset',async()=>{
  const first=deferred(),second=deferred();
  const h=statusSetup(payload=>payload.sid==='S1'?first.promise:second.promise);
  const pending=h.api.show(source,8);
  const newer=h.api.show({id:'S2',url:'https://github.com/team/other'},9);
  second.resolve(releaseData({repo:'team/other',trial:{version:'new selection'}}));await newer;
  first.resolve(releaseData({trial:{version:'old selection'}}));await pending;
  assert.match(h.panel.textContent,/new selection/);assert.doesNotMatch(h.panel.textContent,/old selection/);
  button(h.panel,'Theo dõi phiên bản').onclick();
  h.api.reset();await h.watches[0].onAdded();
  assert.equal(h.calls.length,2);assert.equal(h.panel.hidden,true);
  const later=deferred();
  const resetCase=statusSetup(()=>later.promise);
  const loading=resetCase.api.show(source,8);resetCase.api.reset();
  later.resolve(releaseData());await loading;
  assert.equal(resetCase.panel.hidden,true);assert.equal(resetCase.panel.textContent,'');
});

test('release links reject other hosts, credentials and other repositories; tag text stays literal',async()=>{
  const tag='<img src=x onerror=alert(1)>';
  for(const url of ['javascript:alert(1)','https://github.com.evil.test/team/tool/releases/tag/v2',
    'https://user@github.com/team/tool/releases/tag/v2','https://github.com/other/tool/releases/tag/v2',
    'https://github.com:8080/team/tool/releases/tag/v2']){
    const h=statusSetup(async()=>releaseData({release:{...release,tag,url}}));await h.api.show(source,8);
    const link=nodes(h.panel).find(item=>item.tag==='a');
    assert.equal(link.href,undefined,url);assert.equal(link.textContent,tag);
  }
});

test('release notes remain collapsed literal text and mark truncation and an unknown trial date',async()=>{
  const body='# Changes\n<script>alert(1)</script>\n[bad](javascript:alert(1))';
  const snapshot={...release,body,body_truncated:true};
  const h=statusSetup(async()=>releaseData({release:snapshot,trial:{version:'v1',tested_at:''}}));
  await h.api.show(source,8);
  assert.match(h.panel.textContent,/Chưa ghi ngày thử/);
  const details=nodes(h.panel).find(item=>item.tag==='details');
  assert.ok(details);assert.notEqual(details.open,true);
  const text=nodes(details).find(item=>item.tag==='pre');assert.equal(text.textContent,body);
  assert.equal(text.style.whiteSpace,'pre-wrap');
  assert.match(details.textContent,/đã được rút gọn/);
  const full=nodes(details).find(item=>item.tag==='a');assert.equal(full.href,release.url);
  assert.equal(full.textContent,'Đọc đầy đủ trên GitHub ↗');
  const tracking=trackingSetup([{id:10,kind:'release',repo:'team/tool',release:snapshot,
    interval_hours:24,last_checked:1,last_success:1,next_check:2,paused:true,running:false,unread:0}]);
  await tracking.api.render();
  const savedNotes=nodes(tracking.$('dWatchList')).find(item=>item.tag==='details');
  assert.notEqual(savedNotes.open,true);assert.equal(nodes(savedNotes).find(item=>item.tag==='pre').textContent,body);
  assert.match(savedNotes.textContent,/đã được rút gọn/);
});

function trackingSetup(items=[],getItem,respond){
  const h=surface(),calls=[],messages=[],restored=[],shown=[],saved=[];
  const store={follow:[],history:[]};
  const config={query:'Find texture tools',sources:['github'],mode:'quick',use:true};
  h.$('dInterval').options=['0','6','24','168'].map(value=>({value}));
  h.$('dTracking').hidden=true;h.$('dProfile').value='Private Unity profile';
  const api=factory('createDiscoveryTracking','discovery_tracking.js',h.context)({
    $:h.$,request:async payload=>{
      calls.push(payload);
      if(respond)return respond(payload);
      if(payload.action==='track_list')return {items,unread:0};
      return {item:getItem?await getItem(payload):items[0]};
    },
    load:key=>store[key]||[],save(key,value){saved.push(key);store[key]=value;return true},
    status:text=>messages.push(text),restore:cfg=>restored.push(cfg),
    showResults:(rows,item)=>shown.push({rows,item}),labels:{github:'GitHub'},
    same:(a,b)=>a.query===b.query,settings:()=>config,
  });
  return {...h,api,calls,messages,restored,shown,saved,store,config};
}

test('release consent defaults daily, excludes browser-only follow and sends only the repo config',async()=>{
  const h=trackingSetup();let added=0;
  h.api.watchRelease('Team/Tool',()=>{added++});
  assert.equal(h.$('dWatchDialog').open,true);assert.equal(h.$('dInterval').value,'24');
  assert.equal(h.$('dInterval').options[0].disabled,true);
  assert.equal(h.$('dInterval').options[0].hidden,true);
  assert.match(h.$('dWatchConsent').textContent,/không gửi báo cáo, kết quả thử hoặc hồ sơ/);
  assert.match(h.$('dWatchConsent').textContent,/Không dùng AI/);
  assert.equal(h.calls.length,0);
  h.$('dInterval').value='0';h.$('dInterval').onchange();
  assert.equal(h.$('dInterval').value,'24');
  await h.$('dConfirmWatch').onclick();
  const payload=h.calls.find(item=>item.action==='track_add');
  assert.deepEqual(JSON.parse(JSON.stringify(payload)),{action:'track_add',kind:'release',repo:'team/tool',interval_hours:24});
  assert.equal(added,1);assert.equal(h.saved.length,0);
  h.$('dFollow').onclick();
  assert.equal(h.$('dWatchTitle').textContent,'Theo dõi truy vấn');
  assert.equal(h.$('dInterval').value,'0');assert.equal(h.$('dInterval').options[0].disabled,false);
  assert.equal(h.$('dInterval').options[0].hidden,false);
  await h.$('dConfirmWatch').onclick();
  assert.equal(h.store.follow.length,1);assert.equal(h.store.follow[0].query,h.config.query);
});

test('release tracking cards show their own changes and preserve query-only actions on query cards',async()=>{
  const common={interval_hours:24,paused:true,running:false,next_check:1798600000,last_checked:1798500000,
    last_success:1798500000,read_through:0,last_event:1,unread:1,warning:'GitHub unavailable; retained snapshot.'};
  const watched={...common,id:10,kind:'release',repo:'team/tool',release};
  const query={...common,id:11,query:'Texture tools',sources:['github'],mode:'quick',profile:'',results:[{title:'Tool'}],events:[]};
  const event={id:1,at:1798500000,kind:'release_changed',detail:'Tag hoặc ghi chú phát hành đã đổi.',
    release:{...release,url:'javascript:alert(1)',body:'Historical <script>notes</script>'}};
  const h=trackingSetup([watched,query],payload=>payload.id===10?{...watched,events:[event]}:query);
  await h.api.render();
  const [releaseCard,queryCard]=h.$('dWatchList').children;
  assert.ok(releaseCard.textContent.includes('Theo dõi phiên bản · team/tool'));
  assert.match(releaseCard.textContent,/GitHub unavailable/);
  const titles=nodes(releaseCard).filter(item=>item.tag==='button').map(item=>item.textContent);
  assert.deepEqual(titles,['Thay đổi','Kiểm tra ngay','Tiếp tục','Xóa lịch']);
  await button(releaseCard,'Thay đổi').onclick();
  assert.match(releaseCard.textContent,/Tag hoặc ghi chú phát hành đã đổi/);
  const eventLink=nodes(releaseCard).filter(item=>item.tag==='a').at(-1);
  assert.equal(eventLink.href,undefined);
  const history=nodes(releaseCard).filter(item=>item.tag==='details').at(-1);
  assert.equal(nodes(history).find(item=>item.tag==='pre').textContent,event.release.body);
  assert.equal(h.restored.length,0);assert.equal(h.shown.length,0);
  await button(queryCard,'Xem kết quả').onclick();await button(queryCard,'Khôi phục truy vấn').onclick();
  assert.equal(h.shown.length,1);assert.equal(h.restored.length,1);
  assert.equal(h.restored[0].id,11);
});

test('pending tracking actions and old controls cannot alter a reset project',async()=>{
  const pending=deferred();
  const query={id:11,query:'Texture tools',sources:['github'],mode:'quick',profile:'',
    interval_hours:24,paused:true,running:false,results:[{title:'Old result'}],events:[]};
  const h=trackingSetup([query],()=>pending.promise);
  await h.api.render();
  const oldCard=h.$('dWatchList').children[0], oldRestore=button(oldCard,'Khôi phục truy vấn');
  const loading=button(oldCard,'Xem kết quả').onclick();
  h.api.reset();pending.resolve(query);await loading;await oldRestore.onclick();
  assert.equal(h.shown.length,0);assert.equal(h.restored.length,0);
  assert.equal(h.$('dWatchList').textContent,'');
  assert.deepEqual(h.calls.map(item=>item.action),['track_list','track_get']);
});

test('a completed or failed old consent request leaves a newer dialog untouched',async()=>{
  for(const fails of [false,true]){
    const pending=deferred();let added=0;
    const h=trackingSetup([],null,payload=>payload.action==='track_add'?pending.promise:{items:[],unread:0});
    h.api.watchRelease('team/tool',()=>{added++});
    const loading=h.$('dConfirmWatch').onclick();
    h.api.reset();h.api.watchRelease('team/other',()=>{});
    if(fails)pending.reject(Error('Old project failure'));else pending.resolve({item:{id:10}});
    await loading;
    assert.equal(h.$('dWatchDialog').open,true);
    assert.equal(h.$('dWatchQuery').textContent,'team/other');
    assert.equal(h.$('dWatchError').textContent,'');assert.equal(h.$('dConfirmWatch').disabled,false);
    assert.equal(added,0);assert.equal(h.messages.filter(Boolean).length,0);
    assert.deepEqual(h.calls.map(item=>item.action),['track_add']);
  }
});

test('polling preserves expanded release notes and discards older list responses',async()=>{
  const pending=[];let immediate=true;
  const watched={id:10,kind:'release',repo:'team/tool',release,interval_hours:24,paused:true,running:false};
  const h=trackingSetup([],null,()=>{
    if(immediate)return {items:[watched],unread:0};
    const call=deferred();pending.push(call);return call.promise;
  });
  h.$('dTracking').hidden=false;await h.api.render();
  const original=h.$('dWatchList').children[0];
  let checked='';h.$('dWatchList').querySelector=selector=>{checked=selector;return original};
  immediate=false;
  const older=h.api.counts(), newer=h.api.counts();
  pending[1].resolve({items:[{...watched,unread:2}],unread:2});await newer;
  pending[0].resolve({items:[],unread:0});await older;
  assert.match(checked,/details\[open\]/);
  assert.equal(h.$('dWatchList').children[0],original);
  assert.equal(h.$('dUnread').textContent,'2 mới');assert.equal(h.$('dWatchesCount').textContent,'1');
});

test('polling cannot supersede an explicit render or leave visible query controls inert',async()=>{
  const query={id:11,query:'Texture tools',sources:['github'],mode:'quick',profile:'',
    interval_hours:24,paused:true,running:false,results:[{title:'Tool'}],events:[]};
  const response={items:[query],unread:0}, pending=[];let immediate=true;
  const h=trackingSetup([],null,payload=>{
    if(payload.action!=='track_list')return {item:query};
    if(immediate)return response;
    const call=deferred();pending.push(call);return call.promise;
  });
  h.$('dTracking').hidden=false;h.store.follow=[{query:'Manual tools',sources:['github'],mode:'quick'}];
  await h.api.render();immediate=false;
  const oldCount=h.api.counts(), refreshing=h.api.render();
  pending[0].resolve(response);await oldCount;
  const requestCount=h.calls.length;await h.api.counts();
  assert.equal(h.calls.length,requestCount,'Polling waits until the explicit render has finished');
  pending[1].resolve(response);await refreshing;
  const current=h.$('dWatchList').children[0];
  await button(current,'Xem kết quả').onclick();
  await button(current,'Khôi phục truy vấn').onclick();
  await button(h.$('dManualList'),'Khôi phục').onclick();
  assert.equal(h.shown.length,1);
  assert.deepEqual(h.restored.map(item=>item.query),['Texture tools','Manual tools']);
  assert.equal(h.calls.at(-1).action,'track_get');
});
