const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.echo||'{"played":0,"wins":0,"stars":0,"best":{}}')
function sound(){
 if(!window.AudioContext)return
 if(!audio){
 audio=new AudioContext();gain=audio.createGain();gain.connect(audio.destination);gain.gain.value=.32
 const b=audio.createBuffer(1,audio.sampleRate*4,audio.sampleRate),d=b.getChannelData(0)
 for(let i=0;i<d.length;i++)d[i]=(Math.random()-.5)*.09
 const rain=audio.createBufferSource(), filter=audio.createBiquadFilter()
 rain.buffer=b;rain.loop=true;filter.frequency.value=380;const surf=audio.createOscillator(),depth=audio.createGain();surf.frequency.value=.42;depth.gain.value=420;surf.connect(depth).connect(filter.frequency);surf.start();rain.connect(filter).connect(gain);rain.start()
 }
 audio.resume()
}
function tone(f=290,len=.09,delay=0,vol=.25,type='sine'){
 if(!audio||muted)return
 const o=audio.createOscillator(),g=audio.createGain(),t=audio.currentTime+delay
 o.type=type;o.frequency.value=f;g.gain.setValueAtTime(vol,t);g.gain.exponentialRampToValueAtTime(.0001,t+len)
 o.connect(g).connect(gain);o.start(t);o.stop(t+len)
}
function toast(x){
 let a=$('toast');(box.open?box:document.body).append(a);a.hidden=false;a.textContent=x;clearTimeout(timer);timer=setTimeout(()=>a.hidden=true,2700)
}
function dialog(title,body,zoom=''){
 document.body.append($('toast'));$('toast').hidden=true
 box.innerHTML='<button class="close" onclick="box.close()">✕</button>'+zoom+'<h2>'+title+'</h2>'+body
 if(!box.open)box.showModal()
 box.scrollTop=0
}
box.onclose=()=>{active='';document.body.append($('toast'))}
function btn(label,js,cls=''){return '<button class="'+cls+'" onclick="'+js+'">'+label+'</button>'}
const action=(label,k,v='')=>btn(label,"send('"+k+"','"+v+"')",'primary')
const recovery=gameRecovery('echo'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 16 &nbsp; / &nbsp; TLEMCEN • 1316</small>
 <h1>${L('La Chambre des Échos','The Echo Chamber')}</h1>
 <p>${L('Sous la ville, une porte exige deux gardiens. Tu es seul. Pourtant, dans l’eau noire, ton reflet marche encore quand tu t’arrêtes.','Beneath the city, a door demands two keepers. You are alone. Yet in the black water your reflection keeps walking after you stop.')}</p>
 <small>${L('Difficile · 15 à 35 min · Sans sursaut','Hard · 15–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 16" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Une autre vie se souvient de toi.','Another life remembers you.'):L('🔒 Dernière page','🔒 Final page')}</p></details></article>`
}

let auth={}
function enter(op){
 sound()
 if(op==='resume'){
 const saved=recovery.read()
 if(!saved)return landing()
 auth={code:saved.code,token:saved.token}
 wall=[0,1,2,3].includes(saved.wall)?saved.wall:0
 }
 else{
 let name=$('nick').value.trim()
 if(!name)return $('nick').focus()
 if(recovery.read()&&!confirm(L('Remplacer la partie sauvegardée ?','Replace your saved game?')))return
 wall=0
 localStorage.pseudo=name;auth={name,code:$('code').value.trim().toUpperCase()}
 }
 if(matchMedia('(pointer:coarse)').matches)full()
 send(op,$('mode').value)
}
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/echo',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 16 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans La Chambre des Échos.','Share this code in The Echo Chamber.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/echo',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
 const d=await res.json()
 if(d.error){
 if(d.error==='missing'){recovery.forget();s=null;$('game').hidden=true;home.hidden=false;box.close();landing();return toast(L('Partie expirée ou serveur redémarré.','Game expired or server restarted.'))}
 return toast(L('Vérifie le code, le pseudo et les places disponibles.','Check the code, name and availability.'))
 }
 if(d.token){auth={code:d.code,token:d.token};}
 const prev=s;s=d
 if(d.token||(!prev?.bag&&s.bag))recovery.remember()
 if(!s.bag){if(JSON.stringify(prev)!==JSON.stringify(s))lobby();return}
 until=Date.now()+s.left*1000
 if(s.winner!==undefined){if(prev?.winner===undefined)end();else $('board').innerHTML=ranks();return}
 if(!prev?.bag){home.hidden=true;$('game').hidden=false;draw();if(op!=='resume')intro();tone(820,.65)}
 if(s.wrong)toast(L('Trajet refusé','Route rejected'))
 if(s.dark>0||!s.left){box.close();$('veil').hidden=false;$('veil').textContent=s.left?L('Panne générale…','Blackout…'):L('Temps écoulé · Autre équipe en jeu','Time up · Other team playing')}
 else if(!$('veil').className)$('veil').hidden=true
 if(prev?.bag&&s.bag.length>prev.bag.length){
 if(box.open){box.close();active=''}
 else if(active==='log'||active==='win')inspect(active)
 tone(560,.25);tone(880,.32,.13)
 draw();toast('✦ '+s.bag.length+' / 10 · '+objective())
 }
 if(active&&s.hints.includes(active)&&!prev?.hints?.includes(active)&&!has(active)&&s.left&&s.dark<=0)inspect(active)
 if(op==='dark')box.close()
 hud()
 }catch(e){console.warn(e);toast(L('Connexion interrompue','Connection interrupted'))}finally{busy=false}
}
setInterval(()=>{if(s&&s.winner===undefined)send('poll')},1400)
function end(){
 box.close();home.hidden=false;$('game').hidden=true
 if(gain)gain.gain.value=0
 const win=s.spy?s.winner===-1:s.winner===s.team
 if(win&&!s.spy)home.classList.add('victory')
 const id=s.code+auth.token
 if(save.last!==id){
 save.last=id;save.played++
 if(win){save.wins++;save.stars+=s.spy?1:s.stars;if(!s.spy)save.best[s.mode]=Math.min(save.best[s.mode]||Infinity,s.elapsed)}
 localStorage.echo=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 16 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Le jour se lève','Daybreak')):L('Pris dans la boucle','Lost in the loop')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('Tu retrouves la lumière. Dans la fontaine, ton double te salue et descend seul dans la crypte. Cette fois, c’est lui qui va enregistrer tes pas.','Back in daylight, your double waves from the fountain and descends alone into the crypt. This time, your double will record your steps.'):L('Une goutte tombe. La même goutte. Tout recommence.','A drop falls. The same drop. It begins again.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=echo">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/10').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 $('scan').textContent=L('Règles','Rules')
}
$('hint').onclick=()=>{if(s.left&&s.dark<=0&&!s.spy)inspect(s.stage)}
setInterval(()=>{
 if(!s?.bag||s.winner!==undefined)return
 const t=Math.max(0,Math.ceil((until-Date.now())/1000))
 $('time').textContent=clock(t)
 if(lastBeat===t)return
 lastBeat=t
 if(t<60){tone(65,.34,0,.55);tone(57,.3,.24,.38)}
},200)

$('quit').onclick=()=>dialog('N° 16',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
let past='',nowPath='',live=false,lock=false
const names=L(['Le puits','Les deux rives','La vasque','Contretemps','Les lanternes','La citerne','Les trois sceaux','La faille','Le miroir','La dernière goutte'],['The well','Two shores','The basin','Offbeat','Lanterns','The cistern','Three seals','The rift','Mirror','The last drop'])
const objective=()=>names[s.bag.length]||'✓'
const glyph=d=>({U:'↑',D:'↓',L:'←',R:'→',W:'Ⅱ'})[d],symbols=v=>[...v].map(glyph).join('')
function intro(){
 active=''
 dialog(L('Deux vies, une porte','Two lives, one door'),'<p>'+L('① Trace le chemin de ton écho vers les dalles turquoise ◇ dans l’ordre. Les flèches déplacent ton pion. Ⅱ attend un tour.','① Record a route to the cyan ◇ tiles in order. Arrows move one square. Ⅱ waits one turn.')+'</p><p>'+L('② Remonte le temps. Va sur les dalles or ○. À chaque pas, ton écho rejoue un mouvement, puis reste sur sa dernière case.','② Rewind. Head for the gold ○ tiles. Your echo replays one move per step, then stays on its last tile.')+'</p><p>'+L('③ Occupez les deux 1 au même tour, puis les deux 2, et ainsi de suite. En équipe, un seul parcours réussi suffit.','③ Stand on both 1s on the same turn, then both 2s, and so on. One teammate solving a chamber unlocks it for everyone.')+'</p>'+(s.spy?btn(L('Panne','Blackout')+' ×'+s.uses,"send('dark')"):'')+btn(L('Entrer','Enter'),'box.close()','primary'))
}
$('scan').onclick=intro
function inspect(k){
 active=k
 dialog(objective(),s.prefix?'<p>'+L('Enregistre ce trajet pour ton écho','Record this path for your echo')+'</p><h2>'+symbols(s.prefix)+'</h2>':btn(L('Trajet de l’écho · −60 s','Echo route · −60s'),"send('hint')",'primary'))
}
function draw(){
 lock=false;past=nowPath='';live=false
 $('view').textContent=objective()
 $('bag').textContent=L('◇ Écho　○ Toi','◇ Echo　○ You')
 scene.innerHTML='<div id="tracks"></div><div id="desk"><small>'+objective()+'　'+(s.bag.length+1)+'/10</small><strong id="phase"></strong><div id="msg"></div><div id="tape"></div><div id="keys">'+[...'LURDW'].map(d=>btn(glyph(d),"stepDir(\'"+d+"\')")).join('')+'</div><div id="run">'+btn('↺','restartEcho()')+btn('⌫','undoStep()')+'<button class="primary" id="backtime" onclick="rewind()"></button></div></div>'
 hud();paint()
}
const advance=(q,d)=>q+({U:-6,D:6,R:1,L:-1,W:0})[d]
function restartEcho(){if(!lock)draw()}
function rewind(){
 if(lock||!past)return
 live=true;nowPath='';tone(550,.25);tone(230,.3,.12);paint()
}
function undoStep(){if(lock)return;if(live)nowPath=nowPath.slice(0,-1);else past=past.slice(0,-1);paint()}
function spots(){
 const a=s.map
 let x=a.start,y=x,j=0
 for(let t=0;t<(live?nowPath:past).length;t++){
 x=advance(x,past[t]||'W')
 if(live){y=advance(y,nowPath[t]);if(a.pairs[j]?.[0]===x&&a.pairs[j][1]===y)j++}
 }
 return {x,y,j}
}
async function stepDir(d){
 if(lock||s.dark||!s.left||s.winner!==undefined)return
 const a=s.map,{x,y,j}=spots(),p=live?y:x,q=advance(p,d)
 if((live?nowPath:past).length>=a.limit)return toast(L('Limite atteinte · ⌫ pour corriger','Limit reached · ⌫ to edit'))
 if(!a.floor.includes(q)||Math.abs(p%6-q%6)>1){tone(80);return}
 if(live)nowPath+=d;else past+=d
 const count=spots().j
 tone(count>j?760:live?320:460,.15);paint()
 if(count===a.pairs.length){
 lock=true
 await send(s.stage,past+'/'+nowPath)
 lock=false
 }
}
function paint(){
 const a=s.map,{x,y,j}=spots(),v=live?nowPath:past
 $('phase').textContent=live?L('② Toi · or','② You · gold'):L('① Écho · turquoise','① Echo · cyan')
 $('msg').textContent=live?L('Synchronise la paire ','Match pair ')+Math.min(j+1,a.pairs.length)+' / '+a.pairs.length:L('Relie les ◇ puis remonte le temps','Reach the ◇ tiles then rewind')
 $('tracks').innerHTML=Array.from({length:30},(_,q)=>{
 if(!a.floor.includes(q))return '<div></div>'
 const n=a.pairs.findIndex(pair=>pair.includes(q)),blue=n>=0&&a.pairs[n][0]===q
 return '<div class="tile '+(n<0?'':n<j?'sealed':blue?'cyan':'gold')+'">'+(n<0?(q===a.start?'✧':''):n<j?'✓':(blue?'◇':'○')+(n+1))+'<div>'+(q===x?'<b>◆</b>':'')+(live&&q===y?'<em>●</em>':'')+'</div></div>'
 }).join('')
 $('tape').innerHTML='<b>◇ '+symbols(past)+'</b><br><em>○ '+symbols(nowPath)+'</em><small>'+v.length+'/'+a.limit+'</small>'
 $('backtime').textContent=live?L('↶ Rejouer','↶ Replay'):L('↶ Remonter le temps','↶ Rewind time')
 $('backtime').disabled=!past
}
document.addEventListener('keydown',e=>{
 if(!s?.bag||box.open||s.winner!==undefined||e.repeat||e.ctrlKey||e.altKey)return
 const d={ArrowUp:'U',ArrowDown:'D',ArrowLeft:'L',ArrowRight:'R',' ':'W'}[e.key]
 if(d){e.preventDefault();stepDir(d)}
})
