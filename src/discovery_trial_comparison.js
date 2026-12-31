// Both attempts come from one saved history. A is the baseline, regardless of date.
function discoveryTrialNumber(value,raw=false){
  const size=Math.abs(value);
  const options=size>0&&(size<(raw?1e-6:0.01)||size>1e15)?{notation:'scientific'}:{};
  if(raw)options.maximumSignificantDigits=17;
  else options.maximumFractionDigits=2;
  return new Intl.NumberFormat('vi-VN',options).format(value);
}

function discoveryTrialMeasurementText(row){
  return row&&Number.isFinite(row.after)?discoveryTrialNumber(row.after,true)+' '+row.unit:'—';
}

function compareDiscoveryTrials(first,second){
  const key=value=>(value||'').trim().normalize('NFC');
  const warnings=[], missing=[], different=[];
  for(const [field,label] of [['runtime','công cụ và phiên bản'],['platform','nền tảng'],['device','thiết bị và hệ điều hành']]){
    const left=key(first.environment?.[field]),right=key(second.environment?.[field]);
    if(!left||!right)missing.push(label);
    else if(left!==right)different.push(label);
  }
  if(missing.length)warnings.push('Thiếu thông tin môi trường về '+missing.join(', ')+'.');
  if(different.length)warnings.push('Hai lần thử khác nhau về '+different.join(', ')+'.');
  const environmentMatches=!warnings.length;
  const planned=first.outcome==='untried'||second.outcome==='untried';
  if(planned)warnings.push('Có bản ghi ở trạng thái Chưa thử. Hãy chọn hai lần đã có kết quả để tính chênh lệch.');

  // Keep names and units case-sensitive. Never guess a pairing from the row order.
  const groups=new Map(), rows=[];
  for(const [side,attempt] of [['first',first],['second',second]]){
    for(const measurement of attempt.measurements||[]){
      const name=key(measurement.name);
      if(!groups.has(name))groups.set(name,{first:[],second:[]});
      groups.get(name)[side].push(measurement);
    }
  }
  const signed=value=>(value>0?'+':'')+discoveryTrialNumber(value);
  function add(name,a,b,reason=''){
    if(!reason){
      if(!a||!b)reason='Thiếu chỉ số ở lần '+(a?'B':'A')+'.';
      else if(!key(a.unit)||key(a.unit)!==key(b.unit))reason='Đơn vị không khớp.';
      else if(a.direction!==b.direction)reason='Chiều đánh giá không khớp.';
      else if(planned)reason='Chưa có kết quả cho cả hai lần.';
      else if(!environmentMatches)reason='Môi trường khác nhau hoặc chưa ghi đủ.';
    }
    const row={name,first:a,second:b,reason,delta:null,percent:null,trend:'unavailable',changeText:reason};
    rows.push(row);
    if(reason)return;
    const delta=b.after-a.after, percent=a.after?delta/a.after*100:null;
    row.delta=delta;
    if(Number.isFinite(percent))row.percent=percent;
    if(!delta)row.trend='same';
    else if(a.direction==='neutral')row.trend='neutral';
    else row.trend=(a.direction==='lower'?delta<0:delta>0)?'better':'worse';
    const explanation={same:'Không đổi',neutral:'Chỉ ghi nhận',better:'Cải thiện',worse:'Kém hơn'};
    const rate=row.percent!==null?signed(row.percent)+'%':a.after?'Chênh lệch quá lớn để tính %':'Mốc A bằng 0, không tính %';
    row.changeText=signed(delta)+' '+a.unit+' ('+rate+') · '+explanation[row.trend];
  }
  for(const [name,group] of groups){
    if(group.first.length>1||group.second.length>1){
      const reason='Trùng tên chỉ số, chưa thể ghép hai giá trị.';
      for(const a of group.first)add(name,a,null,reason);
      for(const b of group.second)add(name,null,b,reason);
    }else add(name,group.first[0]||null,group.second[0]||null);
  }
  return {first,second,environmentMatches,warnings,rows};
}

function discoveryTrialDetails({first,second}){
  const outcomes={untried:'Chưa thử',success:'Thành công',partial:'Thành công một phần',failure:'Thất bại',inconclusive:'Chưa kết luận'};
  return [
    ['Bản ghi',item=>item.attempt_id],['Phiên bản',item=>item.version],['Ngày thử',item=>item.tested_at],
    ['Kết quả',item=>outcomes[item.outcome]],['Kiểm chứng',item=>item.verified?'Đã kiểm chứng':'Chưa kiểm chứng'],
    ['Công cụ và phiên bản',item=>item.environment?.runtime],['Nền tảng',item=>item.environment?.platform],
    ['Thiết bị và hệ điều hành',item=>item.environment?.device],['Ghi chú',item=>item.notes]
  ].map(([label,get])=>[label,get(first)||'—',get(second)||'—']);
}

