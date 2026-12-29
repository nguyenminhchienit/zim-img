import {$,$$,main,dialog,icon,esc,btn,api,toast,modal,cancel,primary,onSubmit,
  state,titleBar,fileUrl,imageUrl} from './ui.js'

const family=key=>/^[0-9a-f]{32}$/.test(key)?'uploaded-'+key:key
async function loadFont(key){
  if(!/^[0-9a-f]{32}$/.test(key))return
  if([...document.fonts].some(face=>face.family===family(key)))return
  const face=new FontFace(family(key),'url('+fileUrl(key)+')')
  document.fonts.add(await face.load())
}

export async function showEditor(id,logId){
  const base='/projects/'+id
  const [p,brand,logs,info,analysis]=await Promise.all([api(base),api('/brand'),api('/logs?pid='+id),api('/info'),api(base+'/analysis')])
  const concept=analysis.plan?.result.concepts[analysis.selected]
  const chosen=logId?logs.find(l=>l.id===logId):logs.find(l=>l.editable)
  const scene=chosen?.editable?(await api('/logs/'+chosen.id)).scene:null
  const cfg=brand.config
  const fontKeys=new Set([...cfg.fonts,...(scene?.layers||[]).map(l=>l.font)])
  await Promise.all([...fontKeys].map(loadFont))
  const fonts=['Inter','Arial','Georgia',...cfg.fonts].map(f=>
    `<option value="${f}">${esc(brand.assets.find(a=>a.id===f)?.name||f)}</option>`).join('')
  const refs=p.files.filter(a=>a.kind==='reference')
  let w=scene?.width||800,h=scene?.height||1200
  main.innerHTML=`<a class="back" href="#project/${id}">${icon('arrow-left',16)} Chi tiết dự án</a>`+
    titleBar(p.title,`<button id="download">${icon('download')}PNG</button>
      <button class="primary" id="save">${icon('save')}Lưu bìa</button>`)+`
    <div class="studio">
      <div class="stage"><div id="paper"><canvas id="canvas"></canvas><div id="guides"></div></div></div>
      <div class="panel stack controls">
      ${concept?`<details class="conceptGuide" open><summary>Concept ${analysis.selected+1} đã chọn</summary>
        <p>${esc(concept.central_visual_idea)}</p><p>${esc(concept.layout_proposal)}</p>
        <details><summary>Prompt minh họa</summary><pre>${esc(concept.illustration_prompt)}</pre></details></details>`:''}
      <a class="sourceLink" href="#analysis/${id}">Phân tích và chọn concept</a>
      <h2>Công cụ</h2>
      <div class="row"><button data-act="text">${icon('type')}Thêm chữ</button>
      <button data-act="ai">${icon('sparkles')}Ảnh AI</button></div>
      <label>Tỷ lệ bìa<select id="ratio"><option value="${w/h}">${w} × ${h} px</option>
      ${cfg.ratios.map(r=>`<option value="${r.width/r.height}">${esc(r.name)} · ${r.width} × ${r.height}</option>`).join('')}</select></label>
      <div class="row between">Màu nền<input id="background" aria-label="Màu nền" type="color" value="${scene?.background||'#ffffff'}"></div>
      <div id="textProps" class="stack" hidden>
      <label>Phông chữ<select id="font">${fonts}</select></label>
      <div class="row"><input id="color" type="color" title="Màu chữ">
      <input id="size" type="number" min="1" max="600" title="Cỡ chữ">${btn('bold','bold','In đậm')}</div></div>
      <div class="row swatches">${cfg.colors.map(c=>`<button class="swatch" style="background:${c.value}" data-hex="${c.value}" title="${esc(c.name)}"></button>`).join('')}</div>
      <div id="objectTools" class="row" hidden>${btn('front','bring-to-front','Lên trên cùng')}${btn('back','send-to-back','Xuống dưới cùng')}${btn('delete','trash-2','Xóa đối tượng')}</div>
      <small>Nhấp đúp để sửa chữ. Kéo các góc để thay đổi kích thước.</small>
      ${cfg.logo?`<button data-act="logo">${icon('image-plus')}Thêm logo</button>`:''}
      ${refs.length?`<strong>Chèn ảnh tham chiếu</strong><div class="refs">${refs.map(a=>`<button data-src="${a.id}" title="${esc(a.name)}"><img src="${fileUrl(a.id)}" alt="${esc(a.name)}"></button>`).join('')}</div>`:''}
      ${cfg.regions.length?'<label class="row"><input type="checkbox" id="guide">Hiện vùng bố cục</label>':''}
      ${cfg.rules.length?`<details><summary>Quy tắc thiết kế</summary><ul>${cfg.rules.map(r=>`<li>${esc(r)}</li>`).join('')}</ul></details>`:''}
      <small>${brand.version?'Kiểm tra theo thương hiệu v'+brand.version:'Chưa cấu hình thương hiệu'}</small>
      <button data-act="validate">${icon('shield-check')}Kiểm tra bìa</button>
      </div>
    </div>`
  const canvas=new fabric.Canvas('canvas',{selection:false,preserveObjectStacking:true,backgroundColor:$('#background').value})
  const active=()=>canvas.getActiveObject()
  const dirty=()=>{state.dirty=true}
  const fit=()=>{
    const scale=Math.min(($('.stage').clientWidth-50)/w,Math.max(375,innerHeight-265)/h,1)
    canvas.setDimensions({width:Math.round(w*scale),height:Math.round(h*scale)})
    canvas.setZoom(scale)
  }
  fit()
  const observer=new ResizeObserver(fit)
  observer.observe($('.stage'))
  state.cleanup=()=>{observer.disconnect();canvas.dispose()}
  function add(obj,layer){
    obj.set({lockRotation:true,lockScalingFlip:true,lockSkewingX:true,lockSkewingY:true,
      borderColor:'#355bea',cornerColor:'#355bea',cornerSize:10,transparentCorners:false,strokeWidth:0})
    obj.setControlVisible('mtr',false)
    if(layer)obj.set({left:layer.x,top:layer.y,scaleX:layer.sx,scaleY:layer.sy})
    canvas.add(obj)
    if(!layer){canvas.setActiveObject(obj);dirty()}
    canvas.requestRenderAll()
    return obj
  }
  function text(value,layer){
    const count=canvas.getObjects().filter(o=>o instanceof fabric.Textbox).length
    const top=h*(.15+.13*(count%6))
    return add(new fabric.Textbox(value,{left:w*.1,top,width:layer?.width||w*.8,
      fontSize:layer?.size||Math.round(w/12),fontFamily:family(layer?.font||cfg.fonts[0]||'Inter'),
      fill:layer?.color||'#172033',fontWeight:layer?.bold?'bold':'normal',splitByGrapheme:false}),layer)
  }
  async function picture(key,full=false,layer){
    const obj=await fabric.FabricImage.fromURL(imageUrl(key))
    obj.key=key
    obj.scale(Math.min(w/obj.width,h/obj.height)*(full?1:.5))
    obj.set({left:(w-obj.getScaledWidth())/2,top:(h-obj.getScaledHeight())/2})
    add(obj,layer)
    if(full)canvas.sendObjectToBack(obj)
  }
  if(scene) {
    for(const layer of scene.layers){
      if(layer.type==='text')text(layer.text,layer)
      else await picture(layer.key,false,layer)
    }
  } else if(chosen?.preview)await picture(chosen.preview,true)
  else if(p.sample)await picture('sample-'+p.sample,true)
  else text(p.title)
  canvas.discardActiveObject()
  canvas.renderAll()
  state.dirty=false
  const isText=o=>o instanceof fabric.Textbox
  function props(){
    const o=active()
    $('#textProps').hidden=!isText(o)
    $('#objectTools').hidden=!o
    if(isText(o)){
      $('#font').value=o.fontFamily.replace(/^uploaded-/,'')
      $('#color').value=o.fill
      $('#size').value=o.fontSize
      $('[data-act=bold]').classList.toggle('selected',o.fontWeight==='bold')
    }
  }
  function setProp(key,value){
    const obj=active()
    if(isText(obj)){
      obj.set(key,value)
      obj.setCoords()
      canvas.requestRenderAll()
      dirty()
    }
  }
  canvas.on({'object:modified':dirty,'text:changed':dirty,'selection:created':props,
    'selection:updated':props,'selection:cleared':props})
  $('#font').onchange=e=>setProp('fontFamily',family(e.target.value))
  $('#size').onchange=e=>setProp('fontSize',Math.min(600,Math.max(1,Number(e.target.value))))
  $('#color').oninput=e=>setProp('fill',e.target.value)
  $('#background').oninput=e=>{canvas.backgroundColor=e.target.value;canvas.requestRenderAll();dirty()}
  $('#ratio').onchange=e=>{
    const ratio=Number(e.target.value)
    const height=Math.min(1200,2400/ratio)
    const width=Math.round(height*ratio)
    for(const o of canvas.getObjects()){
      const scale=Math.min(width/w,height/h)
      o.set({left:o.left*width/w,top:o.top*height/h,scaleX:o.scaleX*scale,scaleY:o.scaleY*scale})
      o.setCoords()
    }
    w=width;h=Math.round(height)
    fit();dirty()
  }
  if($('#guide'))$('#guide').onchange=e=>{
    $('#guides').innerHTML=e.target.checked?cfg.regions.map(r=>
      `<div style="left:${r.x}%;top:${r.y}%;width:${r.width}%;height:${r.height}%">${esc(r.name)}</div>`).join(''):''
  }
  function serialize(){
    canvas.discardActiveObject()
    return {width:w,height:h,background:canvas.backgroundColor,version:brand.version,
      layers:canvas.getObjects().map(o=>({
        x:o.left,y:o.top,width:o.width,height:o.height,sx:o.scaleX,sy:o.scaleY,
        ...(isText(o)?{type:'text',text:o.text,color:o.fill,font:o.fontFamily.replace(/^uploaded-/,''),size:o.fontSize,
          bold:o.fontWeight==='bold'}:{type:'image',key:o.key})
      }))}
  }
  function raster(){
    canvas.discardActiveObject()
    canvas.requestRenderAll()
    return canvas.toCanvasElement(1/canvas.getZoom(),{width:w*canvas.getZoom(),height:h*canvas.getZoom()})
  }
  $('#download').onclick=()=>{
    const link=document.createElement('a')
    link.download=p.title+'.png'
    link.href=raster().toDataURL()
    link.click()
  }
  $('#save').onclick=async e=>{
    const button=e.currentTarget
    button.disabled=true
    const payload=new FormData()
    const scene=serialize()
    payload.append('scene',JSON.stringify(scene))
    try{
      const png=await new Promise(resolve=>raster().toBlob(resolve))
      if(!png)throw Error('Không xuất được ảnh.')
      payload.append('file',png,'cover.png')
      const result=await api(base+'/covers',payload)
      if(button.isConnected){
        state.dirty=JSON.stringify(scene)!==JSON.stringify(serialize())
        toast('Đã lưu bìa vào lịch sử.'+(result.warnings.length?' '+result.warnings.join(' '):''))
      }
    } finally {button.disabled=false}
  }
  main.onclick=async e=>{
    const b=e.target.closest('button')
    if(!b)return
    const obj=active()
    if(b.dataset.src)await picture(b.dataset.src)
    if(b.dataset.hex){
      const picker=$(isText(obj)?'#color':'#background')
      picker.value=b.dataset.hex
      picker.dispatchEvent(new Event('input'))
    }
    switch(b.dataset.act){
      case 'text': {
        const layer=text('Nội dung mới')
        layer.enterEditing()
        layer.selectAll()
        break
      }
      case 'logo': await picture(cfg.logo);break
      case 'bold': setProp('fontWeight',obj.fontWeight==='bold'?'normal':'bold');props();break
      case 'front': canvas.bringObjectToFront(obj);dirty();break
      case 'back': canvas.sendObjectToBack(obj);dirty();break
      case 'delete': canvas.remove(obj);dirty();break
      case 'validate': {
        const {warnings}=await api(base+'/validate',serialize())
        modal('Kiểm tra bìa',warnings.map(s=>'<p>'+esc(s)+'</p>').join('')||'<p>Không có cảnh báo tự động. Hãy kiểm tra nội dung, vùng bố cục và quy tắc thủ công trước khi xuất bản.</p>')
        break
      }
      case 'ai':
        if(!info.ai){
          modal('Tạo ảnh AI','<p>Chưa cấu hình khóa API. Nhờ quản trị viên đặt OPENAI_API_KEY trong tệp .env và khởi động lại máy chủ. Bạn vẫn có thể thêm chữ và dùng ảnh tham chiếu.</p>')
          break
        }
        modal('Tạo ảnh AI','<label>Mô tả hình ảnh<textarea name="prompt" rows="5" required maxlength="3000"></textarea></label><p>Chỉ mô tả bạn nhập sẽ được gửi đến OpenAI. Yêu cầu có thể phát sinh phí. Ảnh được lưu trong lịch sử và chèn phía sau các lớp hiện có.</p>',cancel+primary('Tạo ảnh','sparkles'))
        onSubmit(async form=>{
          const result=await api(base+'/generate',{prompt:form.get('prompt')})
          dialog.close()
          await picture(result.id,true)
          toast('Ảnh đã được thêm vào lớp dưới cùng.')
        })
    }
    canvas.requestRenderAll()
  }
}
