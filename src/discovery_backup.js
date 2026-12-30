// Portable project copies contain only explicitly selected local collections.
function createDiscoveryBackup({$,request,projects,load,canOpen,status}) {
  const dialog=$('dBackupDialog'), file=$('dBackupFile'), importButton=$('dBackupImport');
  const limit=20*1024*1024-1024;
  const counters={reports:'báo cáo',sources:'nguồn',attempts:'bản ghi lần thử',watches:'lịch theo dõi',
    events:'thay đổi đã ghi nhận',saved:'mục lưu trên trình duyệt',history:'lượt tìm',follow:'truy vấn theo dõi thủ công'};
  let working=false, draft=null, imported=null;
  const message=(text,error=false)=>{const line=$('dBackupStatus');line.textContent=text;line.className=error?'dwarn':''};
  function controls(){
    for(const button of dialog.querySelectorAll('button'))button.disabled=working;
    file.disabled=working||!!imported;
    $('dBackupName').disabled=working||!!imported;
    importButton.hidden=!draft&&!imported;
    importButton.textContent=imported?'Thử lưu lại dữ liệu trình duyệt':'Khôi phục thành dự án mới';
    importButton.disabled=working||(!imported&&!$('dBackupName').value.trim());
    $('dBackupOpen').disabled=working;
    dialog.oncancel=working?event=>event.preventDefault():null;
  }
  async function perform(action){
    if(working)return;
    working=true;controls();
    try{await action()}catch(error){message(error.message,true)}
    finally{working=false;controls()}
  }
  function summary(value){
    const list=$('dBackupCounts');list.replaceChildren();
    for(const [key,label] of Object.entries(counters)){
      const row=document.createElement('li');row.textContent=String(value[key]||0)+' '+label;list.append(row);
    }
    if(value.profile){const row=document.createElement('li');row.textContent='Có hồ sơ công việc của khu vực Chung';list.append(row)}
    const exclusions=$('dBackupExclusions');exclusions.replaceChildren();
    for(const text of value.exclusions||[]){const row=document.createElement('li');row.textContent=text;exclusions.append(row)}
    $('dBackupExclusionsBox').hidden=!exclusions.children.length;
    $('dBackupPreview').hidden=false;
  }
  $('dBackupOpen').onclick=()=>{
    if(working||!canOpen())return;
    $('dBackupProject').textContent=projects.name;
    if(!imported)message('Bản sao chỉ gồm những thay đổi đã lưu.');
    controls();dialog.showModal();
  };
  $('dBackupClose').onclick=()=>{if(!working)dialog.close()};
  $('dBackupName').oninput=controls;
  $('dBackupExport').onclick=()=>perform(async()=>{
    message('Đang tạo bản sao dự án '+projects.name+'…');
    const browser={saved:load('saved'),history:load('history'),follow:load('follow'),
      profile:projects.id===0?load('profile',''):''};
    const data=await request({action:'backup_export',project_id:projects.id,browser});
    const blob=new Blob([JSON.stringify(data.backup)],{type:'application/json;charset=utf-8'}), url=URL.createObjectURL(blob);
    const link=document.createElement('a');link.href=url;
    link.download='github-trending-project-'+projects.id+'-'+new Date().toISOString().slice(0,10)+'.json';
    dialog.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
    message('Đã tạo tệp sao lưu JSON cho '+projects.name+'. Giữ tệp này ở nơi riêng tư.');
  });
  file.onchange=()=>perform(async()=>{
    if(imported)return;
    draft=null;controls();$('dBackupPreview').hidden=true;
    const selected=file.files[0];if(!selected)return;
    if(selected.size>limit)throw Error('Tệp sao lưu phải nhỏ hơn 20 MiB.');
    let backup;
    try{backup=JSON.parse(await selected.text())}catch{throw Error('Không đọc được JSON trong tệp này.')}
    message('Đang kiểm tra bản sao. Chưa tạo dự án.');
    const data=await request({action:'backup_preview',backup});
    draft={backup};
    $('dBackupName').value=(data.project.name+' (khôi phục)').slice(0,80);
    $('dBackupOriginal').textContent='Dự án gốc · '+data.project.name;
    summary(data.summary);
    message('Bản sao hợp lệ. Kiểm tra nội dung và tên dự án mới trước khi khôi phục.');
  });
  function writeBrowser(result){
    // These are the only destination keys; the original project and global
    // preferences are never destinations for imported browser data.
    for(const key of ['saved','history','follow'])
      localStorage.setItem('discovery.project.'+result.item.id+'.'+key,JSON.stringify(result.browser[key]||[]));
  }
  importButton.onclick=()=>perform(async()=>{
    if(!canOpen(true)){message('Hãy đóng cửa sổ này và lưu thay đổi trong báo cáo trước khi khôi phục.',true);return}
    if(!imported){
      if(!draft)return;
      const name=$('dBackupName').value.trim();
      if(!name||name.length>80)throw Error('Nhập tên dự án mới từ 1 đến 80 ký tự.');
      message('Đang khôi phục thành dự án mới…');
      imported=await request({action:'backup_import',backup:draft.backup,name});
      projects.registerImported(imported.item,false);
    }
    try{writeBrowser(imported)}catch{
      message('Đã khôi phục dữ liệu máy chủ vào “'+imported.item.name+'”. Chưa lưu đủ dữ liệu trình duyệt vì bộ nhớ bị hạn chế. Giữ tệp sao lưu, giải phóng dung lượng rồi bấm thử lại. Thử lại sẽ dùng chính dự án đã tạo.',true);
      return;
    }
    const result=imported;imported=null;draft=null;file.value='';$('dBackupPreview').hidden=true;
    projects.registerImported(result.item);dialog.close();
    status('Đã khôi phục thành dự án mới “'+result.item.name+'”. Các lịch theo dõi đã tạm dừng.');
  });
  return {get busy(){return working}};
}
