import {$,$$,main,dialog,icon,esc,btn,api,toast,report,modal,cancel,primary,onSubmit,drop,upload,
  empty,state,go,titleBar,fileUrl,imageUrl,imageTypes,date,elapsed} from './ui.js'
import {showBrand} from './brand.js'
import {showEditor} from './editor.js'
import {showAnalysis} from './analysis.js'
import {showGeneration} from './generate.js'

const pages = {
  projects:['Dự án sách','folder-open'], brand:['Thương hiệu','palette'],
  history:['Lịch sử tạo bìa','history'], favorites:['Yêu thích','star'], archive:['Đã lưu trữ','archive']
}
const statuses = {draft:'Bản nháp', design:'Đang thiết kế', done:'Hoàn thành'}
const badge = status => `<span class="badge ${status}">${statuses[status]}</span>`
const nav = key=>`<a href="#${key}">${icon(pages[key][1],20)}${pages[key][0]}</a>`
const options = selected=>Object.entries(statuses).map(([k,v])=>`<option value="${k}" ${selected===k?'selected':''}>${v}</option>`).join('')
const hideSamples = ()=>localStorage.hideSamples==='yes'
let active='', previous='', projects=[], view=localStorage.view || 'grid'
let search='', status='', sort='recent'

$('#side').innerHTML=`<a href="#projects" class="logo"><img src="/mark.svg" alt="" width="42"><div>ZIM AI<small>Book Cover Generator</small></div></a>
<nav><small>Không gian làm việc</small>${nav('projects')}${nav('brand')}${nav('history')}
<hr><small>Thư viện</small>${nav('favorites')}${nav('archive')}</nav>
<div class="sideFoot">
<button class="plain" id="samples"></button>
<div class="storage">${icon('hard-drive',20)}<div>Lưu trữ cục bộ<small><i></i> Đã kết nối</small></div></div>
</div>`
$('#top').innerHTML=`<div class="row">${btn('toggle','panel-left','Ẩn hoặc hiện thanh bên')}<span class="divider"></span>
<a class="crumb" href="#projects">Không gian làm việc</a>${icon('chevron-right',15)}<strong id="page"></strong></div>
<button class="plain" id="help">${icon('circle-help')}<span>Hướng dẫn</span></button>`
function sampleLabel(){
  $('#samples').innerHTML=icon(hideSamples()?'eye':'eye-off')+(hideSamples()?'Hiện dự án mẫu':'Ẩn dự án mẫu')
}
sampleLabel()
$('#samples').onclick=()=>{
  localStorage.hideSamples=hideSamples()?'no':'yes'
  sampleLabel()
  if(['projects','favorites','archive'].includes(active)) renderCards()
  else toast(hideSamples()?'Đã ẩn dự án mẫu khỏi danh sách.':'Đã bật hiển thị dự án mẫu.')
}
$('#help').onclick=()=>modal('Hướng dẫn sử dụng',`
  <div><h3>1. Tạo dự án sách</h3><p>Đặt tên dự án, thêm PDF đọc thử và ảnh bìa tham chiếu. Bạn có thể bổ sung tài liệu sau.</p></div>
  <div><h3>2. Cấu hình thương hiệu</h3><p>Thêm logo, phông chữ, bảng màu, tỷ lệ, vùng bố cục và quy tắc đã được duyệt. Mỗi lần lưu tạo một phiên bản riêng.</p></div>
  <div><h3>3. Thiết kế bìa</h3><p>Mở dự án, chọn Thiết kế bìa, thêm chữ và hình. Nhấp đúp để sửa chữ. Kiểm tra trước khi lưu phiên bản hoặc tải ảnh PNG.</p></div>
  <div><h3>4. Xem lại phiên bản</h3><p>Mở Lịch sử tạo bìa để xem và chỉnh sửa lại một bản đã lưu. Các bìa mẫu là ảnh minh họa phẳng, độc lập với thương hiệu.</p></div>`)
$('[data-act=toggle]').onclick=()=>document.body.classList.toggle(innerWidth<=850?'opened':'collapsed')
$('#shade').onclick=()=>document.body.classList.remove('opened')
window.addEventListener('beforeunload',e=>{if(state.dirty){e.preventDefault();e.returnValue=''}})
window.addEventListener('unhandledrejection',e=>report(e.reason))
window.addEventListener('hashchange',route)

