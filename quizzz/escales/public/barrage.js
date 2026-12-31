const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.barrage||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
box.onclose=()=>{pulse++;active='';document.body.append($('toast'))}
function btn(label,js,cls=''){return '<button class="'+cls+'" onclick="'+js+'">'+label+'</button>'}
const action=(label,k,v='')=>btn(label,"send('"+k+"','"+v+"')",'primary')
const recovery=gameRecovery('barrage'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 13 &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 1978</small>
 <h1>${L('Le Barrage','The Dam')}</h1>
 <p>${L('Une crue coupe la vallée du monde. L’eau monte dans la centrale. Rétablis le courant et ouvre la porte avant que le dernier tunnel ne disparaisse.','A flood cuts the valley off. Water is rising inside the plant. Restore power and open the hatch before the last tunnel goes under.')}</p>
 <small>${L('Difficile · 25 à 35 min · Sans sursaut','Hard · 25–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 13" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('La vallée rallume ses lumières.','The valley lights up again.'):L('🔒 Dernière page','🔒 Final page')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/barrage',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 13 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Le Barrage.','Share this code in The Dam.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/barrage',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 if(prev?.bag&&JSON.stringify(prev.levels)!==JSON.stringify(s.levels)){
 water();if(active==='pump')pump();else if(active===s.stage&&((prev.levels[prev.zone]>prev.limit)!==blocked()))inspect(active)
 }
 if(s.spill)toast(L('Débordement · −10 s','Overflow · −10s'))
 if(s.wrong){seq="";if(active)inspect(active);tone(88,.6);toast(L('Ça bloque. Réessaie.','Still locked. Try again.'))}
 if(s.dark>0||!s.left){box.close();$('veil').hidden=false;$('veil').textContent=s.left?L('Panne générale…','Blackout…'):L('Temps écoulé · Autre équipe en jeu','Time up · Other team playing')}
 else if(!$('veil').className)$('veil').hidden=true
 if(prev?.bag&&s.bag.length>prev.bag.length){
 if(active&&has(active)){box.close();active=''}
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
 localStorage.barrage=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 13 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Vallée sauvée','Valley saved')):L('Sous les eaux','Under water')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('La porte cède. Au loin, les fenêtres du village se rallument une à une. La sirène se tait enfin.','The hatch opens. Across the valley, village windows light up one by one. The siren finally falls silent.'):L('La dernière lampe s’éteint. Il ne reste que le bruit de l’eau.','The last lamp goes out. Only the sound of the water remains.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=barrage">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/10').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 $('scan').textContent=L('Pompe','Pump')
 $('bag').textContent='≈ '+s.levels[wall]+'%　'+s.seals.map((v,j)=>icons[j]+v).join(' ')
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

$('quit').onclick=()=>dialog('N° 13',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
let pulse=0,seq='',mask=0,dial=0,jugs=[0,0],source=0
const steps=['gauges','fuses','rotor','wheel','case','map','vice','sluice','signal','win'],icons='◆●▲■',abc='ABCDE'
const views=L(['Commande','Turbines','Atelier','Tunnel'],['Control','Turbines','Workshop','Tunnel'])
const names=L(['Manomètres','Fusibles','Turbine','Vanne','Caisse','Plan','Étau','Écluse','Terminal','Porte blindée'],['Gauges','Fuses','Turbine','Valve','Toolbox','Blueprint','Vise','Sluice','Terminal','Hatch'])
const zones=[[0,6,54,34,28],[0,84,10,15,57],[1,4,25,34,59],[1,76,26,21,48],[2,73,56,24,39],[2,48,6,46,47],[2,5,51,31,42],[3,6,29,21,51],[3,75,25,21,45],[3,32,18,36,60]]
const range=n=>Array.from({length:n},(_,i)=>i),idx=()=>steps.indexOf(s.stage),objective=()=>views[s.zone]+' › '+names[idx()],blocked=()=>s.levels[s.zone]>s.limit
const row=t=>'<div class="row">'+t+'</div>',out=t=>'<output>'+t+'</output>',grid=(a,n)=>'<div class="marks" style="--n:'+n+'">'+a.join('')+'</div>'
function intro(){active='';dialog(L('Alerte crue','Flood warning'),'<p>'+L('L’eau gagne 1 point toutes les 12 secondes dans les quatre secteurs. Appuie sur Pompe pour la transférer. Un débordement coûte 10 secondes. Récupère les quatre plaques gravées.','Water rises one point every 12 seconds across all four sectors. Use Pump to transfer it. Overflow costs 10 seconds. Collect four engraved plates.')+'</p>'+out(s.spy?L('Saboteur · retarde les secours','Saboteur · delay the rescue'):modes[s.mode])+(s.spy?row(btn(L('Panne','Blackout')+' ×'+s.uses,"send('dark')")):'')+row(btn(L('Commencer','Begin'),'box.close()','primary')))}
function water(){
 if(!$('flood')||s.winner!==undefined)return
 $('flood').style.height=s.levels[wall]+'%'
 $('waterBar').innerHTML=btn('➜ '+objective(),'go()')+btn('≈ '+s.levels[s.zone]+'% / '+s.limit+'%','pump(s.zone)',blocked()?'danger':'')
}
function draw(){
 if(s.winner!==undefined)return
 const pos=(wall%2?'100%':'0%')+' '+(wall>1?'100%':'0%')
 scene.style.backgroundPosition=pos;$('stage').style.setProperty('--pos',pos)
 scene.innerHTML=zones.map(([w,x,y,a,b],i)=>w===wall?'<button class="hot '+(i===idx()?'target':has(steps[i])?'done':'')+'" aria-label="'+names[i]+'" style="left:'+x+'%;top:'+y+'%;width:'+a+'%;height:'+b+'%" onclick="inspect(steps['+i+'])"></button>':'').join('')+'<div id="flood"><div class="reflection" style="background-position:'+pos+'"></div></div>'
 $('view').textContent=views[wall];water();hud()
}
function turn(d){wall=(wall+d+4)%4;draw();recovery.remember();tone(125)}
function go(){wall=s.zone;draw();recovery.remember();inspect(s.stage)}
$('prev').onclick=()=>turn(-1);$('next').onclick=()=>turn(1);$('scan').onclick=()=>pump(wall)
function pump(n=source){
 source=n;active='pump'
 let b='<p>'+objective()+' · '+L('maximum','max')+' '+s.limit+'%<br>'+L('1. Choisis la pièce à vider.','1. Select the room to drain.')+'</p><div class="tanks">'+s.levels.map((v,i)=>btn('<i style="height:'+v+'%"></i><span>'+views[i]+'<br>'+v+'%</span>','pump('+i+')',i===source?'selected':'')).join('')+'</div>'
 b+=s.spy?'<p>'+L('Seuls les techniciens peuvent pomper.','Only technicians can pump.')+'</p>':'<p>'+L('2. Envoie jusqu’à 25 points vers…','2. Transfer up to 25 points to…')+'</p>'+row(s.levels.map((v,i)=>i===source?'':btn(views[i]+'<br>'+(v+Math.min(25,s.levels[source])>88?'⚠ −10 s':'→ '+(v+Math.min(25,s.levels[source]))+'%'),"send('pump','"+source+i+"')")).join(''))
 b+=row(btn('➜ '+objective(),'go()',blocked()?'':'primary'))
 dialog(L('Pompe de secours','Backup pump'),b)
}
function choose(n){
 const i=idx()
 if(i===1)mask^=1<<n
 else if(i===2)dial=(dial+n+12)%12
 else if(i===4)seq=seq.includes(String(n))?seq.replace(String(n),''):[...seq+String(n)].sort().join('').slice(0,4)
 else if(i===7)dial=Math.min(10,Math.max(0,dial+n))
 else if(seq.length<(i===6?5:4))seq+=n
 tone(240+30*n);inspect(active)
}
function pour(n,op){
 const max=[8,5],m=1-n
 if(op===0)jugs[n]=max[n]
 if(op===1)jugs[n]=0
 if(op===2){let q=Math.min(jugs[n],max[m]-jugs[m]);jugs[n]-=q;jugs[m]+=q}
 inspect(active)
}
function flash(){
 const nodes=box.querySelectorAll('.marks button')
 s.tiles.forEach(n=>nodes[n].classList.add('glow'))
 setTimeout(()=>nodes.forEach(n=>n.classList.remove('glow')),1800)
}
function signal(){
 const t=++pulse
 s.word.forEach((n,i)=>setTimeout(()=>{if(t!==pulse||!$('radio'))return
 $('radio').textContent=icons[n];tone(330+90*n,.28);setTimeout(()=>{if(t===pulse&&$('radio'))$('radio').textContent='·'},570)
 },800*i))
}
const tips=L(['Associe chaque symbole à sa valeur, puis suis la ligne du bas.','En partant de la gauche, corrige chaque lampe éteinte ou allumée à tort.','Ajoute des crans jusqu’à ce que la flèche soit à midi.','Remplis le petit réservoir et verse-le dans le grand. Vide le grand quand il est plein, puis recommence avec le reste.','Les quatre cases allumées doivent toutes rester sélectionnées.','Ne prends pas la case de départ. Note chaque chiffre après le déplacement.','Commence par le plus petit calibre.','La somme vaut 10. La valeur de gauche est la moitié de 10 plus la différence signée divisée par deux.','Commence par le dernier symbole affiché.','Les quatre plaques apparaissent à côté de leurs symboles. Lis-les dans l’ordre demandé.'],['Match symbols with values, then read the bottom line.','Correct the lights from left to right.','Advance until the pointer reaches twelve.','Fill the smaller tank and pour into the larger one. Empty the larger one when full and repeat with the remainder.','Keep all four lit squares selected.','Skip the starting square. Record one digit after each move.','Start with the smallest size.','The sum is ten. Left equals five plus half the signed difference.','Start with the last symbol shown.','Read the engraved numbers in the requested symbol order.'])
function inspect(k){
 if(!s.left||s.dark>0||s.winner!==undefined)return
 let i=steps.indexOf(k),same=active===k,top=same?box.scrollTop:0
 if(i!==idx()||wall!==s.zone){active='';return dialog(names[i],row(btn('➜ '+objective(),'go()','primary')))}
 if(blocked()){active=k;return dialog(names[i],out('≈ '+s.levels[wall]+'% > '+s.limit+'%')+'<p>'+L('Sous l’eau. Abaisse le niveau pour accéder à cet objet.','Submerged. Drain this room to reach the object.')+'</p>'+row(btn(L('Pomper','Drain'),'pump(wall)','primary')))}
 if(!same){mask=0;seq='';dial=0;jugs=[0,0];pulse++}
 active=k
 let p='',b='',val=seq,ready=seq.length===(i===6?5:4)
 const list=(a,n)=>grid(a.map((v,j)=>btn(v,'choose('+j+')',i===4&&seq.includes(j)?'primary':'')),n)
 const pad=()=>list(range(10),5)
 if(i===0){p=L('Lis les pressions dans l’ordre gravé sous les cadrans.','Read the gauges in the order engraved below them.');b=out(s.nums.map((n,j)=>icons[j]+n).join(' '))+out(s.order.map(n=>icons[n]).join(' '))+pad()}
 if(i===1){
 p=L('Reproduis le motif du haut. Un fusible inverse sa lampe et celle immédiatement à droite.','Match the top pattern. A fuse flips its light and the next one to the right.')
 b=out(range(4).map(n=>s.bits>>n&1?'●':'○').join(' '))+list(range(4).map(n=>(mask^(mask<<1))>>n&1?'●':'○'),4);val=mask;ready=true}
 if(i===2){
 p=L('Ramène l’aiguille à midi. Les deux leviers avancent de 3 et 5 crans sur 12.','Return the pointer to noon. Levers advance by 3 or 5 of 12 notches.')
 b='<div class="wheel"><i style="transform:rotate('+30*(s.offset+dial)+'deg)"></i></div>'+row(btn('+3','choose(3)')+btn('+5','choose(5)'));val=dial;ready=true}
 if(i===3){
 p=L('Isole exactement '+s.aim+' L dans le réservoir A. Un transfert s’arrête quand la source est vide ou la destination pleine.','Isolate exactly '+s.aim+' L in tank A. Transfer until empty or full.')
 b=jugs.map((v,n)=>out(abc[n]+' · '+v+' / '+[8,5][n]+' L')+row([L('Remplir','Fill'),L('Vider','Empty'),'→ '+abc[1-n]].map((v,j)=>btn(v,'pour('+n+','+j+')')).join(''))).join('');val=jugs[0];ready=true}
 if(i===4){p=L('Repère les quatre contacts sous la lampe puis marque-les de mémoire.','Find four contacts under the light, then mark them from memory.');b=row(btn(L('Éclairer','Illuminate'),'flash()'))+list(range(9).map(n=>'◌'),3)}
 if(i===5){p=L('Pars du coin supérieur gauche. Entre les chiffres traversés après chaque flèche.','Start at the top left. Enter one digit after each arrow.');b=out(s.route.split('').map(x=>x==='R'?'→':'↓').join(' '))+grid(s.grid.map(n=>'<b>'+n+'</b>'),3)+pad()}
 if(i===6){p=L('Serre les cinq boulons par diamètre croissant.','Tighten all five bolts by increasing diameter.');b=list(s.sizes.map((n,j)=>abc[j]+' · '+n),3)}
 if(i===7){p=L('Répartis les dix unités. Respecte la différence signée gauche − droite.','Distribute ten units. Match the signed difference left − right.')+'　A − B = '+(2*s.ratio-10);b=out('A '+dial+'　 B '+(10-dial))+row(btn('←','choose(1)')+btn('→','choose(-1)'));val=dial;ready=true}
 if(i===8){p=L('Le terminal reçoit une transmission inversée. Rejoue les quatre symboles à rebours.','The terminal receives a reversed transmission. Enter the four symbols backwards.');b='<output id="radio">·</output>'+row(btn('▶ '+L('Signal','Play'),'signal()'))+list([...icons],4)}
 if(i===9){p=L('Les quatre plaques de la centrale forment le code du sas. Suis la gravure.','Use the four plates from the plant. Follow the engraving.');b=out(s.seals.map((v,j)=>icons[j]+v).join(' '))+out(s.final.map(n=>icons[n]).join(' '))+pad()}
 if(typeof val==='string')b+=out([...seq].map(n=>i===8?icons[n]:i===6?abc[n]:i===4?+n+1:n).join('').padEnd(i===6?5:4,'·'))
 b+=row(btn('↺',"active='';inspect('"+k+"')")+(ready?btn(L('Valider','Confirm'),"send('"+k+"','"+val+"')",'primary'):''))
 if(!s.spy)b+=s.hints.includes(k)?'<p class="tip">'+tips[i]+'</p>':btn(L('Indice −60 s','Hint −60s'),"send('hint')",'tip')
 dialog(names[i],'<p>'+p+'</p>'+b);box.scrollTop=top
}
