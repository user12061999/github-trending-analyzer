// Run with: node --test tests/test_discovery_backup_ui.js
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');

const code = readFileSync(path.join(__dirname, '../src/discovery_backup.js'), 'utf8');

function element() {
  return {value:'', hidden:false, disabled:false, textContent:'', className:'', children:[],
    append(...items){this.children.push(...items)},
    replaceChildren(...items){this.children=[...items]},
    showModal(){this.open=true}, close(){this.open=false}};
}

function setup() {
  const elements = new Map();
  const $ = id => {if(!elements.has(id))elements.set(id, element()); return elements.get(id)};
  const buttons = ['dBackupExport','dBackupImport','dBackupClose'].map($);
  $('dBackupDialog').querySelectorAll = () => buttons;
  const browser = {saved:[{title:'Saved source'}], history:[{query:'texture'}], follow:[]};
  const result = {item:{id:42,name:'Restored'}, browser};
  const calls = [], registrations = [], messages = [], checks = [];
  const values = new Map([['discovery.project.1.saved', 'Original data']]);
  let quotaAfter = Infinity, writes = 0, dirty = false, failImport = false, releaseImport;
  const projects = {id:1,name:'Original',registerImported(item,activate=true){
    registrations.push({id:item.id,activate}); if(activate)this.id=item.id;
  }};
  const factory = vm.runInNewContext(code+';createDiscoveryBackup', {
    document:{createElement:element},
    localStorage:{setItem(key,value){
      if(writes++>=quotaAfter)throw Error('QuotaExceededError');
      values.set(key,value);
    }},
  });
  const api = factory({$,projects,load:()=>[],status:text=>messages.push(text),
    canOpen(restoring=false){checks.push(restoring); return !restoring||!dirty},
    async request(payload){
      calls.push(payload);
      if(payload.action==='backup_preview')return {project:{name:'Original'},summary:{reports:1}};
      if(payload.action==='backup_import'){
        if(failImport)throw Error('Import failed');
        if(releaseImport)await releaseImport;
        return result;
      }
      throw Error('Unexpected request');
    },
  });
  return {$,api,projects,result,calls,registrations,messages,checks,values,
    setDirty(value){dirty=value}, setQuota(after=0){quotaAfter=after;writes=0},
    failImport(value){failImport=value},
    holdImport(){let release;releaseImport=new Promise(resolve=>{release=resolve});return release},
    async preview(text='{}'){
      $('dBackupOpen').onclick();
      $('dBackupFile').files=[{size:Buffer.byteLength(text),text:async()=>text}];
      await $('dBackupFile').onchange();
    },
    importCount(){return calls.filter(call=>call.action==='backup_import').length},
  };
}

test('preview does not import or write browser data, then import activates the new project',async()=>{
  const h=setup();
  await h.preview();
  assert.equal(h.importCount(),0);
  assert.equal(h.values.size,1);
  assert.equal(h.$('dBackupName').value,'Original (khôi phục)');
  await h.$('dBackupImport').onclick();
  assert.equal(h.importCount(),1);
  assert.deepEqual(h.registrations,[{id:42,activate:false},{id:42,activate:true}]);
  for(const key of ['saved','history','follow'])
    assert.deepEqual(JSON.parse(h.values.get('discovery.project.42.'+key)),h.result.browser[key]);
  assert.equal(h.values.get('discovery.project.1.saved'),'Original data');
  assert.equal(h.$('dBackupDialog').open,false);
  assert.equal(h.api.busy,false);
});

test('quota retry protects an unsaved report and reuses the created project after saving',async()=>{
  const h=setup();
  await h.preview();
  h.setQuota(1);
  await h.$('dBackupImport').onclick();
  assert.equal(h.importCount(),1);
  assert.equal(h.projects.id,1);
  assert.deepEqual(h.registrations,[{id:42,activate:false}]);
  assert.match(h.$('dBackupStatus').textContent,/bộ nhớ bị hạn chế/);
  assert.equal(h.$('dBackupImport').textContent,'Thử lưu lại dữ liệu trình duyệt');
  assert.equal(h.$('dBackupFile').disabled,true);
  h.$('dBackupClose').onclick();
  h.setDirty(true);
  h.$('dBackupOpen').onclick();
  const before = new Map(h.values);
  const checksBefore = h.checks.length;
  await h.$('dBackupImport').onclick();
  assert.equal(h.checks.length,checksBefore+1);
  assert.equal(h.checks.at(-1),true);
  assert.match(h.$('dBackupStatus').textContent,/lưu thay đổi/);
  assert.deepEqual(h.values,before);
  assert.equal(h.projects.id,1);
  assert.equal(h.registrations.length,1);
  assert.equal(h.importCount(),1);
  h.setDirty(false);
  h.setQuota(Infinity);
  await h.$('dBackupImport').onclick();
  assert.equal(h.importCount(),1);
  assert.equal(h.projects.id,42);
  assert.deepEqual(h.registrations,[{id:42,activate:false},{id:42,activate:true}]);
  assert.equal(h.$('dBackupDialog').open,false);
  assert.equal(h.values.get('discovery.project.1.saved'),'Original data');
  assert.equal(h.values.size,4);
});

test('pending retry writes only its original destination after a project switch',async()=>{
  const h=setup();
  await h.preview();h.setQuota();
  await h.$('dBackupImport').onclick();
  h.$('dBackupClose').onclick();
  h.projects.id=9;h.projects.name='Other';
  h.values.set('discovery.project.9.saved','Other data');
  h.setQuota(Infinity);h.$('dBackupOpen').onclick();
  await h.$('dBackupImport').onclick();
  assert.equal(h.importCount(),1);
  assert.equal(h.projects.id,42);
  assert.equal(h.values.get('discovery.project.9.saved'),'Other data');
  assert.equal(h.values.get('discovery.project.1.saved'),'Original data');
});

test('concurrent clicks make one import and release busy controls afterward',async()=>{
  const h=setup();
  await h.preview();
  const release=h.holdImport();
  const pending=h.$('dBackupImport').onclick();
  assert.equal(h.api.busy,true);
  assert.equal(h.$('dBackupClose').disabled,true);
  await h.$('dBackupImport').onclick();
  assert.equal(h.importCount(),1);
  release();await pending;
  assert.equal(h.importCount(),1);
  assert.equal(h.api.busy,false);
  assert.equal(h.$('dBackupClose').disabled,false);
});

test('invalid files and failed import leave original project and browser data untouched',async()=>{
  const h=setup();
  await h.preview('{broken');
  assert.equal(h.calls.length,0);
  assert.match(h.$('dBackupStatus').textContent,/Không đọc được JSON/);
  assert.equal(h.$('dBackupImport').hidden,true);
  await h.preview();h.failImport(true);
  await h.$('dBackupImport').onclick();
  assert.equal(h.projects.id,1);
  assert.equal(h.registrations.length,0);
  assert.equal(h.values.size,1);
  assert.equal(h.$('dBackupImport').disabled,false);
  assert.equal(h.api.busy,false);
  assert.equal(h.$('dBackupStatus').textContent,'Import failed');
});