async function route(){
  const hash = location.hash || '#projects'
  if (state.dirty && !confirm('Bạn có thay đổi chưa lưu. Rời trang và bỏ thay đổi?')) {
    history.replaceState(null,'',previous)
    return
  }
  previous=hash
  state.dirty=false
  state.cleanup?.()
  state.cleanup=null
  dialog.close()
  document.body.classList.remove('opened')
  const [key,id,log] = hash.slice(1).split('/')
  const next=Object.hasOwn(pages,key)?key:'projects'
  if (next!==active) {search='';status=''}
  active=next
  $$('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+active))
  $('#page').textContent=key==='edit'?'Thiết kế bìa':key==='project'?'Chi tiết dự án':key==='analysis'?'Phân tích sách':pages[active][0]
  if(key==='generate')$('#page').textContent='Tạo bìa tự động'
  main.onclick=main.onchange=main.oninput=null
  main.innerHTML='<div class="empty">Đang tải…</div>'
  window.scrollTo(0,0)
  try {
    if (key==='brand') await showBrand()
    else if (key==='generate') await showGeneration(Number(id),Number(log))
    else if (key==='analysis') await showAnalysis(Number(id))
    else if (key==='edit') await showEditor(Number(id),Number(log))
    else if (key==='project') await detail(Number(id))
    else if (key==='history') main.innerHTML=titleBar(pages.history[0])+historyRows(await api('/logs'))
    else await listing()
  } catch(e) {
    main.innerHTML=empty('circle-alert',esc(e.message),'<a href="#projects">Về danh sách dự án</a>')
    $('.storage small').textContent='Không tải được dữ liệu'
  }
}
async function listing(){
  projects=await api('/projects')
  main.innerHTML=titleBar(pages[active][0],active==='projects'?`<button class="primary" data-act="new">${icon('plus',20)}Tạo dự án</button>`:'',0)+`
  <section class="tools">
    <label class="search">${icon('search')}<input type="search" placeholder="Tìm kiếm dự án..." value="${esc(search)}" aria-label="Tìm kiếm dự án"></label>
    <div class="filters row">
      <label class="selectwrap">${icon('sliders-horizontal',16)}<select aria-label="Trạng thái" id="filter">
        <option value="">Tất cả trạng thái</option>${options(status)}</select>${icon('chevron-down',15)}</label>
      <label class="selectwrap">${icon('arrow-down-wide-narrow',17)}<select id="sort" aria-label="Sắp xếp">
        <option value="recent">Mới nhất</option><option value="old">Cũ nhất</option><option value="name">Tên A – Z</option></select>${icon('chevron-down',15)}</label>
      <div class="segment">${btn('grid','layout-grid','Dạng lưới')}${btn('list','list','Danh sách')}</div>
    </div>
  </section><section id="cards"></section>`
  $('#sort').value=sort
  $('.search input').oninput=e=>{search=e.target.value;renderCards()}
  $('#filter').onchange=e=>{status=e.target.value;renderCards()}
  $('#sort').onchange=e=>{sort=e.target.value;renderCards()}
  main.onclick=async e=>{
    const action=e.target.closest('[data-act]')?.dataset.act
    const id=Number(e.target.closest('[data-id]')?.dataset.id)
    const item=projects.find(p=>p.id===id)
    if(action==='new') projectModal()
    if(['grid','list'].includes(action)) {view=localStorage.view=action;renderCards()}
    if(action==='star') {
      await api('/projects/'+id,{...item,favorite:!item.favorite},'PUT')
      item.favorite=!item.favorite
      renderCards()
    }
    if(action==='menu') projectMenu(item)
  }
  renderCards()
}
function picture(p){
  const src=p.preview?fileUrl(p.preview):p.sample?imageUrl('sample-'+p.sample):''
  return `<div class="cover tint${p.sample||0}">${src?
    `<div class="book"><img alt="" src="${src}"></div>`:
    `<div class="blank">${icon('book-open',30)}<small>Chưa có bìa</small></div>`}</div>`
}
function renderCards(){
  const fold=v=>v.normalize('NFD').replace(/\p{Diacritic}/gu,'').toLowerCase().replaceAll('đ','d')
  const items=projects.filter(p=>!!p.archived===(active==='archive') &&
    (active!=='favorites'||p.favorite) && !(p.sample && hideSamples()) &&
    (!status || p.status===status) && fold(p.title+' '+p.author).includes(fold(search.trim())))
  if(sort==='name') items.sort((a,b)=>a.title.localeCompare(b.title,'vi'))
  if(sort==='old') items.reverse()
  $('.count').textContent=items.length
  $$('.segment button').forEach(b=>b.classList.toggle('selected',b.dataset.act===view))
  $('#cards').className=view
  $('#cards').innerHTML=items.map(p=>`<article class="card" data-id="${p.id}">
    <a class="cardlink" href="#project/${p.id}">${picture(p)}
    <div class="meta"><h3 title="${esc(p.title)}">${esc(p.title)}</h3>
    <div class="sub row between">${badge(p.status)}<small class="row" title="${date(p.updated)}">${icon('clock-3',14)}${elapsed(p.updated)}</small></div></div></a>
    ${btn('star','star',p.favorite?'Bỏ yêu thích':'Yêu thích',p.favorite?'favorite':'')}
    ${btn('menu','ellipsis','Tùy chọn dự án')}</article>`).join('') ||
    empty('folder-open',search||status?'Không tìm thấy dự án':'Chưa có dự án',search||status?'Thử đổi từ khóa hoặc trạng thái.':active==='projects'?'Chọn “Tạo dự án” để bắt đầu.':'')
}
function projectMenu(p) {
  modal(p.title,`<a class="button" href="#edit/${p.id}">${icon('pen-tool')}Thiết kế bìa</a>
    <button type="button" id="change">${icon('pencil')}Sửa thông tin</button>
    <button type="button" id="archive">${icon(p.archived?'archive-restore':'archive')}${p.archived?'Khôi phục dự án':'Lưu trữ dự án'}</button>`)
  $('#change').onclick=()=>projectModal(p)
  $('#archive').onclick=async()=>{
    await api('/projects/'+p.id,{...p,archived:!p.archived},'PUT')
    dialog.close()
    await listing()
    toast(p.archived?'Đã khôi phục dự án':'Đã chuyển vào mục Đã lưu trữ')
  }
}
function projectModal(p){
  modal(p?'Sửa thông tin dự án':'Tạo dự án sách',`
    <label>Tên dự án *<input required name="title" maxlength="180" placeholder="Nhập tên sách" value="${esc(p?.title)}"></label>
    <div class="two"><label>Tác giả<input name="author" maxlength="140" placeholder="Tên tác giả" value="${esc(p?.author)}"></label>
    <label>Trạng thái<select name="status">${options(p?.status)}</select></label></div>
    <label>Mô tả<textarea name="description" rows="2" maxlength="3000" placeholder="Nội dung hoặc ý tưởng bìa…">${esc(p?.description)}</textarea></label>
    ${p?'':drop('pdf','Tải lên PDF đọc thử','.pdf','Tùy chọn · Tối đa 40 MB')+drop('reference','Tải lên bìa tham chiếu',imageTypes,'Chọn nhiều ảnh JPG, PNG, WebP · 12 MB/ảnh',true)}
    `, cancel+primary(p?'Lưu thay đổi':'Tạo dự án',p?'save':'plus'))
  onSubmit(async (data,form)=>{
    const body=Object.fromEntries(data)
    delete body.reference
    delete body.pdf
    const item=await api(p?'/projects/'+p.id:'/projects',{...p,...body},p?'PUT':'POST')
    let failed=[]
    if(!p) for(const kind of ['pdf','reference']) {
      for(const file of form.elements[kind].files) {
        try { await upload('/projects/'+item.id+'/files/'+kind,file) }
        catch(e){ failed.push(file.name+': '+e.message) }
      }
    }
    dialog.close()
    if(!p) {
      search=status=''
      go('project/'+item.id)
    } else await route()
    toast(failed.length?'Đã tạo dự án. Chưa tải được '+failed.join(', '):p?'Đã cập nhật dự án':'Đã tạo dự án',!!failed.length)
  })
}
async function detail(id){
  const p=await api('/projects/'+id)
  const logs=await api('/logs?pid='+id)
  const pdf=p.files.find(f=>f.kind==='pdf')
  const refs=p.files.filter(f=>f.kind==='reference')
  const latest=logs.find(l=>l.editable)
  const remove=f=>btn('remove-'+f.id,'x','Gỡ tệp')
  main.innerHTML=`<a href="#projects" class="back">${icon('arrow-left',16)} Dự án sách</a>`+
    titleBar(p.title,`${btn('change','pencil','Sửa thông tin')}<a class="button" href="#analysis/${id}">${icon('file-text')}Phân tích sách</a><a class="button" href="#edit/${id}">${icon('pen-tool')}Thiết kế bìa</a><a class="button primary" href="#generate/${id}">${icon('sparkles')}Tạo bìa tự động</a>`)+`
    <div class="detail"><div class="panel stack">${picture({...p,preview:latest?.preview})}
    <div class="row between">${badge(p.status)}<small>${p.sample?'Dự án mẫu':date(p.created)}</small></div>
    ${p.author?`<strong>${esc(p.author)}</strong>`:''}<p class="pre">${esc(p.description)}</p></div>
    <div class="panel stack"><h2>PDF đọc thử</h2>
    ${pdf?`<div class="file row">${icon('file-text')}<a target="_blank" rel="noopener" href="${fileUrl(pdf.id)}">${esc(pdf.name)} · ${pdf.pages} trang</a>${remove(pdf)}</div>`:''}
    ${drop('pdf',pdf?'Thay PDF':'Tải lên PDF đọc thử','.pdf','Tối đa 40 MB')}
    ${pdf?`<a class="back" href="#analysis/${id}">${icon('file-text')}Chọn trang và trích xuất nội dung</a>`:
      '<div class="row wrap"><button data-act="sample">Dùng PDF đọc thử của ZIM</button><a class="sourceLink" href="https://zim.vn/sach/understanding-vocab-for-ielts-2nd-edition" target="_blank" rel="noopener">Xem nguồn ↗</a></div>'}
    <h2>Bìa tham chiếu (${refs.length})</h2>
    ${refs.length?`<div class="refs">${refs.map(f=>`<div><a target="_blank" rel="noopener" href="${fileUrl(f.id)}"><img alt="${esc(f.name)}" src="${fileUrl(f.id)}"></a>${remove(f)}</div>`).join('')}</div>`:''}
    ${drop('reference','Thêm bìa tham chiếu',imageTypes,'Chọn nhiều ảnh JPG, PNG, WebP · 12 MB/ảnh',true)}
    </div></div><h2 class="section">Lịch sử tạo bìa</h2>${historyRows(logs)}`
  main.onchange=async e=>{
    const input=e.target
    input.disabled=true
    try {
      for(const file of input.files) await upload('/projects/'+id+'/files/'+input.name,file)
      toast('Đã tải tệp lên')
    } finally {await detail(id)}
  }
  main.onclick=async e=>{
    const action=e.target.closest('[data-act]')?.dataset.act || ''
    if(action==='change') projectModal(p)
    if(action==='sample'){
      const button=e.target.closest('button')
      button.disabled=true
      try{
        await api('/projects/'+id+'/sample',{})
        if(button.isConnected)go('analysis/'+id)
      }finally{button.disabled=false}
    }
    if(action.startsWith('remove-') && confirm('Gỡ tệp này khỏi dự án?')) {
      await api('/projects/'+id+'/files/'+action.slice(7),null,'DELETE')
      await detail(id)
    }
  }
}
function historyRows(logs){
  return '<section class="panel history">'+(logs.map(l=>`<div class="log row">
    ${l.preview?`<a href="${fileUrl(l.preview)}" target="_blank" rel="noopener"><img src="${fileUrl(l.preview)}" alt="Xem ảnh"></a>`:icon('circle-alert')}
    <div class="grow"><a href="#project/${l.project_id}"><strong>${esc(l.title)}</strong></a>
    <small>${l.action==='ai'?'Tạo ảnh AI':l.action==='compose'?'Tạo bìa tự động':'Lưu bìa'} · ${date(l.created)}${l.brand_version?' · Thương hiệu v'+l.brand_version:''}</small>
    ${l.prompt?`<details><summary>Mô tả đã dùng</summary>${esc(l.prompt)}</details>`:''}<div class="alert">${esc(l.error)}</div></div>
    ${l.error?'':`<a class="button" href="#edit/${l.project_id}/${l.id}">${l.editable?'Mở bản này':'Dùng ảnh'}</a>`}</div>`).join('')||
    empty('history','Chưa có lịch sử','Ảnh AI và các phiên bản bìa đã lưu sẽ xuất hiện tại đây.'))+'</section>'
}
route()
