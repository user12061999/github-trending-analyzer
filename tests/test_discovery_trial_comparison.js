// Run with: node --test tests/test_discovery_trial_comparison.js
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const path=require('node:path');
const {test}=require('node:test');
const vm=require('node:vm');

const api=vm.createContext({});
vm.runInContext(readFileSync(path.join(__dirname,'../src/discovery_trial_comparison.js'),'utf8'),api);
const {compareDiscoveryTrials:compare,discoveryTrialComparisonMarkdown:markdown,discoveryTrialMeasurementText:valueText}=api;
const metric=(name,after,unit='MB',direction='lower')=>({name,unit,direction,before:100,after});
const trial=(id,measurements,other={})=>({
  attempt_id:id,version:'v'+id,tested_at:'2026-12-0'+id,notes:'Trial '+id,
  outcome:'success',verified:true,environment:{runtime:'Unity 6',platform:'WebGL',device:'Pixel 6'},
  measurements,...other
});

test('compares final values by name in the chosen order and respects each target',()=>{
  const a=trial(1,[metric('Build',8),metric('FPS',50,'fps','higher'),metric('Count',3,'items','neutral'),metric('RAM',8)]);
  const b=trial(2,[metric('RAM',8),metric('Count',4,'items','neutral'),metric('Build',6),metric('FPS',45,'fps','higher')]);
  const saved=structuredClone([a,b]);
  const {rows,warnings,environmentMatches}=compare(a,b);
  assert.ok(environmentMatches);
  assert.equal(warnings.length,0);
  assert.deepEqual(Array.from(rows,row=>[row.name,row.delta,row.trend]),[
    ['Build',-2,'better'],['FPS',-5,'worse'],['Count',1,'neutral'],['RAM',0,'same']]);
  assert.equal(rows[0].percent,-25);
  assert.match(rows[0].changeText,/-2 MB \(-25%\) · Cải thiện/);
  const reversed=compare(b,a).rows.find(row=>row.name==='Build');
  assert.equal(reversed.trend,'worse');
  assert.match(reversed.changeText,/\+2 MB \(\+33,33%\)/);
  assert.deepEqual([a,b],saved);
});

test('shows the raw values but never ranks incompatible environments or a planned attempt',()=>{
  const a=trial(1,[metric('Build',5.8)]);
  const b=trial(2,[metric('Build',4.2)],{environment:{runtime:'Unity 6',platform:'Android'}});
  const result=compare(a,b);
  assert.equal(result.environmentMatches,false);
  assert.match(result.warnings.join(' '),/thiết bị/);
  assert.match(result.warnings.join(' '),/nền tảng/);
  assert.equal(valueText(result.rows[0].first),'5,8 MB');
  assert.equal(valueText(result.rows[0].second),'4,2 MB');
  const plan=compare(a,{...b,environment:a.environment,outcome:'untried'});
  assert.match(plan.warnings.join(' '),/Chưa thử/);
  for(const comparison of [result,plan,compare({...a,environment:{}},{...b,environment:{}})]){
    const [row]=comparison.rows;
    assert.equal(row.trend,'unavailable');
    assert.equal(row.delta,null);
    assert.equal(row.percent,null);
    assert.ok(row.reason);
  }
});

test('preserves unmatched rows and refuses ambiguous name, unit or target matches',()=>{
  const a=trial(1,[metric('Build',6),metric('Build',4),metric('RAM',12),metric('Count',3),metric('Old',2)]);
  const b=trial(2,[metric('Build',5),metric('RAM',12,'Mb'),metric('Count',2,'MB','higher'),metric('New',1)]);
  const {rows}=compare(a,b);
  const duplicated=rows.filter(row=>row.name==='Build');
  assert.deepEqual(Array.from(duplicated,row=>[row.first?.after,row.second?.after]),[[6,undefined],[4,undefined],[undefined,5]]);
  assert.ok(duplicated.every(row=>row.reason.includes('Trùng')));
  assert.match(rows.find(row=>row.name==='RAM').reason,/Đơn vị/);
  assert.match(rows.find(row=>row.name==='Count').reason,/Chiều/);
  assert.equal(valueText(rows.find(row=>row.name==='Old').second),'—');
  assert.equal(valueText(rows.find(row=>row.name==='New').first),'—');
  assert.ok(rows.every(row=>row.trend==='unavailable'&&row.delta===null&&row.percent===null));
});

test('zero baselines and extreme numeric ranges keep absolute changes without invalid percentages',()=>{
  const a=trial(1,[metric('RAM',0),metric('Delay',Number.MIN_VALUE),metric('Time',0.0001)]);
  const b=trial(2,[metric('RAM',2),metric('Delay',1),metric('Time',0.0002)]);
  const [zero,overflow,small]=compare(a,b).rows;
  assert.equal(zero.delta,2);
  assert.equal(zero.percent,null);
  assert.match(zero.changeText,/Mốc A bằng 0/);
  assert.equal(overflow.percent,null);
  assert.doesNotMatch(overflow.changeText,/NaN|Infinity/);
  assert.equal(small.percent,100);
  assert.doesNotMatch(small.changeText,/^\+0 MB/);
});

test('Markdown includes trial details, changed values and literal text without links or injected rows',()=>{
  const name='Tải | dữ liệu';
  const a=trial(1,[metric(name,5)],{notes:'A\r\n| break | row |\n# heading\n<img src=x> https://example.org'});
  const b=trial(2,[metric(name,4)],{verified:false,outcome:'partial',notes:'[open](javascript:bad) www.example.org'});
  const result=markdown(compare(a,b),{reportTitle:'Study\n## section',sourceTitle:'Tool <b>x</b> & user@example.org'});
  assert.match(result,/\| Phiên bản \| v1 \| v2 \|/);
  assert.match(result,/2026-12-01 \| 2026-12-02/);
  assert.match(result,/Thành công \| Thành công một phần/);
  assert.match(result,/Đã kiểm chứng \| Chưa kiểm chứng/);
  assert.match(result,/Unity 6 \| Unity 6/);
  assert.match(result,/5 MB \| 4 MB \| -1 MB \(-20%\)/);
  assert.match(result,/Study ↵ /);
  assert.match(result,/Tải &#124; dữ liệu/);
  assert.doesNotMatch(result,/<|\[open\]|javascript:|https:|www\.|user@|\n## section|\n# heading|\n\| break/);
  assert.equal(result.split('\n').find(line=>line.startsWith('| Ghi chú')).split('|').length,5);
});

test('legacy trials still export their missing environment and empty measurements',()=>{
  const result=markdown(compare(trial(1,[],{environment:{}}),trial(2,[])));
  assert.match(result,/Thiếu thông tin môi trường/);
  assert.match(result,/chưa có số đo/);
  assert.doesNotMatch(result,/undefined|null|NaN/);
});
