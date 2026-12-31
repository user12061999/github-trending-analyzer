// Run with: node --test tests/test_discovery_review_ui.js
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const path=require('node:path');
const {test}=require('node:test');
const vm=require('node:vm');

class Element{
  constructor(tag='div'){this.tag=tag;this.children=[];this._text='';this.value='';this.style={};this.dataset={};this.hidden=false;this.disabled=false}
  set textContent(value){this._text=String(value);this.children=[]}
  get textContent(){return this._text+this.children.map(item=>typeof item==='string'?item:item.textContent).join('')}
  append(...items){this.children.push(...items)}
  replaceChildren(...items){this._text='';this.children=items}
  focus(){this.focused=true}
  setAttribute(name,value){this[name]=value}
}
function nodes(el){return [el,...el.children.flatMap(item=>typeof item==='string'?[]:nodes(item))]}
function button(el,text){const result=nodes(el).find(item=>item.tag==='button'&&item.textContent===text);assert.ok(result,'Missing '+text);return result}
function deferred(){let resolve,reject;const promise=new Promise((done,fail)=>{resolve=done;reject=fail});return {promise,resolve,reject}}
function surface(){
  const elements=new Map(),$=id=>{if(!elements.has(id))elements.set(id,new Element());return elements.get(id)};
  return {$,context:{URL,structuredClone,document:{createElement:tag=>new Element(tag)},confirm:()=>true}};
}
function factory(name,file,context){return vm.runInNewContext(readFileSync(path.join(__dirname,'../src/'+file),'utf8')+';'+name,context)}
function plain(value){return JSON.parse(JSON.stringify(value))}
function item(overrides={}){
  return {note_id:8,sid:'S1',report_title:'Texture tooling',title:'Tool',repo:'team/tool',
    trial:{version:'v1',tested_at:'2026-12-20',attempt_id:4,outcome:'success',verified:true,environment:{runtime:'Unity',platform:'WebGL',device:'Desktop'}},
    release:{tag:'v2',name:'Version 2',url:'https://github.com/team/tool/releases/tag/v2',published_at:'2026-12-29T00:00:00Z'},
    comparison:{code:'different_version',message:'Tag khác lần thử có kết quả.',published_after_trial:true},
    watch:{id:10,paused:true,warning:'Giữ bản đọc thành công trước.',last_checked:1798500000,last_success:1798400000},...overrides};
}
function page(items=[item()],total=items.length,next_offset=null,offset=0){return {items,total,offset,next_offset,local_only:true}}
function setup(respond=()=>page(),canOpen=()=>true){
  const h=surface(),calls=[],messages=[],opened=[];
  const api=factory('createDiscoveryReview','discovery_review.js',h.context)({
    $:h.$,request:async payload=>{calls.push(payload);return respond(payload)},status:value=>messages.push(value),canOpen,
    openNote:(...args)=>{opened.push(args)},
  });
  return {...h,api,calls,messages,opened,list:h.$('dReviewList')};
}

test('queue reads only local data and presents saved trial, environment, release and warning literally',async()=>{
  const row=item({report_title:'<script>report</script>',title:'<img src=x>',
    comparison:{message:'[unsafe](javascript:alert(1))'},release:{...item().release,tag:'<b>v2</b>',url:'javascript:alert(1)'}});
  const h=setup(()=>page([row]));await h.api.render();
  assert.deepEqual(plain(h.calls),[{action:'review_list'}]);
  assert.ok(h.list.textContent.includes('<script>report</script>'));assert.match(h.list.textContent,/<img src=x>/);
  assert.match(h.list.textContent,/Lần thử gần nhất có kết quả/);assert.match(h.list.textContent,/Ngày thử 2026-12-20/);
  assert.match(h.list.textContent,/Thành công · Đã kiểm chứng/);assert.match(h.list.textContent,/Unity · WebGL · Desktop/);
  assert.match(h.list.textContent,/Lịch đang tạm dừng/);assert.match(h.list.textContent,/Giữ bản đọc thành công trước/);
  const link=nodes(h.list).find(el=>el.tag==='a');assert.equal(link.href,undefined);assert.equal(link.textContent,'<b>v2</b>');
  assert.equal(h.$('dReviewStatus').textContent,'1/1 mục · Chỉ đọc dữ liệu trên máy.');
  assert.equal(h.$('dReviewCount').textContent,'1');assert.equal(h.$('dReviewMore').hidden,true);
});

