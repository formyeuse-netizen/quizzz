const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.rail||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
const recovery=gameRecovery('rail'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 15 &nbsp; / &nbsp; CONSTANTINE • 1936</small>
 <h1>${L('Le Dernier Aiguillage','The Last Switch')}</h1>
 <p>${L('Le pont est condamné. Le train de nuit transporte 86 voyageurs et la cabine est verrouillée. Trace dix déviations pour libérer la sortie avant minuit.','The bridge is closed. The night train carries 86 passengers and the signal box is locked. Plot ten detours to unlock the exit before midnight.')}</p>
 <small>${L('Difficile · 15 à 35 min · Sans sursaut','Hard · 15–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 15" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('86 voyageurs sont rentrés chez eux.','86 passengers made it home.'):L('🔒 Dernière page','🔒 Final page')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/rail',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 15 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Le Dernier Aiguillage.','Share this code in The Last Switch.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/rail',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 localStorage.rail=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 15 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Terminus à l’aube','Arrival at dawn')):L('Ligne fermée','Line closed')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('Le train s’arrête. La serrure saute. Sur le quai, 86 lanternes se lèvent pour te saluer. Une dernière enveloppe t’attend. Elle contient ton billet pour le retour.','The train stops. The lock springs open. On the platform, 86 lanterns rise in salute. One last envelope holds your ticket home.'):L('Le frein d’urgence a immobilisé le train. La cabine reste verrouillée.','The emergency brake stopped the train. The cabin stays locked.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=rail">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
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

$('quit').onclick=()=>dialog('N° 15',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
let seq='',running=false,version=0
const glyph=d=>({U:'↑',D:'↓',L:'←',R:'→',W:'Ⅱ'})[d],symbols=v=>[...v].map(glyph).join(' ')
const names=L(['Dépôt','Quai postal','Bifurcation','Les Arcades','Sémaphore','Tunnel nord','Les Remparts','Double feu','Le Viaduc','Gare centrale'],['Depot','Mail platform','Fork','The Arches','Semaphore','North tunnel','Ramparts','Twin signals','Viaduct','Central station'])
const objective=()=>names[s.bag.length]||'✓'
function intro(){
 active=''
 dialog(L('Le train de minuit','Midnight express'),'<p>'+L('Programme le train doré avec les flèches. Chaque ordre avance d’une case sur les rails. Visite les quais numérotés dans l’ordre puis termine au drapeau ⚑. Un essai raté ne coûte que le temps passé.','Program the gold train with arrows. Each command moves one space on the rails. Visit numbered platforms in order and finish at ⚑. Failed trials only cost time spent.')+'</p><p>'+L('Une flèche bleue impose la sortie de la case. Les feux montrent la couleur pour le prochain ordre et changent à chaque pas. Entre uniquement au vert. Ⅱ attend un tour.','Blue arrows force the exit direction. Signals show the color for the next command and alternate every step. Enter only on green. Ⅱ waits one turn.')+'</p><p>'+L('En équipe, chacun teste son trajet. Le premier succès fait avancer tout le groupe.','Each teammate can try a route. The first success advances the group.')+'</p>'+(s.spy?btn(L('Saboteur · Panne','Saboteur · Blackout')+' ×'+s.uses,"send('dark')"):'')+btn(L('Aux commandes','Take control'),'box.close()','primary'))
}
$('scan').onclick=intro
function inspect(k){
 active=k
 dialog(objective(),s.prefix?'<p>'+L('Début d’un trajet possible','Start of one possible route')+'</p><h2>'+symbols(s.prefix)+'</h2>':btn(L('Révéler les premiers ordres · −60 s','Reveal first commands · −60s'),"send('hint')",'primary'))
}
function draw(){
 version++;running=false;seq=''
 $('view').textContent=objective()
 $('bag').textContent=L('Quais','Platforms')+' 1 → '+(s.map.stops.length-1)+' → ⚑'
 scene.innerHTML='<div id="tracks"></div><div id="desk"><small>EXPRESS 86　/　'+(s.bag.length+1)+' · 10</small><strong>'+objective()+'</strong><div id="msg"></div><div id="tape"></div><div id="keys">'+[...'LURDW'].map(d=>btn(glyph(d),"addDir(\'"+d+"\')")).join('')+'</div><div id="run">'+btn('↺',"edit(true)")+btn('⌫','edit(false)')+btn(L('▶ Départ','▶ Run'),'launch()','primary')+'</div></div>'
 hud();paint()
}
function edit(clear){if(!running){seq=clear?'':seq.slice(0,-1);paint()}}
function addDir(d){if(!running&&seq.length<s.map.limit){seq+=d;tone(300);paint()}}
function paint(p=s.map.start,t=0,j=0,msg=''){
 const a=s.map
 $('tracks').innerHTML=Array.from({length:30},(_,q)=>{
 if(!a.track.includes(q))return '<div></div>'
 const n=a.stops.indexOf(q),g=a.gates[q],good=g===(t+1)%2
 let mark=n<0?'':n<j?'✓':n===a.stops.length-1?'⚑':n+1
 return '<div class="node '+(q%6<5&&a.track.includes(q+1)?'east ':'')+(a.track.includes(q+6)?'south ':'')+'"><b class="'+(q===p?'engine':n===j?'nextStop':'')+'">'+(q===p?'▣':mark||'·')+'</b>'+(g!=null?'<i class="'+(good?'green':'red')+'">'+(good?'✓':'×')+'</i>':a.arrows[q]?'<i>'+glyph(a.arrows[q])+'</i>':'')+'</div>'
 }).join('')
 $('msg').textContent=msg||(Object.keys(a.gates).length?L('Feux alternés · Ⅱ attend','Alternating lights · Ⅱ waits'):Object.keys(a.arrows).length?L('Bleu = sortie imposée','Blue = forced exit'):L('Suis les numéros puis ⚑','Follow numbers then ⚑'))
 $('tape').innerHTML='<small>'+seq.length+'/'+a.limit+'</small> '+[...seq].map((d,i)=>'<span class="'+(i<t?'used':'')+'">'+glyph(d)+'</span>').join('')
}
async function launch(){
 if(!seq||running)return
 const a=s.map,id=version,k=s.stage
 let p=a.start,j=0,t=0
 running=true
 function fail(msg){running=false;paint(p,t,j,msg);tone(85,.35)}
 for(const d of seq){
 await new Promise(resolve=>setTimeout(resolve,330))
 if(id!==version||s.winner!==undefined)return
 if(s.dark||!s.left)return fail(L('Interrompu','Interrupted'))
 if(d!=='W'&&a.arrows[p]&&a.arrows[p]!==d)return fail(L('Suis la flèche bleue','Follow blue arrow'))
 let q=p+({U:-6,D:6,R:1,L:-1,W:0})[d]
 if(!a.track.includes(q)||Math.abs(q%6-p%6)>1)return fail(L('Hors voie','Off track'))
 if(d!=='W'&&a.gates[q]!=null&&a.gates[q]!==((t+1)%2))return fail(L('Feu rouge · utilise Ⅱ','Red signal · use Ⅱ'))
 p=q;t++
 if(p===a.stops[j])j++
 paint(p,t,j);tone(150+j*100,.12)
 if(j===a.stops.length){
 if(t<seq.length)return fail(L('Retire les ordres en trop','Remove extra commands'))
 await send(k,seq);if(id===version)running=false
 return
 }
 }
 fail(L('Prochain arrêt · ','Next stop · ')+(j===a.stops.length-1?'⚑':j+1))
}
