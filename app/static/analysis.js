import {$,$$,main,api,toast,icon,esc,empty,fileUrl,titleBar,date} from './ui.js'

const tabs={
  content:['Nội dung sách','file-text'], identity:['Bìa tham chiếu','palette'],
  plan:['Concept bìa','sparkles'], history:['Nhật ký','history']
}
const labels={
  title:'Tên sách',subtitle:'Phụ đề',topic:'Chủ đề chính',readers:'Độc giả',
  goals:'Mục tiêu học tập',highlights:'Nội dung nổi bật',illustration_concepts:'Gợi ý minh họa',
  colors:'Màu sắc',typography:'Kiểu chữ',logo_position:'Vị trí logo',
  visual_hierarchy:'Thứ bậc thị giác',layout:'Bố cục',illustration_style:'Phong cách minh họa',
  transformation:'Biến đổi thị giác',visual_metaphor:'Ẩn dụ hình ảnh',rationale:'Vì sao phù hợp',illustration_prompt:'Prompt minh họa',
  layout_proposal:'Đề xuất bố cục'
}
const info=record=>`<dl class="findings">${Object.entries(record).filter(([k])=>labels[k]).map(([k,v])=>
  `<dt>${labels[k]}</dt><dd>${esc(v||'Chưa rõ')}</dd>`).join('')}</dl>`
const permission=(id,title)=>`<label class="row permission"><input type="checkbox" id="${id}">${title}</label>`
const action=(id,label,disabled=false,symbol='sparkles')=>
  `<button class="primary" data-run="${id}" ${disabled?'disabled':''}>${icon(symbol)}${label}</button>`
const block=(title,body)=>`<section class="panel stack"><h2>${title}</h2>${body}</section>`
const picture=(key,i)=>`<a href="${fileUrl(key)}" target="_blank" rel="noopener"><img alt="Bìa ${i}" src="${fileUrl(key)}">Bìa ${i}</a>`

function numbers(value,limit){
  const result=new Set()
  for(const group of value.split(',')){
    const m=group.trim().match(/^(\d+)(?:\s*-\s*(\d+))?$/)
    if(!m)throw Error('Nhập số trang, ví dụ 3, 6-8.')
    const a=Number(m[1]),b=Number(m[2]||m[1])
    if(a<2 || b>limit || a>b)throw Error('Chỉ chọn trang từ 2 đến '+limit+'. Trang 1 đã bị khóa.')
    for(let n=a;n<=b;n++){
      result.add(n)
      if(result.size>60)throw Error('Chọn tối đa 60 trang mỗi lần.')
    }
  }
  return [...result].sort((a,b)=>a-b)
}

