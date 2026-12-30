// Project preferences and local recall are independent of the live search providers.
function createDiscoveryProjects({$, request, load, save, canSwitch, onChange, openNote, status, measurementText}) {
  const common={id:0,name:'Chung',goal:'',constraints:'',profile:''};
  const outcomes={untried:'Chưa thử',success:'Thành công',partial:'Thành công một phần',failure:'Thất bại',inconclusive:'Chưa kết luận'};
  const environmentIds={runtime:'dRecallRuntime',platform:'dRecallPlatform',device:'dRecallDevice'};
  const environmentLabels={runtime:'Công cụ',platform:'Nền tảng',device:'Thiết bị'};
  const picker=$('dProject'), dialog=$('dProjectDialog'), form=$('dProjectForm');
  let all=[], current=common, editing=0, revision=0, recallTicket=0;
  const active=()=>[common,...all.filter(p=>!p.archived)];
  const options=items=>items.map(p=>new Option(p.name,p.id));
  function moveOptions(saved){
    const targets=active().filter(p=>p.id!==current.id);
    $('dMoveTarget').replaceChildren(...options(targets));
    $('dMoveBar').hidden=!saved||!targets.length;
  }
  function select(id,initial=false){
    const previous=current.id;
    current=active().find(p=>p.id===id)||common;
    const changed=previous!==current.id;
    if(changed)revision++;
    picker.replaceChildren(...options(active()));picker.value=String(current.id);picker.disabled=false;
    $('dProjectEdit').hidden=!current.id;
    $('dShowArchived').hidden=!all.some(p=>p.archived);
    $('dProfileLabel').textContent=current.id?'Hồ sơ phiên tìm kiếm · sửa mặc định trong Hồ sơ':'Hồ sơ công việc · lưu trên trình duyệt';
    $('dSaveProfile').hidden=$('dClearProfile').hidden=!!current.id;
    $('dProfile').value=current.id?current.profile:load('profile','');
    const details=[current.goal&&'Mục tiêu · '+current.goal,current.constraints&&'Cần kiểm tra · '+current.constraints];
    $('dProjectDetail').textContent=details.filter(Boolean).join('\n');
    $('dProjectInfo').hidden=!$('dProjectDetail').textContent;
    $('dProjectInfo').open=false;
    hideSuggestions();
    if(!initial)save('activeProject',current.id);
    onChange(changed,initial);
  }
  async function init(){
    const {items}=await request({action:'project_list'});
    all=items;
    select(load('activeProject',0),true);
  }
  function registerImported(item,activate=true){
    all=[...all.filter(p=>p.id!==item.id),item].sort((a,b)=>a.name.localeCompare(b.name,'vi'));
    if(activate)select(item.id);
    else{picker.replaceChildren(...options(active()));picker.value=String(current.id)}
  }
  picker.onchange=()=>{
    if(Number(picker.value)===current.id)return;
    if(!canSwitch()){picker.value=String(current.id);return}
    select(Number(picker.value));
  };
  function showForm(item){
    editing=item.id;
    $('dProjectError').textContent='';
    $('dProjectTitle').textContent=editing?'Hồ sơ dự án':'Dự án mới';
    $('dProjectName').value=editing?item.name:'';
    $('dProjectTech').value=item.profile;
    $('dProjectGoal').value=item.goal;
    $('dProjectLimits').value=item.constraints;
    $('dArchive').hidden=!editing;
    form.hidden=false;$('dArchived').hidden=true;
    dialog.showModal();$('dProjectName').focus();
  }
  $('dProjectAdd').onclick=()=>showForm(common);
  $('dProjectEdit').onclick=()=>showForm(current);
  $('dCancelProject').onclick=()=>dialog.close();
  async function apply(payload){
    if((payload.id!==current.id||payload.action==='project_archive'||!payload.id)&&!canSwitch())return;
    const buttons=[...dialog.querySelectorAll('button')];
    buttons.forEach(b=>b.disabled=true);dialog.oncancel=e=>e.preventDefault();
    try{
      const data=await request(payload);
      if(data.item){
        all=[...all.filter(p=>p.id!==data.item.id),data.item].sort((a,b)=>a.name.localeCompare(b.name,'vi'));
      }else{
        all.find(p=>p.id===data.id).archived=data.archived;
      }
      dialog.close();
      select(data.item?.id??(data.archived?0:data.id));
      status(data.item?'Đã lưu dự án '+current.name+'.':data.archived?'Đã lưu trữ dự án và tạm dừng các lịch.':
        'Đã khôi phục dự án. Chọn Tiếp tục trong Theo dõi để chạy lại lịch.');
    }catch(err){$('dProjectError').textContent=err.message}
    finally{buttons.forEach(b=>b.disabled=false);dialog.oncancel=null}
  }
  form.onsubmit=e=>{
    e.preventDefault();
    apply({action:'project_save',id:editing,name:$('dProjectName').value,profile:$('dProjectTech').value,
      goal:$('dProjectGoal').value,constraints:$('dProjectLimits').value});
  };
  $('dArchive').onclick=()=>{
    if(confirm('Lưu trữ dự án và tạm dừng các lịch? Báo cáo và kết quả thử vẫn được giữ.'))
      apply({action:'project_archive',id:editing,archived:true});
  };
  $('dShowArchived').onclick=()=>{
    const box=$('dArchived');box.replaceChildren();box.hidden=false;form.hidden=true;
    $('dProjectTitle').textContent='Dự án đã lưu trữ';$('dProjectError').textContent='';
    for(const p of all.filter(p=>p.archived)){
      const row=document.createElement('div'), restore=document.createElement('button');
      restore.textContent='Khôi phục';row.className='drow';
      restore.onclick=()=>apply({action:'project_archive',id:p.id,archived:false});
      row.append(p.name,restore);box.append(row);
    }
    const close=document.createElement('button');close.textContent='Đóng';close.onclick=()=>dialog.close();
    box.append(close);dialog.showModal();
  };
  function hideSuggestions(){
    recallTicket++;
    $('dSuggestions').hidden=true;$('dRecommendations').replaceChildren();
  }
  $('dHideSuggestions').onclick=hideSuggestions;
  $('dQuery').addEventListener('input',hideSuggestions);
  $('dUse').addEventListener('change',hideSuggestions);
  for(const id of Object.values(environmentIds))$(id).addEventListener('input',hideSuggestions);
  $('dRecall').onclick=()=>recall(true);
  async function recall(explicit=false){
    hideSuggestions();
    const ticket=recallTicket, query=$('dQuery').value.trim();
    const box=$('dRecommendations'), explanation=$('dReason');
    const useProfile=$('dUse').checked;
    const environment=Object.fromEntries(Object.entries(environmentIds).map(([key,id])=>[key,$(id).value.trim()]));
    $('dSuggestionTitle').textContent='Gợi ý từ thư viện · '+current.name;
    if(explicit){$('dSuggestions').hidden=false;explanation.textContent='Đang đối chiếu báo cáo trên máy…'}
    try{
      const data=await request({action:'recommend',query,use_profile:useProfile,environment});
      if(ticket!==recallTicket||query!==$('dQuery').value.trim())return;
      if(!data.total&&!explicit)return;
      $('dSuggestions').hidden=false;
      explanation.textContent=data.total?data.items.length+'/'+data.total+' mục liên quan trên máy. Kết quả đã kiểm chứng có thể bao gồm cả lần thử thất bại.':
        query||current.goal||(useProfile&&current.profile)?'Không có mục khớp. Hãy thử từ khóa khác hoặc lưu thêm báo cáo.':'Nhập câu hỏi hoặc thêm mục tiêu hay hồ sơ công nghệ cho dự án.';
      if(current.constraints){
        const reminder=document.createElement('p');reminder.textContent='Cần đối chiếu · '+current.constraints;box.append(reminder);
      }
      for(const item of data.items){
        const card=document.createElement('article'), head=document.createElement('div'), button=document.createElement('button');
        const tag=document.createElement('span'), reason=document.createElement('small');
        head.className='drow';button.className='dplain';button.textContent=item.title+' →';
        button.title=(item.attempt_id?'Mở báo cáo và xem lần thử · ':'Mở báo cáo · ')+item.report_title;
        button.onclick=async()=>{
          button.disabled=true;
          try{
            const data=await request({action:'get',id:item.note_id});
            if(ticket===recallTicket)openNote(data.item,item.sid,item.attempt_id);
          }catch(err){if(ticket===recallTicket)status(err.message)}finally{button.disabled=false}
        };
        tag.className=['failure','partial'].includes(item.outcome)?'dwarn':item.verified&&item.outcome==='success'?'dtag':'dmuted';
        tag.textContent=outcomes[item.outcome]||'Chưa kết luận';
        reason.textContent=item.reason;
        head.append(button,tag);card.append(head,reason);
        const details=document.createElement('p'), verification=document.createElement('small');
        verification.textContent=[item.verified?'Đã kiểm chứng':'Chưa kiểm chứng',item.version&&'Phiên bản '+item.version,
          item.tested_at?'Ngày thử '+item.tested_at:item.attempt_id?'Chưa ghi ngày thử':'Chưa có lần thử được lưu'].filter(Boolean).join(' · ');
        details.append(verification);
        const storedEnvironment=Object.entries(environmentLabels).filter(([key])=>item.environment?.[key])
          .map(([key,label])=>label+' · '+item.environment[key]).join(' | ');
        if(storedEnvironment){const line=document.createElement('small');line.textContent=storedEnvironment;details.append(document.createElement('br'),line)}
        card.append(details);
        if(item.warning){const warning=document.createElement('p');warning.className='dwarn';warning.textContent=item.warning;card.append(warning)}
        if(item.notes||item.preview){
          const note=document.createElement('p');
          note.textContent=item.notes||item.preview;
          if(!item.notes)note.className='dmuted';
          card.append(note);
        }
        if(item.measurements?.length){
          const numbers=document.createElement('details'), summary=document.createElement('summary');
          summary.textContent='Số đo trước và sau · '+item.measurements.length+' chỉ số';numbers.append(summary);
          for(const row of item.measurements){
            const line=document.createElement('p');line.textContent=row.name+' · '+measurementText(row);numbers.append(line);
          }
          card.append(numbers);
        }
        box.append(card);
      }
      if(explicit)$('dSuggestions').scrollIntoView({block:'nearest'});
    }catch(err){if(ticket===recallTicket&&explicit)explanation.textContent='Chưa đọc được thư viện. '+err.message}
  }
  return {init,moveOptions,hideSuggestions,recall,registerImported,get id(){return current.id},
    get name(){return current.name},get revision(){return revision}};
}
