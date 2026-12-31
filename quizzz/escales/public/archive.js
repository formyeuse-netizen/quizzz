const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.archive||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
const recovery=gameRecovery('archive'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 10 &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 00:00</small>
 <h1>${L('Les Archives de minuit','The Midnight Archives')}</h1>
 <p>${L('Sous Alger, neuf objets ont survécu à la disparition des archives. À minuit, le dernier portail se referme. Chaque objet cache un fragment du chemin.','Under Algiers, nine objects survived the loss of the archives. At midnight the last portal closes. Each object holds a fragment of the path.')}</p>
 <small>${L('Difficile · 25 à 35 min · Sans sursaut','Hard · 25–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 10" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Le registre s’ouvre à la dernière page. Sous les neuf aventures, ta signature. Tu es le dixième gardien.','The ledger opens on its final page. Beneath nine adventures, your signature. You are the tenth keeper.'):L('🔒 Dernière page','🔒 Final page')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/archive',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 10 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Les Archives de minuit.','Share this code in The Midnight Archives.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/archive',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 if(active&&has(active))box.close()
 else if(active==='log'||active==='win')inspect(active)
 tone(560,.25);tone(880,.32,.13)
 draw();toast('✦ '+s.bag.length+' / 9 · '+objective())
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
 localStorage.archive=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 10 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Portail ouvert','Portal opened')):L('Archives perdues','Archives lost')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('Les neuf objets retrouvent leur place. Une dernière page vient de se remplir dans ton carnet.','All nine objects return home. A final page appears in your journal.'):L('Minuit. Les archives disparaissent sous la ville.','Midnight. The archives vanish beneath the city.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=archive">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
const views=L(['Trésors','Transmissions','Reliques','Portail'],['Treasures','Signals','Relics','Portal'])
const zones=[[[0,1,46,57,'keys'],[54,34,46,38,'gold'],[29,59,34,31,'lock']],[[0,0,53,55,'sonar'],[68,18,32,64,'rail'],[18,56,50,33,'tuner']],[[0,0,48,44,'buds'],[69,0,31,83,'timepiece'],[30,45,36,40,'mask']],[[16,5,68,77,'win']]]
const steps=['keys','gold','lock','sonar','rail','tuner','buds','timepiece','mask','win']
const titles=Object.fromEntries(steps.map((k,i)=>[k,L(['Clés · 404','Butin','Coffre','Sonar','Métro','Radio','Lys','Horloge','Masque','Portail'][i],['Keys · 404','Loot','Safe','Sonar','Metro','Radio','Lily','Clock','Mask','Portal'][i])]))
const label=titles
const hints={
keys:L('Chaque rangée complète totalise 28. Retire les six chiffres visibles.','A complete row adds to 28. Subtract the six visible digits.'),
gold:L('Choisis deux lingots. Soustrais leurs valeurs des deux cibles et cherche un troisième qui donne les restes.','Pick two bars. Subtract both values from the targets and look for a third matching both remainders.'),
lock:L('Additionne les trois sommes et divise par deux pour obtenir A+B+C. Retire B+C pour isoler A.','Add the sums and halve the result for A+B+C. Subtract B+C to isolate A.'),
sonar:L('Depuis A, marque mentalement la diagonale à la distance donnée. Compte les pas depuis B pour isoler une case.','Trace the diagonal at the given distance from A. Count from B to isolate one cell.'),
rail:L('Tu as exactement deux mouvements à droite et deux vers le bas. Les deux gares extrêmes comptent aussi.','Take exactly two steps right and two down. Both endpoints count too.'),
tuner:L('Une flèche vers le haut signifie que la molette doit monter. Essaie 5 sur chaque axe, puis coupe chaque intervalle en deux.','An up arrow means increase that dial. Start at 5, then halve each interval.'),
buds:L('Remplis la ligne et la colonne de quatre. Une rangée déjà complète interdit les autres cases.','Fill the row and column of four. Once a line has its quota, exclude the remaining cells.'),
timepiece:L('Une journée vaut 1 440 minutes. Après 23 h 59 on revient à 00 h 00.','A day has 1,440 minutes. After 23:59 comes 00:00.'),
mask:L('Retourne deux cartes à la fois. Si elles diffèrent, mémorise leur place avant de toucher la suivante.','Flip two cards. If different, remember their positions before revealing the next.'),
win:L('Une seule case ne reçoit aucune flèche. Pars de là, puis avance d’une case par flèche jusqu’au losange.','One tile has no incoming arrow. Start there and move one cell per arrow to the diamond.')}

const roomFor=k=>zones.findIndex(a=>a.some(z=>z[4]===k))
const objective=()=>views[roomFor(s.stage)]+' → '+titles[s.stage]
function intro(){
 dialog(s.spy?L('Tu es le saboteur','You are the saboteur'):L('Les neuf fragments','Nine fragments'),
 '<p>'+L('Résous les neuf objets dans l’ordre de ton choix. En équipe, répartissez-vous le travail. Explore avec ‹ › et révèle les objets avec ◎. Les fragments ouvrent le portail de la quatrième salle.','Solve nine objects in any order. Split up in teams. Explore with ‹ › and reveal objects with ◎. Use the fragments at the portal in the fourth room.')+'</p>'+strip(objective())+
 '<p>'+(s.spy?L('Empêche l’ouverture du portail. Deux coupures de 10 s à 90 s d’intervalle.','Stop the crew. Two 10s blackouts, 90s apart.'):s.mode==='spy'?L('Un saboteur est dans les archives.','A saboteur is in the archives.'):s.mode==='race'?L('La première équipe à sortir gagne.','First team out wins.'):'')+'</p>'+
 (s.spy&&s.uses&&!s.cool?action(L('Coupure','Blackout')+' ×'+s.uses,'dark'):s.spy&&s.uses?Math.ceil(s.cool)+' s ':'')+btn(L('Explorer','Explore'),'sound();box.close()','primary'))
}

function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/10').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 const chips=steps.filter(has).map(k=>btn(label[k],"inspect('log')")).join('')
 if($('bag').dataset.items!==chips){$('bag').innerHTML=chips;$('bag').dataset.items=chips}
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


function draw(){ $('sweep').style.setProperty('--progress',s.bag.length*36+'deg');$('sweep').textContent=s.bag.length+'/10'
 $('navSub').innerHTML='<small>'+L('ZONES','AREAS')+' / 04</small>'+views.map((v,i)=>btn('0'+(i+1)+'　'+v,'turn('+(i-wall+4)%4+')',i===wall?'on':'')).join('')
 $('objective').innerHTML=views[roomFor(s.stage)]+'<strong>'+titles[s.stage]+'</strong>' 
 scene.style.backgroundPosition=(wall%2*100)+'% '+(wall>1?100:0)+'%'
 scene.innerHTML=zones[wall].map(([x,y,w,h,k])=>'<button aria-label="'+titles[k]+'" class="hot '+(has(k)?"done":"")+'" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%" onclick="inspect(\''+k+'\')"></button>').join('')
 $('view').textContent=(wall+1)+'/4 · '+views[wall]
}
$('prev').onclick=()=>turn(3);$('next').onclick=()=>turn(1)
function turn(i){wall=(wall+i)%4;recovery.remember();draw();tone(92,.24)}
$('scan').onclick=()=>{scene.classList.add('lit');setTimeout(()=>scene.classList.remove('lit'),2600)}
$('quit').onclick=()=>dialog('N° 10',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
function pad(k,n){
 return `<form class="row" onsubmit="event.preventDefault();send('${k}',this.elements.pass.value)"><input name="pass" maxlength="${n}" required autocomplete="off" placeholder="${'•'.repeat(n)}" inputmode="numeric" pattern="[0-9]{${n}}"><button class="primary">OK</button></form>`
}
const strip=t=>'<output>'+t+'</output>'
let pulse=0,seq='',flips=[],dials=[0,0]
const row=x=>'<div class="row">'+x+'</div>'
const range=n=>Array.from({length:n},(_,i)=>i)
const grid=(n,list)=>'<div class="marks" style="--n:'+n+'">'+list.join('')+'</div>'
const cell=(i,t,lit=false)=>btn(t,'touchTile('+i+')',lit?'on':'')
const near=(i,j)=>Math.abs(i%3-j%3)+Math.abs(Math.floor(i/3)-Math.floor(j/3))===1
function touchTile(i){
 const c=i.toString(16)
 if(active==='sonar')seq=String(i)
 if(active==='gold'){
  if(seq.includes(c))seq=seq.replace(c,'')
  else if(seq.length<3)seq+=c
 }
 if(active==='rail'||active==='win'){
  if(seq.endsWith(c))seq=seq.slice(0,-1)
  else if(!seq.includes(c)&&(!seq.length||near(i,+seq.at(-1))))seq+=c
 }
 if(active==='buds')seq=seq.slice(0,i)+(1-seq[i])+seq.slice(i+1)
 if(active==='mask'){
  if(seq.includes(c))return
  if(flips.length===2)flips=[]
  if(flips.includes(i))return
  flips.push(i)
  if(flips.length===2&&s.masks[i]===s.masks[flips[0]]){
   seq+=flips.map(n=>n.toString(16)).join('');flips=[]
  }
 }
 tone(210+i*14,.07);inspect(active)
}
function tune(i,inc){
 dials[i]=Math.max(0,Math.min(9,dials[i]+inc))
 seq=dials.join('');inspect('tuner')
}
function tuning(){
 const strength=100-5*dials.reduce((a,n,i)=>a+Math.abs(s.freq[i]-n),0)
 return '<div class="signal"><div style="width:'+strength+'%"></div></div>'+dials.map((x,i)=>row(btn('−','tune('+i+',-1)')+'<strong>'+'AB'[i]+'　'+x+'　'+(x===s.freq[i]?'✓':x<s.freq[i]?'↑':'↓')+'</strong>'+btn('+','tune('+i+',1)'))).join('')
}
function mosaic(){
 const tiles=Object.values(s.tiles)
 return grid(3,range(9).map(i=>{
  const arrow=tiles.find(t=>t[0]===i)?.[1]
  return arrow&&tiles.length===9?cell(i,arrow+(seq.includes(i)?'<sup>'+ (seq.indexOf(i)+1)+'</sup>':''),seq.includes(i)):'<span>'+(arrow||'·')+'</span>'
 }))
}
function inspect(k){
 const top=active===k?box.scrollTop:0
 if(active!==k){seq=k==='buds'?'0'.repeat(16):k==='tuner'?'00':'';flips=[];dials=[0,0]}
 active=k
 let p='',b='',target=0
 if(k==='log'||has(k)||(k==='win'&&s.bag.length<9)){
 p=L('Fragments retrouvés','Fragments recovered')+' · '+s.bag.length+'/9'
 b=mosaic()+row(btn('→ '+objective(),"box.close();turn((roomFor(s.stage)-wall+4)%4)",'primary'))
 }else if(k==='keys'){
 p=L('Chambre 404. Une clé manque à chaque étage, numérotée de 1 à 7. Entre les numéros manquants de haut en bas.','Room 404. Each floor is missing one key out of 1–7. Enter the missing numbers from top to bottom.')
 b=grid(6,s.keys.flat().map(x=>'<span>'+x+'</span>'))+pad(k,4)
 }else if(k==='gold'){
 p=L('Le registre du capitaine indique le poids et la valeur du butin. Retrouve les trois lingots qui donnent ces deux totaux.','The captain recorded the weight and value of the loot. Choose three bars matching both totals.')
 const sums=s.target.map((t,j)=>[...seq].reduce((a,i)=>a+s.coins[i][j],0)+' / '+t+(j?' DA':' kg'))
 b=strip(sums.join('　'))+grid(3,s.coins.map(([w,v],i)=>cell(i,w+' kg<br>'+v+' DA',seq.includes(i))));target=3
 }else if(k==='lock'){
 p=L('Le braqueur a additionné les chiffres deux par deux. Retrouve le code ABC.','The thief added the digits in pairs. Find code ABC.')
 b=strip(['A+B','B+C','A+C'].map((t,i)=>t+' = '+s.pairs[i]).join('<br>'))+pad(k,3)
 }else if(k==='sonar'){
 p=L('Localise le sous-marin. Les trois balises donnent la distance en cases horizontales et verticales, sans diagonales.','Locate the submarine. Each beacon gives distance in horizontal and vertical steps, no diagonals.')
 b=strip(s.ranges.map((n,i)=>'ABC'[i]+' = '+n).join('　'))+grid(5,range(25).map(i=>cell(i,({0:'A',4:'B',20:'C'})[i]||'·',seq===String(i))));target=seq?seq.length:1
 }else if(k==='rail'){
 p=L('Du coin supérieur gauche au coin inférieur droit, touche cinq stations voisines sans diagonale. Le prix total doit égaler ton ticket. Retouche la dernière pour annuler.','Tap five adjacent stations from top left to bottom right, no diagonals. Match the ticket price. Tap the last station again to undo.')
 b=strip([...seq].reduce((a,i)=>a+s.rail[i],0)+' / '+s.budget)+grid(3,s.rail.map((x,i)=>cell(i,x,seq.includes(i))));target=5
 }else if(k==='tuner'){
 p=L('Fréquence 13. Ajuste les deux molettes dans le sens des flèches jusqu’à obtenir un signal stable.','Frequency 13. Follow the arrows on both dials until the signal holds.')
 b=tuning();target=2
 }else if(k==='buds'){
 p=L('Fais éclore les lys. Les chiffres en haut et à gauche donnent le nombre exact de fleurs dans chaque colonne et ligne.','Grow the lilies. Numbers above and to the left show the exact flower count in each column and row.')
 b=grid(5,['✿',...s.cols.map(x=>'<b>'+x+'</b>'),...s.row.flatMap((x,j)=>['<b>'+x+'</b>',...range(4).map(i=>cell(j*4+i,seq[j*4+i]==='1'?'✿':'·',seq[j*4+i]==='1'))])]);target=16
 }else if(k==='timepiece'){
 p=L('L’horloger avance et recule dans le temps. Applique tous les décalages en minutes et saisis l’heure finale au format HHMM sur 24 h.','Apply all minute offsets to the watch. Enter the final 24-hour time as HHMM.')
 b=strip(clock(s.start)+'<br>'+s.delta.map(x=>x>0?'+'+x:x).join('　')+' min')+pad(k,4)
 }else if(k==='mask'){
 p=L('Sous le masque, retrouve les six paires de symboles identiques.','Under the mask, find six pairs of identical symbols.')
 b=grid(4,s.masks.map((x,i)=>{const hit=seq.includes(i.toString(16));return cell(i,hit||flips.includes(i)?'♛✦☂☾♞⚑'[x]:'?',hit)}));target=12
 }else if(k==='win'){
 p=L('Tes neuf fragments forment un chemin. Touche chaque case une seule fois en suivant les flèches, un pas à la fois. Termine sur ◆.','The nine fragments form a path. Tap each tile once following the arrows, one step at a time. Finish on ◆.')
 b=mosaic();target=9
 }
 if(target)b+=row(btn('↺',"active='';inspect('"+k+"')")+(seq.length===target?action(L('Valider','Confirm'),k,seq):''))
 if(!s.spy&&steps.includes(k)&&!has(k)&&(k!=='win'||s.bag.length===9)){
 b+=s.hints.includes(k)?'<p class="tip">'+hints[k]+'</p>':btn(L('Indice · −60 s','Hint · −60s'),"send('hint','"+k+"')",'tip')
 }
 dialog(titles[k]||L('Fragments','Fragments'),'<p>'+p+'</p>'+b)
 box.scrollTop=top
}