export async function showAnalysis(id){
  const base='/projects/'+id
  const url=base+'/analysis'
  const [project,initial]=await Promise.all([api(base),api(url)])
  const pdf=project.files.find(f=>f.kind==='pdf')
  const refs=project.files.filter(f=>f.kind==='reference')
  let data=initial,tab=pdf||!refs.length?'content':'identity'
  main.innerHTML=`<a class="back" href="#project/${id}">${icon('arrow-left',16)}Chi tiết dự án</a>`+
    titleBar('Phân tích sách',`<a class="button" href="#edit/${id}">${icon('pen-tool')}Thiết kế bìa</a><a class="button primary" href="#generate/${id}">${icon('sparkles')}Tạo bìa tự động</a>`)+`
    <p class="versionNote">${esc(project.title)} · Xử lý cục bộ với Ollama</p>
    <section class="analysis">
      <div class="tabs">${Object.entries(tabs).map(([key,[name,s]])=>
        `<button data-tab="${key}">${icon(s)}${name}</button>`).join('')}</div>
      <div role="status" class="progress" hidden></div><div role="alert" class="alert"></div>
      <div class="stack results"></div></section>`
  const shell=$('.analysis'),results=$('.results',shell)
  const back=`<a class="sourceLink" href="#project/${id}">Thêm tài liệu ở trang chi tiết dự án</a>`
  function content(){
    if(!pdf)return block('Tài liệu',empty('file-text','Chưa có PDF đọc thử',back))
    const count=data.pages.reduce((sum,p)=>sum+p.text.length,0)
    const input=block('Chọn trang nội dung',`
      <div class="row source">${icon('file-text')}<a class="sourceLink" target="_blank" rel="noopener" href="${fileUrl(pdf.id)}">${esc(pdf.name)} ↗</a> · ${pdf.pages} trang</div>
      <p>Trang 1 luôn bị loại. Mở PDF và bỏ qua cả bìa sau, bìa lót hoặc trang quảng cáo khi chọn.</p>
      <div class="row wrap"><input class="grow" id="range" aria-label="Trang nội dung" placeholder="Ví dụ 3, 6-8" value="${data.pages.map(p=>p.page).join(', ')}">
      ${action('extract','Trích xuất',pdf.pages<2,'file-text')}</div>
      ${pdf.pages<2?'<p>PDF chỉ có một trang. Hãy thay bằng bản có trang nội dung.</p>':''}`)
    if(!data.pages.length)return input
    const preview=block('Văn bản trích xuất',`
      <small>${data.pages.length} trang · ${count.toLocaleString('vi-VN')} / 9.000 ký tự</small>
      <div class="preview">${data.pages.map((p,i)=>`<details ${i?'':'open'}><summary>Trang ${p.page} · ${p.text.length} ký tự</summary>
      <pre>${esc(p.text||'Không có lớp văn bản trên trang này.')}</pre></details>`).join('')}</div>
      ${count>9000?'<p>Giảm số trang, sau đó trích xuất lại.</p>':!count?'<p>PDF cần có lớp chữ. Hãy chọn trang khác hoặc dùng bản đã OCR.</p>':
        permission('contentOnly','Tôi đã kiểm tra các trang trên và loại hết trang bìa.')+action('content','Phân tích nội dung',true)}`)
    return input+preview+(data.content?block('Kết quả phân tích',info(data.content.result)+
      '<button data-tab="plan">Xem bước đề xuất concept →</button>'):'')
  }
  function identity(){
    if(!refs.length)return block('Nguồn tham chiếu',empty('image','Chưa có bìa tham chiếu',back))
    const run=data.identity
    const selection=block('Chọn bìa được phép sử dụng',`
      <p>Chọn từ 1 đến 6 ảnh. Chọn ít nhất hai bìa để đối chiếu các đặc điểm lặp lại.</p>
      <div class="refGrid">${refs.map(f=>`<label><input type="checkbox" name="ref" value="${f.id}" ${run?.inputs.references.includes(f.id)?'checked':''}>
      <img src="${fileUrl(f.id)}" alt=""><small>${esc(f.name)}</small></label>`).join('')}</div>
      ${permission('allowed','Tôi có quyền sử dụng các bìa đã chọn để phân tích.')}${action('identity','Phân tích bìa',true)}`)
    if(!run)return selection
    const keys=run.inputs.references
    const rules=run.result.rules.map((r,i)=>`<section class="rule">
      <div class="row between wrap"><strong>Quy luật ${i+1} · Độ tin cậy ${r.confidence}%</strong>
      <select data-rule="${i}" aria-label="Trạng thái quy luật ${i+1}">
      ${[['pending','Chờ xác nhận'],['confirmed','Đã xác nhận'],['rejected','Đã từ chối']].map(([v,label])=>
      `<option value="${v}" ${r.status===v?'selected':''}>${label}</option>`).join('')}</select></div>
      <p>${esc(r.description)}</p><div class="evidence row">Bằng chứng ${r.evidence.map(n=>picture(keys[n-1],n)).join('')}</div>
      ${r.evidence.length===1?'<small>Chỉ có một bìa làm bằng chứng. Chưa đủ để kết luận về tính nhất quán.</small>':''}</section>`).join('')
    return selection+block('Đặc điểm quan sát được',`<div class="evidence row">${keys.map((k,i)=>picture(k,i+1)).join('')}</div>`+info(run.result))+
      block('Duyệt quy luật',`<p>Độ tin cậy do mô hình tự ước lượng. Chỉ quy luật đã xác nhận được dùng cho concept của dự án. Thay đổi trạng thái sẽ cập nhật căn cứ lập concept.</p>${rules||'<p>Chưa đủ bằng chứng để đề xuất quy luật.</p>'}`)
  }
  function plan(){
    const count=data.identity?.result.rules.filter(r=>r.status==='confirmed').length||0
    const inputs=block('Căn cứ thiết kế',`
      <div>${data.content?esc(data.content.result.title):'Cần phân tích nội dung sách trước.'}</div>
      <p><a href="#brand" class="sourceLink">${data.brand_version?'Thương hiệu v'+data.brand_version:'Chưa có cấu hình thương hiệu'}</a> · ${count} quy luật được xác nhận</p>
      ${data.content?action('plan',data.plan?'Đề xuất lại':'Đề xuất concept'):'<button data-tab="content">Chọn trang và phân tích</button>'}`)
    if(!data.plan)return inputs
    return inputs+data.plan.result.concepts.map((c,i)=>`<section class="panel stack concept ${i===data.selected?'chosen':''}">
      <div class="row between wrap"><h2>Concept ${i+1}</h2>
      ${i===data.selected?`<a class="button primary" href="#generate/${id}">${icon('check')}Đã chọn · Tạo bìa</a>`:
      `<button data-choice="${i}">Chọn concept</button>`}</div>
      <h3>${esc(c.central_visual_idea)}</h3><p>${labels[c.basis]} · ${esc(data.content.result[c.basis])}</p>
      ${info(c)}</section>`).join('')
  }
  function history(){
    return block('Nhật ký phân tích',data.history.map(r=>`<details class="run" data-log="${r.id}">
    <summary><strong>${tabs[r.kind]?.[0]||'Mô tả minh họa'} · ${r.error?'Lỗi':'Thành công'}</strong> · ${date(r.created)}
    <small>${esc(r.model)} · ${(r.duration_ms/1000).toFixed(2)} giây · Token vào ${r.input_tokens??'—'} · Token ra ${r.output_tokens??'—'}</small></summary>
    <div></div></details>`).join('')||empty('history','Chưa có lần phân tích nào'))
  }
  function draw(){
    $$('.tabs button',shell).forEach(b=>b.classList.toggle('selected',b.dataset.tab===tab))
    results.innerHTML={content,identity,plan,history}[tab]()
    $$('[data-log]',shell).forEach(d=>d.ontoggle=async()=>{
      if(!d.open || $('div',d).innerHTML)return
      const r=await api(url+'/runs/'+d.dataset.log)
      $('div',d).innerHTML=`<div class="alert">${esc(r.error)}</div><h3>Dữ liệu đầu vào</h3>
        <pre>${esc(JSON.stringify(r.inputs,null,2))}</pre><div class="evidence row">${(r.inputs.references||[]).map((k,i)=>picture(k,i+1)).join('')}</div>
        <h3>Prompt nguyên văn</h3><pre>${esc(r.prompt)}</pre><h3>Phản hồi nguyên văn</h3><pre>${esc(r.response||'Không nhận được phản hồi.')}</pre>`
    })
  }
  const checked=()=>$$('[name=ref]:checked',shell).map(i=>i.value)
  const alert=$('.alert',shell)
  async function perform(fn,success){
    const progress=$('.progress',shell)
    progress.textContent='Đang xử lý trên máy… Mô hình có thể cần vài phút. Bạn có thể xem lại trong nhật ký.'
    progress.hidden=false
    results.inert=true
    $('.tabs',shell).inert=true
    alert.textContent=''
    let error
    try {await fn()}
    catch(e){error=e}
    try{
      if(!shell.isConnected)return
      if(!error || tab==='history'){
        data=await api(url)
        draw()
        if(success)toast(success)
      } else {
        alert.textContent=error.message
        alert.scrollIntoView({block:'nearest'})
      }
    }finally{
      progress.hidden=true
      results.inert=false
      $('.tabs',shell).inert=false
    }
  }
  shell.oninput=e=>{
    if(tab==='content' && $('#contentOnly',shell)){
      const changed=$('#range',shell).value!==data.pages.map(p=>p.page).join(', ')
      if(changed)$('#contentOnly',shell).checked=false
      $('[data-run=content]',shell).disabled=changed||!$('#contentOnly',shell).checked
      alert.textContent=changed?'Trích xuất lại để xem văn bản của các trang mới.':''
    }
    if(tab==='identity' && $('#allowed',shell)){
      if(e.target.name==='ref')$('#allowed',shell).checked=false
      $('[data-run=identity]',shell).disabled=!$('#allowed',shell).checked||!checked().length||checked().length>6
      alert.textContent=checked().length>6?'Mỗi lần chỉ chọn tối đa 6 bìa.':''
    }
  }
  shell.onchange=e=>{
    const index=e.target.dataset.rule
    if(index!==undefined)perform(()=>api(url+'/rules/'+data.identity.id+'/'+index,{status:e.target.value},'PUT'),'Đã lưu đánh giá')
  }
  shell.onclick=async e=>{
    const button=e.target.closest('button')
    if(!button)return
    const {tab:next,run,choice}=button.dataset
    if(next){
      tab=next
      alert.textContent=''
      data=await api(url)
      draw()
      shell.scrollIntoView({block:'start'})
    }
    if(choice!==undefined)await perform(()=>api(url+'/choice/'+data.plan.id+'/'+choice,null,'PUT'),'Đã chọn concept')
    if(run==='extract')await perform(()=>api(base+'/extract',{pdf:pdf.id,pages:numbers($('#range',shell).value,pdf.pages)}))
    if(run==='content')await perform(()=>api(url+'/content',{pdf:pdf.id,pages:data.pages.map(p=>p.page),content_only:$('#contentOnly',shell).checked}),'Đã phân tích nội dung')
    if(run==='identity')await perform(()=>api(url+'/identity',{references:checked(),permitted:$('#allowed',shell).checked}),'Đã phân tích bìa')
    if(run==='plan')await perform(()=>api(url+'/plan',{}),'Đã lập concept')
  }
  draw()
}