function discoveryTrialComparisonMarkdown({first,second,warnings,rows},{reportTitle,sourceTitle}={}){
  // Keep user data inside a single table cell. Escape Markdown, HTML and autolinks.
  const literal=value=>String(value||'—').replace(/\r\n|[\r\n\u2028\u2029]/g,' ↵ ')
    .replace(/[\x00-\x1f\x7f-\x9f]/g,' ').replace(/[&<>|\\\x60*_\[\]~@$#:!^]/g,c=>'&#'+c.charCodeAt(0)+';')
    .replace(/\bwww\./gi,prefix=>prefix.slice(0,3)+'&#46;');
  const line=(...cells)=>'| '+cells.map(literal).join(' | ')+' |';
  const lines=['# So sánh hai lần thử','','**Báo cáo** · '+literal(reportTitle),'','**Nguồn** · '+literal(sourceTitle),'',
    '| Thông tin | Lần A (mốc) | Lần B |','| --- | --- | --- |'];
  for(const cells of discoveryTrialDetails({first,second}))lines.push(line(...cells));
  for(const warning of warnings)lines.push('','> '+literal(warning));
  lines.push('','## Số đo sau mỗi lần thử','');
  if(!rows.length)lines.push('Hai lần thử chưa có số đo.');
  else{
    lines.push('Chênh lệch tính bằng giá trị sau của lần B trừ giá trị sau của lần A. Tỷ lệ tính theo mốc A.', '',
      '| Chỉ số | Lần A | Lần B | Chênh lệch |','| --- | --- | --- | --- |');
    for(const row of rows)lines.push(line(row.name,discoveryTrialMeasurementText(row.first),discoveryTrialMeasurementText(row.second),row.changeText));
  }
  return lines.join('\n')+'\n';
}

function createDiscoveryTrialComparison({$,download}){
  const panel=$('dTrialComparison'), output=$('dTrialComparisonOutput'), content=$('dTrialComparisonData');
  const pickA=$('dTrialPickA'), pickB=$('dTrialPickB'), swap=$('dTrialSwap'), compare=$('dTrialCompare');
  const hint=$('dTrialCompareHint'), save=$('dTrialExport');
  let history=new Map(), context, result=null, hasMore=false;

  function node(tag,text=''){
    const el=document.createElement(tag);el.textContent=text;return el;
  }
  function table(label,headers,lines){
    const element=node('table'), head=node('thead'), row=node('tr'), body=node('tbody');
    element.setAttribute('aria-label',label);
    for(const text of headers){const th=node('th',text);th.scope='col';row.append(th)}
    head.append(row);
    for(const [title,...cells] of lines){
      const tr=node('tr'), th=node('th',title);th.scope='row';tr.append(th);
      for(const value of cells){
        const cell=node('td',value?.changeText??value);
        if(value?.trend)cell.className='dTrial-'+value.trend;
        tr.append(cell);
      }
      body.append(tr);
    }
    element.append(head,body);return element;
  }
  function clear(){
    result=null;content.replaceChildren();output.hidden=true;save.disabled=true;
  }
  function reset(source){
    clear();context=source;history.clear();hasMore=false;panel.hidden=true;
    pickA.replaceChildren();pickB.replaceChildren();pickA.value=pickB.value='';
    compare.disabled=swap.disabled=true;hint.textContent='';
  }
  function validate(){
    const valid=history.has(pickA.value)&&history.has(pickB.value)&&pickA.value!==pickB.value;
    swap.disabled=compare.disabled=!valid;
    const more=hasMore?' Chọn “Xem thêm” ở cuối lịch sử để tải các lần cũ hơn.':'';
    hint.textContent=(history.size<2?'Cần hai lần đã lưu có kết quả. Các kế hoạch “Chưa thử” được bỏ qua.':
      !valid?'Chọn hai bản ghi khác nhau.':'So sánh giá trị “Sau” của B với mốc A.')+more;
    return valid;
  }
  function update(items,more){
    const a=pickA.value,b=pickB.value, previous=history;
    const saved=items.filter(item=>item.outcome!=='untried');
    history=new Map(saved.map(item=>[String(item.attempt_id),item]));hasMore=more;
    const keep=history.has(a)&&history.has(b)&&previous.get(a)===history.get(a)&&previous.get(b)===history.get(b);
    if(!keep)clear();
    panel.hidden=!items.length;$('dTrialPicks').hidden=saved.length<2;
    for(const select of [pickA,pickB]){
      select.replaceChildren();
      for(const [id,item] of history){
        const option=node('option',['#'+id,item.version||'Chưa ghi phiên bản',item.tested_at||'Chưa ghi ngày thử'].join(' · '));
        option.value=id;select.append(option);
      }
    }
    pickA.value=keep?a:String(saved[1]?.attempt_id??'');
    pickB.value=keep?b:String(saved[0]?.attempt_id??'');
    validate();
  }
  function render(){
    clear();if(!validate())return;
    result=compareDiscoveryTrials(history.get(pickA.value),history.get(pickB.value));
    for(const warning of result.warnings){const p=node('p',warning);p.className='dwarn';content.append(p)}
    if(result.rows.length){
      const metrics=table('Số đo sau mỗi lần thử',['Chỉ số','Lần A','Lần B','Chênh lệch (B − A)'],
        result.rows.map(row=>[row.name,discoveryTrialMeasurementText(row.first),discoveryTrialMeasurementText(row.second),row]));
      metrics.className='dTrialMetrics';
      content.append(metrics);
    }else content.append(node('p','Hai lần thử chưa có số đo.'));
    content.append(table('Kết quả và môi trường',['Thông tin','Lần A (mốc)','Lần B'],discoveryTrialDetails(result)));
    output.hidden=false;save.disabled=false;
    hint.textContent='Đang so sánh giá trị “Sau” của B (#'+pickB.value+') với mốc A (#'+pickA.value+').';
  }
  pickA.onchange=pickB.onchange=()=>{clear();validate()};
  compare.onclick=render;
  swap.onclick=()=>{
    [pickA.value,pickB.value]=[pickB.value,pickA.value];
    if(result)render();else validate();
  };
  save.onclick=()=>{
    if(!result)return;
    const {first,second}=result;
    download('so-sanh-lan-thu-'+first.attempt_id+'-'+second.attempt_id+'.md',discoveryTrialComparisonMarkdown(result,context));
  };
  return {update,reset};
}
