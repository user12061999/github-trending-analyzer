// Trial data stays local and is excluded from public source snapshots.
function createDiscoveryTrials({$,request,status,comparison,getReportId,getSourceId,getValue,setValue,hasUnsaved}) {
  const outcomes={untried:'Chưa thử',success:'Thành công',partial:'Thành công một phần',failure:'Thất bại',inconclusive:'Chưa kết luận'};
  const inputIds={version:'dVersion',notes:'dTrialNotes',verified:'dVerified',outcome:'dTrialOutcome',tested_at:'dTrialDate'};
  const envIds={runtime:'dTrialRuntime',platform:'dTrialPlatform',device:'dTrialDevice'};
  let ticket=0, historyRequest=0, historyBusy=0, nextBefore=null, loaded=[], report=0, sid='general';
  const number=new Intl.NumberFormat('vi-VN',{maximumFractionDigits:2});
  const signed=v=>(v>0?'+':'')+number.format(v);
  function node(tag,text='',cls=''){
    const element=document.createElement(tag);element.textContent=text;if(cls)element.className=cls;return element;
  }
  function trial(item={}){
    return {version:item.version||'',notes:item.notes||'',verified:!!item.verified,
      outcome:item.outcome||(item.version||item.notes||item.verified?'inconclusive':'untried'),tested_at:item.tested_at||'',
      environment:{runtime:'',platform:'',device:'',...item.environment},measurements:structuredClone(item.measurements||[]),
      base_attempt_id:item.base_attempt_id??item.attempt_id??0,attempt_id:item.attempt_id||0,attempts:item.attempts||0,
      origin:item.origin||'',recorded_at:item.recorded_at||'',new_attempt:!!item.new_attempt};
  }
  function measurementText(row){
    const before=row.before, after=row.after;
    if(before===null||after===null||!Number.isFinite(before)||!Number.isFinite(after)||before<0||after<0)
      return 'Nhập đủ giá trị trước và sau từ 0 trở lên.';
    const delta=after-before, change=before?delta/before*100:null;
    const percent=change!==null&&Number.isFinite(change)?' ('+signed(change)+'%)':
      before?' (chênh lệch quá lớn, chưa tính %)':' (mốc trước bằng 0, chưa tính %)';
    let result='';
    if(row.direction!=='neutral'&&delta!==0)result=(row.direction==='lower'?delta<0:delta>0)?' · Cải thiện theo chiều đã chọn':' · Giảm hiệu quả theo chiều đã chọn';
    return number.format(before)+' → '+number.format(after)+' '+row.unit+' · '+signed(delta)+' '+row.unit+percent+result;
  }
  function rowValue(row){
    const value=key=>row.querySelector('[data-field='+key+']').value;
    const numeric=key=>value(key).trim()===''?null:Number(value(key));
    return {name:value('name').trim(),unit:value('unit').trim(),before:numeric('before'),after:numeric('after'),direction:value('direction')};
  }
  function read(){
    const value={...getValue()};
    for(const [key,id] of Object.entries(inputIds))value[key]=key==='verified'?$(id).checked:$(id).value;
    value.environment=Object.fromEntries(Object.entries(envIds).map(([key,id])=>[key,$(id).value.trim()]));
    value.measurements=[...$('dMeasurementsList').children].map(rowValue);
    return value;
  }
  function capture(keepVerification=false){
    if(!keepVerification)$('dVerified').checked=false;
    const value=read();setValue(value);
    for(const row of $('dMeasurementsList').children)row.querySelector('output').textContent=measurementText(rowValue(row));
    summary(value);
    $('dTrialStatus').textContent='Lưu báo cáo để ghi thay đổi vào lịch sử.';
  }
  function addRow(value={name:'',unit:'',before:null,after:null,direction:'neutral'}){
    const row=node('div','','dmeasure');
    for(const [key,label,placeholder] of [['name','Chỉ số','Dung lượng build'],['unit','Đơn vị','MB'],['before','Trước','7.2'],['after','Sau','4.8']]){
      const wrap=node('label',label), input=document.createElement('input');
      input.dataset.field=key;input.value=value[key]??'';input.placeholder=placeholder;input.setAttribute('aria-label',label+' số đo');
      if(key==='before'||key==='after'){input.type='number';input.min='0';input.max='1000000000000000';input.step='any'}
      else{input.type='text';input.maxLength=key==='name'?64:24}
      input.oninput=()=>capture();wrap.append(input);row.append(wrap);
    }
    const label=node('label','Mục tiêu'), select=document.createElement('select');select.dataset.field='direction';
    select.append(new Option('Chỉ ghi nhận','neutral'),new Option('Càng thấp càng tốt','lower'),new Option('Càng cao càng tốt','higher'));
    select.value=value.direction||'neutral';select.onchange=()=>capture();label.append(select);
    const remove=node('button','Bỏ');remove.type='button';remove.setAttribute('aria-label','Bỏ chỉ số');
    remove.onclick=()=>{row.remove();$('dAddMeasurement').disabled=false;capture()};
    const output=node('output',measurementText(value));
    row.append(label,remove,output);$('dMeasurementsList').append(row);
    $('dAddMeasurement').disabled=$('dMeasurementsList').children.length>=8;
  }
  $('dAddMeasurement').onclick=()=>{if($('dMeasurementsList').children.length<8){addRow();capture()}};
  for(const [key,id] of Object.entries(inputIds))$(id).oninput=()=>capture(key==='verified');
  for(const id of Object.values(envIds))$(id).oninput=()=>capture();
  function draw(value){
    for(const [key,id] of Object.entries(inputIds)){
      if(key==='verified')$(id).checked=value[key];else $(id).value=value[key];
    }
    for(const [key,id] of Object.entries(envIds))$(id).value=value.environment[key]||'';
    $('dMeasurementsList').replaceChildren();$('dAddMeasurement').disabled=false;
    value.measurements.forEach(addRow);
    summary(value);
  }
  function summary(value){
    $('dTrialSummary').textContent=(value.new_attempt?'Bản nháp lần thử mới · ':'')+outcomes[value.outcome]+'. '+
      (value.attempts?value.attempts+' bản ghi lịch sử. ':'')+(value.origin==='legacy'?'Dữ liệu từ phiên bản cũ, ngày thử chưa được ghi.':'');
  }
  async function loadHistory(more=false){
    const revision=ticket, note=report, source=sid, before=nextBefore;
    if(!note||more&&!before)return false;
    const operation=++historyRequest;historyBusy=operation;
    const button=$('dMoreTrials');button.disabled=true;
    $('dTrialHistoryError').hidden=true;
    try{
      const data=await request({action:'trial_list',id:note,sid:source,...(more?{before}:{})});
      if(operation!==historyRequest||revision!==ticket||getReportId()!==note||getSourceId()!==source)return false;
      loaded=more?[...loaded,...data.items]:data.items;nextBefore=data.next_before;
      $('dTrialHistoryTitle').textContent='Lịch sử lần thử · '+data.total+' bản ghi';
      button.hidden=!nextBefore;button.textContent='Xem thêm';renderHistory();
      comparison.update(loaded,!!nextBefore);return true;
    }catch(err){
      if(operation===historyRequest&&revision===ticket){
        $('dTrialHistoryError').textContent='Chưa đọc được lịch sử. '+err.message;$('dTrialHistoryError').hidden=false;
        button.hidden=false;button.textContent='Thử lại';
      }
      return false;
    }finally{if(operation===historyRequest&&revision===ticket){historyBusy=0;button.disabled=false}}
  }
  function renderHistory(){
    const list=$('dTrialHistoryList');list.replaceChildren();
    if(!loaded.length){list.append(node('p','Chưa có lần thử được lưu cho mục này.'));return}
    for(const item of loaded){
      const article=node('article'), head=node('div','','drow');
      head.append(node('strong',outcomes[item.outcome]),node('span',item.verified?'Đã kiểm chứng':'Chưa kiểm chứng',item.verified?'dtag':'dmuted'));
      article.append(head,node('small',[item.tested_at?'Ngày thử '+item.tested_at:'Chưa ghi ngày thử',item.version&&'Phiên bản '+item.version].filter(Boolean).join(' · ')));
      const env=Object.values(item.environment).filter(Boolean).join(' · ');
      article.append(node('small',env?'Môi trường · '+env:'Chưa ghi môi trường'));
      if(item.notes)article.append(node('p',item.notes));
      for(const row of item.measurements)article.append(node('small',row.name+' · '+measurementText(row)));
      article.append(node('small',item.origin==='legacy'?'Nhập từ dữ liệu cũ. Kết quả chưa được phân loại.':'Ghi nhận '+new Date(item.recorded_at).toLocaleString('vi-VN')));
      const use=node('button','Dùng làm mẫu');use.type='button';
      use.onclick=()=>template(item);
      article.append(use);list.append(article);
    }
  }
  function template(item){
    if(hasUnsaved()&&!confirm('Dùng lần thử này làm mẫu? Nội dung chưa lưu của mục đang chọn sẽ được thay thế.'))return;
    const previous=getValue(), value={...trial(item),base_attempt_id:previous.base_attempt_id,
      attempt_id:previous.attempt_id,attempts:previous.attempts,new_attempt:true,verified:false,tested_at:'',origin:'',recorded_at:''};
    setValue(value);draw(value);$('dTrialStatus').textContent='Đã tạo bản nháp từ lịch sử. Điền ngày và kiểm chứng lại trước khi lưu.';
    $('dTrialOutcome').focus();
  }
  $('dNewTrial').onclick=()=>{
    if(hasUnsaved()&&!confirm('Tạo lần thử mới? Nội dung chưa lưu của mục đang chọn sẽ được thay thế.'))return;
    const previous=getValue(), now=new Date(), local=new Date(now-now.getTimezoneOffset()*60000).toISOString().slice(0,10);
    const value={...trial(),base_attempt_id:previous.base_attempt_id,attempt_id:previous.attempt_id,
      attempts:previous.attempts,new_attempt:true,tested_at:local,environment:structuredClone(previous.environment)};
    setValue(value);draw(value);$('dTrialStatus').textContent='Bản nháp mới. Các lần đã lưu vẫn giữ nguyên trong lịch sử.';
    $('dTrialOutcome').focus();
  };
  function startReleaseTrial(tag){
    if(typeof tag!=='string'||!tag.trim()||tag.length>120||/[\x00-\x1f\x7f-\x9f]/.test(tag)){
      status('Tag release không thể dùng trong trường phiên bản thử (tối đa 120 ký tự). Nhập phiên bản phù hợp trước khi lưu.');
      return false;
    }
    if(hasUnsaved()&&!confirm('Tạo bản nháp thử lại với release này? Nội dung chưa lưu của mục đang chọn sẽ được thay thế.'))return false;
    const previous=getValue(), value={...trial(),version:tag,base_attempt_id:previous.base_attempt_id,
      attempt_id:previous.attempt_id,attempts:previous.attempts,new_attempt:true,
      environment:structuredClone(previous.environment)};
    setValue(value);draw(value);
    $('dTrialStatus').textContent='Đã tạo bản nháp thử lại với tag release. Nhập ngày thử thực tế, kết quả và kiểm chứng trước khi lưu báo cáo. Chưa lưu tự động.';
    $('dTrialDate').focus();return true;
  }
  $('dTrialHistory').ontoggle=()=>{if($('dTrialHistory').open&&!loaded.length&&report&&!historyBusy)loadHistory()};
  $('dMoreTrials').onclick=()=>loadHistory(!!loaded.length&&!!nextBefore);
  function reset(context){
    ticket++;historyRequest++;historyBusy=0;report=0;sid='general';loaded=[];nextBefore=null;
    comparison.reset(context);
    $('dTrialStatus').textContent='';$('dTrialHistoryList').replaceChildren();$('dMoreTrials').hidden=true;$('dMoreTrials').disabled=false;
    $('dTrialHistoryError').hidden=true;$('dTrialHistoryError').textContent='';
    $('dTrialHistoryTitle').textContent='Lịch sử lần thử';
  }
  function show(value,context){
    reset(context);report=getReportId();sid=getSourceId();
    if(value.attempts)$('dTrialHistoryTitle').textContent+=' · '+value.attempts+' bản ghi';
    if(!report)$('dTrialHistoryList').textContent='Lưu báo cáo để bắt đầu ghi lịch sử.';
    draw(value);
    if(report&&$('dTrialHistory').open)loadHistory();
  }
  async function openAttempt(ident){
    // Opening history never changes the editable current state.
    if(!ident)return;
    const revision=ticket, note=report, source=sid;
    $('dTrialHistory').open=true;
    if(!await loadHistory())return;
    while(revision===ticket&&getReportId()===note&&getSourceId()===source&&!loaded.some(a=>a.attempt_id===ident)&&nextBefore)
      if(!await loadHistory(true))return;
    if(revision!==ticket)return;
    const index=loaded.findIndex(a=>a.attempt_id===ident);
    const card=$('dTrialHistoryList').children[index];
    if(card){card.style.borderColor='#75b5ee';card.scrollIntoView({block:'nearest'})}
    else status('Không còn thấy bản ghi lần thử này. Hãy tải lại thư viện.');
  }
  return {trial,show,reset,read,openAttempt,measurementText,startReleaseTrial};
}