test('pagination retries the same offset after errors, ignores duplicate clicks and keeps exact totals',async()=>{
  const second=deferred();let retry=false;
  const h=setup(payload=>{
    if(!payload.offset)return page([item()],3,1);
    if(!retry)return second.promise;
    return page([item({note_id:9}),item({note_id:10})],3,null,1);
  });
  await h.api.render();const loading=h.$('dReviewMore').onclick();await h.$('dReviewMore').onclick();
  assert.equal(h.calls.length,2);assert.equal(h.$('dReviewMore').disabled,true);
  second.reject(Error('Local database busy'));await loading;
  assert.match(h.$('dReviewStatus').textContent,/Local database busy/);assert.equal(h.list.children.length,1);
  assert.equal(h.$('dReviewMore').textContent,'Thử lại');assert.equal(h.$('dReviewMore').disabled,false);
  retry=true;await h.$('dReviewMore').onclick();
  assert.deepEqual(h.calls.map(call=>call.offset),[undefined,1,1]);
  assert.equal(h.list.children.length,3);assert.ok(h.$('dReviewStatus').textContent.includes('3/3 mục'));
  assert.equal(h.$('dReviewMore').hidden,true);
});

test('a failed initial page can be retried without an offset',async()=>{
  let failed=true;const h=setup(()=>{if(failed)throw Error('Unavailable');return page()});
  await h.api.render();assert.equal(h.list.children.length,0);assert.equal(h.$('dReviewMore').hidden,false);
  failed=false;await h.$('dReviewMore').onclick();
  assert.deepEqual(plain(h.calls),[{action:'review_list'},{action:'review_list'}]);assert.equal(h.list.children.length,1);
});

test('pagination reloads a changed same-total snapshot from the first page without retaining stale rows',async()=>{
  const before='a'.repeat(64),after='b'.repeat(64);let step=0;
  const h=setup(()=>{
    step++;
    if(step===1)return {...page([item({title:'Removed source'}),item({note_id:9,title:'Old nine'})],3,2),snapshot:before};
    if(step===2)return {...page([item({note_id:9,title:'Updated nine'}),item({note_id:10,title:'New ten'})],3,2),snapshot:after};
    return {...page([item({note_id:11,title:'New eleven'})],3,null,2),snapshot:after};
  });
  await h.api.render();await h.$('dReviewMore').onclick();
  assert.deepEqual(plain(h.calls[1]),{action:'review_list',offset:2,snapshot:before});
  assert.equal(h.list.children.length,2);assert.match(h.list.textContent,/Updated nine/);assert.match(h.list.textContent,/New ten/);
  assert.doesNotMatch(h.list.textContent,/Removed source|Old nine/);
  assert.match(h.$('dReviewStatus').textContent,/Danh sách đã thay đổi; đã tải lại từ đầu/);
  assert.ok(h.$('dReviewStatus').textContent.includes('2/3 mục'));
  await h.$('dReviewMore').onclick();
  assert.deepEqual(plain(h.calls[2]),{action:'review_list',offset:2,snapshot:after});
  assert.equal(h.list.children.length,3);assert.match(h.list.textContent,/New eleven/);
  assert.ok(h.$('dReviewStatus').textContent.includes('3/3 mục'));assert.equal(h.$('dReviewMore').hidden,true);
});

test('pagination replaces a shrinking queue instead of reporting stale rows as a complete total',async()=>{
  const before='a'.repeat(64),after='c'.repeat(64);let step=0;
  const h=setup(()=>++step===1?{...page([item({title:'Resolved source'})],2,1),snapshot:before}:
    {...page([item({note_id:9,title:'Remaining source'})],1),snapshot:after});
  await h.api.render();await h.$('dReviewMore').onclick();
  assert.deepEqual(plain(h.calls[1]),{action:'review_list',offset:1,snapshot:before});
  assert.equal(h.list.children.length,1);assert.match(h.list.textContent,/Remaining source/);assert.doesNotMatch(h.list.textContent,/Resolved source/);
  assert.equal(h.$('dReviewCount').textContent,'1');assert.equal(h.$('dReviewMore').hidden,true);
  assert.ok(h.$('dReviewStatus').textContent.includes('1/1 mục'));
  assert.match(h.$('dReviewStatus').textContent,/Danh sách đã thay đổi; đã tải lại từ đầu/);
});

test('counts never repaints cards and cannot supersede an explicit render',async()=>{
  const oldCount=deferred(),fresh=deferred();let calls=0;
  const h=setup(()=>{calls++;return calls===1?page():calls===2?oldCount.promise:fresh.promise});
  await h.api.render();const original=h.list.children[0];
  const pendingCount=h.api.counts(),rendering=h.api.render();await h.api.counts();
  assert.equal(h.calls.length,3);
  oldCount.resolve(page([],0));await pendingCount;
  fresh.resolve(page());await rendering;assert.equal(h.$('dReviewCount').textContent,'1');
  assert.notEqual(h.list.children[0],original);
  const stable=h.list.children[0];await h.api.counts();assert.equal(h.list.children[0],stable);
});

