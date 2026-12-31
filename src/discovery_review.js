// This queue reads local saved evidence. Opening it never refreshes GitHub or saves a trial.
function createDiscoveryReview({$,request,status,openNote,canOpen}) {
  const list=$('dReviewList'), message=$('dReviewStatus'), more=$('dReviewMore'), refresh=$('dReviewRefresh');
  const outcomes={untried:'Chưa thử',success:'Thành công',partial:'Thành công một phần',failure:'Thất bại',inconclusive:'Chưa kết luận'};
  let revision=0, loadRequest=0, countRequest=0, opening=0, loading=0, nextOffset=null, snapshot=null, items=[], total=0, hasPage=false;
  function node(tag,text='',style=''){
    const el=document.createElement(tag);el.textContent=text;el.className=style;return el;
  }
  function dateText(value,epoch=false){
    const date=value&&new Date(epoch?value*1000:value);
    return date&&!Number.isNaN(date.getTime())?date.toLocaleString('vi-VN'):'Chưa có dữ liệu';
  }
  function badge(value){$('dReviewCount').textContent=value?String(value):''}
  function releaseLink(release,repo){
    const link=node('a',release.tag||'Xem release');
    try{
      const url=new URL(release.url), prefix='/'+repo+'/releases/tag/';
      if(url.protocol==='https:'&&url.hostname==='github.com'&&!url.port&&!url.username&&!url.password
        &&url.pathname.toLowerCase().startsWith(prefix.toLowerCase())&&url.pathname.length>prefix.length)link.href=url.href;
    }catch{}
    link.target='_blank';link.rel='noopener noreferrer';return link;
  }
  function card(item,ticket){
    const box=node('article','','dcard'), actions=node('div','','drow'), trial=item.trial, release=item.release, watch=item.watch;
    box.append(node('h3',item.title||item.repo),node('p','Báo cáo · '+item.report_title+' · ['+item.sid+'] · '+item.repo),
      node('strong','Lần thử gần nhất có kết quả'),
      node('p',(trial.version?'Phiên bản '+trial.version:'Chưa ghi phiên bản')+' · '+
        (trial.tested_at?'Ngày thử '+trial.tested_at:'Chưa ghi ngày thử')+' · '+(outcomes[trial.outcome]||'Chưa kết luận')+' · '+
        (trial.verified?'Đã kiểm chứng':'Chưa kiểm chứng')));
    const environment=Object.values(trial.environment||{}).filter(Boolean).join(' · ');
    box.append(node('small',environment?'Môi trường · '+environment:'Chưa ghi môi trường'));
    const latest=node('p');latest.append('Release đã đọc · ',releaseLink(release,item.repo),' · Phát hành '+dateText(release.published_at));
    box.append(latest,node('p',item.comparison.message),
      node('small','Lần kiểm tra · '+dateText(watch.last_checked,true)+' · Đọc thành công lần cuối · '+dateText(watch.last_success,true)+' · '+(watch.paused?'Lịch đang tạm dừng':'Lịch đang bật')));
    if(watch.warning)box.append(node('p',watch.warning,'dwarn'));
    const choices=[['Mở kết quả thử','history']];
    if(item.plan){
      box.append(node('p','Kế hoạch đã lưu · '+(item.plan.version||'Chưa ghi phiên bản')+' · Chưa thử'));
      choices.push(['Tiếp tục lần thử','resume']);
    }
    if(!item.plan||item.plan.version!==release.tag)choices.push(['Tạo bản nháp thử lại','draft']);
    for(const [text,action] of choices){
      const button=node('button',text);button.type='button';
      button.onclick=async()=>{
        if(ticket!==revision||opening||button.disabled||!canOpen())return;
        const operation=++loadRequest;opening=operation;button.disabled=true;
        try{
          const data=await request({action:'get',id:item.note_id});
          if(ticket!==revision||opening!==operation)return;
          let tag=null;
          if(action==='resume'){
            const source=data.item.sources?.find(source=>source.id===item.sid);
            if(source?.outcome!=='untried'||source.attempt_id!==item.plan.attempt_id||source.version!==item.plan.version)
              throw Error('Kế hoạch đã thay đổi. Hãy làm mới danh sách đối chiếu.');
            await openNote(data.item,item.sid,null,null);
            return;
          }
          if(action==='draft'){
            const current=await request({action:'release_status',id:item.note_id,sid:item.sid});
            if(ticket!==revision||opening!==operation)return;
            if(!current.supported||current.repo!==item.repo||!current.watch||!current.release)
              throw Error('Thông tin theo dõi đã thay đổi. Làm mới danh sách trước khi tạo bản nháp.');
            tag=current.release.tag;
            if(typeof tag!=='string'||!tag.trim()||tag.length>120||/[\x00-\x1f\x7f-\x9f]/.test(tag))
              throw Error('Tag release không thể dùng trong trường phiên bản thử (tối đa 120 ký tự). Mở kết quả thử để nhập phiên bản phù hợp.');
            if(current.plan?.attempt_id!==item.plan?.attempt_id||current.plan?.version===tag||
               (current.trial&&current.trial.attempt_id!==trial.attempt_id))
              throw Error('Kế hoạch hoặc kết quả thử đã thay đổi. Hãy làm mới danh sách đối chiếu.');
          }
          await openNote(data.item,item.sid,tag,item.trial.attempt_id);
        }catch(error){if(ticket===revision&&opening===operation)status(error.message)}
        finally{if(opening===operation)opening=0;button.disabled=false}
      };
      actions.append(button);
    }
    box.append(actions);return box;
  }
  async function load(append=false){
    if(loading||append&&nextOffset===null)return;
    const ticket=revision, operation=++loadRequest, offset=append?nextOffset:0;
    loading=operation;countRequest++;more.disabled=true;refresh.disabled=true;
    message.textContent='Đang đọc danh sách từ dữ liệu trên máy…';
    try{
      const data=await request({action:'review_list',...(offset?{offset,...(snapshot?{snapshot}:{})}:{})});
      if(ticket!==revision||loading!==operation)return;
      const restarted=offset>0&&data.offset===0, extending=append&&!restarted;
      const seen=new Set(extending?items.map(item=>item.note_id+':'+item.sid):[]);
      const added=data.items.filter(item=>{const key=item.note_id+':'+item.sid;if(seen.has(key))return false;seen.add(key);return true});
      items=extending?[...items,...added]:added;total=data.total;nextOffset=data.next_offset;hasPage=true;
      snapshot=typeof data.snapshot==='string'?data.snapshot:null;
      if(!extending)list.replaceChildren();
      list.append(...added.map(item=>card(item,ticket)));
      if(!items.length)list.append(node('p','Chưa có kết quả thử cần xem lại theo release đã lưu.','dempty'));
      badge(total);message.textContent=(restarted?'Danh sách đã thay đổi; đã tải lại từ đầu. ':'')+items.length+'/'+total+' mục · Chỉ đọc dữ liệu trên máy.';
      more.hidden=nextOffset===null;more.textContent='Xem thêm';
    }catch(error){
      if(ticket!==revision||loading!==operation)return;
      message.textContent='Chưa đọc được danh sách. '+error.message;more.hidden=false;more.textContent='Thử lại';
    }finally{
      if(ticket===revision&&loading===operation){loading=0;more.disabled=false;refresh.disabled=false}
    }
  }
  function render(){
    revision++;loading=0;opening=0;nextOffset=null;snapshot=null;items=[];total=0;hasPage=false;list.replaceChildren();more.hidden=true;
    return load();
  }
  async function counts(){
    if(loading)return;
    const ticket=revision, operation=++countRequest;
    try{
      const data=await request({action:'review_list'});
      if(ticket===revision&&operation===countRequest&&!loading)badge(data.total);
    }catch{if(ticket===revision&&operation===countRequest&&!loading)$('dReviewCount').textContent='–'}
  }
  function reset(){
    revision++;countRequest++;loading=0;opening=0;nextOffset=null;snapshot=null;items=[];total=0;hasPage=false;
    list.replaceChildren();message.textContent='';badge(0);more.hidden=true;more.disabled=false;refresh.disabled=false;
  }
  refresh.onclick=render;more.onclick=()=>load(hasPage);
  return {render,counts,reset};
}
