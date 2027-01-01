const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.phare||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
const recovery=gameRecovery('phare'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 17 &nbsp; / &nbsp; BÉJAÏA • 1899</small>
 <h1>${L('Le Phare des Brumes','Beacon in the Mist')}</h1>
 <p>${L('Cap Carbon. La foudre a verrouillé la lanterne. Dans la brume, un trois-mâts dérive vers les récifs. Réaligne les dix lentilles pour guider le navire et libérer la trappe.','Cape Carbon. Lightning has sealed the lantern room. A ship drifts toward the reefs. Realign ten lenses to guide it home and release the hatch.')}</p>
 <small>${L('Difficile · 10 à 35 min · Sans sursaut','Hard · 10–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 17" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Trois éclats au large. Merci.','Three flashes at sea. Thank you.'):L('🔒 Dernière page','🔒 Final page')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/phare',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 17 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Le Phare des Brumes.','Share this code in Beacon in the Mist.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/phare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 localStorage.phare=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 17 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Terre en vue','Land in sight')):L('Brouillard total','Whiteout')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('Le navire vire de bord. Trois éclats répondent à ton signal. Sous tes pieds, la trappe s’ouvre enfin.','The ship turns. Three flashes answer your signal. The hatch under your feet finally opens.'):L('La dernière lampe s’éteint. Au loin, une corne de brume.','The last lamp fades. A foghorn sounds in the distance.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=phare">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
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

$('quit').onclick=()=>dialog('N° 17',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
let angles='',historyLens=[]
const names=L(['Premier éclat','La vigie','Les récifs','Le prisme','La houle','Le chenal','La falaise','Les trois mâts','Œil du cyclone','Cap Carbon'],['First light','Lookout','Reefs','Prism','Swell','Channel','Cliff','Three masts','Eye of the storm','Cape Carbon'])
const objective=()=>names[s.bag.length]||'✓'
function intro(){
 active=''
 dialog(L('Le livre du gardien','Keeper’s log'),'<p>'+L('Touche les miroirs bleus pour dévier le rayon doré vers les balises ◎. Chaque miroir pivote d’un quart de tour. Les rochers ✕ arrêtent la lumière.','Tap blue mirrors to steer the golden beam toward the ◎ beacons. Each tap turns a mirror 90°. Rocks ✕ block light.')+'</p><p>'+L('Les prismes violets laissent aussi passer un rayon tout droit. Allume toutes les balises en même temps, puis envoie le signal.','Purple prisms also let a beam pass straight through. Light every beacon at once, then send your signal.')+'</p><p>'+L('En équipe, chaque joueur teste ses réglages. Le premier signal réussi fait avancer tout le groupe.','Try your own settings. The first successful signal advances your entire team.')+'</p>'+(s.spy?btn(L('Panne','Blackout')+' ×'+s.uses,"send('dark')"):'')+btn(L('Entrer','Enter'),'box.close()','primary'))
}
$('scan').onclick=intro
function inspect(k){
 active=k
 const j=s.guide?[...angles].findIndex((v,i)=>s.guide[i]!==v):-1
 dialog(objective(),s.guide?'<p>'+(j<0?L('Envoie le signal.','Send your signal.'):L('Prochaine rotation possible · pièce ','Next possible turn · piece ')+(j+1))+'</p>':btn(L('Débloquer le guide · −60 s','Unlock guide · −60s'),"send('hint')",'primary'))
}
function draw(){
 angles=s.map.initial;historyLens=[]
 $('view').textContent=objective()
 $('bag').textContent=L('✕ Roche　◎ Balise','✕ Rock　◎ Beacon')
 scene.innerHTML='<div id="tracks"></div><div id="desk"><small>CAP CARBON　/　'+(s.bag.length+1)+' · 10</small><strong>'+objective()+'</strong><div id="msg"></div><div id="meter"></div><div id="run">'+btn('↺','resetLens()')+btn('↶','undoLens()')+'<button class="primary" id="fire" onclick="fire()">'+L('Envoyer le signal','Send signal')+'</button></div></div>'
 hud();paint()
}
function resetLens(){historyLens=[];angles=s.map.initial;paint()}
function undoLens(){if(historyLens.length){angles=historyLens.pop();paint()}}
function fire(){if(!s.dark&&s.left)send(s.stage,angles)}
function spin(i){
 if(s.dark||!s.left)return
 historyLens.push(angles);if(historyLens.length>80)historyLens.shift()
 angles=angles.slice(0,i)+(angles[i]==='1'?'0':'1')+angles.slice(i+1)
 tone(260+i*31,.12);paint()
}
function paint(){
 const a=s.map,stack=[[a.source,a.dir]],seen=new Set(),hits=new Set(),lines=[]
 while(stack.length){
 let [p,d]=stack.pop()
 if(seen.has(p*4+d))continue
 seen.add(p*4+d)
 const q=p+[1,6,-1,-6][d],x=p%6*100+50,y=Math.floor(p/6)*100+50,edge=q<0||q>=30||Math.abs(q%6-p%6)>1,len=edge?50:100
 lines.push('<path d="M'+x+' '+y+'l'+[1,0,-1,0][d]*len+' '+[0,1,0,-1][d]*len+'"/>')
 if(edge||a.rocks.includes(q)||q===a.source)continue
 if(a.targets.includes(q)){hits.add(q);continue}
 const i=a.glass.indexOf(q)
 if(i>=0){
 if(a.split.includes(q))stack.push([q,d])
 d^=angles[i]==='1'?1:3
 }
 stack.push([q,d])
 }
 $('tracks').innerHTML=Array.from({length:30},(_,p)=>{
 const i=a.glass.indexOf(p)
 if(i>=0)return '<button aria-label="'+L('Pièce ','Piece ')+(i+1)+'" class="lens '+(a.split.includes(p)?'prism':'')+'" onclick="spin('+i+')"><i style="transform:rotate('+(angles[i]==='1'?45:-45)+'deg)"></i><small>'+(i+1)+'</small></button>'
 return '<div class="cell '+(hits.has(p)?'lit':p===a.source?'lamp':a.targets.includes(p)?'goal':'')+'">'+(p===a.source?'▶▼◀▲'[a.dir]:a.rocks.includes(p)?'✕':a.targets.includes(p)?hits.has(p)?'✦':'◎':'')+'</div>'
 }).join('')+'<svg viewBox="0 0 600 500" preserveAspectRatio="none">'+lines.join('')+'</svg>'
 $('msg').textContent=a.split.length?L('Violet · réflexion + passage direct','Purple · reflection + straight beam'):L('Touche un miroir pour le pivoter','Tap a mirror to rotate it')
 $('meter').textContent='✦  '+hits.size+' / '+a.targets.length+L(' balises',' beacons')
 $('fire').disabled=hits.size!==a.targets.length
 if(!$('fire').disabled)tone(760,.3)
}
