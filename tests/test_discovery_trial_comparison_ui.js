// Run with: node --test tests/test_discovery_trial_comparison_ui.js
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const path=require('node:path');
const {test}=require('node:test');
const vm=require('node:vm');

class Element {
  constructor(tag='div'){
    this.tag=tag;this.children=[];this._text='';this.value='';this.hidden=false;this.disabled=false;
    this.dataset={};this.style={};
  }
  set textContent(value){this._text=String(value);this.children=[]}
  get textContent(){return this._text+this.children.map(child=>typeof child==='string'?child:child.textContent).join('')}
  get options(){return this.children}
  append(...items){this.children.push(...items)}
  replaceChildren(...items){this._text='';this.children=items;if(this.tag==='select')this.value=items[0]?.value||''}
  setAttribute(key,value){this[key]=value}
  click(){if(!this.disabled)return this.onclick()}
  focus(){}
  scrollIntoView(){}
}
class Option extends Element {
  constructor(label,value){super('option');this.textContent=label;this.value=String(value)}
}
function attempt(id,after,overrides={}){
  return {attempt_id:id,version:'v'+id,notes:'Note '+id,outcome:'success',verified:true,
    recorded_at:'2026-12-25T10:00:00Z',tested_at:'2026-12-20',origin:'user',
    environment:{runtime:'Unity 6',platform:'WebGL',device:'Pixel 6'},
    measurements:[{name:'Build',before:10,after,unit:'MB',direction:'lower'}],...overrides};
}
function page(items,next_before=null,total=items.length){return {items,next_before,total}}
function setup(respond){
  const elements=new Map(),calls=[],downloads=[],writes=[];
  const $=id=>{
    if(!elements.has(id))elements.set(id,new Element(id.startsWith('dTrialPick')?'select':'div'));
    return elements.get(id);
  };
  $('dTrialComparison').hidden=true;$('dTrialComparisonOutput').hidden=true;
  $('dTrialComparisonOutput').append($('dTrialComparisonData'),$('dTrialExport'));
  const api=vm.createContext({Option,structuredClone,document:{createElement:tag=>new Element(tag)}});
  for(const file of ['discovery_trial_comparison.js','discovery_trials.js']){
    vm.runInContext(readFileSync(path.join(__dirname,'../src',file),'utf8'),api,{filename:file});
  }
  let source,current;
  const comparison=api.createDiscoveryTrialComparison({$,download:(filename,content)=>downloads.push({filename,content})});
  const editor=api.createDiscoveryTrials({$,comparison,request:async payload=>{
    calls.push({...payload});return respond(payload);
  },getReportId:()=>8,getSourceId:()=>source,status:()=>{},getValue:()=>current,
  setValue:next=>writes.push(next),hasUnsaved:()=>true});
  function show(sid){
    source=sid;
    current=editor.trial({attempts:3,notes:'Unsaved draft'});
    editor.show(current,{reportTitle:'Build report',sourceTitle:'Source '+sid});
  }
  show('S1');
  return {$,editor,calls,downloads,writes,show,load:()=>$('dMoreTrials').onclick(),
    a:$('dTrialPickA'),b:$('dTrialPickB'),out:$('dTrialComparisonOutput')};
}

test('history defaults to the last two results and swaps both the baseline and the local export',async()=>{
  const h=setup(()=>page([attempt(9,1,{outcome:'untried'}),attempt(8,4,{notes:'<b>saved</b>'}),attempt(7,5)]));
  const {$,a,b,out}=h;
  await h.load();
  assert.equal($('dTrialComparison').hidden,false);
  assert.equal(out.hidden,true);
  assert.deepEqual([a.value,b.value],['7','8']);
  for(const pick of [a,b])assert.ok(!pick.options.some(option=>option.value==='9'));
  $('dTrialCompare').click();
  assert.equal(out.hidden,false);
  assert.match(out.textContent,/-20%/);
  assert.match(out.textContent,/<b>saved<\/b>/);
  $('dTrialSwap').click();
  assert.deepEqual([a.value,b.value],['8','7']);
  assert.equal(out.hidden,false);
  assert.match(out.textContent,/\+25%/);
  $('dTrialExport').click();
  assert.equal(h.downloads.length,1);
  const [{filename,content}]=h.downloads;
  assert.match(filename,/\.md$/);
  assert.match(content,/Build report/);
  assert.match(content,/Source S1/);
  assert.match(content,/\+25%/);
  assert.doesNotMatch(content,/Unsaved draft|Note 9|<b>/);
  assert.deepEqual(h.calls,[{action:'trial_list',id:8,sid:'S1'}]);
  assert.equal(h.writes.length,0);
});

test('picking another attempt invalidates previous results and prevents exporting a self-comparison',async()=>{
  const h=setup(()=>page([attempt(3,3),attempt(2,5),attempt(1,6)]));
  const {$,a,b,out}=h;
  await h.load();$('dTrialCompare').click();
  assert.equal(out.hidden,false);
  a.value=b.value;a.onchange();
  assert.equal(out.hidden,true);
  $('dTrialCompare').click();$('dTrialExport').click();
  assert.equal(out.hidden,true);assert.equal(h.downloads.length,0);
  b.value='1';b.onchange();
  assert.equal(out.hidden,true);
  $('dTrialCompare').click();$('dTrialExport').click();
  assert.match(out.textContent,/\+100%/);
  assert.match(h.downloads[0].content,/Note 3 \| Note 1/);
});

test('an older history page provides a second result when the first page includes only one and a plan',async()=>{
  const h=setup(request=>request.before?page([attempt(5,8)],null,3):page([attempt(7,4),attempt(6,5,{outcome:'untried'})],6,3));
  await h.load();
  assert.equal(h.out.hidden,true);
  await h.load();
  assert.deepEqual(h.calls[1],{action:'trial_list',id:8,sid:'S1',before:6});
  assert.deepEqual([h.a.value,h.b.value],['5','7']);
  h.$('dTrialCompare').click();
  assert.match(h.out.textContent,/-50%/);
  assert.equal(h.$('dMoreTrials').hidden,true);
});

test('a late page from a previous source cannot replace the new comparison or leak into its export',async()=>{
  let release;
  const older=new Promise(resolve=>{release=resolve});
  const h=setup(request=>request.sid==='S2'?page([attempt(12,4),attempt(11,8)]):
    request.before?older:page([attempt(8,2),attempt(7,5)],7,3));
  const {$,a,b,out}=h;
  await h.load();$('dTrialCompare').click();
  assert.equal(out.hidden,false);
  const pending=h.load();h.show('S2');
  assert.equal(out.hidden,true);
  await h.load();$('dTrialCompare').click();
  release(page([attempt(6,1)],null,3));await pending;
  assert.deepEqual([a.value,b.value],['11','12']);
  for(const pick of [a,b])assert.ok(pick.options.every(option=>['11','12'].includes(option.value)));
  assert.match(out.textContent,/-50%/);
  $('dTrialExport').click();
  assert.match(h.downloads[0].content,/Source S2/);
  assert.doesNotMatch(h.downloads[0].content,/Source S1|Note [678]/);
  h.editor.reset();
  assert.equal(out.hidden,true);assert.equal($('dTrialComparisonData').textContent,'');
  assert.equal(a.options.length+b.options.length,0);
  $('dTrialExport').click();assert.equal(h.downloads.length,1);
});
