const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.brig||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
box.onclose=()=>{active='';document.body.append($('toast'))}
function btn(label,js,cls=''){return '<button class="'+cls+'" onclick="'+js+'">'+label+'</button>'}
const action=(label,k,v='')=>btn(label,"send('"+k+"','"+v+"')",'primary')
const recovery=gameRecovery('brig'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>ALBATROS &nbsp; / &nbsp; ${L('CARAÏBES','CARIBBEAN')} • 1716</small>
 <h1>${L('Le Trésor du capitaine','The Captain’s Treasure')}</h1>
 <p>${L('Le capitaine a disparu en laissant un dernier ordre. « Récupérez le coffre avant que la marée n’emporte le navire. »','The captain vanished, leaving one last order. “Recover the chest before the tide carries the ship away.”')}</p>
 <small>${L('Intermédiaire + · 25 à 35 min · Sans sursaut','Intermediate + · 25–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · Albatros" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('« À vous qui avez déjoué mes serrures, je lègue l’Albatros. Cherchez-moi là où la mer gèle. » — Capitaine Vega','“To those who bested my locks, I leave the Albatross. Find me where the sea freezes.” — Captain Vega'):L('🔒 Gagne pour lire la lettre.','🔒 Win to read the letter.')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/escales',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>ALBATROS / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Le Trésor du capitaine.','Share this code in The Captain’s Treasure.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/escales',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 if(s.dark>0||!s.left){box.close();$('veil').hidden=false;$('veil').textContent=s.left?L('Brouillard…','Fog…'):L('Temps écoulé · Autre équipe en jeu','Time up · Other team playing')}
 else if(!$('veil').className)$('veil').hidden=true
 if(prev?.bag&&s.bag.length>prev.bag.length){
 if(op==='scope'&&has('scope'))inspect('scope')
 else if(op!=='poll')box.close()
 tone(560,.25);tone(880,.32,.13)
 if(op!=='scope')toast(L('Progression enregistrée · ','Progress saved · ')+label[s.bag.find(k=>!prev.bag.includes(k))])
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
 localStorage.brig=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>ALBATROS · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Trésor retrouvé','Treasure recovered')):L('Navire perdu','Ship lost')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win?L('Une lettre du capitaine est apparue dans ton carnet.','The captain’s letter is now in your journal.'):L('La marée a englouti l’Albatros…','The tide swallowed the Albatross…')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=cap">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const views=L(['Cabine','Pont','Batterie','Soute'],['Cabin','Deck','Gun deck','Hold'])
const zones=[
 [[0,19,20,62,'log'],[21,55,54,40,'map'],[76,48,23,40,'scope'],[22,20,14,31,'globe']],
 [[5,7,18,76,'bell'],[28,15,44,78,'wheel'],[72,7,26,37,'flags']],
 [[2,27,36,63,'cannon'],[40,22,26,66,'barrel'],[69,10,25,33,'bottles'],[69,47,15,21,'case'],[84,51,13,15,'scroll']],
 [[2,12,21,45,'scale'],[26,22,57,69,'win'],[83,3,15,42,'light']]]
const titles=L({log:'Journal de bord',map:'Carte marine',scope:'Longue-vue',globe:'Atlas des sceaux',bell:'Cloche',wheel:'Barre',flags:'Pavillons',cannon:'Canon',barrel:'Tonneau',case:'Coffret',bottles:'Fioles',scroll:'Parchemin',scale:'Balance',win:'Trésor',light:'Lanterne'},
{log:'Captain’s log',map:'Nautical chart',scope:'Spyglass',globe:'Atlas of seals',bell:'Bell',wheel:'Helm',flags:'Flags',cannon:'Cannon',barrel:'Barrel',case:'Lockbox',bottles:'Bottles',scroll:'Scroll',scale:'Scales',win:'Treasure',light:'Lantern'})
const label=L({barrel:'Lentille',case:'Prisme',scope:'Signal',bell:'Boussole',wheel:'Clé',cannon:'Filtre',light:'Sceaux'}, {barrel:'Lens',case:'Prism',scope:'Signal',bell:'Compass',wheel:'Key',cannon:'Filter',light:'Seals'})
const hints=L({
 barrel:'Relève les quatre pavillons sur le pont. Pars de l’ancre sur la carte et avance sans revenir au départ. Note les quatre chiffres d’arrivée pour le tonneau.',
 case:'Additionne les trois pesées et divise par deux. Ce total moins la paire verte et bleue donne le rouge. Fais pareil pour les autres fioles.',
 scope:'Dans la cabine, ajuste la mise au point de la longue-vue jusqu’à voir la cible nette au centre.',
 bell:'Observe les six éclats dans la longue-vue. Reproduis-les à la cloche en gardant le même ordre.',
 wheel:'Pars du cap de la boussole. Chaque cran vaut 45°. Tourne puis marque le cap après chaque instruction, sans revenir au nord.',
 cannon:'Fais tourner les segments du canon pour relier l’entrée en haut à gauche à la sortie en bas à droite. Toutes les extrémités doivent se toucher.',
 light:'Glisse le filtre dans la lanterne de la soute.',
 win:'Commence par le dernier symbole de la lanterne. Lis les quatre de droite à gauche et cherche leur valeur sur le globe de la cabine.'
},{
 barrel:'Read the four flags on deck. Start at the anchor on the chart. Move without resetting. Record the four landing digits for the barrel.',
 case:'Add the three weighings and halve the result. Subtract green plus blue to get red. Repeat for the other two.',
 scope:'Focus the spyglass in the cabin until the target looks sharp in the center.',
 bell:'Use the spyglass to see six flashes. Repeat them on the bell in the same order.',
 wheel:'Start at the compass heading. Each step is 45°. Turn and mark each heading without resetting.',
 cannon:'Rotate the segments to link the top left inlet to the bottom right outlet. Leave no loose ends.',
 light:'Place the filter in the lantern in the hold.',
 win:'Start with the last lantern symbol. Read all four from right to left and look them up on the cabin globe.'
})
const has=k=>s.bag.includes(k), seals=['☀','☾','◆','♜','★','♠'],dirs=L(['N','NE','E','SE','S','SO','O','NO'],['N','NE','E','SE','S','SW','W','NW'])
let seq='',head,marked='',pipes,focusValue=50,seen=new Set(),blink=0
function intro(){
 dialog(s.spy?L('Saboteur à bord','Saboteur aboard'):L('À bord de l’Albatros','Aboard the Albatross'),
 '<p>'+L('Ouvre le grand coffre avant la marée. Commence par le journal sur la gauche. Explore les quatre vues avec ‹ ›. ◎ révèle les objets.','Open the big chest before high tide. Start with the log on the left. Explore four views with ‹ ›. ◎ reveals objects.')+'</p><p>'+
 (s.spy?L('Fais échouer la mission. Tu peux couvrir le pont de brouillard deux fois pendant 10 s, à 90 s d’intervalle.','Stop the crew. Call in fog twice for 10s at a time, 90s apart.'):(s.mode==='race'?L('Première équipe au trésor, victoire ! ','First team to the treasure wins! '):s.mode==='spy'?L('Un saboteur est parmi vous. ','There is a saboteur among you. '):'')+L('Le butin est partagé par équipe. Les indices coûtent 60 secondes.','Your team shares its loot. Hints cost 60 seconds.'))+'</p>'+
 (s.spy&&s.uses&&!s.cool?action(L('Brouillard','Fog')+' ×'+s.uses,'dark'):s.spy&&s.uses?Math.ceil(s.cool)+' s ':'')+btn(L('Explorer','Explore'),'sound();box.close()','primary'))
}
function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/8').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 const chips=Object.keys(label).filter(has).map(k=>btn(label[k],"inspect('"+({barrel:'scope',case:'scope',scope:'scope',bell:'wheel',wheel:'cannon',cannon:'light',light:'light'}[k])+"')")).join('')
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
 scene.style.backgroundPosition=(wall%2*100)+'% '+(wall>1?100:0)+'%'
 scene.innerHTML=zones[wall].map(([x,y,w,h,k])=>'<button aria-label="'+titles[k]+'" class="hot" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%" onclick="inspect(\''+k+'\')"></button>').join('')
 $('view').textContent=(wall+1)+'/4 · '+views[wall]
}
$('prev').onclick=()=>turn(3);$('next').onclick=()=>turn(1)
function turn(i){wall=(wall+i)%4;recovery.remember();draw();tone(92,.24)}
$('scan').onclick=()=>{scene.classList.add('lit');setTimeout(()=>scene.classList.remove('lit'),2600)}
$('quit').onclick=()=>dialog('Albatros',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
function pad(k,n){
 return `<form class="row" onsubmit="event.preventDefault();send('${k}',this.elements.pass.value)"><input name="pass" maxlength="${n}" required autocomplete="off" placeholder="${'•'.repeat(n)}" inputmode="numeric" pattern="[0-9]{${n}}"><button class="primary">OK</button></form>`
}
const strip=t=>'<output>'+t+'</output>'
function route(){
 return '<div class="pennants">'+s.moves.map(([d,n],i)=>'<b class="flag f'+i+'">'+'↑→↓←'[d]+n+'</b>').join('')+'</div>'
}
function weights(){
 let [a,b,c]=s.pairs
 return strip('A + B = '+a+' g<br>B + C = '+b+' g<br>C + A = '+c+' g')
}
function replay(){
 const id=++blink
 let i=0
 function flash(){
  if(id!==blink||active!=='scope'||!$('beam')||i===6)return
  const el=$('beam'),ms=s.pulses[i++]==='1'?750:250
  el.classList.add('flash')
  setTimeout(()=>{el.classList.remove('flash');setTimeout(flash,340)},ms)
 }
 flash()
}
function focusScope(x){
 focusValue=Number(x)
 const d=Math.abs(s.focus-focusValue)
 $('lens').style.filter='blur('+d*.15+'px)'
 $('lens').style.transform='translateX('+(s.focus-focusValue)+'px)'
 $('align').disabled=d!==0
}
function strike(bit){
 if(seq.length>=6)return
 seq+=bit
 tone(587,bit==='1'?1.35:.28,0,.55)
 tone(1177,bit==='1'?.86:.18,0,.25)
 $('echo').textContent=seq.split('').map(n=>n==='1'?'━':'•').join(' ')
}
function compass(d,mark){
 head=(head+d+8)%8
 if(mark&&marked.length<3)marked+=head
 $('needle').style.transform='rotate('+head*45+'deg)'
 $('heading').textContent=dirs[head]
 $('marks').textContent=Array.from(marked,x=>dirs[x]).join('  ·  ')||'—'
 tone(170)
}
function channels(){
 $('grid').innerHTML=pipes.map((m,i)=>!m?'<i></i>':btn([1,2,4,8].map((bit,j)=>m&bit?'<span style=&quot;transform:rotate('+j*90+'deg)&quot;></span>':'').join('').replaceAll('&quot;','"'),"rotateTile("+i+")")).join('')
}
function rotateTile(i){
 const x=pipes[i];pipes[i]=((x<<1)|(x>>3))&15;tone(120);channels()
}
function inspect(k){
 active=k;seen.add(k);tone()
 const i=zones.findIndex(ls=>ls.some(a=>a[4]===k))
 let [x,y,w,h]=zones[i].find(a=>a[4]===k)
 const xp=(i%2*100+x+w/2)/2,yp=((i>1?100:0)+y+h/2)/2
 const zoom='<div class="zoom" style="background-position:'+Math.max(0,Math.min(100,(xp-10.42)*4.8/3.8))+'% '+Math.max(0,Math.min(100,(yp-6)*100/88))+'%"></div>'
 let p='',b='',done=L('Déjà récupéré.','Already taken.')
 const read=L('Lire','Read'), back=L('Effacer','Reset'),short=L('Court','Short'),long=L('Long','Long')
 switch(k){
 case 'log':
 p=L('« Mes deux verres ont été séparés. Le tonneau suit la route des pavillons. Le coffret obéit au poids des fioles. Réunissez les deux verres dans la longue-vue. »','“I hid my two lenses apart. The barrel follows the flags. The lockbox answers to the weight of the bottles. Bring both lenses to the spyglass.”')
 b=btn(L('Carte marine','Nautical chart'),"inspect('map')");break
 case 'map':
 p=L('Pars de ⚓. Suis les pavillons du pont de gauche à droite. Pour chaque trajet, note uniquement la case d’arrivée.','Start at ⚓. Follow the deck flags from left to right. Record only the last square of each leg.')
 b='<div class="chart">'+s.grid.map((n,j)=>'<b>'+(j===s.startCell?'⚓':n)+'</b>').join('')+'</div>'+(seen.has('flags')?route():'');break
 case 'flags':
 p=L('Chaque flèche indique une direction et chaque nombre une distance en cases.','Arrows show directions. Numbers count squares.');b=route();break
 case 'barrel':
 p=has(k)?L('La lentille est dans ton inventaire.','Lens collected.'):L('Quatre escales, quatre chiffres. La carte est dans la cabine.','Four stops, four digits. The chart is in the cabin.')
 if(!has(k))b=pad(k,4);break
 case 'bottles':
 p=L('Trois fioles scellées. Le coffret réclame leur poids individuel, en grammes, dans cet ordre.','Three sealed bottles. The lockbox requires their individual weights in grams in this order.')
 b=strip(L('A rouge · B verte · C bleue','A red · B green · C blue'));break
 case 'scale':
 p=L('Le quartier-maître a pesé les fioles deux par deux.','The quartermaster weighed the bottles in pairs.')
 b=weights();break
 case 'case':
 p=has(k)?L('Le prisme a rejoint ton inventaire.','Prism collected.'):L('A • B • C — un chiffre par fiole. Les pesées sont dans la soute.','A • B • C — one digit per bottle. Find the weights in the hold.')
 if(!has(k))b=(seen.has('scale')?weights():'')+pad(k,3);break
 case 'scope':
 if(has(k)){
 p=L('Le phare envoie six signaux à la cloche.','The lighthouse sends six signals to the bell.')
 b='<div id="beam">✦</div><div class="row">'+btn('▶ '+read,'replay()')+'</div><details><summary>'+L('Transcription','Transcript')+'</summary>'+s.pulses.map(a=>a==='1'?long:short).join(' · ')+'</details>'
 }else if(!has('barrel')||!has('case')){
 p=L('Deux pièces nécessaires. Consulte le journal de bord.','Two parts required. Check the captain’s log.')
 b=strip((has('barrel')?'✓ ':'○ ')+label.barrel+'　'+(has('case')?'✓ ':'○ ')+label.case)
 }else{
 p=L('Fais la mise au point jusqu’à centrer l’étoile nette.','Focus until the sharp star is centered.')
 b='<div class="scope"><div id="lens">✦</div></div><input type="range" min="0" max="100" step="5" value="'+focusValue+'" oninput="focusScope(this.value)"><button id="align" class="primary" onclick="send(\'scope\',focusValue)">'+L('Fixer les verres','Lock lenses')+'</button>'
 }break
 case 'bell':
 p=has(k)?L('La boussole indique le cap de départ sur la barre.','The compass shows your starting heading at the helm.'):has('scope')?L('Reproduis les six éclats de la longue-vue.','Repeat the six flashes from the spyglass.'):L('Fais fonctionner la longue-vue pour trouver le signal.','Repair the spyglass to find the signal.')
 if(has('scope')&&!has(k)){
 b='<output id="echo">'+(Array.from(seq,v=>v==='1'?'━':'•').join(' ')||'—')+'</output><div class="row">'+btn('• '+short,"strike('0')")+btn('━ '+long,"strike('1')")+btn(back,"seq='';inspect('bell')")+btn('OK',"send('bell',seq)",'primary')+'</div>'
 }break
 case 'wheel':
 if(has(k))p=L('La clé libère la plaque du canon.','The key releases the cannon plate.')
 else if(!has('bell'))p=L('La boussole manque. Écoute la cloche.','Compass missing. Check the bell.')
 else{
 head??=s.heading
 p=L('Départ ','Start ')+dirs[s.heading]+L('. Tourne du nombre de crans indiqué puis marque chaque cap.','. Turn the given number of steps, marking each heading in turn.')
 b=strip(s.turns.map(x=>(x>0?'↻ ':'↺ ')+Math.abs(x)).join('　'))+'<div class="row">'+btn('↺ 45°','compass(-1)')+'<div class="dial"><div id="needle">↑</div><strong id="heading"></strong></div>'+btn('45° ↻','compass(1)')+'</div><output id="marks"></output><div class="row">'+btn(back,"head=s.heading;marked='';compass(0)")+btn(L('Marquer','Mark'),'compass(0,true)')+btn('OK',"send('wheel',marked)",'primary')+'</div>'
 }break
 case 'cannon':
 if(has(k))p=L('Le filtre de verre va dans la lanterne.','Put the glass filter in the lantern.')
 else if(!has('wheel'))p=L('Une plaque verrouillée porte le dessin de la barre.','A locked plate bears a drawing of the helm.')
 else{
 pipes??=[...s.pieces]
 p=L('Tourne les conduits de cuivre. Relie les deux flèches sans laisser de bout libre.','Rotate the copper channels. Link the arrows without loose ends.')
 b='<div id="grid"></div><div class="row">'+btn(back,"pipes=[...s.pieces];channels()")+btn('OK',"send('cannon',pipes.map(x=>x.toString(16)).join(''))",'primary')+'</div>'
 }break
 case 'light':
 p=has(k)?L('Les sceaux apparaissent sur la vitre. Le parchemin indique le sens de lecture.','Seals appear on the glass. The scroll gives the reading direction.'):L('Un logement pour un filtre de verre.','A slot for a glass filter.')
 if(has(k))b=strip(s.order.map(i=>seals[i]).join('　'))
 else if(has('cannon'))b=action(L('Glisser le filtre','Insert filter'),'light')
 break
 case 'scroll':p=L('« Le coffre lit le reflet de la lanterne. Commence donc à droite. Mon globe donne la valeur de chaque sceau. »','“The chest reads the reflection of the lantern. Begin on the right. My globe holds the value of each seal.”');break
 case 'globe':p=L('Six sceaux gravés sur le globe.','Six seals carved into the globe.');b=strip(seals.map((x,i)=>x+' '+s.legend[i]).join('　'));break
 case 'win':p=has('light')?L('Quatre chiffres. Souviens-toi du parchemin sous les fioles.','Four digits. Remember the scroll beneath the bottles.'):L('La serrure ne répondra qu’à la lumière filtrée.','The lock only responds to filtered light.')
 if(has('light'))b=pad('win',4);break
 }
 dialog(titles[k],'<p>'+p+'</p>'+b,['wheel','cannon','map','scope'].includes(k)?'':zoom)
 if($('lens'))focusScope(focusValue)
 if($('marks'))compass(0)
 if($('grid'))channels()
 if($('beam'))replay()
}
