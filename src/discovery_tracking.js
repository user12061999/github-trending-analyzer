// Runs inside the live dashboard. Browser-only follows never become schedules on their own.
function createDiscoveryTracking({$, request, load, save, status, restore, showResults, labels, same, settings}) {
  const allowed=['github','issues','docs','stackoverflow','articles'];
  const times={6:'Mỗi 6 giờ',24:'Mỗi ngày',168:'Mỗi tuần'};
  const when=t=>t?new Date(t*1000).toLocaleString('vi-VN'):'Chưa kiểm tra';
  const list=$('dWatchList'), dialog=$('dWatchDialog'), interval=$('dInterval');
  let pending=null, revision=0, lastList='', listRequest=0, rendering=0;
  function node(tag,text='',style=''){
    const el=document.createElement(tag);el.className=style;el.textContent=text;return el;
  }
  function button(text,handle){
    const el=node('button',text), ticket=revision;
    el.onclick=async()=>{
      if(el.disabled||ticket!==revision)return;
      el.disabled=true;status('');
      try{await handle()}catch(err){if(ticket===revision)status(err.message)}finally{el.disabled=false}
    };
    return el;
  }
  function releaseRepo(value){
    return typeof value==='string'&&/^[a-z0-9](?:[a-z0-9-]{0,37}[a-z0-9])?\/[a-z0-9_.-]{1,100}$/i.test(value)
      &&!['.','..'].includes(value.split('/')[1])?value.toLowerCase():'';
  }
  function releaseLink(release,repo){
    const link=node('a',release.tag||'Xem release');
    try{
      const url=new URL(release.url);
      const prefix='/'+repo+'/releases/tag/';
      if(releaseRepo(repo)&&url.protocol==='https:'&&url.hostname==='github.com'&&!url.port&&!url.username&&!url.password
        &&url.pathname.toLowerCase().startsWith(prefix)&&url.pathname.length>prefix.length)link.href=url.href;
    }catch{}
    link.target='_blank';link.rel='noopener noreferrer';return link;
  }
  function published(value){
    const date=value&&new Date(value);
    return date&&!Number.isNaN(date.getTime())?date.toLocaleString('vi-VN'):'Chưa có ngày phát hành';
  }
  function releaseNotes(release,repo){
    const details=node('details'), body=node('pre',release.body||'Release này chưa có ghi chú trong bản đã lưu.');
    body.style.whiteSpace='pre-wrap';body.style.overflowWrap='anywhere';
    details.append(node('summary','Ghi chú phát hành'),body);
    if(release.body_truncated)details.append(node('p','Ghi chú đã được rút gọn trong bản lưu trên máy.'));
    const full=releaseLink(release,repo);full.textContent='Đọc đầy đủ trên GitHub ↗';details.append(full);return details;
  }
  function manualOption(visible){
    const option=[...interval.options].find(item=>item.value==='0');
    if(option){option.hidden=!visible;option.disabled=!visible}
  }
  function setup(cfg,upgrade=false){
    if(cfg.query.length<3||!cfg.sources.length)return status('Nhập ít nhất 3 ký tự và chọn nguồn để theo dõi.');
    pending=cfg;
    manualOption(true);$('dWatchTitle').textContent='Theo dõi truy vấn';
    $('dWatchQuery').textContent=cfg.query;
    $('dWatchError').textContent='';
    $('dCancelWatch').disabled=interval.disabled=false;
    interval.value=upgrade?'24':'0';
    interval.onchange();dialog.showModal();
  }
  function watchRelease(value,onAdded){
    const repo=releaseRepo(value);
    if(!repo)return status('Chọn một repository GitHub hợp lệ để theo dõi phiên bản.');
    pending={kind:'release',repo,onAdded};
    manualOption(false);$('dWatchTitle').textContent='Theo dõi phiên bản';
    $('dWatchQuery').textContent=repo;$('dWatchError').textContent='';
    $('dCancelWatch').disabled=interval.disabled=false;interval.value='24';
    interval.onchange();dialog.showModal();
  }
  interval.onchange=()=>{
    if(!pending)return;
    if(pending.kind==='release'){
      if(interval.value==='0')interval.value='24';
      $('dWatchConsent').textContent=`Lưu lịch trên máy chạy server. Khi server mở, đọc release ổn định của ${pending.repo} từ GitHub ngay lần đầu và theo lịch. Chỉ gửi tên repo, không gửi báo cáo, kết quả thử hoặc hồ sơ. Không dùng AI. Có sử dụng hạn mức GitHub. Bạn có thể tạm dừng bất cứ lúc nào.`;
      $('dConfirmWatch').textContent='Bật theo dõi phiên bản';$('dConfirmWatch').disabled=false;return;
    }
    const auto=interval.value!=='0', unsupported=pending.sources.some(s=>!allowed.includes(s));
    const sources=pending.sources.map(s=>labels[s]).join(', ');
    $('dWatchConsent').textContent=!auto?'Chỉ lưu truy vấn trong trình duyệt. Tìm lại để thấy URL mới.':unsupported?
      'Lịch tự động không dùng Brave hoặc Tavily. Bỏ các nguồn này trong tùy chọn rồi thử lại.':
      `Lưu truy vấn${pending.profile?' và bản sao hồ sơ':''} trên máy chạy server. Khi server mở, gửi từ khóa tới ${sources} ngay lần đầu và theo lịch. Không dùng AI. Việc kiểm tra sử dụng hạn mức nguồn. Bạn có thể tạm dừng bất cứ lúc nào.`;
    $('dConfirmWatch').textContent=auto?'Bật lịch tự động':'Lưu thủ công';
    $('dConfirmWatch').disabled=auto&&unsupported;
  };
  $('dCancelWatch').onclick=()=>dialog.close();
  dialog.oncancel=e=>{if(interval.disabled)e.preventDefault()};
  $('dFollow').onclick=()=>{
    const cfg=settings();setup({...cfg,profile:cfg.use?$('dProfile').value.trim():''});
  };
  $('dConfirmWatch').onclick=async()=>{
    if(!pending||interval.disabled)return;
    const current=pending;
    const {query,sources,mode,use,profile}=current, cfg={query,sources,mode,use};
    const release=current.kind==='release';
    const auto=interval.value!=='0';
    $('dCancelWatch').disabled=interval.disabled=$('dConfirmWatch').disabled=true;
    try{
      if(release){
        await request({action:'track_add',kind:'release',repo:current.repo,interval_hours:Number(interval.value)});
      }else if(auto){
        await request({action:'track_add',query,sources,mode,profile,interval_hours:Number(interval.value)});
      }else{
        const items=load('follow');
        if(items.some(x=>same(x,cfg)))throw Error('Trình duyệt đã lưu truy vấn này.');
        const previous=load('history').find(x=>same(x,cfg));
        if(!save('follow',[{...cfg,seen:previous?.seen||[]},...items]))throw Error('Không lưu được trên trình duyệt.');
      }
      if(pending!==current)return;
      dialog.close();
      if(!$('dTracking').hidden)await render();else counts();
      if(pending!==current)return;
      status(release?'Đã bật theo dõi phiên bản. Xem tiến độ trong Nghiên cứu của tôi → Theo dõi.':auto?'Đã bật lịch. Xem tiến độ trong Nghiên cứu của tôi → Theo dõi.':'Đã theo dõi thủ công. Tìm lại để xem URL mới.');
      if(release&&current.onAdded)await current.onAdded();
    }catch(err){if(pending===current)$('dWatchError').textContent=err.message}
    finally{if(pending===current)$('dCancelWatch').disabled=interval.disabled=$('dConfirmWatch').disabled=false}
  };
  function manualList(){
    const box=$('dManualList'), items=load('follow');box.replaceChildren();
    if(items.length)box.append(node('h3','Thủ công trên trình duyệt'));
    items.forEach((cfg,i)=>{
      const card=node('div','','dcard'), actions=node('div','','drow');
      actions.append(button('Khôi phục',()=>restore(cfg)),button('Tạo lịch riêng',()=>setup({...cfg,profile:cfg.use?$('dProfile').value.trim():''},true)),
        button('Bỏ theo dõi',()=>{if(save('follow',items.filter((_,n)=>n!==i)))return render()}));
      card.append(node('strong',cfg.query),actions);box.append(card);
    });
  }
  function showChanges(panel,item){
    panel.replaceChildren();panel.hidden=false;
    if(!item.events.length)panel.append(node('p','Chưa ghi nhận thay đổi.'));
    for(const event of item.events){
      const line=node('div','','drow'), link=node('a',event.row.title+' ↗');
      if(/^https?:\/\//i.test(event.row.url))link.href=event.row.url;
      link.target='_blank';link.rel='noopener noreferrer';
      line.append(node('small',when(event.at)),link,node('span',event.kind==='new'?'Nguồn mới':'Đã đổi · '+event.detail));
      if(event.id>item.read_through)line.prepend(node('span','Chưa đọc','dtag'));
      panel.append(line);
    }
    const unique=[...new Map(item.events.map(e=>[e.row.url,e.row]).reverse()).values()].reverse();
    if(unique.length)panel.prepend(button('Xem nguồn có thay đổi',()=>showResults(unique,item)));
  }
  function card(item){
    if(item.kind==='release')return releaseCard(item);
    const ticket=revision;
    const box=node('article','','dcard'), head=node('div','','drow'), buttons=node('div','','drow');
    const changes=node('div','','dchanges');changes.hidden=true;
    head.append(node('h3',item.query));
    if(item.unread)head.append(node('span',item.unread+' chưa đọc','dtag'));
    const state=item.running?'Đang kiểm tra…':item.paused?'Đã tạm dừng':item.next_check*1000<Date.now()?'Đang chờ lượt':'Lần tới '+when(item.next_check);
    const mode={quick:'Nhanh',deep:'Chuyên sâu',full:'Toàn diện'}[item.mode];
    box.append(head,node('p',[times[item.interval_hours],mode,item.sources.map(s=>labels[s]).join(', '),item.profile?'Có hồ sơ':''].filter(Boolean).join(' · ')),
      node('small',`${item.last_checked?'Lần cuối '+when(item.last_checked):'Chưa kiểm tra'} · ${state}`));
    if(item.warning)box.append(node('p',item.warning,'dwarn'));
    const call=async(action,extra={})=>(await request({action,id:item.id,...extra})).item;
    async function change(action,extra){await call(action,extra);if(ticket===revision)await render()}
    const check=button('Kiểm tra ngay',async()=>{
      check.textContent='Đang kiểm tra…';
      try{await change('track_check')}finally{check.textContent='Kiểm tra ngay'}
    });
    check.disabled=item.running;
    buttons.append(button('Thay đổi',async()=>{
      if(!changes.hidden){changes.hidden=true;return}
      const current=await call('track_get');if(ticket!==revision)return;showChanges(changes,current);
      if(current.unread)changes.prepend(button('Đánh dấu đã đọc',()=>change('track_read',{through:current.last_event})));
    }),button('Xem kết quả',async()=>{
      const current=await call('track_get');
      if(ticket!==revision)return;
      if(!current.results.length)return status('Lịch này chưa có kết quả.');
      showResults(current.results,current);
    }),check,button(item.paused?'Tiếp tục':'Tạm dừng',()=>change('track_pause',{paused:!item.paused})),
    button('Khôi phục truy vấn',()=>restore(item)),button('Xóa lịch',()=>{
      if(confirm('Xóa lịch và nhật ký thay đổi của truy vấn này?'))return change('track_delete');
    }));
    box.append(buttons,changes);return box;
  }
  function releaseChanges(panel,item){
    panel.replaceChildren();panel.hidden=false;
    if(!item.events.length)panel.append(node('p','Chưa ghi nhận thay đổi release. Lần kiểm tra thành công đầu tiên là mốc đối chiếu.'));
    for(const event of item.events){
      const line=node('div','','drow');
      line.append(node('small',when(event.at)),releaseLink(event.release,item.repo),
        node('span',event.detail||'Release đã thay đổi'));
      if(event.id>item.read_through)line.prepend(node('span','Chưa đọc','dtag'));
      panel.append(line,releaseNotes(event.release,item.repo));
    }
  }
  function releaseCard(item){
    const ticket=revision;
    const box=node('article','','dcard'), head=node('div','','drow'), buttons=node('div','','drow');
    const changes=node('div','','dchanges');changes.hidden=true;
    head.append(node('h3','Theo dõi phiên bản · '+item.repo));
    if(item.unread)head.append(node('span',item.unread+' chưa đọc','dtag'));
    const state=item.running?'Đang kiểm tra…':item.paused?'Đã tạm dừng':item.next_check*1000<Date.now()?'Đang chờ lượt':'Lần tới '+when(item.next_check);
    box.append(head,node('p',times[item.interval_hours]+' · GitHub Releases · Bản ổn định'),
      node('small',`${item.last_checked?'Lần cuối '+when(item.last_checked):'Chưa kiểm tra'} · ${state}`));
    if(item.release){
      const latest=node('p');latest.append('Release đã đọc · ',releaseLink(item.release,item.repo),
        ' · '+published(item.release.published_at));box.append(latest,releaseNotes(item.release,item.repo));
    }else box.append(node('p',item.last_success?'Lần đọc thành công chưa tìm thấy release ổn định.':'Đang chờ lần đọc GitHub Releases thành công đầu tiên.'));
    box.append(node('small',item.last_success?'Đọc thành công lần cuối · '+when(item.last_success):'Chưa có lần đọc thành công.'));
    if(item.warning)box.append(node('p',item.warning,'dwarn'));
    const call=async(action,extra={})=>(await request({action,id:item.id,...extra})).item;
    async function change(action,extra){await call(action,extra);if(ticket===revision)await render()}
    const check=button('Kiểm tra ngay',async()=>{
      check.textContent='Đang kiểm tra…';
      try{await change('track_check')}finally{check.textContent='Kiểm tra ngay'}
    });
    check.disabled=item.running;
    buttons.append(button('Thay đổi',async()=>{
      if(!changes.hidden){changes.hidden=true;return}
      const current=await call('track_get');if(ticket!==revision)return;releaseChanges(changes,current);
      if(current.unread)changes.prepend(button('Đánh dấu đã đọc',()=>change('track_read',{through:current.last_event})));
    }),check,button(item.paused?'Tiếp tục':'Tạm dừng',()=>change('track_pause',{paused:!item.paused})),
    button('Xóa lịch',()=>{if(confirm('Xóa lịch theo dõi phiên bản và nhật ký thay đổi của repo này?'))return change('track_delete')}));
    box.append(buttons,changes);return box;
  }
  function badges(data){
    $('dUnread').textContent=data.unread?data.unread+' mới':'';
    $('dWatchesCount').textContent=data.items.length+load('follow').length;
  }
  function showList(data){
    lastList=JSON.stringify(data.items);
    list.replaceChildren(...data.items.map(card));
    if(!data.items.length&&!load('follow').length)list.append(node('p','Theo dõi truy vấn từ AI Discovery hoặc chọn “Theo dõi phiên bản” trong kết quả thử của một repo GitHub.','dempty'));
  }
  async function counts(){
    if(rendering)return;
    const ticket=revision, operation=++listRequest;
    try{
      const data=await request({action:'track_list'});
      if(ticket!==revision||operation!==listRequest)return;
      badges(data);
      if(!$('dTracking').hidden && JSON.stringify(data.items)!==lastList && !list.querySelector('.dchanges:not([hidden]), details[open], :focus'))showList(data);
    }
    catch{if(ticket===revision&&operation===listRequest)$('dWatchesCount').textContent='–'}
  }
  async function render(){
    const ticket=++revision, operation=++listRequest;rendering=operation;manualList();
    try{
      const data=await request({action:'track_list'});
      if(ticket!==revision||operation!==listRequest)return;
      badges(data);showList(data);
    }catch(err){if(ticket===revision&&operation===listRequest)list.textContent='Chưa tải được lịch. '+err.message}
    finally{if(rendering===operation)rendering=0}
  }
  $('dRefresh').onclick=render;
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)counts()});
  setInterval(()=>{if(!document.hidden)counts()},60000);
  function reset(){
    revision++;lastList='';pending=null;rendering=0;
    dialog.close();
    list.replaceChildren();$('dManualList').replaceChildren();
    $('dUnread').textContent='';$('dWatchesCount').textContent='–';
  }
  return {counts,render,reset,watchRelease};
}
