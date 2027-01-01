const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.souk||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
const recovery=gameRecovery('souk'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 19 &nbsp; / &nbsp; GHARDAÏA • 1742</small>
 <h1>${L('Le Souk des Ombres','Market of Shadows')}</h1>
 <p>${L('Les portes du marché se ferment. Un faussaire a remplacé des pièces par du plomb et de la cire. Une balance, dix étals et une seule chance de sortir avant le départ de la caravane.','The gates close. A forger replaced coins with lead and wax. One scale, ten stalls and a caravan leaving before dawn.')}</p>
 <small>${L('Difficile · 10 à 35 min · Sans sursaut','Hard · 10–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 19" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('La balance ne ment jamais.','The scales never lie.'):L('🔒 Dernière page','🔒 Final page')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/souk',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 19 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Le Souk des Ombres.','Share this code in Market of Shadows.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/souk',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v,step:s?.stage}),signal:AbortSignal.timeout(8000)})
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
 if(s.wrong)toast(L('Erreur · −15 s','Incorrect · −15s'))
 if(prev?.stage===s.stage&&s.map&&(s.result||prev.logbook?.length!==s.logbook.length))updateScale(s.result||s.logbook.at(-1))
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
 localStorage.souk=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 19 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('La caravane attend','The caravan awaits')):L('Portes closes','Gates closed')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('Le dernier coffre livre la clé. Ton nom figure déjà dans le registre, à la ligne du nouveau maître des poids.','The last chest holds the key. Your name is already in the ledger as the new keeper of weights.'):L('La caravane disparaît derrière les dunes.','The caravan disappears behind the dunes.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=souk">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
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

$('quit').onclick=()=>dialog('N° 19',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
let leftPan='',rightPan='',guess='',mode=0
const names=L(['Le changeur','Les épices','La soie','Les dattes','Les bijoux','La cire','Les dinars','Le faussaire','La caravane','La clé de cuivre'],['Money changer','Spices','Silk','Dates','Jewels','Wax','Dinars','Forger','Caravan','Copper key'])
const objective=()=>names[s.bag.length]||'✓'
function task(){return ({'+':L('1 plus lourd','1 heavier'),'-':L('1 plus léger','1 lighter'),'++':L('2 plus lourds','2 heavier'),'--':L('2 plus légers','2 lighter'),'+-':L('Lourd puis léger','Heavy then light')})[s.map.kind]}
function intro(){
 active=''
 dialog(L('La balance','The scales'),'<p>'+L('Les coffres normaux ont tous le même poids. Chaque faux ajoute ou retire une même unité. La consigne indique les intrus à trouver.','Normal chests weigh the same. Each fake adds or removes one unit. The objective tells you what to find.')+'</p><p>'+L('Choisis Gauche et touche les coffres, puis Droite et autant de coffres. Pèse. A > B signifie que A est plus lourd. Compare des groupes ou des paires.','Select Left and tap chests, then Right and as many chests. Weigh. A > B means A is heavier. Compare groups or pairs.')+'</p><p>'+L('Après une pesée, choisis Réponse puis les intrus. Si les poids diffèrent, indique le lourd avant le léger. Erreur −15 s. Pesée supplémentaire −10 s. Le carnet est partagé par équipe.','After weighing, select Answer and pick the fakes. For mixed weights choose heavy first. Wrong answer −15s. Extra weighing −10s. The team shares its log.')+'</p>'+(s.spy?btn(L('Panne','Blackout')+' ×'+s.uses,"send('dark')"):'')+btn(L('Entrer','Enter'),'box.close()','primary'))
}
$('scan').onclick=intro
function inspect(k){
 active=k
 dialog(objective(),s.guide?'<p>'+(s.map.kind.length===1?L('Coffres normaux · ','Normal chests · '):L('Premier intrus · ','First fake · '))+s.guide+'</p>':btn(L('Indice · −60 s','Hint · −60s'),"send('hint')",'primary'))
}
function journal(){
 active=''
 dialog(L('Carnet partagé','Team log'),'<p>'+L('Plus lourd > plus léger','Heavier > lighter')+'</p>'+s.logbook.slice().reverse().map(row=>'<p>'+row.join(' ')+'</p>').join(''))
}
function draw(){
 leftPan=rightPan=guess='';mode=0
 $('view').textContent=objective()
 scene.innerHTML='<div class="shop"><small>GHARDAÏA　/　'+(s.bag.length+1)+' · 10</small><strong>'+task()+'</strong><div id="scale"><div class="pole"></div><div id="scaleArm"><span id="panA"></span><span id="panB"></span></div></div><div id="result"></div><div id="buttons">'+btn(L('Carnet','Log'),'journal()')+btn('↺','clearAll()')+'</div></div><div class="shop"><div id="tabs">'+L(['Gauche','Droite','Réponse'],['Left','Right','Answer']).map((v,i)=>btn(v,'selectMode('+i+')')).join('')+'</div><div id="chests"></div><button class="primary" id="confirm" onclick="submitScale()"></button></div>'
 hud();updateScale(s.logbook.at(-1))
}
function clearAll(){leftPan=rightPan=guess='';selectMode(0)}
function selectMode(n){mode=n;renderPans()}
function pickChest(c){
 if(mode===2){
 if(guess.includes(c))guess=guess.replace(c,'')
 else guess=guess.length===s.map.kind.length?c:guess+c
 }else{
 const had=(mode?rightPan:leftPan).includes(c)
 leftPan=leftPan.replace(c,'');rightPan=rightPan.replace(c,'')
 if(!had){if(mode)rightPan+=c;else leftPan+=c}
 }
 tone(210+c.charCodeAt(0)*3);renderPans()
}
function renderPans(){
 $('scaleArm').style.transform='rotate(0deg)'
 $('panA').textContent=leftPan||'—';$('panB').textContent=rightPan||'—'
 Array.from($('tabs').children).forEach((el,i)=>el.className=i===mode?'primary':'')
 $('chests').innerHTML=[...s.map.ids].map(c=>btn(c,"pickChest('"+c+"')",mode===2?(guess.includes(c)?'picked':''):leftPan.includes(c)?'west':rightPan.includes(c)?'east':'')).join('')
 const answer=mode===2
 $('confirm').textContent=answer?L('Valider ','Confirm ')+guess.padEnd(s.map.kind.length,'·'):L('Peser','Weigh')+(s.logbook.length>=s.map.budget?' −10 s':'')
 $('confirm').disabled=answer?!s.logbook.length||guess.length!==s.map.kind.length:!leftPan||leftPan.length!==rightPan.length
}
function updateScale(row){
 $('bag').textContent=L('Pesées ','Weighings ')+s.logbook.length+'/'+s.map.budget
 $('result').textContent=row?row.join(' '):L('Même nombre de chaque côté','Equal numbers on both sides')
 renderPans()
 if(row&&row[0]===leftPan&&row[2]===rightPan)$('scaleArm').style.transform='rotate('+(row[1]==='>'?-10:row[1]==='<'?10:0)+'deg)'
}
function submitScale(){
 if(s.dark||!s.left)return
 if(mode===2)send(s.stage,s.map.kind==='+-'?guess:[...guess].sort().join(''))
 else send('weigh',leftPan+'/'+rightPan)
}
