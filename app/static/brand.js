import {$,$$,main,dialog,icon,esc,btn,api,toast,modal,cancel,primary,onSubmit,drop,upload,
  state,titleBar,fileUrl,imageTypes,date} from './ui.js'

const sections={
  logo:['Logo','image'],fonts:['Phông chữ','type'],colors:['Bảng màu','palette'],
  ratios:['Tỷ lệ bìa','ruler'],regions:['Vùng bố cục','layout-dashboard'],rules:['Quy tắc thiết kế','list-checks']
}
const roles={'':'Chỉ làm hướng dẫn',title:'Tiêu đề',subtitle:'Phụ đề',illustration:'Minh họa',logo:'Logo',decoration:'Trang trí'}
export async function showBrand(){
  let data=await api('/brand')
  let cfg=data.config
  const base=data.version
  const versions=await api('/brand/versions')
  function logoOptions(){
    const asText=cfg.logo_mode==='text'
    const choices=`<div class="logoModes" role="group" aria-label="Loại logo">
      <button type="button" data-mode="image" aria-pressed="${!asText}">${icon('image',16)}Hình ảnh</button>
      <button type="button" data-mode="text" aria-pressed="${asText}">${icon('type',16)}Văn bản cố định</button>
    </div>`
    if(!asText)return choices+(cfg.logo?row('logo',0,`<img class="logoImg" src="${fileUrl(cfg.logo)}" alt="Logo">`):'')+
      drop('logo',cfg.logo?'Thay logo':'Tải lên logo',imageTypes,'JPG, PNG, WebP · Tối đa 12 MB')
    return choices+`<label>Nội dung logo
      <input id="logoText" maxlength="60" required value="${esc(cfg.logo_text)}" placeholder="Nhập tên thương hiệu">
      <small>Một dòng, tối đa 60 ký tự. Lớp logo sẽ được khóa trên bìa mới.</small>
    </label><div class="wordmarkPreview"><small>Xem trước</small>
      <strong id="wordmark" dir="auto">${esc(cfg.logo_text||'…')}</strong></div>`
  }
  function render(){
    main.innerHTML=titleBar('Thương hiệu',`<button id="versions">${icon('history')}Phiên bản${base?' ('+base+')':''}</button>
      <button class="primary" id="saveBrand">${icon('save')}Lưu phiên bản</button>`)+`
      <p class="versionNote">${data.version?'Phiên bản v'+data.version+' · '+date(data.created):'Chưa có cấu hình. Thêm các yếu tố nhận diện đã được duyệt.'}
      <strong>${state.dirty?' · Chưa lưu':''}</strong></p>
      <div class="panel stack" style="margin-bottom:20px"><label>Phong cách minh họa
        <textarea id="artStyle" maxlength="500" rows="2" placeholder="Nhập hướng dẫn minh họa đã được duyệt…">${esc(cfg.illustration_style)}</textarea>
      </label><small>Khi tạo bìa, ba màu đầu tiên lần lượt dùng cho nền, chữ và trang trí. Gán vai trò cho từng vùng bố cục để điều khiển vị trí lớp.</small></div>
      <div class="brandgrid">${Object.entries(sections).map(([key,[title,symbol]])=>`
        <section class="panel stack"><div class="row between"><h2 class="row">${icon(symbol,20)}${title}</h2>
        ${['logo','fonts'].includes(key)?'':`<button data-add="${key}">${icon('plus',16)}Thêm</button>`}</div>
        ${key==='logo' ? logoOptions():
          cfg[key].map((item,i)=>row(key,i,display(key,item))).join('')+(key==='fonts'?
           drop('font','Tải lên phông chữ','.ttf,.otf,.woff,.woff2','TTF, OTF, WOFF, WOFF2 · 8 MB/tệp',true):
          cfg[key].length?'':'<p>Chưa thiết lập</p>')}
        </section>`).join('')}</div>`
    const markDirty=()=>{
      state.dirty=true
      $('.versionNote strong').textContent=' · Chưa lưu'
    }
    $('#artStyle').oninput=e=>{
      cfg.illustration_style=e.target.value
      markDirty()
    }
    $$('[data-mode]',main).forEach(b=>b.onclick=()=>{
      if((cfg.logo_mode||'image')===b.dataset.mode)return
      cfg.logo_mode=b.dataset.mode
      change()
      $('#logoText')?.focus()
    })
    const logoText=$('#logoText')
    if(logoText)logoText.oninput=()=>{
      logoText.setCustomValidity('')
      cfg.logo_text=logoText.value
      $('#wordmark').textContent=cfg.logo_text.trim()||'…'
      markDirty()
    }
    $('#saveBrand').onclick=async e=>{
      if(logoText&&!logoText.value.trim()){
        logoText.setCustomValidity('Vui lòng nhập nội dung logo.')
        logoText.reportValidity()
        return
      }
      e.currentTarget.disabled=true
      try {
        const saved=await api('/brand',{base,config:cfg})
        state.dirty=false
        await showBrand()
        toast('Đã lưu phiên bản v'+saved.version)
      } finally {if($('#saveBrand')) $('#saveBrand').disabled=false}
    }
    $('#versions').onclick=()=>{
      modal('Phiên bản thương hiệu',versions.map(v=>`<button type="button" data-version="${v.version}">v${v.version} · ${date(v.created)}${v.version===base?' · Hiện tại':''}</button>`).join('')||'<p>Chưa có phiên bản.</p>')
      $$('[data-version]',dialog).forEach(b=>b.onclick=async()=>{
        if(state.dirty && !confirm('Bỏ thay đổi chưa lưu để xem phiên bản này?'))return
        data=await api('/brand?version='+b.dataset.version)
        cfg=data.config
        state.dirty=data.version!==base
        dialog.close()
        render()
        if(state.dirty)toast('Đang xem bản cũ. Chọn Lưu phiên bản để khôi phục thành bản mới.')
      })
    }
  }
  function row(key,i,content){
    return `<div class="row setting" data-key="${key}" data-i="${i}"><div class="grow">${content}</div>
    ${['logo','fonts'].includes(key)?'':btn('edit','pencil','Chỉnh sửa')}${btn('delete','trash-2','Gỡ khỏi cấu hình')}</div>`
  }
  function display(key,v){
    if(key==='fonts')return esc(data.assets.find(a=>a.id===v)?.name)
    if(key==='colors')return `<div class="row"><i class="swatch" style="background:${v.value}"></i>${esc(v.name)} · ${v.value}</div>`
    if(key==='ratios')return esc(v.name)+' · '+v.width+' × '+v.height
    if(key==='regions')return `<div class="row"><div class="region"><i style="left:${v.x}%;top:${v.y}%;width:${v.width}%;height:${v.height}%"></i></div>
      <div>${esc(v.name)}<small>${roles[v.role||'']} · X ${v.x}% · Y ${v.y}% · ${v.width}% × ${v.height}%</small></div></div>`
    return esc(v)
  }
  function change(){
    state.dirty=true
    render()
  }
  main.onchange=async e=>{
    const input=e.target
    if(!input.files?.length)return
    $('#saveBrand').disabled=true
    try{
      for(const file of input.files){
        const asset=await upload('/brand/files/'+input.name,file)
        data.assets.push(asset)
        if(input.name==='font')cfg.fonts.push(asset.id)
        else cfg.logo=asset.id
        state.dirty=true
      }
    } finally { render() }
  }
  main.onclick=e=>{
    const b=e.target.closest('button')
    if(!b)return
    const r=b.closest('[data-key]')
    const key=b.dataset.add || r?.dataset.key
    const i=Number(r?.dataset.i)
    if(b.dataset.act==='delete'){
      if(key==='logo')cfg.logo=null
      else cfg[key].splice(i,1)
      change()
    } else if(key) {
      const v=cfg[key][i]
      const field=(id,title)=>`<label>${title}<input name="${id}" required type="number" step="any" min="${['x','y'].includes(id)?0:0.01}" max="${key==='regions'?100:10000}" value="${v?.[id]??''}"></label>`
      const inputs={
        rules:`<label>Nội dung quy tắc<textarea name="rule" required maxlength="2000" rows="5">${esc(v)}</textarea></label>`,
        colors:`<label>Mã màu<div class="row"><input type="color" id="picker" value="${v?.value||'#000000'}"><input name="value" required pattern="#[0-9a-fA-F]{6}" placeholder="#RRGGBB" value="${v?.value||''}"></div></label>`,
        ratios:`<div class="two">${field('width','Rộng')}${field('height','Cao')}</div><small>Tỷ lệ rộng/cao từ 1/4 đến 4.</small>`,
        regions:`<label>Vai trò<select name="role">${Object.entries(roles).map(([k,n])=>`<option value="${k}" ${v?.role===k?'selected':''}>${n}</option>`).join('')}</select></label><p>Tọa độ theo phần trăm, tính từ góc trên bên trái.</p><div class="two">${field('x','X (%)')}${field('y','Y (%)')}${field('width','Rộng (%)')}${field('height','Cao (%)')}</div>`
      }
      modal(sections[key][0],(key==='rules'?'':`<label>Tên<input name="name" required maxlength="180" value="${esc(v?.name)}"></label>`)+inputs[key],cancel+primary(v?'Cập nhật':'Thêm'))
      if(key==='colors'){
        $('#picker').oninput=e=>$('input[name=value]').value=e.target.value
        $('input[name=value]').oninput=e=>{if(e.target.checkValidity())$('#picker').value=e.target.value}
      }
      onSubmit(fields=>{
        const item=Object.fromEntries(fields)
        if(item.role&&cfg.regions.some((r,j)=>j!==i&&r.role===item.role))throw Error('Vai trò đã được gán cho vùng khác.')
        for(const n of ['x','y','width','height'])if(n in item)item[n]=Number(item[n])
        if(key==='regions'&&(item.x+item.width>100||item.y+item.height>100))throw Error('Vùng phải nằm trong phạm vi bìa.')
        if(key==='ratios'&&(item.width/item.height<.25||item.width/item.height>4))throw Error('Tỷ lệ rộng/cao phải từ 1/4 đến 4.')
        if(!(item.rule||item.name||'').trim())throw Error('Vui lòng nhập nội dung.')
        cfg[key][v?i:cfg[key].length]=item.rule||item
        dialog.close()
        change()
      })
    }
  }
  render()
}