test('reset and a newer render discard stale pages, errors and callbacks',async()=>{
  const first=deferred(),second=deferred();let count=0;
  const h=setup(()=>++count===1?first.promise:second.promise);
  const old=h.api.render(),fresh=h.api.render();second.resolve(page([item({title:'New source'})]));await fresh;
  first.resolve(page([item({title:'Old source'})]));await old;
  assert.match(h.list.textContent,/New source/);assert.doesNotMatch(h.list.textContent,/Old source/);
  const oldButton=button(h.list,'Mở kết quả thử');h.api.reset();await oldButton.onclick();
  assert.equal(h.calls.length,2);assert.equal(h.opened.length,0);assert.equal(h.list.textContent,'');
  const failed=deferred(),reset=setup(()=>failed.promise),pending=reset.api.render();
  reset.api.reset();failed.reject(Error('Old project'));await pending;
  assert.equal(reset.$('dReviewStatus').textContent,'');assert.equal(reset.$('dReviewRefresh').disabled,false);
});

test('opening respects unsaved permission and suppresses duplicate or late project opens',async()=>{
  let allowed=false,checks=0;const pending=deferred();
  const h=setup(payload=>payload.action==='review_list'?page():pending.promise,()=>{checks++;return allowed});
  await h.api.render();const open=button(h.list,'Mở kết quả thử'),draft=button(h.list,'Tạo bản nháp thử lại');
  await open.onclick();assert.equal(h.calls.length,1);assert.equal(checks,1);
  allowed=true;const loading=open.onclick();await open.onclick();await draft.onclick();
  assert.equal(h.calls.length,2);assert.equal(checks,2);
  h.api.reset();pending.resolve({item:{id:8,sources:[{id:'S1'}]}});await loading;assert.equal(h.opened.length,0);
});

test('normal open fetches the current saved report and identifies the compared attempt',async()=>{
  const note={id:8,title:'Current report',sources:[{id:'S1'}]};
  const h=setup(payload=>payload.action==='review_list'?page():{item:note});await h.api.render();
  await button(h.list,'Mở kết quả thử').onclick();
  assert.deepEqual(plain(h.calls),[{action:'review_list'},{action:'get',id:8}]);
  assert.deepEqual(plain(h.opened),[[note,'S1',null,4]]);
});

test('resuming a matching plan opens the saved source unchanged, with no duplicate draft',async()=>{
  const plan={version:'v2',attempt_id:7},row=item({plan});
  const note={id:8,sources:[{id:'S1',...plan,outcome:'untried',notes:'Keep my setup',
    environment:{device:'Test device'},measurements:[{name:'Size',unit:'MB',before:6,after:4}]}]};
  const original=plain(note);
  const h=setup(payload=>payload.action==='review_list'?page([row]):{item:note});
  await h.api.render();
  assert.match(h.list.textContent,/Kế hoạch đã lưu · v2 · Chưa thử/);
  assert.doesNotMatch(h.list.textContent,/Tạo bản nháp thử lại/);
  await button(h.list,'Tiếp tục lần thử').onclick();
  assert.deepEqual(plain(h.calls),[{action:'review_list'},{action:'get',id:8}]);
  assert.deepEqual(plain(h.opened),[[original,'S1',null,null]]);
  await button(h.list,'Mở kết quả thử').onclick();
  assert.deepEqual(plain(h.opened.at(-1)),[original,'S1',null,4]);
});

test('a plan for another version can be resumed or replaced by a new draft, with stale controls blocked',async()=>{
  const plan={version:'v1.1',attempt_id:7},row=item({plan});
  const source={id:'S1',...plan,outcome:'untried'},note={id:8,sources:[source]};
  const current={supported:true,repo:row.repo,watch:row.watch,release:row.release,trial:row.trial,plan};
  const h=setup(payload=>payload.action==='review_list'?page([row]):payload.action==='get'?{item:note}:current);
  await h.api.render();
  const resume=button(h.list,'Tiếp tục lần thử'),draft=button(h.list,'Tạo bản nháp thử lại');
  await draft.onclick();
  assert.deepEqual(plain(h.opened),[[note,'S1','v2',4]]);
  current.release={tag:'v1.1'};
  await draft.onclick();
  assert.match(h.messages.at(-1),/làm mới/);
  current.release=row.release;
  source.attempt_id=8;current.plan={...plan,attempt_id:8};
  await resume.onclick();await draft.onclick();
  assert.equal(h.messages.length,3);assert.equal(h.opened.length,1);
  source.attempt_id=7;source.outcome='success';
  await resume.onclick();assert.equal(h.opened.length,1);
  assert.match(h.messages.at(-1),/Kế hoạch đã thay đổi/);
});

