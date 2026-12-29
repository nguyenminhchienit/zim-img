import {$,$$,api,esc,icon,main,titleBar,date,fileUrl,go,state,modal,dialog,cancel,primary,onSubmit,toast} from './ui.js'

const stages={queue:'Đang chờ',pdf:'Nội dung PDF',content:'Phân tích sách',identity:'Nhận diện thương hiệu',
  plan:'Lập concept',brief:'Viết mô tả minh họa',illustration:'Sinh hình minh họa',composition:'Dàn trang',
  validation:'Kiểm tra chất lượng',preview:'Xuất ảnh PNG',done:'Hoàn thành'}
const statusText={pending:'Đang chờ',processing:'Đang xử lý',completed:'Hoàn thành',failed:'Thất bại'}
const active=j=>j&&['pending','processing'].includes(j.status)
const seconds=ms=>(ms/1000).toFixed(1)+' giây'
const price=v=>v==null?'Chưa rõ phí':v===0?'0 USD phí API':v+' USD'
const consent=info=>info.provider==='openai'?
  '<label class="agree"><input name="paid" type="checkbox" required> Tôi đồng ý gửi mô tả minh họa cho OpenAI và chịu chi phí tạo ảnh.</label>':
  '<small>Chạy trên máy bằng OpenVINO · Không phát sinh phí API</small>'
const jobPath=(id,j)=>'/projects/'+id+'/jobs'+(j?'/'+j:'')
const progress=j=>`<div class="row between"><strong>${stages[j.step]}</strong><strong>${j.progress}%</strong></div>
  <progress max="100" value="${j.progress}" aria-label="Tiến trình"></progress>`
const button=(id,type,text)=>`<a class="button" href="${fileUrl(id)}" download="${type}.png">${icon('download')}${text}</a>`

function directionFields(refs){
  return `<label>Chi tiết bổ sung (tùy chọn)
    <input name="focus" maxlength="500" placeholder="Ví dụ: ánh sáng dịu, nét cong mềm"></label>
    ${refs.length?`<fieldset class="refChoice"><legend>Bìa mẫu cho lần tạo này</legend>
    <div class="referenceStrip">${refs.map((f,i)=>`<label><input type="radio" name="reference" value="${f.id}" required>
    <img src="${fileUrl(f.id)}" alt="${esc(f.name)}"><span>Bìa ${i+1}</span></label>`).join('')}
    <label><input type="radio" name="reference" value="" required>${icon('x',22)}<span>Không dùng</span></label></div>
    <small>Chọn một bìa bạn được phép dùng để lấy màu nền, vị trí chữ và vùng minh họa. Cấu hình thương hiệu đã lưu được ưu tiên.</small></fieldset>`:''}
    <label>Phong cách minh họa<select name="style"><option value="auto">Theo cấu hình thương hiệu</option>
    <option value="isometric">Mô hình 3D đẳng cự</option><option value="flat">Đồ họa phẳng</option>
    <option value="watercolor">Màu nước</option></select></label>`
}
function artInputs(data){
  const reference=data.get('reference')||null
  return {focus:data.get('focus'),style:data.get('style'),reference,permitted:!!reference||data.has('permission')}
}
export function illustrationDialog(id,info,concept,insert){
  modal('Tạo ảnh minh họa',`<label>Mô tả hình ảnh
    <textarea name="prompt" rows="5" required maxlength="3000" placeholder="Mô tả hình ảnh bạn muốn tạo">${esc(concept?.illustration_prompt||'')}</textarea></label>
    ${directionFields(info.refs)}
    <p>${esc(info.model)} · Tạo một lớp ảnh riêng, không kèm tiêu đề và logo.</p>
    ${consent(info)}<div id="miniProgress" class="stack"></div>`,cancel+primary('Tạo ảnh','sparkles'))
  onSubmit(async data=>{
    const j=await api(jobPath(id),{mode:'illustration',prompt:data.get('prompt'),...artInputs(data),version:info.version,paid:data.has('paid')})
    const box=$('#miniProgress')
    // A background job survives dialog dismissal or navigation.
    dialog.oncancel=null
    $$('[data-act=close]',dialog).forEach(b=>b.disabled=false)
    while(dialog.open&&box.isConnected){
      const job=await api(jobPath(id,j.id))
      if(!dialog.open||!box.isConnected)return
      if(job.error)throw Error(job.error)
      if(job.result){
        dialog.close()
        await insert(job.result.art)
        toast('Đã thêm lớp minh họa')
        return
      }
      box.innerHTML=progress(job)+'<small>Đóng cửa sổ này nếu muốn xem ảnh trong lịch sử sau.</small>'
      await new Promise(resolve=>setTimeout(resolve,1800))
    }
  })
}

