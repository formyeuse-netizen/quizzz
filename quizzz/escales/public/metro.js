const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.metro||'{"played":0,"wins":0,"stars":0,"best":{}}')
function sound(){
 if(!window.AudioContext)return
 if(!audio){
 audio=new AudioContext();gain=audio.createGain();gain.connect(audio.destination);gain.gain.value=.32
 const b=audio.createBuffer(1,audio.sampleRate*4,audio.sampleRate),d=b.getChannelData(0)
 for(let i=0;i<d.length;i++)d[i]=(Math.random()-.5)*.09
 const rain=audio.createBufferSource(), filter=audio.createBiquadFilter()
 rain.buffer=b;rain.loop=true;filter.frequency.value=380;const surf=audio.createOscillator(),depth=audio.createGain();surf.frequency.value=1.8;depth.gain.value=420;surf.connect(depth).connect(filter.frequency);surf.start();rain.connect(filter).connect(gain);rain.start()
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
const recovery=gameRecovery('metro'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>M-00 &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 00:17</small>
 <h1>${L('Le Dernier Métro','The Last Metro')}</h1>
 <p>${L('Alger, 00 h 17. Pour la troisième fois, la rame passe devant le même quai. Le conducteur a disparu. Sur la vitre, ton reflet reste immobile.','Algiers, 00:17. The same platform passes for the third time. The driver is missing. Your reflection in the window stands still.')}</p>
 <small>${L('Difficile · 25 à 35 min · Sans sursaut','Hard · 25–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · M-00" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Sur le billet retrouvé dans ta poche, la date de demain. Au dos, ton nom à la place du conducteur.','Your ticket is dated tomorrow. On the back, the driver’s name is yours.'):L('🔒 Billet retour','🔒 Return ticket')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/metro',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>M-00 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans le Dernier Métro.','Share this code in The Last Metro.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/metro',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 localStorage.metro=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>M-00 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Boucle brisée','Loop broken')):L('Terminus','End of the line')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('Les portes s’ouvrent enfin sur Alger. Regarde le billet dans ton carnet.','The doors finally open onto Algiers. Check your ticket in the journal.'):L('La rame disparaît dans le tunnel.','The train disappears into the tunnel.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=metro">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
const views=L(['Wagon','Guichet','Aiguillage','Cabine'],['Carriage','Ticket office','Switch room','Cab'])
const zones=[
 [[8,77,25,18,'seat'],[40,9,25,26,'clock'],[10,21,20,44,'log']],
 [[8,42,22,40,'punch'],[65,11,30,43,'map']],
 [[7,33,35,33,'cars'],[46,35,48,55,'track'],[9,70,32,24,'log']],
 [[8,48,25,35,'brake'],[75,62,19,22,'win']]]
const steps=['seat','clock','punch','map','track','cars','brake','win']
const titles=Object.fromEntries([...steps,'log'].map((k,i)=>[k,L(['Billet oublié','Horloge de quai','Composteur','Plan des lignes','Leviers','Composition','Frein de secours','Arrêt final','Carnet du contrôleur'][i],['Lost ticket','Platform clock','Ticket punch','Route map','Levers','Train order','Emergency brake','Final stop','Inspector’s notes'][i])]))
const label=titles
const hints={
seat:L('A est la première rangée. Le chiffre après la lettre indique la colonne.','A is the top row. The number after each letter is the column.'),
clock:L('Ajoute les trois durées aux minutes du départ. Après 23 h 59, il est 00 h 00.','Add all three durations. The minute after 23:59 is 00:00.'),
punch:L('Chaque ligne reste en place. Les colonnes 1 et 4 échangent leurs places, ainsi que 2 et 3.','Keep each row. Swap columns 1 and 4, then 2 and 3.'),
map:L('Compare les durées de ABDF, ABEF, ACDF et ACEF.','Compare the times for ABDF, ABEF, ACDF and ACEF.'),
track:L('Trouve A en retirant B + C du total A + B + C. Déduis B puis C.','Subtract B + C from A + B + C to get A. Then find B and C.'),
cars:L('Le wagon de tête ne figure jamais à droite d’une flèche.','The first car never appears to the right of an arrow.'),
brake:L('Après le premier levier, sa valeur opposée annule son effet. Alterne les signes.','After the first lever, its opposite cancels it out. Alternate signs.'),
win:L('Lis les chiffres par numéro de quai croissant, même si certains quais sont absents.','Read the digits in increasing platform order, skipping missing platforms.')}
const roomFor=k=>zones.findIndex(a=>a.some(z=>z[4]===k))
const objective=()=>views[roomFor(s.stage)]+' → '+titles[s.stage]
function intro(){
 dialog(s.spy?L('Tu es le saboteur','You are the saboteur'):L('Ligne 00','Line 00'),
 '<p>'+L('Le dernier métro tourne en boucle. Retrouve le billet sur le siège de gauche. Utilise ‹ › pour explorer et ◎ pour repérer les objets. Chaque voyage laisse des traces dans le carnet.','The last train is stuck in a loop. Find the ticket on the left seat. Explore with ‹ › and reveal objects with ◎. Check your notes for platform stamps.')+'</p>'+strip(objective())+
 '<p>'+(s.spy?L('Empêche le freinage. Deux coupures de 10 s à 90 s d’intervalle.','Stop the crew. Two 10s blackouts, 90s apart.'):s.mode==='spy'?L('Un saboteur est à bord.','A saboteur is aboard.'):s.mode==='race'?L('La première équipe à sortir gagne.','First team out wins.'):'')+'</p>'+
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
 $('navSub').innerHTML='<small>'+L('LIGNE','LINE')+' / 04</small>'+views.map((v,i)=>btn('0'+(i+1)+'　'+v,'turn('+(i-wall+4)%4+')',i===wall?'on':'')).join('')
 $('objective').innerHTML=views[roomFor(s.stage)]+'<strong>'+titles[s.stage]+'</strong>' 
 scene.style.backgroundPosition=(wall%2*100)+'% '+(wall>1?100:0)+'%'
 scene.innerHTML=zones[wall].map(([x,y,w,h,k])=>'<button aria-label="'+titles[k]+'" class="hot" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%" onclick="inspect(\''+k+'\')"></button>').join('')
 $('view').textContent=(wall+1)+'/4 · '+views[wall]
}
$('prev').onclick=()=>turn(3);$('next').onclick=()=>turn(1)
function turn(i){wall=(wall+i)%4;recovery.remember();draw();tone(92,.24)}
$('scan').onclick=()=>{scene.classList.add('lit');setTimeout(()=>scene.classList.remove('lit'),2600)}
$('quit').onclick=()=>dialog('M-00',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
function pad(k,n){
 return `<form class="row" onsubmit="event.preventDefault();send('${k}',this.elements.pass.value)"><input name="pass" maxlength="${n}" required autocomplete="off" placeholder="${'•'.repeat(n)}" inputmode="numeric" pattern="[0-9]{${n}}"><button class="primary">OK</button></form>`
}
const strip=t=>'<output>'+t+'</output>'
let seq='',pulse=0
const row=x=>'<div class="row">'+x+'</div>'
function choose(i){
 tone(230+40*i,.08)
 let c=String(i)
 if(active==='punch')seq=seq.includes(c)?seq.replace(c,''):[...seq,c].sort().join('')
 else if(!seq.includes(c))seq+=c
 inspect(active)
}
function controls(k,items,size,alphabet=false){
 const buttons=items.map((x,i)=>btn(x,'choose('+i+')',seq.includes(String(i))?'on':'')).join('')
 let val=alphabet?[...seq].map(i=>items[i]).join(''):seq
 return row(buttons)+(k==='punch'?'':strip([...seq].map(i=>items[i]).join(' → ')||'—'))+row(btn('↺',"seq='';inspect(active)")+(seq.length===size?action(L('Valider','Confirm'),k,val):''))
}
function logBook(){
 return s.stamps.map(([m,d])=>strip(L('Quai ','Platform ')+m+'　·　'+d)).join('')||L('Aucun tampon.','No stamps yet.')
}
function inspect(k){
 if(k!==active)seq=''
 active=k
 let p='',b=''
 if(k==='log'){p=objective();b=logBook()}
 else if(has(k)){p=L('Étape terminée.','Step complete.');b=strip(objective())+logBook()}
 else if(k!==s.stage){p=L('Prochaine intervention','Next task');b=strip(objective())}
 else if(k==='seat'){
 p=L('Lis les numéros des sièges dans l’ordre inscrit sur le billet.','Read the seat digits in the order printed on the ticket.')
 b=strip(s.stops.map(i=>'ABC'[Math.floor(i/3)]+(i%3+1)).join(' · '))+'<div class="ticket"><b>◆</b><b>1</b><b>2</b><b>3</b>'+[0,1,2].map(i=>'<b>'+'ABC'[i]+'</b>'+s.seat.slice(i*3,i*3+3).map(x=>'<span>'+x+'</span>').join('')).join('')+'</div>'+pad(k,4)
 }else if(k==='clock'){
 p=L('Le train quitte le dépôt à 23 h ','The train leaves the depot at 23:')+s.minute+L('. Entre son heure d’arrivée après ces trois trajets, sans pause (HHMM).','. Enter the arrival time after these three legs without stops (HHMM).')
 b=strip(s.delay.join(' min + ')+' min')+pad(k,4)
 }else if(k==='punch'){
 p=L('Le composteur se ferme comme un livre. Perfore à droite le reflet des quatre trous de gauche.','The punch closes like a book. Mirror the four holes across the vertical fold.')
 b='<div class="fold">'+[0,1].map(j=>'<div class="ticket">'+Array.from({length:8},(_,i)=>j?btn(seq.includes(String(i))?'●':'○','choose('+i+')',seq.includes(String(i))?'on':''):'<span>'+(s.holes.includes(i)?'●':'○')+'</span>').join('')+'</div>').join('')+'</div>'+row(btn('↺',"seq='';inspect(active)")+action(L('Composter','Punch'),k,seq))
 }else if(k==='map'){
 p=L('De A à F, choisis le trajet le plus rapide. Les temps entre les stations sont en minutes.','Choose the fastest route from A to F. Travel times are in minutes.')
 b='<div class="routes">'+Object.entries(s.times).map(([ab,n])=>'<span>'+ab[0]+' → '+ab[1]+'　<b>'+n+'</b></span>').join('')+'</div>'+row(['ABDF','ABEF','ACDF','ACEF'].map(x=>action(x,k,x)).join(''))
 }else if(k==='track'){
 const [a,c,d,e]=s.levers
 p=L('Quatre leviers, quatre poids différents. Actionne-les du plus léger au plus lourd.','Four levers with different weights. Pull them from lightest to heaviest.')
 b=strip('A+B+C = '+(a+c+d)+'　B+C = '+(c+d)+'<br>A+B = '+(a+c)+'　C+D = '+(d+e))+controls(k,[...'ABCD'],4)
 }else if(k==='cars'){
 p=L('Reconstitue la rame depuis la tête. Chaque flèche relie deux wagons voisins dans leur ordre exact.','Rebuild the train from the front. Each arrow links two consecutive cars in that order.')
 b=strip(s.pairs.map(x=>x.split('').join('→')).join('　'))+controls(k,[...'ABCDE'],5,true)
 }else if(k==='brake'){
 const signs=s.changes.map(n=>n>0?'+'+n:String(n))
 p=L('Utilise les six commandes une fois chacune. La pression doit rester entre 1 et 8 inclus. Commence par ','Use each control once. Keep pressure between 1 and 8 inclusive. Start with ')+signs[s.first]+'.'
 const levels=[s.goal]
 for(let i of seq)levels.push(levels.at(-1)+s.changes[i])
 b=strip(levels.join(' → ')+' bar')+(levels.some(x=>x<1||x>8)?L('Hors limite · touche ↺','Out of range · tap ↺'):'')+controls(k,signs,6)
 }else if(k==='win'){
 p=L('Le contrôleur murmure « Du plus petit quai au plus grand, un chiffre par tampon. »','The inspector whispers “From the lowest platform number to the highest, one digit per stamp.”')
 b=logBook()+pad(k,4)
 }
 dialog(titles[k],'<p>'+p+'</p>'+b)
}