import {$,$$,main,dialog,icon,esc,btn,api,toast,modal,cancel,primary,onSubmit,
  state,titleBar,fileUrl,imageUrl} from './ui.js'
import {illustrationDialog} from './generate.js'

const names={background:'Nền',illustration:'Minh họa',title:'Tiêu đề',subtitle:'Phụ đề',logo:'Logo',
  decoration:'Trang trí',image:'Ảnh',text:'Chữ'}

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
  const original=chosen?.action==='compose'?chosen.preview:null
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
      ${concept?`<details class="conceptGuide"><summary>Concept ${analysis.selected+1} đã chọn</summary>
        <p>${esc(concept.central_visual_idea)}</p><p>${esc(concept.layout_proposal)}</p>
        <details><summary>Prompt minh họa</summary><pre>${esc(concept.illustration_prompt)}</pre></details></details>`:''}
      <a class="button primary" href="#generate/${id}">${icon('sparkles')}Tạo bìa tự động</a>
      <a class="sourceLink" href="#analysis/${id}">Phân tích và chọn concept</a>
      <details open><summary>Danh sách lớp</summary><div class="layerlist" id="layers"></div></details>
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
      <div id="transform" class="two" hidden>
        <label>Độ mờ (%)<input type="number" id="opacity" min="0" max="100"></label>
        <label>Góc (°)<input type="number" id="rotation" min="-360" max="360"></label>
      </div>
      <small>Nhấp đúp để sửa chữ. Kéo các góc để thay đổi kích thước.</small>
      ${cfg.logo_mode==='text'?`<button data-act="logo" title="${esc(cfg.logo_text)}">${icon('type')}Thêm logo chữ</button>`:
        cfg.logo?`<button data-act="logo">${icon('image-plus')}Thêm logo</button>`:''}
      ${refs.length?`<strong>Chèn ảnh tham chiếu</strong><div class="refs">${refs.map(a=>`<button data-src="${a.id}" title="${esc(a.name)}"><img src="${fileUrl(a.id)}" alt="${esc(a.name)}"></button>`).join('')}</div>`:''}
      ${cfg.regions.length?'<label class="row"><input type="checkbox" id="guide">Hiện vùng bố cục</label>':''}
      ${cfg.rules.length?`<details><summary>Quy tắc thiết kế</summary><ul>${cfg.rules.map(r=>`<li>${esc(r)}</li>`).join('')}</ul></details>`:''}
      <small>${brand.version?'Kiểm tra theo thương hiệu v'+brand.version:'Chưa cấu hình thương hiệu'}</small>
      <button data-act="validate">${icon('shield-check')}Kiểm tra bìa</button>
      </div>
    </div>`
  const canvas=new fabric.Canvas('canvas',{selection:false,preserveObjectStacking:true,backgroundColor:$('#background').value})
  let end=scene?.gradient_end
  function applyBackground(){
    const color=$('#background').value
    canvas.backgroundColor=end?new fabric.Gradient({type:'linear',gradientUnits:'pixels',
      coords:{x1:0,y1:0,x2:w/(1+w*w/(h*h))*2,y2:h/(1+h*h/(w*w))*2},
      colorStops:[{offset:0,color},{offset:1,color:end}]}):color
    canvas.requestRenderAll()
  }
  applyBackground()
  const active=()=>canvas.getActiveObject()
  const dirty=()=>{state.dirty=true}
  function layerList(){
    $('#layers').innerHTML=canvas.getObjects().map((o,i)=>`<div class="row">
      <button data-select="${i}" class="grow ${active()===o?'selected':''}" ${o.locked?'disabled':''}>
      ${icon(o.key?'image':o.role==='decoration'?'shapes':'type',15)}
      <span>${names[o.role]} ${o.text?'· '+esc(o.text):''}</span></button>
      <button title="${o.locked?'Mở khóa lớp':'Khóa lớp'}" data-lock="${i}">${o.locked?'Mở khóa':'Khóa'}</button>
      </div>`).reverse().join('')+`<div class="row"><small>Nền · ${$('#background').value}${end?' → '+end:''}</small></div>`
  }
  function lock(o,flag){
    o.set({locked:flag,selectable:!flag,evented:!flag,editable:!flag})
  }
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
    obj.role=layer?.type||(obj instanceof fabric.Textbox?'text':'image')
    obj.uid=layer?.id||crypto.randomUUID()
    obj.set({lockRotation:false,lockScalingFlip:true,lockSkewingX:true,lockSkewingY:true,
      borderColor:'#355bea',cornerColor:'#355bea',cornerSize:10,transparentCorners:false,strokeWidth:0})
    lock(obj,layer?.locked||false)
    if(layer)obj.set({left:layer.x,top:layer.y,scaleX:layer.sx*(layer.width/obj.width),
      scaleY:layer.sy*(obj instanceof fabric.Textbox?1:layer.height/obj.height),
      angle:layer.rotation||0,opacity:layer.opacity??1})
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
  function wordmark(layer){
    const font=layer?.font||cfg.fonts[0]||'Arial'
    const rgb=$('#background').value.slice(1).match(/../g).map(v=>parseInt(v,16))
    const dark=(rgb[0]*.299+rgb[1]*.587+rgb[2]*.114)<145
    const obj=new fabric.FabricText(layer?.text||cfg.logo_text,{
      fontFamily:family(font),fontSize:layer?.size||Math.round(w*.038),
      fontWeight:(layer?.bold??!cfg.fonts.length)?'bold':'normal',
      fill:layer?.color||cfg.colors[1]?.value||(dark?'#ffffff':'#121d2a'),strokeWidth:0})
    if(!layer){
      const region=cfg.regions.find(r=>r.role==='logo')||{x:7.5,y:3,width:60,height:6}
      const scale=Math.min(1,w*region.width/100/obj.width,h*region.height/100/obj.height)
      layer={type:'logo',x:w*region.x/100,y:h*region.y/100,width:obj.width,height:obj.height,
        sx:scale,sy:scale,locked:true}
      dirty()
    }
    return add(obj,layer)
  }
  async function picture(key,full=false,layer){
    const obj=await fabric.FabricImage.fromURL(imageUrl(key))
    obj.key=key
    obj.scale(Math.min(w/obj.width,h/obj.height)*(full?1:.5))
    obj.set({left:(w-obj.getScaledWidth())/2,top:(h-obj.getScaledHeight())/2})
    add(obj,layer)
    if(full){obj.role='illustration';canvas.sendObjectToBack(obj)}
    layerList()
  }
  if(scene) {
    for(const layer of scene.layers){
      if(layer.type==='background')continue
      if(layer.type==='logo'&&layer.text)wordmark(layer)
      else if(['text','title','subtitle'].includes(layer.type))text(layer.text,layer)
      else if(layer.type==='decoration')add(new fabric.Rect({width:layer.width,height:layer.height,fill:layer.color}),layer)
      else await picture(layer.key,false,layer)
    }
  } else if(chosen?.preview)await picture(chosen.preview,true)
  else if(p.sample)await picture('sample-'+p.sample,true)
  else text(p.title)
  canvas.discardActiveObject()
  canvas.renderAll()
  layerList()
  state.dirty=false
  const isText=o=>o instanceof fabric.FabricText
  function props(){
    const o=active()
    $('#textProps').hidden=!isText(o)
    $('#objectTools').hidden=!o
    $('#transform').hidden=!o
    if(o){
      $('#opacity').value=Math.round(o.opacity*100)
      $('#rotation').value=Math.round(o.angle)
    }
    layerList()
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
  canvas.on({'object:modified':()=>{dirty();props()},'text:changed':()=>{dirty();layerList()},'selection:created':props,
    'selection:updated':props,'selection:cleared':props})
  $('#opacity').onchange=e=>{
    if(active()){active().set('opacity',Math.min(100,Math.max(0,+e.target.value))/100);dirty();props();canvas.requestRenderAll()}
  }
  $('#rotation').onchange=e=>{
    if(active()){active().rotate(Math.min(360,Math.max(-360,+e.target.value)));active().setCoords();dirty();props();canvas.requestRenderAll()}
  }
  $('#font').onchange=e=>setProp('fontFamily',family(e.target.value))
  $('#size').onchange=e=>setProp('fontSize',Math.min(600,Math.max(1,Number(e.target.value))))
  $('#color').oninput=e=>setProp('fill',e.target.value)
  $('#background').oninput=()=>{end=null;applyBackground();dirty();layerList()}
  $('#ratio').onchange=e=>{
    const ratio=Number(e.target.value)
    const height=ratio<1?1240/ratio:Math.min(1200,2400/ratio)
    const width=Math.round(height*ratio)
    for(const o of canvas.getObjects()){
      const scale=Math.min(width/w,height/h)
      o.set({left:o.left*width/w,top:o.top*height/h,scaleX:o.scaleX*scale,scaleY:o.scaleY*scale})
      o.setCoords()
    }
    w=width;h=Math.round(height)
    applyBackground();fit();dirty()
  }
  if($('#guide'))$('#guide').onchange=e=>{
    $('#guides').innerHTML=e.target.checked?cfg.regions.map(r=>
      `<div style="left:${r.x}%;top:${r.y}%;width:${r.width}%;height:${r.height}%">${esc(r.name)}</div>`).join(''):''
  }
  function serialize(){
    canvas.discardActiveObject()
    return {width:w,height:h,background:$('#background').value,gradient_end:end,version:brand.version,
      layers:[{type:'background',id:'background',x:0,y:0,width:w,height:h,sx:1,sy:1,
        locked:true,opacity:1,rotation:0,z_index:0,color:$('#background').value,content:$('#background').value},
        ...canvas.getObjects().map((o,i)=>({
          id:o.uid,type:o.role,z_index:i+1,rotation:o.angle,opacity:o.opacity,locked:o.locked,
          x:o.left,y:o.top,width:o.width,height:o.height,sx:o.scaleX,sy:o.scaleY,
          ...(isText(o)?{text:o.text,color:o.fill,font:o.fontFamily.replace(/^uploaded-/,''),size:o.fontSize,
            bold:o.fontWeight==='bold'}:o.role==='decoration'?{color:o.fill}:{key:o.key})
        }))]}
  }
  function raster(){
    canvas.discardActiveObject()
    canvas.requestRenderAll()
    const zoom=canvas.getZoom()
    const factor=Math.max(1,1240/Math.min(w,h))
    const rendered=canvas.toCanvasElement(factor/zoom,{width:w*zoom,height:h*zoom})
    const out=document.createElement('canvas')
    out.width=Math.round(w*factor)
    out.height=Math.round(h*factor)
    out.getContext('2d').drawImage(rendered,0,0,out.width,out.height)
    return out
  }
  $('#download').onclick=()=>{
    const link=document.createElement('a')
    link.download=p.title+'.png'
    link.href=original&&!state.dirty?fileUrl(original):raster().toDataURL()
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
    if(b.dataset.select!==undefined)canvas.setActiveObject(canvas.item(+b.dataset.select))
    if(b.dataset.lock!==undefined){
      const target=canvas.item(+b.dataset.lock)
      canvas.discardActiveObject()
      lock(target,!target.locked)
      dirty()
    }
    if(b.dataset.src)await picture(b.dataset.src)
    if(b.dataset.hex){
      if(obj?.role==='decoration'){obj.set('fill',b.dataset.hex);dirty()}
      else{
        const picker=$(isText(obj)?'#color':'#background')
        picker.value=b.dataset.hex
        picker.dispatchEvent(new Event('input'))
      }
    }
    switch(b.dataset.act){
      case 'text': {
        const layer=text('Nội dung mới')
        layer.enterEditing()
        layer.selectAll()
        break
      }
      case 'logo':
        if(cfg.logo_mode==='text')wordmark()
        else {await picture(cfg.logo);active().role='logo'}
        break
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
        illustrationDialog(id,{...info,version:brand.version,refs},concept,async key=>{
          const old=canvas.getObjects().find(o=>o.role==='illustration'&&!o.locked)
          await picture(key,true)
          if(old){
            const obj=active(),index=canvas.getObjects().indexOf(old)
            const scale=Math.min(old.getScaledWidth()/obj.width,old.getScaledHeight()/obj.height)
            obj.scale(scale)
            obj.set({left:old.left+(old.getScaledWidth()-obj.getScaledWidth())/2,
              top:old.top+old.getScaledHeight()-obj.getScaledHeight()})
            obj.setCoords()
            canvas.moveObjectTo(obj,index)
            old.set({opacity:0})
            layerList()
            canvas.requestRenderAll()
          }
        })
    }
    layerList()
    canvas.requestRenderAll()
  }
}
