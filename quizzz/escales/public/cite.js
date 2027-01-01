const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.cite||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
const recovery=gameRecovery('cite'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 18 &nbsp; / &nbsp; TASSILI • 1934</small>
 <h1>${L('La Cité renversée','The Inverted City')}</h1>
 <p>${L('Au coucher du soleil, la cité se détache du Tassili. Ton guide tombe vers le ciel. Tu as dix arches à franchir pour le ramener avant que la ville disparaisse.','At sunset the city breaks free of the Tassili. Your guide falls skyward. Cross ten arches to bring him back before the city vanishes.')}</p>
 <small>${L('Difficile · 10 à 35 min · Sans sursaut','Hard · 10–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 18" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Du sable coule vers le haut.','Sand trickles upward.'):L('🔒 Dernière page','🔒 Final page')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/cite',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 18 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans La Cité renversée.','Share this code in The Inverted City.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/cite',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 localStorage.cite=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 18 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Les pieds sur terre','Back on solid ground')):L('En apesanteur','Weightless')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('Vous retombez tous les deux dans le sable. Sur la roche, une peinture ancienne montre deux silhouettes, l’une en or et l’autre en turquoise. Elle porte la date de demain.','You both land in the sand. An ancient painting shows two figures, one gold and one turquoise. It bears tomorrow’s date.'):L('La cité se referme et le ciel devient votre seul horizon.','The city seals itself. Only sky remains.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=cite">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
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

$('quit').onclick=()=>dialog('N° 18',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
let route='',pos=[],moving=false,epoch=0
const names=L(['La corniche','Le puits','Le sablier','Le vertige','Les retrouvailles','La passerelle','Les deux lunes','Le gouffre','Le palais suspendu','La chute du ciel'],['The ledge','The well','Hourglass','Vertigo','Reunion','Footbridge','Two moons','The chasm','Hanging palace','Falling sky'])
const objective=()=>names[s.bag.length]||'✓',arrows=v=>[...v].map(d=>({U:'↑',R:'→',D:'↓',L:'←'})[d]).join('')
function intro(){
 active=''
 dialog(L('La gravité','Gravity'),'<p>'+L('Choisis une direction. Tout glisse jusqu’au premier mur ou au bord de la cité. Arrête le pion or dans le cercle doré. Traverser la cible ne suffit pas.','Choose a direction. Everything slides until it hits stone or the edge. Stop the gold piece inside the gold circle. Passing through does not count.')+'</p><p>'+L('Dès la cinquième arche, amène aussi le guide turquoise sur le losange. Les deux glissent ensemble et peuvent se bloquer. Les deux cibles doivent être occupées en même temps.','From arch five, bring the turquoise guide to the diamond too. Both slide together and can block each other. Occupy both targets at once.')+'</p><p>'+L('↶ annule un coup. ↺ réinitialise le plateau. En équipe, une réussite suffit pour tous.','↶ undoes one move. ↺ resets the board. One teammate solving the board advances everyone.')+'</p>'+(s.spy?btn(L('Panne','Blackout')+' ×'+s.uses,"send('dark')"):'')+btn(L('Entrer','Enter'),'box.close()','primary'))
}
$('scan').onclick=intro
function inspect(k){
 active=k
 const path=s.guide||'',n=[...path].findIndex((d,i)=>route[i]!==d)
 dialog(objective(),s.guide?'<p>'+L('Depuis le départ · ','From the start · ')+arrows(path.slice(0,Math.min(path.length,Math.max(2,n+2))))+'</p><p>'+L('Refais ce début de trajet puis reviens ici pour la suite.','Follow these moves, then return for the next ones.')+'</p>':btn(L('Débloquer le guide · −60 s','Unlock guide · −60s'),"send('hint')",'primary'))
}
function draw(){
 epoch++;moving=false;route='';pos=s.map.start.slice()
 const a=s.map
 $('view').textContent=objective()
 $('bag').textContent=a.start.length===1?'● → ○':'● → ○　◆ → ◇'
 scene.innerHTML='<div id="tracks">'+Array.from({length:30},(_,p)=>'<div class="stone '+(a.walls.includes(p)?'brick':a.target.includes(p)?'ring r'+a.target.indexOf(p):'')+'"></div>').join('')+pos.map((p,i)=>'<div class="pawn p'+i+'" id="p'+i+'"><b></b></div>').join('')+'</div><div id="desk"><small>TASSILI　/　'+(s.bag.length+1)+' · 10</small><strong>'+objective()+'</strong><div id="msg"></div><div id="tape"></div><div id="keys">'+[...'LURD'].map(d=>btn(arrows(d),"tilt(\'"+d+"\')")).join('')+'</div><div id="run">'+btn('↺ '+L('Départ','Reset'),'edit(true)')+btn('↶ '+L('Annuler','Undo'),'edit(false)')+'</div></div>'
 hud();paint()
}
function slide(from,d){
 const a=from.slice(),delta={L:-1,R:1,U:-6,D:6}[d]
 for(const j of a.map((_,i)=>i).sort((i,j)=>delta*(a[j]-a[i]))){
 while(true){
 const q=a[j]+delta
 if(q<0||q>=30||Math.abs(q%6-a[j]%6)>1||s.map.walls.includes(q)||a.includes(q))break
 a[j]=q
 }}
 return a
}
function edit(reset){
 if(moving)return
 route=reset?'':route.slice(0,-1);pos=[...route].reduce(slide,s.map.start.slice());paint()
}
function paint(){
 pos.forEach((p,i)=>{$('p'+i).style.transform='translate('+p%6*100+'%,'+Math.floor(p/6)*100+'%)'})
 $('tape').textContent=route.length+'/'+s.map.limit+'　'+arrows(route)
 $('msg').textContent=route.length>=s.map.limit?L('Limite atteinte · annule un coup','Limit reached · undo a move'):pos.length===1?L('Arrête le pion dans le cercle','Stop inside the circle'):L('Aligne les deux formes ensemble','Match both shapes at once')
}
async function tilt(d){
 if(moving||!s.left||s.dark||route.length>=s.map.limit||s.winner!==undefined)return
 const next=slide(pos,d)
 if(next.every((p,i)=>p===pos[i]))return tone(80)
 const stamp=epoch
 moving=true;pos=next;route+=d;paint();tone(170,.14)
 await new Promise(r=>setTimeout(r,245))
 if(stamp!==epoch||s.winner!==undefined)return
 tone(95,.12)
 if(pos.every((p,i)=>p===s.map.target[i]))await send(s.stage,route)
 moving=false
}
document.addEventListener('keydown',e=>{
 if(!s?.bag||box.open||e.repeat||e.altKey||e.ctrlKey)return
 const d={ArrowUp:'U',ArrowDown:'D',ArrowLeft:'L',ArrowRight:'R'}[e.key]
 if(d){e.preventDefault();tilt(d)}
})