test('retry draft revalidates the current local release tag and never writes trial data',async()=>{
  const note={id:8,sources:[{id:'S1'}]},current={supported:true,repo:'team/tool',watch:{id:10},release:{tag:'v3'}};
  const h=setup(payload=>payload.action==='review_list'?page():payload.action==='get'?{item:note}:current);
  await h.api.render();await button(h.list,'Tạo bản nháp thử lại').onclick();
  assert.deepEqual(plain(h.calls),[{action:'review_list'},{action:'get',id:8},{action:'release_status',id:8,sid:'S1'}]);
  assert.deepEqual(plain(h.opened),[[note,'S1','v3',4]]);
  current.release.tag='v'.repeat(121);await button(h.list,'Tạo bản nháp thử lại').onclick();
  assert.equal(h.opened.length,1);assert.match(h.messages.at(-1),/120 ký tự/);
  current.watch=null;await button(h.list,'Tạo bản nháp thử lại').onclick();
  assert.equal(h.opened.length,1);assert.match(h.messages.at(-1),/Thông tin theo dõi đã thay đổi/);
});

function trialSetup(unsaved=false,confirm=true){
  const h=surface(),messages=[],writes=[],requests=[],prompts=[];
  let value={version:'v1',notes:'Saved evidence',outcome:'success',verified:true,tested_at:'2026-12-20',
    environment:{runtime:'Unity',platform:'WebGL',device:'Desktop'},measurements:[{name:'Size',unit:'MB',before:10,after:7,direction:'lower'}],
    base_attempt_id:3,attempt_id:4,attempts:2,origin:'legacy',recorded_at:'2026-12-20T00:00:00Z'};
  h.context.confirm=text=>{prompts.push(text);return confirm};
  const api=factory('createDiscoveryTrials','discovery_trials.js',h.context)({
    $:h.$,request:payload=>{requests.push(payload)},status:text=>messages.push(text),getReportId:()=>8,getSourceId:()=>'S1',
    getValue:()=>value,setValue:next=>{writes.push(next);value=next},hasUnsaved:()=>unsaved,
  });
  return {...h,api,messages,writes,requests,prompts,value:()=>value};
}

test('release draft clears result claims, copies environment and retains concurrency identifiers without saving',()=>{
  const h=trialSetup(),previous=h.value();assert.equal(h.api.startReleaseTrial('v2'),true);
  const next=h.value();assert.equal(next.version,'v2');assert.equal(next.new_attempt,true);
  assert.equal(next.outcome,'untried');assert.equal(next.verified,false);assert.equal(next.tested_at,'');
  assert.equal(next.notes,'');assert.equal(next.origin,'');assert.equal(next.recorded_at,'');assert.deepEqual(plain(next.measurements),[]);
  assert.deepEqual(plain(next.environment),previous.environment);assert.notEqual(next.environment,previous.environment);
  assert.equal(next.base_attempt_id,3);assert.equal(next.attempt_id,4);assert.equal(next.attempts,2);
  assert.equal(previous.version,'v1');assert.equal(previous.measurements.length,1);assert.equal(h.prompts.length,0);
  assert.equal(h.requests.length,0);assert.match(h.$('dTrialStatus').textContent,/ngày thử thực tế/);
  assert.match(h.$('dTrialStatus').textContent,/Chưa lưu tự động/);assert.equal(h.$('dTrialDate').focused,true);
});

test('invalid or oversized tags refuse without mutation or an unsaved confirmation',()=>{
  const h=trialSetup(true),previous=h.value();
  for(const tag of ['', '   ',null,12,'v2\n','v2\x7f','v2\x85','v'.repeat(121)])assert.equal(h.api.startReleaseTrial(tag),false);
  assert.equal(h.value(),previous);assert.equal(h.writes.length,0);assert.equal(h.prompts.length,0);
  assert.equal(h.messages.length,8);assert.equal(h.requests.length,0);
});

test('release drafts ask once before replacing unsaved work and cancellation preserves it',()=>{
  const cancelled=trialSetup(true,false),previous=cancelled.value();
  assert.equal(cancelled.api.startReleaseTrial('v2'),false);assert.equal(cancelled.value(),previous);assert.equal(cancelled.writes.length,0);
  assert.equal(cancelled.prompts.length,1);
  const accepted=trialSetup(true,true);assert.equal(accepted.api.startReleaseTrial('v2'),true);
  assert.equal(accepted.prompts.length,1);assert.equal(accepted.writes.length,1);assert.equal(accepted.requests.length,0);
});
