// Viewing a saved trial uses local release snapshots; only an explicit watch/check reads GitHub.
function createDiscoveryReleaseStatus({$,request,status,tracking}) {
  const panel=$('dReleaseStatus');
  let revision=0, current=null;
  function node(tag,text='',style=''){
    const el=document.createElement(tag);el.textContent=text;el.className=style;return el;
  }
  function repoOf(source){
    try{
      const url=new URL(source?.url);
      if(url.protocol!=='https:'||!['github.com','www.github.com'].includes(url.hostname)||url.port||url.username||url.password)return '';
      const match=url.pathname.match(/^\/([a-z0-9](?:[a-z0-9-]{0,37}[a-z0-9])?)\/([a-z0-9_.-]{1,100})\/?$/i);
      if(!match)return '';
      const name=match[2].replace(/\.git$/i,'');
      return name&&!['.','..'].includes(name)?(match[1]+'/'+name).toLowerCase():'';
    }catch{return ''}
  }
  function releaseLink(release,repo){
    const link=node('a',release.tag||'Xem release');
    try{
      const url=new URL(release.url), prefix='/'+repo+'/releases/tag/';
      if(url.protocol==='https:'&&url.hostname==='github.com'&&!url.port&&!url.username&&!url.password
        &&url.pathname.toLowerCase().startsWith(prefix)&&url.pathname.length>prefix.length)link.href=url.href;
    }catch{}
    link.target='_blank';link.rel='noopener noreferrer';return link;
  }
  function dateText(value,epoch=false){
    const date=value&&new Date(epoch?value*1000:value);
    return date&&!Number.isNaN(date.getTime())?date.toLocaleString('vi-VN'):'Chưa có dữ liệu';
  }
  function releaseNotes(release,repo){
    const details=node('details'), body=node('pre',release.body||'Release này chưa có ghi chú trong bản đã lưu.');
    body.style.whiteSpace='pre-wrap';body.style.overflowWrap='anywhere';
    details.append(node('summary','Ghi chú phát hành'),body);
    if(release.body_truncated)details.append(node('p','Ghi chú đã được rút gọn trong bản lưu trên máy.'));
    const full=releaseLink(release,repo);full.textContent='Đọc đầy đủ trên GitHub ↗';details.append(full);return details;
  }
  function intro(repo){
    panel.replaceChildren(node('h4','Phiên bản của '+repo),node('p',
      'Đối chiếu với kết quả thử đã lưu trên máy, không dùng bản nháp đang sửa. Mở mục này chỉ đọc dữ liệu trên máy; không gọi GitHub hoặc AI.'));
    panel.hidden=false;
  }
  function watchButton(repo,ticket){
    const button=node('button','Theo dõi phiên bản');button.type='button';
    button.onclick=()=>{
      if(ticket!==revision)return;
      tracking.watchRelease(repo,async()=>{if(ticket===revision)await refresh()});
    };
    return button;
  }
  function render(data,repo,ticket){
    if(!data.supported){panel.replaceChildren();panel.hidden=true;return}
    intro(repo);
    const trial=data.trial||{};
    if(trial.attempt_id!==0)panel.append(node('p','Lần thử gần nhất có kết quả · '+(trial.version||'Chưa ghi phiên bản')+
      (trial.tested_at?' · Ngày thử '+trial.tested_at:' · Chưa ghi ngày thử')));
    if(data.plan)panel.append(node('p','Kế hoạch đã lưu · '+(data.plan.version||'Chưa ghi phiên bản')+' · Chưa thử'));
    if(data.release){
      const line=node('p');line.append('Release ổn định đã đọc · ',releaseLink(data.release,repo),
        ' · Phát hành '+dateText(data.release.published_at));panel.append(line,releaseNotes(data.release,repo));
    }
    if(data.comparison?.message)panel.append(node('p',data.comparison.message));
    panel.append(node('small','Tag và ngày phát hành là tín hiệu để xem lại kết quả; mức tương thích cần được kiểm tra trên môi trường thử.'));
    const watch=data.watch;
    if(!watch){
      panel.append(node('p','Chưa có lịch theo dõi repo này trong dự án.'),watchButton(repo,ticket));return;
    }
    panel.append(node('p',watch.paused?'Lịch theo dõi đang tạm dừng.':'Đã có lịch theo dõi phiên bản trong dự án.'),
      node('small','Lần kiểm tra · '+dateText(watch.last_checked,true)+' · Đọc thành công lần cuối · '+dateText(watch.last_success,true)));
    if(watch.warning)panel.append(node('p',watch.warning,'dwarn'));
    const check=node('button',watch.running?'Đang kiểm tra…':'Kiểm tra ngay trên GitHub');check.type='button';check.disabled=!!watch.running;
    check.onclick=async()=>{
      if(ticket!==revision||check.disabled)return;
      check.disabled=true;
      try{
        await request({action:'track_check',id:watch.id});
        if(ticket===revision){status('Đã kiểm tra release.');await refresh()}
      }catch(error){if(ticket===revision){status(error.message);check.disabled=false}}
    };
    panel.append(node('p','Kiểm tra ngay đọc GitHub, không gửi kết quả thử. Mở Nghiên cứu của tôi → Theo dõi để tạm dừng, tiếp tục hoặc xem nhật ký.'),check);
  }
  async function show(source,noteId){
    const ticket=++revision, repo=repoOf(source);
    current=repo?{source:{id:source.id,url:source.url},noteId}:null;
    panel.replaceChildren();panel.hidden=!repo;
    if(!repo)return;
    intro(repo);
    if(!Number.isSafeInteger(noteId)||noteId<=0){
      panel.append(node('p','Lưu báo cáo và kết quả thử để đối chiếu phiên bản.'),watchButton(repo,ticket));return;
    }
    panel.append(node('p','Đang đọc thông tin phiên bản đã lưu trên máy…'));
    try{
      const data=await request({action:'release_status',id:noteId,sid:source.id});
      if(ticket===revision)render(data,repo,ticket);
    }catch(error){
      if(ticket!==revision)return;
      intro(repo);panel.append(node('p','Chưa đọc được thông tin phiên bản trên máy. '+error.message,'dwarn'));
    }
  }
  function reset(){revision++;current=null;panel.replaceChildren();panel.hidden=true}
  function refresh(){if(current)return show(current.source,current.noteId)}
  return {show,reset,refresh};
}