export async function showGeneration(id,requested){
  const base='/projects/'+id
  const [project,brand,analysis,info,history]=await Promise.all(
    [api(base),api('/brand'),api(base+'/analysis'),api('/info'),api(jobPath(id))])
  const cfg=brand.config
  const selected=analysis.plan?.result.concepts[analysis.selected]
  const pdf=project.files.find(f=>f.kind==='pdf')
  const refs=project.files.filter(f=>f.kind==='reference')
  const pages=analysis.pages.map(p=>p.page)
  const ratios=cfg.ratios.map((r,i)=>({...r,i})).filter(r=>r.height>r.width)
  const ready=(selected||pages.length)&&(ratios.length||!cfg.ratios.length)
  const running=history.find(active)
  main.innerHTML=`<a class="back" href="#project/${id}">${icon('arrow-left',16)}${esc(project.title)}</a>`+
    titleBar('Tạo bìa tự động',`<a class="button" href="#analysis/${id}">${icon('file-text')}Phân tích sách</a>`)+
    `<div class="generator">
      <section class="stack">
        <form class="panel stack" id="build">
        <h2>Thông tin bìa</h2>
        ${selected?`<div class="brief"><strong>Concept ${analysis.selected+1} đã chọn</strong>
          <p>${esc(selected.central_visual_idea)}</p>
          <details><summary>Nguồn ý tưởng · Trang ${pages.join(', ')}</summary>
            <p>${esc(analysis.content.result[selected.basis])}</p>
            <strong>Mô tả minh họa</strong><p>${esc(selected.illustration_prompt)}</p>
          </details>
          <a class="sourceLink" href="#analysis/${id}">Đổi concept</a></div>`:
          pages.length?`<div class="brief"><strong>Quy trình tự động từ PDF</strong>
          <p>Phân tích trang ${pages.join(', ')} và dùng concept đầu tiên đạt kiểm tra. Có thể tự chọn trong mục <a href="#analysis/${id}" class="sourceLink">Phân tích sách</a>.</p></div>
          <details><summary>Xem lại văn bản đã chọn</summary>${analysis.pages.map(p=>`<h3>Trang ${p.page}</h3><p class="pre">${esc(p.text)}</p>`).join('')}</details>
          <label class="agree"><input type="checkbox" required name="content"> Tôi đã kiểm tra văn bản và loại tất cả trang bìa.</label>
          ${refs.length?`<details><summary>Phân tích thêm ảnh tham chiếu</summary>
            <p>Chỉ chọn ảnh được phép sử dụng. Kết quả suy luận mới sẽ chờ duyệt.</p>
            <div class="refGrid">${refs.map(f=>`<label><input type="checkbox" name="ref" value="${f.id}"><img src="${fileUrl(f.id)}" alt="${esc(f.name)}"></label>`).join('')}</div>
            <label class="agree"><input type="checkbox" name="permission"> Tôi có quyền phân tích các ảnh này.</label></details>`:''}`:
          `<div class="brief"><p>${pdf?'Trích xuất trang nội dung trước khi tạo bìa.':'Tải lên PDF đọc thử để bắt đầu.'}</p>
          <a class="sourceLink" href="#${pdf?'analysis':'project'}/${id}">${pdf?'Chọn trang nội dung':'Thêm PDF'} →</a></div>`}
        <small>Ảnh minh họa dựa trên concept từ đoạn đọc thử. Tiêu đề và phụ đề chỉ dùng để dàn chữ trên bìa.</small>
        <label>Tiêu đề<input name="title" required maxlength="180" value="${esc(project.title)}"></label>
        <label>Phụ đề<input name="subtitle" maxlength="300" placeholder="Tùy chọn" value="${esc(analysis.content?.result.subtitle)}"></label>
        ${directionFields(refs)}
        <label>Tỷ lệ dọc<select name="ratio">
        ${ratios.length?ratios.map(r=>`<option value="${r.i}">${esc(r.name)} · 1240 × ${Math.max(1241,Math.round(1240*r.height/r.width))} px</option>`).join(''):
        `<option value="">${cfg.ratios.length?'Cần bổ sung tỷ lệ dọc':'Mặc định · 1240 × 1860 px'}</option>`}</select></label>
        <label>Phông chữ<select name="font">${cfg.fonts.map(f=>`<option value="${f}">${esc(brand.assets.find(a=>a.id===f)?.name)}</option>`).join('')||'<option value="">Phông hệ thống</option>'}</select></label>
        <div class="row between"><a href="#brand" class="sourceLink">${brand.version?'Thương hiệu v'+brand.version:'Cấu hình thương hiệu'}</a>
        ${cfg.logo_mode==='text'?`<strong class="wordmarkLabel" title="Logo chữ">${esc(cfg.logo_text)}</strong>`:
          cfg.logo?`<img class="brandLogo" src="${fileUrl(cfg.logo)}" alt="Logo">`:'<small>Chưa có logo</small>'}</div>
        ${consent(info)}
        <div class="alert" role="alert"></div>
        <button class="primary" ${!ready||running?'disabled':''}>${icon('sparkles')}${running?'Đang xử lý':'Tạo bìa'}</button>
        </form>
        <div class="panel stack"><h2>Lịch sử tác vụ</h2>${history.map(j=>`<a class="runLink row between" href="#generate/${id}/${j.id}"><span>#${j.id} · ${statusText[j.status]}</span><small>${date(j.created)}</small></a>`).join('')||'<small>Chưa có tác vụ</small>'}</div>
      </section>
      <section class="stack" id="job" aria-live="polite"></section>
    </div>`
  const form=$('#build'),box=$('#job')
  let timer
  state.cleanup=()=>clearTimeout(timer)
  form.onsubmit=async e=>{
    e.preventDefault()
    const data=new FormData(form)
    const b=$('button',form)
    b.disabled=true
    try{
      const references=data.getAll('ref')
      if(references.length>6)throw Error('Chọn tối đa 6 ảnh.')
      if(references.length&&!data.has('permission'))throw Error('Cần xác nhận quyền sử dụng ảnh.')
      const j=await api(jobPath(id),{mode:selected?'selected':'automatic',version:brand.version,
        title:data.get('title'),subtitle:data.get('subtitle'),ratio:data.get('ratio')===''?null:Number(data.get('ratio')),
        font:data.get('font')||null,plan:analysis.plan?.id,position:analysis.selected,pdf:pdf?.id,
        pages,content_only:data.has('content'),references,...artInputs(data),paid:data.has('paid')})
      go('generate/'+id+'/'+j.id)
    }catch(err){$('.alert',form).textContent=err.message;b.disabled=false}
  }
  function timeline(job){
    const list=job.settings.mode==='illustration'?['brief','illustration']:Object.keys(stages).slice(1,-1)
    return `<div class="panel stack timeline"><div class="row between"><h2>Tiến trình #${job.id}</h2>
      <span class="badge ${job.status==='completed'?'done':'design'}">${statusText[job.status]}</span></div>
      ${active(job)?progress(job):''}
      ${job.error?`<div class="alert">${esc(job.error)}</div>`:''}
      ${list.map(k=>{
        const step=job.steps.find(t=>t.name===k)
        const current=k===job.step
        return `<div class="row between ${current?'currentStep':''}"><span class="row">${icon(current?(job.error?'circle-alert':'loader-circle'):step?'circle-check':'clock-3',17)}${stages[k]}</span>
          <small>${step?.cached?'Đã có kết quả':step?.duration_ms!=null?seconds(step.duration_ms):current?'Đang xử lý':''}</small></div>`
      }).join('')}
      <small>${esc(job.settings.model)} · ${date(job.created)}</small>
      <details><summary>Nhật ký kỹ thuật</summary><pre>${esc(JSON.stringify(job.steps,null,2))}</pre></details></div>`
  }
  function output(job){
    const r=job.result
    const plan=job.steps.find(s=>s.name==='plan')
    const prompt=job.steps.find(s=>s.name==='illustration')?.prompt
    const same=plan?.analysis_id===analysis.plan?.id&&plan?.position===analysis.selected
    return `<section class="panel stack"><div class="row between wrap"><h2>${r.preview?'Bìa hoàn chỉnh':'Minh họa'}</h2><small>${r.width?r.width+' × '+r.height+' px · ':''}${price(r.cost_usd)}</small></div>
      ${plan?.concept?`<small>Tác vụ #${job.id} · Concept ${plan.position+1}${same?'':' · Khác lựa chọn hiện tại'}</small>`:
        plan?'<small>Bản tạo trước khi cập nhật cách dùng concept. Tạo lại để áp dụng lựa chọn hiện tại.</small>':''}
      <div class="artboard"><img src="${fileUrl(r.preview||r.art)}" alt="Ảnh xem trước"></div>
      ${prompt?`<details><summary>Mô tả đã gửi cho mô hình tạo ảnh</summary>
        ${plan?.concept?`<p>${esc(plan.concept.central_visual_idea)}</p>`:''}
        <pre>${esc(prompt)}</pre></details>`:''}
      ${r.warnings?.length?`<div class="brief">${r.warnings.map(w=>`<p>${esc(w)}</p>`).join('')}</div>`:''}
      <div class="row wrap"><a class="button primary" href="#edit/${id}/${r.log_id}">${icon('pen-tool')}Mở trình sửa</a>
      ${r.preview?button(r.preview,'cover','Tải PNG'):''}${button(r.art,'illustration','Minh họa')}</div></section>`
  }
  const target=requested||running?.id||history[0]?.id
  let populated=false
  if(!target){
    box.innerHTML=`<div class="panel stack"><h2>Xem trước</h2><div class="artboard placeholder">${icon('layers',44)}
      <strong>Bìa sẽ xuất hiện tại đây</strong><small>Ảnh và chữ nằm trên các lớp riêng biệt</small></div></div>`
    return
  }
  async function poll(){
    if(!box.isConnected)return
    try{
      const job=await api(jobPath(id,target))
      if(!box.isConnected)return
      if(!populated && job.settings.mode!=='illustration'){
        const options=job.settings
        if(options.style)form.elements.style.value=options.style
        if(options.reference&&form.elements.reference)form.elements.reference.value=options.reference
        if(requested&&options.title)form.elements.title.value=options.title
        if(options.subtitle!=null)form.elements.subtitle.value=options.subtitle
        if(options.version===brand.version){
          if(options.ratio!=null)form.elements.ratio.value=String(options.ratio)
          if(options.font)form.elements.font.value=options.font
        }
        populated=true
      }
      const expanded=$('.timeline details[open]',box)
      box.innerHTML=(job.result?output(job):'')+timeline(job)
      if(expanded)$('.timeline details',box).open=true
      if(active(job))timer=setTimeout(poll,1800)
      else if(running?.id===target){
        $('button',form).disabled=!ready
        const link=$('.runLink span')
        if(link)link.textContent='#'+job.id+' · '+statusText[job.status]
        if(job.result&&job.settings.mode==='automatic')await showGeneration(id,target)
      }
    }catch(e){
      box.textContent=e.message
      if(history.some(j=>j.id===target&&active(j)))timer=setTimeout(poll,5000)
    }
  }
  await poll()
}
