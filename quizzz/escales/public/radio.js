const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.radio||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
const recovery=gameRecovery('radio'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>FM 13 &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 1977</small>
 <h1>${L('Fréquence 13','Frequency 13')}</h1>
 <p>${L('Alger, 1977. À minuit, la radio diffuse le journal du lendemain. Une voix annonce ta disparition. C’est la tienne.','Algiers, 1977. At midnight, the radio broadcasts tomorrow’s news. A voice announces your disappearance. It’s yours.')}</p>
 <small>${L('Difficile · 25 à 35 min · Sans sursaut','Hard · 25–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · FM 13" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('La bande est vierge. Sur sa boîte, une date et un lieu. Alger, 1986. S-09.','The tape is blank. Its case bears a date and a place. Algiers, 1986. S-09.'):L('🔒 Dernière bande','🔒 Last recording')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/radio',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>FM 13 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Fréquence 13.','Share this code in Frequency 13.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/radio',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 localStorage.radio=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>FM 13 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Futur réécrit','Future rewritten')):L('Silence radio','Radio silence')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('Le bulletin a changé. Une dernière bande apparaît dans ton carnet.','The bulletin has changed. A final recording appears in your journal.'):L('L’antenne se tait. Ton nom vient de disparaître des archives.','The station falls silent. Your name has vanished from the archives.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=radio">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
const views=L(['Studio','Montage','Régie','Toit'],['Studio','Editing','Control','Roof'])
const zones=[
 [[54,80,43,17,'script'],[6,23,27,68,'mic'],[57,62,29,17,'log']],
 [[3,12,44,42,'tape'],[52,48,46,34,'mix']],
 [[11,24,35,40,'wave'],[64,15,34,66,'patch']],
 [[6,4,28,68,'mast'],[62,67,37,31,'win']]]
const steps=['script','tape','mix','wave','patch','mic','mast','win']
const titles=Object.fromEntries([...steps,'log'].map((k,i)=>[k,L(['Bulletin de demain','Magnétophone','Table de mixage','Oscilloscope','Câblage','Micro de secours','Antenne','Émetteur','Archives'][i],['Tomorrow’s news','Tape recorder','Mixer','Oscilloscope','Patch panel','Backup microphone','Antenna','Transmitter','Archives'][i])]))
const label=titles
const hints={
script:L('Le premier chiffre de chaque ligne porte le numéro 1. Compte les positions depuis la gauche.','Each row starts at position 1. Count from the left.'),
tape:L('Le dernier symbole de chaque morceau doit être le premier du suivant.','Match the last symbol of each strip to the first of the next.'),
mix:L('Le total moins B+C donne A. Déduis ensuite B puis C.','Subtract B+C from the total to get A. Then find B and C.'),
wave:L('Commence par compter les vagues, puis ajuste leur hauteur. Décale enfin les sommets.','Match the number of waves, then the height. Finally align the peaks.'),
patch:L('Les prises restent fixes. Échange seulement les chiffres qui y sont branchés, dans l’ordre indiqué.','Sockets stay fixed. Swap the digits plugged into them in the order shown.'),
mic:L('Les doubles impulsions sont des parasites. Note les symboles qui apparaissent seuls.','Double pulses are noise. Write down the symbols that flash alone.'),
mast:L('Chaque nouvelle rotation part de la dernière position. Après 7, la roue revient à 0.','Each turn starts at the last position. After 7 the dial wraps to 0.'),
win:L('Classe les fréquences en MHz par ordre croissant et garde le chiffre associé à chacune.','Sort frequencies in ascending MHz order and keep the digit associated with each.')}

const roomFor=k=>zones.findIndex(a=>a.some(z=>z[4]===k))
const objective=()=>views[roomFor(s.stage)]+' → '+titles[s.stage]
function intro(){
 dialog(s.spy?L('Tu es le saboteur','You are the saboteur'):L('En direct','On air'),
 '<p>'+L('Annule le bulletin avant sa diffusion. Commence par la feuille à droite du micro. Utilise ‹ › pour explorer et ◎ pour repérer les objets. Les enregistrements sont archivés automatiquement.','Cancel the broadcast. Start with the page to the right of the microphone. Explore with ‹ › and reveal objects with ◎. Recordings are archived automatically.')+'</p>'+strip(objective())+
 '<p>'+(s.spy?L('Empêche la diffusion. Deux coupures de 10 s à 90 s d’intervalle.','Stop the crew. Two 10s blackouts, 90s apart.'):s.mode==='spy'?L('Un saboteur est à bord.','A saboteur is aboard.'):s.mode==='race'?L('La première équipe à modifier le bulletin gagne.','First broadcast wins.'):'')+'</p>'+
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
 $('navSub').innerHTML='<small>'+L('STUDIO','STUDIO')+' / 04</small>'+views.map((v,i)=>btn('0'+(i+1)+'　'+v,'turn('+(i-wall+4)%4+')',i===wall?'on':'')).join('')
 $('objective').innerHTML=views[roomFor(s.stage)]+'<strong>'+titles[s.stage]+'</strong>' 
 scene.style.backgroundPosition=(wall%2*100)+'% '+(wall>1?100:0)+'%'
 scene.innerHTML=zones[wall].map(([x,y,w,h,k])=>'<button aria-label="'+titles[k]+'" class="hot" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%" onclick="inspect(\''+k+'\')"></button>').join('')
 $('view').textContent=(wall+1)+'/4 · '+views[wall]
}
$('prev').onclick=()=>turn(3);$('next').onclick=()=>turn(1)
function turn(i){wall=(wall+i)%4;recovery.remember();draw();tone(92,.24)}
$('scan').onclick=()=>{scene.classList.add('lit');setTimeout(()=>scene.classList.remove('lit'),2600)}
$('quit').onclick=()=>dialog('FM 13',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
function pad(k,n){
 return `<form class="row" onsubmit="event.preventDefault();send('${k}',this.elements.pass.value)"><input name="pass" maxlength="${n}" required autocomplete="off" placeholder="${'•'.repeat(n)}" inputmode="numeric" pattern="[0-9]{${n}}"><button class="primary">OK</button></form>`
}
const strip=t=>'<output>'+t+'</output>'
let seq='',pulse=0,mix=[0,0,0],wave=[1,1,0],pins,plug=null
const row=x=>'<div class="row">'+x+'</div>'
const reset=()=>{seq='';plug=null;pins=s.links?.slice();inspect(active)}
const controls=(k,n)=>row(btn('↺','reset()')+(seq.length===n?action(L('Valider','Confirm'),k,seq):''))
function tap(i){
 if(active==='tape'&&seq.includes(i))return
 if(seq.length>=({tape:5,mic:7,mast:4})[active])return
 seq+=i;tone(300+i*85,.09);inspect(active)
}
function patch(i){
 if(plug===null)plug=i
 else{[pins[plug],pins[i]]=[pins[i],pins[plug]];plug=null;tone(172,.16)}
 inspect('patch')
}
function sliders(k){
 const values=k==='wave'?wave:mix
 const labels=k==='wave'?L(['Cycles','Hauteur','Phase'],['Cycles','Height','Phase']):['A','B','C']
 return values.map((n,i)=>'<label class="fader">'+labels[i]+'<input type="range" min="'+(k==='wave'?[1,1,0][i]:0)+'" max="'+(k==='wave'?[4,5,3][i]:9)+'" value="'+n+'" oninput="adjust('+i+',this.value)"><b>'+n+'</b></label>').join('')+btn(L('Valider','Confirm'),"send(active,(active==='wave'?wave:mix).join(''))",'primary')
}
function adjust(i,v){
 const a=active==='wave'?wave:mix
 a[i]=Number(v);box.querySelectorAll('.fader b')[i].textContent=v
 if(active==='wave')plot()
 else meters()
}
function meters(){
 let [a,b,c]=mix
 $('meters').innerHTML=['A+B','B+C','A+B+C'].map((x,i)=>'<div>'+x+'<br>'+[a+b,b+c,a+b+c][i]+' / '+s.meters[i]+'</div>').join('')
}
function plot(){
 const c=$('scope'),ctx=c.getContext('2d')
 ctx.clearRect(0,0,720,180)
 ;[s.waves,wave].forEach(([n,h,p],j)=>{
  ctx.strokeStyle=j?'#ffb048':'#8affd8';ctx.lineWidth=j?4:8;ctx.setLineDash(j?[10,6]:[]);ctx.beginPath()
  for(let x=0;x<=720;x++)ctx.lineTo(x,90-16*h*Math.sin(Math.PI*(2*n*x/720+p/2)))
  ctx.stroke()
 })
}
const marks=['●','▲','■']
function broadcast(){
 let id=++pulse,notes=s.tones.slice()
 seq='';inspect('mic')
 for(let i of [1,5,8])notes.splice(i,0,marks[(+s.tones[i%7]+1)%3].repeat(2))
 notes.forEach((item,i)=>setTimeout(()=>{
  if(id!==pulse||active!=='mic'||!$('signal'))return
  let noise=item.length===2
  $('signal').textContent=noise?item:marks[+item]
  tone(noise?100:300+85*Number(item),.24)
  setTimeout(()=>{if(id===pulse&&$('signal'))$('signal').textContent='·'},460)
 },400+i*720))
}
function archives(){return s.archive.map(([f,d])=>strip(f+' MHz　·　'+d)).join('')||L('Aucune bande.','No recordings.')}
function inspect(k){
 if(k!==active){seq='';plug=null}
 active=k
 let p='',b=''
 if(k==='log'){p=objective();b=archives()}
 else if(has(k)){p=L('Signal rétabli.','Signal restored.');b=strip(objective())+archives()}
 else if(k!==s.stage){p=L('Hors antenne. Prochaine étape','Off air. Next task');b=strip(objective())}
 else if(k==='script'){
 p=L('« Demain, Alger se réveillera dans le silence. » Sur chaque ligne, garde le chiffre à la position indiquée à droite.','“Tomorrow, Algiers will wake up in silence.” On each line take the digit at the position shown on the right.')
 b='<div class="paper">'+s.rows.map((r,i)=>r.join(' ')+'　 ◀ '+(s.cuts[i]+1)).join('<br>')+'</div>'+pad(k,4)
 }else if(k==='tape'){
 p=L('Raccorde les cinq bandes en faisant coïncider leurs extrémités. Début ','Join five strips by matching the ends. Start at ')+s.startMark+'.'
 b=strip([...seq].map(i=>s.strips[i].join('–')).join(' ')||'···')+row(s.strips.map((x,i)=>btn(x.join('–'),'tap('+i+')',seq.includes(i)?'on':'')).join(''))+controls(k,5)
 }else if(k==='mix'){
 p=L('Équilibre les trois pistes pour atteindre les totaux demandés.','Balance the three channels to match each target sum.')
 b='<div id="meters"></div>'+sliders(k)
 }else if(k==='wave'){
 p=L('Superpose la courbe pointillée à la ligne continue.','Match the dashed waveform to the solid one.')
 b='<canvas id="scope" width="720" height="180"></canvas>'+sliders(k)
 }else if(k==='patch'){
 if(!pins)pins=s.links.slice()
 p=L('Deux fiches ont été interverties à chaque étape. Applique les échanges de gauche à droite en touchant les paires de prises.','Two plugs were swapped at each step. Follow the swaps from left to right by tapping pairs of sockets.')
 b=strip(s.swaps.map(([a,b])=>'ABCDE'[a]+'↔'+'ABCDE'[b]).join(' '))+row(pins.map((n,i)=>btn('ABCDE'[i]+'<br>◉ '+n,'patch('+i+')',plug===i?'on':'')).join(''))+row(btn('↺','reset()')+action(L('Brancher','Connect'),k,pins.join('')))
 }else if(k==='mic'){
 p=L('Lance le message. Ignore les symboles doubles puis reproduis les sept symboles simples dans l’ordre.','Play the message. Ignore double symbols and repeat the seven single symbols in order.')
 b=row(btn('▶ '+L('Écouter','Play'),'broadcast()')+'<strong id="signal">·</strong>')+strip([...seq].map(i=>marks[i]).join(' ')||'···')+row(marks.map((x,i)=>btn(x,'tap('+i+')')).join(''))+controls(k,7)
 }else if(k==='mast'){
 p=L('Huit positions de 0 à 7. Pars de ','Eight positions from 0 to 7. Start at ')+s.bearing+L('. Touche chaque position atteinte, sans revenir au départ.',' and tap each landing position without resetting.')
 b=strip(s.turns.map(t=>t>0?'+'+t:t).join('　'))+'<div class="wheel">'+Array.from({length:8},(_,i)=>btn(i,'tap('+i+')',seq.endsWith(String(i))?'on':'')).join('')+'</div>'+strip(seq||'···')+controls(k,4)
 }else if(k==='win'){
 p=L('Une voix familière murmure « Des basses fréquences aux plus hautes, entre le chiffre de chaque bande pour annuler le bulletin. »','A familiar voice whispers “From low frequencies to high, enter each tape digit to cancel the broadcast.”')
 b=archives()+pad(k,4)
 }
 dialog(titles[k],'<p>'+p+'</p>'+b)
 if($('scope'))plot()
 if($('meters'))meters()
}