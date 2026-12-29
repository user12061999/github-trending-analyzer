// Runs inside the live dashboard. Browser-only follows never become schedules on their own.
function createDiscoveryTracking({$, request, load, save, status, restore, showResults, labels, same, settings}) {
  const allowed=['github','issues','docs','stackoverflow','articles'];
  const times={6:'Mỗi 6 giờ',24:'Mỗi ngày',168:'Mỗi tuần'};
  const when=t=>t?new Date(t*1000).toLocaleString('vi-VN'):'Chưa kiểm tra';
  const list=$('dWatchList'), dialog=$('dWatchDialog'), interval=$('dInterval');
  let pending=null, revision=0, lastList='';
  function node(tag,text='',style=''){
    const el=document.createElement(tag);el.className=style;el.textContent=text;return el;
  }
  function button(text,handle){
    const el=node('button',text);
    el.onclick=async()=>{
      el.disabled=true;status('');
      try{await handle()}catch(err){status(err.message)}finally{el.disabled=false}
    };
    return el;
  }
  function setup(cfg,upgrade=false){
    if(cfg.query.length<3||!cfg.sources.length)return status('Nhập ít nhất 3 ký tự và chọn nguồn để theo dõi.');
    pending=cfg;
    $('dWatchQuery').textContent=cfg.query;
    $('dWatchError').textContent='';
    $('dCancelWatch').disabled=interval.disabled=false;
    interval.value=upgrade?'24':'0';
    interval.onchange();dialog.showModal();
  }
  interval.onchange=()=>{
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
    const {query,sources,mode,use,profile}=pending, cfg={query,sources,mode,use};
    const auto=interval.value!=='0';
    $('dCancelWatch').disabled=interval.disabled=$('dConfirmWatch').disabled=true;
    try{
      if(auto){
        await request({action:'track_add',query,sources,mode,profile,interval_hours:Number(interval.value)});
      }else{
        const items=load('follow');
        if(items.some(x=>same(x,cfg)))throw Error('Trình duyệt đã lưu truy vấn này.');
        const previous=load('history').find(x=>same(x,cfg));
        if(!save('follow',[{...cfg,seen:previous?.seen||[]},...items]))throw Error('Không lưu được trên trình duyệt.');
      }
      dialog.close();
      if(!$('dTracking').hidden)await render();else counts();
      status(auto?'Đã bật lịch. Xem tiến độ trong Nghiên cứu của tôi → Theo dõi.':'Đã theo dõi thủ công. Tìm lại để xem URL mới.');
    }catch(err){$('dWatchError').textContent=err.message}
    finally{$('dCancelWatch').disabled=interval.disabled=$('dConfirmWatch').disabled=false}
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
    async function change(action,extra){await call(action,extra);await render()}
    const check=button('Kiểm tra ngay',async()=>{
      check.textContent='Đang kiểm tra…';
      try{await change('track_check')}finally{check.textContent='Kiểm tra ngay'}
    });
    check.disabled=item.running;
    buttons.append(button('Thay đổi',async()=>{
      if(!changes.hidden){changes.hidden=true;return}
      const current=await call('track_get');showChanges(changes,current);
      if(current.unread)changes.prepend(button('Đánh dấu đã đọc',()=>change('track_read',{through:current.last_event})));
    }),button('Xem kết quả',async()=>{
      const current=await call('track_get');
      if(!current.results.length)return status('Lịch này chưa có kết quả.');
      showResults(current.results,current);
    }),check,button(item.paused?'Tiếp tục':'Tạm dừng',()=>change('track_pause',{paused:!item.paused})),
    button('Khôi phục truy vấn',()=>restore(item)),button('Xóa lịch',()=>{
      if(confirm('Xóa lịch và nhật ký thay đổi của truy vấn này?'))return change('track_delete');
    }));
    box.append(buttons,changes);return box;
  }
  function badges(data){
    $('dUnread').textContent=data.unread?data.unread+' mới':'';
    $('dWatchesCount').textContent=data.items.length+load('follow').length;
  }
  function showList(data){
    lastList=JSON.stringify(data.items);
    list.replaceChildren(...data.items.map(card));
    if(!data.items.length&&!load('follow').length)list.append(node('p','Trong AI Discovery, nhập mục tiêu rồi chọn “Theo dõi truy vấn”.','dempty'));
  }
  async function counts(){
    const ticket=revision;
    try{
      const data=await request({action:'track_list'});
      if(ticket!==revision)return;
      badges(data);
      if(!$('dTracking').hidden && JSON.stringify(data.items)!==lastList && !list.querySelector('.dchanges:not([hidden]), :focus'))showList(data);
    }
    catch{if(ticket===revision)$('dWatchesCount').textContent='–'}
  }
  async function render(){
    const ticket=++revision;manualList();
    try{
      const data=await request({action:'track_list'});
      if(ticket!==revision)return;
      badges(data);showList(data);
    }catch(err){if(ticket===revision)list.textContent='Chưa tải được lịch. '+err.message}
  }
  $('dRefresh').onclick=render;
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)counts()});
  setInterval(()=>{if(!document.hidden)counts()},60000);
  function reset(){
    revision++;lastList='';pending=null;
    list.replaceChildren();$('dManualList').replaceChildren();
    $('dUnread').textContent='';$('dWatchesCount').textContent='–';
  }
  return {counts,render,reset};
}
