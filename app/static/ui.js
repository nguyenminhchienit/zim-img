export const $ = (s, root=document) => root.querySelector(s)
export const $$ = (s, root=document) => [...root.querySelectorAll(s)]
export const icon = (name, size=18) => `<svg aria-hidden="true" width="${size}" height="${size}" class="icon"><use href="/vendor/icons.svg#${name}"></use></svg>`
export const esc = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[c])
export const btn = (id, name, title, extra='') => `<button type="button" class="iconbtn ${extra}" data-act="${id}" title="${esc(title)}" aria-label="${esc(title)}">${icon(name)}</button>`
export const fileUrl = id => '/api/files/' + encodeURIComponent(id)
export const imageUrl = key => /^sample-[1-6]$/.test(key) ? '/'+key+'.svg' : fileUrl(key)
export const imageTypes = 'image/jpeg,image/png,image/webp'
export const date = v => new Date(v).toLocaleString('vi-VN',{hour:'2-digit',minute:'2-digit',day:'2-digit',month:'2-digit',year:'numeric'})
export function elapsed(v) {
  const m = Math.floor((Date.now()-Date.parse(v))/60000)
  if (m < 1) return 'Vừa xong'
  if (m < 60) return m+' phút trước'
  if (m < 1440) return Math.floor(m/60)+' giờ trước'
  if (m < 10080) return Math.floor(m/1440)+' ngày trước'
  return new Date(v).toLocaleDateString('vi-VN')
}
export async function api(path, body, method=body?'POST':'GET') {
  const opt = {method}
  if (body instanceof FormData) opt.body = body
  else if (body) {
    opt.body = JSON.stringify(body)
    opt.headers = {'Content-Type':'application/json'}
  }
  let res
  try { res = await fetch('/api'+path,opt) }
  catch { throw Error('Không thể kết nối máy chủ. Hãy thử lại.') }
  const data = await res.json().catch(()=>({}))
  if (!res.ok) throw Error(data.detail || 'Có lỗi xảy ra. Hãy thử lại.')
  return data
}
export function upload(path, file) {
  const body = new FormData()
  body.append('file',file)
  return api(path,body)
}
let timer
export function toast(message, error=false) {
  const box = $('#toast')
  box.className = 'visible'+(error?' error':'')
  box.textContent = message
  clearTimeout(timer)
  timer = setTimeout(()=>box.className='',error?6500:3300)
}
export function report(error) {
  const alert = $('#dialog[open] .alert')
  if (alert) alert.textContent = error.message
  else toast(error.message,true)
}
export const dialog = $('#dialog')
export function modal(title, content, footer='', wide=false) {
  dialog.className = wide?'wide':''
  dialog.innerHTML = `<form id="modalForm"><div class="row between"><h2>${esc(title)}</h2>${btn('close','x','Đóng')}</div>
    <div class="stack modalbody">${content}<div role="alert" class="alert"></div></div>
    ${footer?`<footer>${footer}</footer>`:''}</form>`
  dialog.onsubmit = e=>e.preventDefault()
  dialog.onclick = e=>{ if(e.target.closest('[data-act=close]')) dialog.close() }
  dialog.oncancel = null
  dialog.showModal()
}
export const cancel = '<button type="button" data-act="close">Hủy</button>'
export const primary = (label, symbol='check')=>`<button class="primary" type="submit">${icon(symbol)}${label}</button>`
export function onSubmit(fn) {
  dialog.onsubmit = async e=>{
    e.preventDefault()
    const button = $('button[type=submit]',dialog)
    if (button.disabled) return
    button.disabled = true
    dialog.oncancel = ev=>ev.preventDefault()
    $$('[data-act=close]',dialog).forEach(b=>b.disabled=true)
    const form = e.target
    try { await fn(new FormData(form),form) }
    catch (err) { report(err) }
    finally {
      if (form.isConnected) {
        button.disabled = false
        dialog.oncancel = null
        $$('[data-act=close]',dialog).forEach(b=>b.disabled=false)
      }
    }
  }
}
export function drop(name,label,accept,note,multi=false) {
  return `<label class="drop">${icon('cloud-upload',23)}<span><strong>${label}</strong><small>${note}</small></span>
    <input name="${name}" type="file" accept="${accept}" ${multi?'multiple':''}></label>`
}
document.addEventListener('change', e=>{
  const input = e.target
  const drop = input.closest('.drop')
  if (drop && input.files.length) $('strong',drop).textContent = Array.from(input.files,f=>f.name).join(', ')
})
export const empty = (symbol,label,desc='')=>`<div class="empty">${icon(symbol,32)}<h3>${label}</h3><p>${desc}</p></div>`
export const state = { dirty:false, cleanup:null }
export const main = $('#main')
export const go = hash=>{location.hash=hash}
export function titleBar(title, actions='', count='') {
  return `<div class="pageTitle row between"><h1>${esc(title)}${count!==''?` <span class="count">${count}</span>`:''}</h1><div class="row">${actions}</div></div>`
}
