const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.abyss||'{"played":0,"wins":0,"stars":0,"best":{}}')
function sound(){
 if(!window.AudioContext)return
 if(!audio){
 audio=new AudioContext();gain=audio.createGain();gain.connect(audio.destination);gain.gain.value=.32
 const b=audio.createBuffer(1,audio.sampleRate*4,audio.sampleRate),d=b.getChannelData(0)
 for(let i=0;i<d.length;i++)d[i]=(Math.random()-.5)*.09
 const rain=audio.createBufferSource(), filter=audio.createBiquadFilter()
 rain.buffer=b;rain.loop=true;filter.frequency.value=700;const surf=audio.createOscillator(),depth=audio.createGain();surf.frequency.value=.14;depth.gain.value=420;surf.connect(depth).connect(filter.frequency);surf.start();rain.connect(filter).connect(gain);rain.start()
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
const recovery=gameRecovery('abyss'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>S-09 &nbsp; / &nbsp; ${L('MÉDITERRANÉE','MEDITERRANEAN')} • 1986</small>
 <h1>${L('Abysses','Abyss')}</h1>
 <p>${L('Le S-09 a coulé au large d’Alger. À 900 mètres sous la surface, un autre sous-marin répond encore à vos appels.','S-09 sank off Algiers. At 900 metres below the surface, another submarine still answers your calls.')}</p>
 <small>${L('Difficile · 25 à 35 min · Sans sursaut','Hard · 25–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · S-09" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Dernière transmission · Le S-08 qui nous guidait a disparu en 1962.','Last transmission · S-08, the vessel that guided us, vanished in 1962.'):L('🔒 Transmission finale','🔒 Final transmission')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/abyss',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>S-09 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Abysses.','Share this code in Abyss.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/abyss',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 if(!prev?.bag){home.hidden=true;$('game').hidden=false;draw();if(op!=='resume')intro();tone(820,.65);tone(870,.7,.8)}
 if(s.wrong){tone(88,.6);toast(L('Ça bloque. Réessaie.','Still locked. Try again.'))}
 if(s.dark>0||!s.left){box.close();$('veil').hidden=false;$('veil').textContent=s.left?L('Panne générale…','Blackout…'):L('Temps écoulé · Autre équipe en jeu','Time up · Other team playing')}
 else if(!$('veil').className)$('veil').hidden=true
 if(prev?.bag&&s.bag.length>prev.bag.length){
 if(active&&(has(active)||active==='log'))box.close()
 else if(op!=='poll')box.close()
 tone(560,.25);tone(880,.32,.13)
 draw();toast(L('Progression enregistrée · ','Progress saved · ')+label[s.bag.find(k=>!prev.bag.includes(k))])
 }
 if(op==='hint')showHint()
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
 localStorage.abyss=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>S-09 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Retour en surface','Back on the surface')):L('Signal perdu','Signal lost')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('La coque fend les vagues. Une dernière transmission attend dans ton carnet.','The hull breaks the surface. One last transmission awaits in your log.'):L('Le S-09 ne répond plus.','S-09 has gone silent.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=abyss">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
const views=L(['Passerelle','Machines','Transmissions','Sas'],['Bridge','Engine room','Signals','Airlock'])
const zones=[
 [[8,66,25,25,'log'],[37,60,29,30,'route'],[28,12,45,40,'glass']],
 [[10,22,19,60,'valve'],[76,26,17,43,'power']],
 [[8,19,31,45,'sonar'],[65,45,28,34,'radio'],[40,62,21,18,'echo']],
 [[9,25,26,56,'tank'],[53,18,39,62,'win']]]
const steps=['power','valve','sonar','radio','route','tank','echo','win']
const titles=Object.fromEntries([...steps,'log','glass'].map((k,i)=>[k,L(['Disjoncteurs','Vannes couplées','Sonar','Radio','Pilote automatique','Ballasts','Hydrophone','Sas de secours','Journal de plongée','Hublot'][i],['Breakers','Linked valves','Sonar','Radio','Autopilot','Ballast','Hydrophone','Escape hatch','Dive log','Porthole'][i])]))
const label=titles
const hints={
 power:L('Prends la plus grande puissance qui tient dans le total, puis recommence avec le reste.','Take the largest power that fits, then repeat with the remainder.'),
 valve:L('Essaie chaque position de A. Ajuste B pour la deuxième jauge, puis C pour la troisième. Vérifie la première.','Try each A setting. Set B for gauge two and C for gauge three. Check gauge one.'),
 sonar:L('Compte les cases depuis A, puis depuis B. Chaque déplacement horizontal ou vertical vaut 1.','Count squares from A, then B. Each horizontal or vertical move costs 1.'),
 radio:L('De 1 à 5, compte les points au début. De 6 à 9, ajoute 5 au nombre de traits au début.','For 1–5 count leading dots. For 6–9 add 5 to the leading dashes.'),
 route:L('Pars mentalement du drapeau et remonte vers le départ pour éviter les impasses.','Trace a path backwards from the flag to avoid dead ends.'),
 tank:L('Pour 4 L, remplis A puis verse dans B. Pour 1 L, utilise deux remplissages de B et récupère le surplus.','For 4 L fill A then pour into B. For 1 L fill B twice and recover the overflow.'),
 echo:L('Note les six numéros. Tape le dernier en premier.','Write the six numbers down. Tap the last one first.'),
 win:L('Classe les profondeurs de la plus grande à la plus petite. Garde le chiffre de chaque ligne.','Order the depths from largest to smallest. Keep the digit from each line.')}
const roomFor=k=>zones.findIndex(a=>a.some(z=>z[4]===k))
const objective=()=>views[roomFor(s.stage)]+' → '+titles[s.stage]
function intro(){
 dialog(s.spy?L('Tu es le saboteur','You are the saboteur'):'S-09 · −900 m',
 '<p>'+L('Rétablis le courant, décode le SOS et regagne la surface. Utilise ‹ › pour explorer et ◎ pour repérer les objets. Le journal conserve les relevés de toute l’équipe.','Restore power, decode the SOS and surface. Use ‹ › to explore and ◎ to find objects. The log keeps your team’s readings.')+'</p>'+strip(objective())+
 '<p>'+(s.spy?L('Empêche la remontée. Deux coupures de 10 s, espacées de 90 s.','Stop the ascent. Two 10s blackouts, 90s apart.'):s.mode==='spy'?L('Un saboteur est à bord.','A saboteur is aboard.'):s.mode==='race'?L('Première équipe en surface gagnante.','First team up wins.'):'')+'</p>'+
 (s.spy&&s.uses&&!s.cool?action(L('Coupure','Blackout')+' ×'+s.uses,'dark'):s.spy&&s.uses?Math.ceil(s.cool)+' s ':'')+btn(L('Explorer','Explore'),'sound();box.close()','primary'))
}

function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/8').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 const chips=steps.filter(has).map(k=>btn(label[k],"inspect('log')")).join('')
 if($('bag').dataset.items!==chips){$('bag').innerHTML=chips;$('bag').dataset.items=chips}
}
function showHint(){
 if(!s.left||s.dark>0||s.winner!==undefined)return
 dialog(L('Indice','Hint'),s.hints.includes(s.stage)?'<p>'+hints[s.stage]+'</p>':action(L('Révéler · −60 s pour l’équipe','Reveal · −60s for the team'),'hint'))
}
$('hint').onclick=showHint
setInterval(()=>{
 if(!s?.bag||s.winner!==undefined)return
 const t=Math.max(0,Math.ceil((until-Date.now())/1000))
 $('time').textContent=clock(t)
 if(lastBeat===t)return
 lastBeat=t
 if(t<60){tone(65,.34,0,.55);tone(57,.3,.24,.38)}
},200)


function draw(){
 $('navSub').innerHTML='<small>'+L('PONT','DECK')+' / 04</small>'+views.map((v,i)=>btn('0'+(i+1)+'　'+v,'turn('+(i-wall+4)%4+')',i===wall?'on':'')).join('')
 $('objective').innerHTML=views[roomFor(s.stage)]+'<strong>'+titles[s.stage]+'</strong>' 
 scene.style.backgroundPosition=(wall%2*100)+'% '+(wall>1?100:0)+'%'
 scene.innerHTML=zones[wall].map(([x,y,w,h,k])=>'<button aria-label="'+titles[k]+'" class="hot" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%" onclick="inspect(\''+k+'\')"></button>').join('')
 $('view').textContent=(wall+1)+'/4 · '+views[wall]
}
$('prev').onclick=()=>turn(3);$('next').onclick=()=>turn(1)
function turn(i){wall=(wall+i)%4;recovery.remember();draw();tone(92,.24)}
$('scan').onclick=()=>{scene.classList.add('lit');setTimeout(()=>scene.classList.remove('lit'),2600)}
$('quit').onclick=()=>dialog('S-09',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
function pad(k,n){
 return `<form class="row" onsubmit="event.preventDefault();send('${k}',this.elements.pass.value)"><input name="pass" maxlength="${n}" required autocomplete="off" placeholder="${'•'.repeat(n)}" inputmode="numeric" pattern="[0-9]{${n}}"><button class="primary">OK</button></form>`
}
const strip=t=>'<output>'+t+'</output>'
let switches=[0,0,0,0,0],wheels=[0,0,0],path='',water=[0,0],pours='',notes='',pulse=0
const row=x=>'<div class="row">'+x+'</div>'
const test=(k,v)=>action(L('Valider','Confirm'),k,v)
const resetBtn=btn('↺','resetPanel()')
function resetPanel(){pulse++;path='';water=[0,0];pours='';notes='';wheels.fill(0);switches.fill(0);inspect(active)}
function moveTank(c){
 if(pours.length>=24)return toast(L('Repars de zéro avec ↺','Reset with ↺'))
 let [a,b]=water,n
 if(c==='A')a=5
 if(c==='B')b=3
 if(c==='a')a=0
 if(c==='b')b=0
 if(c==='X'){n=Math.min(a,3-b);a-=n;b+=n}
 if(c==='Y'){n=Math.min(b,5-a);a+=n;b-=n}
 if(a!==water[0]||b!==water[1])pours+=c
 water=[a,b];inspect('tank')
}
function walk(c){
 const x=path.split('R').length-1,y=path.length-x
 if(c==='R'&&x===4||c==='D'&&y===4)return
 if(s.mines.includes(y*5+x+(c==='R'?1:5)))return toast(L('Mine détectée','Mine detected'))
 path+=c;inspect('route')
}
function replay(){
 const id=++pulse;notes='';inspect('echo')
 s.echo.forEach((n,i)=>setTimeout(()=>{
 if(pulse!==id||!box.open||active!=='echo')return
 const b=$('key'+n);if(!b)return
 b.classList.add('on');tone(180+90*Number(n),.38)
 setTimeout(()=>b.classList.remove('on'),320)
 },350+i*620))
}
function note(n){pulse++;notes=(notes+n).slice(0,6);tone(180+n*90,.25);inspect('echo')}
function logBook(){
 return s.scraps.map(([m,d])=>strip('−'+m+'00 m　·　'+d)).join('')||L('Aucun relevé.','No readings.')
}
function inspect(k){
 active=k
 let p='',b=''
 if(k==='log'){p=objective();b=logBook()}
 else if(k==='glass'){p=L('Sur la vitre, un message gravé. « À la remontée, lis les relevés dans l’ordre où tu croises les profondeurs. »','Scratched into the glass. “On ascent, read the log in the order you pass each depth.”')}
 else if(has(k)){p=L('Système en ligne.','System online.');b=strip(objective())+logBook()}
 else if(k!==s.stage){p=L('En attente. Prochaine intervention','Stand by. Next task');b=strip(objective())}
 else if(k==='power'){
 const watts=[16,8,4,2,1]
 p=L('Active les circuits pour atteindre exactement la puissance demandée.','Switch on circuits to match the exact load.')
 b=strip(watts.reduce((t,n,i)=>t+n*switches[i],0)+' / '+s.target+' kW')+row(watts.map((n,i)=>btn((switches[i]?'● ':'○ ')+n,'switches['+i+']^=1;inspect(active)',switches[i]?'on':'')).join(''))+test(k,switches.join(''))
 }else if(k==='valve'){
 p=L('Chaque roue avance sa jauge et la suivante de 1. C agit sur C et A. Après 4, retour à 0. Atteins les trois cibles.','Each wheel advances its own gauge and the next by 1. C turns C and A. After 4 comes 0. Match all targets.')
 b=row(wheels.map((n,i)=>btn('↻ '+'ABC'[i]+'<br>'+((n+wheels[(i+2)%3])%5)+' / '+s.valves[i],'wheels['+i+']=(wheels['+i+']+1)%5;inspect(active)')).join(''))+row(resetBtn+test(k,wheels.join('')))
 }else if(k==='sonar'){
 tone(760,.85)
 p=L('Touche la balise invisible. Distances minimales depuis les trois bouées, sans diagonale.','Locate the hidden beacon. Shortest distances from the three buoys, no diagonals.')
 b=strip(s.distances.map((n,i)=>'ABC'[i]+' · '+n).join('　'))+'<div class="radar">'+Array.from({length:49},(_,i)=>btn(({0:'A',6:'B',42:'C'})[i]||'·',"send('sonar','"+i+"')")).join('')+'</div>'
 }else if(k==='radio'){
 p=L('Décode les quatre groupes du SOS avec le manuel Morse.','Read the four SOS groups using the Morse manual.')
 b=strip(s.morse.join(' '))+pad(k,4)+'<details><summary>'+L('Manuel','Manual')+'</summary>'+['-----','.----','..---','...--','....-','.....','-....','--...','---..','----.'].map((m,i)=>'<code>'+i+' '+m+'</code>').join(' ')+'</details>'
 }else if(k==='route'){
 p=L('Pilote le drone jusqu’au drapeau. Évite les mines ×. Le courant interdit de reculer.','Guide the drone to the flag. Avoid mines ×. The current prevents backtracking.')
 let pos=0;const track=[0];for(let c of path){pos+=c==='R'?1:5;track.push(pos)}
 b='<div class="sea">'+Array.from({length:25},(_,i)=>'<b>'+(pos===i?'◉':s.mines.includes(i)?'×':i===24?'⚑':track.includes(i)?'•':'')+'</b>').join('')+'</div>'+row(resetBtn+btn('→',"walk('R')")+btn('↓',"walk('D')")+(pos===24?test(k,path):''))
 }else if(k==='tank'){
 p=L('Obtiens dans A exactement ','Leave in A exactly ')+s.volume+L(' L. Verse jusqu’à vider la source ou remplir la destination.',' L. Transfers stop when empty or full.')
 b=row(water.map((n,i)=>'<div class="tank" style="--level:'+n/(i?3:5)*100+'%">'+'AB'[i]+' · '+n+'/'+(i?3:5)+' L</div>').join(''))+
 row(['A','B'].map(t=>btn('+ '+t,"moveTank('"+t+"')")+btn('− '+t,"moveTank('"+t.toLowerCase()+"')")).join(''))+row(btn('A → B',"moveTank('X')")+btn('B → A',"moveTank('Y')")+resetBtn+test(k,pours))
 }else if(k==='echo'){
 p=L('Le S-08 demande un écho inversé. Lance le signal, puis reproduis les six touches à l’envers.','S-08 requests a reversed echo. Play the signal then repeat all six keys backwards.')
 b=btn(L('▶ Signal','▶ Play'),'replay()')+row([1,2,3,4].map(n=>'<button id="key'+n+'" onclick="note('+n+')">'+n+'</button>').join(''))+strip(notes.padEnd(6,'·'))+row(resetBtn+test(k,notes))
 }else if(k==='win'){
 p=L('Entre les quatre chiffres des relevés dans l’ordre de la remontée. Un message sur le hublot peut t’aider.','Enter four log digits in ascent order. Check the porthole for a clue.')
 b=logBook()+pad(k,4)
 }
 dialog(titles[k],'<p>'+p+'</p>'+b)
}

