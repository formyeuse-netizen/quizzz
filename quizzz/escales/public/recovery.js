// Shared by Escales and Hôtel 404. Only the server decides progress and time.
function gameRecovery(id) {
  const key='btq:resume:'+id
  function read(){
    try {
      const data=JSON.parse(localStorage.getItem(key)||sessionStorage.getItem(id)||'null')
      if(data && typeof data.token==='string' && typeof data.code==='string') return data
    } catch {}
  }
  function remember(){
    if(!s || !auth.token || s?.winner!==undefined) return
    const data=JSON.stringify({code:auth.code,token:auth.token,wall,started:!!s?.bag})
    try { localStorage.setItem(key,data) } catch {
      try { sessionStorage.setItem(id,data) } catch {}
    }
  }
  function forget(){
    if(read()?.token===auth.token) localStorage.removeItem(key)
    sessionStorage.removeItem(id)
  }
  async function full(){
    try {
      if(!document.fullscreenElement) await document.documentElement.requestFullscreen?.()
      await screen.orientation?.lock?.('landscape')
    } catch {} // Browser may require a tap or deny orientation lock.
  }
  const style=document.createElement('style')
  style.textContent=`
    #game #rotate{display:none}
    #recoverBar{display:none}
    @media (orientation:portrait){
      #game:not([hidden]){grid-template-rows:auto auto minmax(0,1fr) auto;grid-template-columns:minmax(0,1fr)}
      #game #recoverBar{display:flex;justify-content:center;background:#171513;padding:5px}
      #recoverBar button{font-size:14px;background:#ffb458;color:#1a1208}
      #game header,#game footer{flex-wrap:wrap;gap:4px;font-size:12px}
      #game header button,#game footer button{padding:6px;min-height:36px}
      #game #scene{width:min(100vw,calc((100dvh - 210px)*16/9))}
      #game #prev,#game #next{top:auto;bottom:3px}
      #game #bag{min-width:90px}
    }`
  document.head.append(style)
  const bar=document.createElement('div')
  bar.id='recoverBar'
  const button=document.createElement('button')
  button.textContent=L('↻ Relancer le mode paysage','↻ Restore landscape')
  button.onclick=full
  bar.append(button)
  $('game').prepend(bar)
  let pending
  function wake(){
    clearTimeout(pending)
    if(document.hidden || !s?.bag || s.winner!==undefined) return
    pending=setTimeout(()=>{
      if(document.hidden || !s?.bag || s.winner!==undefined) return
      if(document.fullscreenElement && innerWidth<innerHeight)
        screen.orientation?.lock?.('landscape')?.catch(()=>{})
      send('poll')
    },180)
  }
  document.addEventListener('visibilitychange',()=>document.hidden?remember():wake())
  window.addEventListener('pageshow',wake)
  window.addEventListener('focus',wake)
  window.addEventListener('pagehide',remember)
  return {read,remember,forget,full}
}
