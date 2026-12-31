const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.bank||'{"played":0,"wins":0,"stars":0,"best":{}}')
function sound(){
 if(!window.AudioContext)return
 if(!audio){
 audio=new AudioContext();gain=audio.createGain();gain.connect(audio.destination);gain.gain.value=.32
 const b=audio.createBuffer(1,audio.sampleRate*4,audio.sampleRate),d=b.getChannelData(0)
 for(let i=0;i<d.length;i++)d[i]=(Math.random()-.5)*.09
 const rain=audio.createBufferSource(), filter=audio.createBiquadFilter()
 rain.buffer=b;rain.loop=true;filter.frequency.value=330;const surf=audio.createOscillator(),depth=audio.createGain();surf.frequency.value=.14;depth.gain.value=420;surf.connect(depth).connect(filter.frequency);surf.start();rain.connect(filter).connect(gain);rain.start()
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
 box.innerHTML='<button class="close" onclick="box.close()">✕</button>'+zoom+'<time id="count">'+clock(Math.max(0,Math.ceil((until-Date.now())/1000)))+'</time><h2>'+title+'</h2>'+body
 if(!box.open)box.showModal()
 box.scrollTop=0
}
box.onclose=()=>{active='';document.body.append($('toast'))}
function btn(label,js,cls=''){return '<button class="'+cls+'" onclick="'+js+'">'+label+'</button>'}
const action=(label,k,v='')=>btn(label,"send('"+k+"','"+v+"')",'primary')
const recovery=gameRecovery('bank'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>ATLAS &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 1998</small>
 <h1>${L('Le Braquage du siècle','Heist of the Century')}</h1>
 <p>${L('Une banque privée, un registre falsifié. Emporte les preuves avant la relève. Laisse l’or.','A private bank. A forged ledger. Get the evidence before the shift changes. Leave the gold.')}</p>
 <small>${L('Difficile · 30 à 40 min · Sans sursaut','Hard · 30–40 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · Atlas" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Au matin, la une révèle le scandale Atlas. La source reste anonyme.','The Atlas scandal makes the morning headlines. The source remains anonymous.'):L('🔒 Gagne pour lire la une.','🔒 Win to read the headlines.')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/bank',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>ATLAS / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Le Braquage du siècle.','Share this code in Heist of the Century.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/bank',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 if(active==='panel'&&box.open&&d.tries&&JSON.stringify(prev?.tries)!==JSON.stringify(d.tries))historyPanel()
 if(s.wrong&&(op!=='panel'||JSON.stringify(prev?.tries)===JSON.stringify(d.tries))){tone(88,.6);toast(L('Ça bloque. Réessaie.','Still locked. Try again.'))}
 if(s.dark>0||!s.left){box.close();$('veil').hidden=false;$('veil').textContent=s.left?L('Écran brouillé…','Signal lost…'):L('Temps écoulé · Autre équipe en jeu','Time up · Other team playing')}
 else if(!$('veil').className)$('veil').hidden=true
 if(prev?.bag&&s.bag.length>prev.bag.length){
 if(op==='vault'&&has('vault'))inspect('vault')
 else if(op!=='poll'||has(active))box.close()
 tone(560,.25);tone(880,.32,.13)
 if(op!=='vault')toast(L('Progression enregistrée · ','Progress saved · ')+label[s.bag.find(k=>!prev.bag.includes(k))])
 }
 if(op==='hint')showHint(v)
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
 localStorage.bank=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>ATLAS · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Preuves livrées','Evidence delivered')):L('Mission échouée','Mission failed')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win?L('Le journal du matin est dans ton carnet.','Read the morning headlines in your journal.'):L('La relève vient de prendre son poste.','The next shift is here.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=bank">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const views=L(['Hall','Régie','Bureau','Chambre forte'],['Lobby','Security','Office','Vault room'])
const zones=[
 [[5,23,15,70,'directory'],[32,5,44,25,'clocks'],[46,51,17,13,'win'],[83,21,16,58,'lion']],
 [[8,64,21,22,'phone'],[22,2,59,60,'cams'],[32,64,37,22,'desk'],[84,4,15,68,'rack']],
 [[5,2,27,45,'art'],[25,44,16,30,'lamp'],[39,68,37,23,'ledger'],[77,58,21,24,'case']],
 [[1,11,19,84,'boxes'],[27,3,52,88,'vault'],[86,22,13,34,'panel']]]
const titles=L({directory:'Tableau de service',clocks:'Horloges',win:'Dossier rouge',lion:'Lion de bronze',phone:'Ligne privée',cams:'Mur de contrôle',desk:'Console',rack:'Relais',art:'Mosaïque',lamp:'Lampe verte',ledger:'Livre de comptes',case:'Mallette',boxes:'Casiers',vault:'Chambre forte',panel:'Clavier rouge'},
{directory:'Duty board',clocks:'Clocks',win:'Red folder',lion:'Bronze lion',phone:'Private line',cams:'Camera wall',desk:'Console',rack:'Relay',art:'Mosaic',lamp:'Green lamp',ledger:'Ledger',case:'Briefcase',boxes:'Lockers',vault:'Vault',panel:'Red keypad'})
const label=L({phone:'Ligne',cams:'Jeton I',case:'Bande',lion:'Jeton II',art:'Négatif',boxes:'Jeton III',panel:'Accès',vault:'Registre'},{phone:'Line',cams:'Token I',case:'Tape',lion:'Token II',art:'Film',boxes:'Token III',panel:'Access',vault:'Ledger'})
const hints=L({
 phone:'Corrige les trois heures du hall avec le tableau de service, modulo 24. Sur le téléphone rouge, saisis deux chiffres par horloge dans l’ordre demandé.',
 cams:'Éteins les caméras. Essaie une combinaison sur la première ligne. Plus bas, appuie uniquement sous les écrans encore allumés. Si la dernière ligne résiste, change la première combinaison.',
 case:'Dans le bureau, soustrais chaque retrait au solde de départ. Recopie les quatre références erronées de haut en bas pour ouvrir la mallette.',
 lion:'Lis la bande dans la mallette. Reproduis les sept symboles sur le lion du hall. La transcription est disponible.',
 art:'Dans le bureau, remplis la ligne ou la colonne marquée 5. Un indice 3 · 1 donne trois cases dorées, un vide, puis une dorée.',
 boxes:'Lis le négatif sous la lampe verte. Additionne les deux résultats et divise par deux pour trouver la ligne. Déduis la colonne du total.',
 panel:'Teste 1234 au clavier rouge. Un chiffre bien placé est exclu du nombre de chiffres déplacés. Change une seule position pour comparer.',
 vault:'Fixe I en premier, puis II, puis III. Chaque bouton entraîne le suivant, jamais le précédent.',
 win:'Lis les trois marques sur le registre de la chambre forte. Au dossier rouge du hall, choisis le seul pli qui porte les trois.'
},{
 phone:'Use the duty board to correct each lobby clock, wrapping at 24. Enter two digits per clock on the red phone in the indicated order.',
 cams:'Switch cameras off. Try a first-row combination. Below it, only press directly under lit cameras. If the last row fails, change the first row.',
 case:'Subtract each withdrawal from its starting balance. Enter the four incorrect references from top to bottom on the briefcase.',
 lion:'Play the tape inside the briefcase. Repeat its seven symbols on the lobby lion. A transcript is available.',
 art:'In the office, fill a row or column marked 5 first. A 3 · 1 means three gold squares, a gap, then one gold square.',
 boxes:'Use the green lamp. Add the two results and divide by two to find the row. Deduct it from the total for the column.',
 panel:'Try 1234 on the red keypad. Correctly placed digits are not counted as displaced. Change one position to compare.',
 vault:'Set I first, then II, then III. Each button also moves the next dial, never the previous one.',
 win:'Read the three marks on the ledger in the vault. Choose the matching envelope at the lobby’s red folder.'
})
const has=k=>s.bag.includes(k),roman=['I','II','III'],glyph=['◆','●','▲','✚'],letters='ABC'
const seen=new Set()
let tapped=new Set(),tiles=Array(25).fill(0),seq='',wheels=[0,0,0],pulseId=0
function intro(){
 const a=L('Trois pistes, à mener dans l’ordre de ton choix. Les horloges du hall, les comptes et la mosaïque du bureau. Rassemble les trois jetons pour ouvrir le coffre, puis rapporte les preuves au dossier rouge.','Three leads, in any order. The lobby clocks, the office accounts and the mosaic. Collect three tokens, open the vault and bring the evidence back to the red folder.')
 const role=s.spy?L('Retarde le groupe. Tu peux brouiller les écrans deux fois pendant 12 s, à 90 s d’intervalle.','Delay the crew. Jam everyone’s screens twice for 12s, 90s apart.'):s.mode==='spy'?L('Il y a un saboteur dans ton équipe.','Your crew includes a saboteur.'):s.mode==='race'?L('La première équipe à livrer le registre gagne.','First team to deliver the ledger wins.'):''
 dialog(s.spy?L('Agent double','Double agent'):L('Opération Atlas','Operation Atlas'),'<p>'+a+'</p><b>'+role+'</b><p>'+L('‹ › pour explorer · ◎ pour repérer les objets · −1 min par indice. Butin partagé par équipe.','‹ › to explore · ◎ to locate objects · −1 min per hint. Shared inventory per crew.')+'</p>'+(s.spy&&s.uses&&!s.cool?action(L('Brouiller','Jam')+' ×'+s.uses,'dark'):s.spy&&s.uses?Math.ceil(s.cool)+' s ':'')+btn(L('Entrer','Enter'),'sound();box.close()','primary'))
}


function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/9').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 const chips=Object.keys(label).filter(has).map(k=>btn(label[k],"inspect('"+k+"')")).join('')
 if($('bag').dataset.items!==chips){$('bag').innerHTML=chips;$('bag').dataset.items=chips}
}
function showHint(k){
 if(!s.left||s.dark>0||s.winner!==undefined||s.spy)return
 if(k&&s.hints.includes(k)){
  dialog(titles[k],'<p>'+hints[k]+'</p>')
  return
 }
 const options=s.available.map(key=>'<div class="row">'+btn(titles[key]+(s.hints.includes(key)?' · '+L('Relire','Review'):' · −60 s'),(s.hints.includes(key)?"showHint('":"send('hint','")+key+"')")+'</div>').join('')
 dialog(L('Choisis ton indice','Choose a hint'),'<p>'+L('Chaque nouvel indice coûte une minute à ton équipe.','Each new hint costs your team one minute.')+'</p>'+options)
}
$('hint').onclick=()=>showHint()
setInterval(()=>{
 if(!s?.bag||s.winner!==undefined)return
 const t=Math.max(0,Math.ceil((until-Date.now())/1000))
 $('time').textContent=clock(t)
 if($('count'))$('count').textContent=clock(t)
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
$('quit').onclick=()=>dialog('Atlas',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
function pad(k,n){
 return `<form class="row" onsubmit="event.preventDefault();send('${k}',this.elements.pass.value)"><input name="pass" maxlength="${n}" required autocomplete="off" placeholder="${'•'.repeat(n)}" inputmode="numeric" pattern="[0-9]{${n}}"><button class="primary">OK</button></form>`
}
const strip=t=>'<output>'+t+'</output>'
const two=n=>String(n).padStart(2,'0')
const readouts=adjust=>strip(s.hours.map((x,i)=>letters[i]+' '+(adjust?(s.offsets[i]>0?'+':'')+s.offsets[i]+'h':two(x)+':00')).join('　'))
function ledger(){
 const cols=L(['Réf.','Avant','Retrait','Après'],['Ref.','Before','Debit','After'])
 return '<table><tr>'+cols.map(n=>'<th>'+n+'</th>').join('')+'</tr>'+s.log.map(r=>'<tr>'+r.map(n=>'<td>'+n+'</td>').join('')+'</tr>').join('')+'</table>'
}
function playTape(){
 const id=++pulseId
 let i=0
 function next(){
  const el=$('pulse')
  if(!el||pulseId!==id||i===7)return
  el.textContent=glyph[s.pulse[i++]]
  tone(690,.13)
  setTimeout(()=>{el.textContent='·';setTimeout(next,180)},570)
 }
 next()
}
function pressSymbol(i){
 if(seq.length===7)return
 seq+=i;tone(420,.11)
 $('seq').textContent=Array.from(seq,x=>glyph[x]).join(' ')
}
function camsPaint(){
 let state=s.cams
 for(const k of tapped)for(let i=0;i<9;i++)if(Math.abs(Math.floor(k/3)-Math.floor(i/3))+Math.abs(k%3-i%3)<=1)state^=1<<i
 $('monitors').innerHTML=Array.from({length:9},(_,i)=>btn('0'+(i+1)+' '+(state>>i&1?'●':'—'),'flip('+i+')',state>>i&1?'live':'off')).join('')
}
function flip(i){if(tapped.has(i))tapped.delete(i);else tapped.add(i);tone(220);camsPaint()}
function tile(i,el){
 tiles[i]=(tiles[i]+1)%3
 el.className=['','gold','cross'][tiles[i]]
 el.textContent=['','','×'][tiles[i]]
 tone(230)
}
function mosaic(){
 let h='<i></i>'+s.cols.map(x=>'<i>'+x.join('<br>')+'</i>').join('')
 for(let y=0;y<5;y++){
 h+='<i>'+s.rows[y].join('·')+'</i>'
 for(let x=0;x<5;x++){
 const j=y*5+x
 h+=btn(tiles[j]===2?'×':'','tile('+j+',this)',['','gold','cross'][tiles[j]])
 }
 }
 return '<div class="mosaic">'+h+'</div>'
}
function historyPanel(){
 const h=$('guesses')
 if(!h)return
 h.innerHTML=s.tries.length?[...s.tries].reverse().map(([v,[x,y]])=>'<div><b>'+v+'</b>　◎ '+x+'　⇄ '+y+'</div>').join(''):L('Aucun essai','No attempts')
}
function checkEntry(e){
 e.preventDefault()
 const a=e.target.guess.value
 if(!/^[1-6]{4}$/.test(a)||new Set(a).size!==4)return toast(L('Quatre chiffres différents de 1 à 6','Four distinct digits from 1 to 6'))
 if(s.tries.some(([v])=>v===a))return toast(L('Déjà essayé','Already tried'))
 send('panel',a)
 e.target.reset()
}
function spin(i,n){
 wheels[i]=(wheels[i]+n+10)%10
 $('rings').innerHTML=wheels.map((v,j)=>'<div><small>'+roman[j]+' → '+s.dials[j]+'</small>'+btn('+','spin('+j+',1)')+'<strong>'+((v+(wheels[j-1]||0))%10)+'</strong>'+btn('−','spin('+j+',-1)')+'</div>').join('')
 if(n)tone(135,.14,.01,.34,'triangle')
}
function stamp(n){
 return ['◆','●'][n>>2]+' '+['A','B'][(n>>1)&1]+' '+['17','71'][n&1]
}
function inspect(k){
 active=k;seen.add(k);tone()
 const i=zones.findIndex(ls=>ls.some(a=>a[4]===k))
 let [x,y,w,h]=zones[i].find(a=>a[4]===k)
 const xp=(i%2*100+x+w/2)/2,yp=((i>1?100:0)+y+h/2)/2
 const zoom='<div class="zoom" style="background-position:'+Math.max(0,Math.min(100,(xp-10.42)*4.8/3.8))+'% '+Math.max(0,Math.min(100,(yp-6)*100/88))+'%"></div>'
 let p='',b=''
 const reset=L('Réinitialiser','Reset')
 switch(k){
 case 'clocks':p=L('Heures enregistrées au début du service. Applique les corrections du panneau de gauche.','Shift start times. Apply the corrections on the board to the left.');b=readouts(false);break
 case 'directory':p=L('Décalages par rapport aux heures enregistrées. Après 23 h, on revient à 00 h. Numéro de la ligne privée à la régie.','Adjustments to the recorded times. After 23 comes 00. Use the private line in security.');b=readouts(true);break
 case 'phone':
 p=has(k)?L('Ligne active. Le mur de contrôle répond.','Line active. Camera controls online.'):L('Compose les heures corrigées du hall. Deux chiffres par horloge, dans cet ordre.','Dial the corrected lobby hours. Two digits per clock in this order.')
 if(!has(k))b=(seen.has('clocks')?readouts(false):'')+(seen.has('directory')?readouts(true):'')+strip(s.order.map(i=>letters[i]).join(' → '))+pad(k,6)
 break
 case 'desk':p=L('Une pression inverse l’écran choisi et ses voisins directs, sauf les diagonales. Il faut neuf écrans éteints.','Each press toggles that monitor and its neighbors, excluding diagonals. All nine must be dark.');break
 case 'rack':p=L('Jetons de la chambre forte. I · Caméras. II · Lion de bronze. III · Casiers.','Vault tokens. I · Cameras. II · Bronze lion. III · Lockers.');b=strip(s.dials.map(n=>n??'—').join('　'));break
 case 'cams':
 p=!has('phone')?L('Active la ligne privée.','Activate the private line.'):L('Éteins les neuf écrans. Chaque touche inverse aussi ses voisins horizontaux et verticaux.','Switch off all nine screens. Each press toggles horizontal and vertical neighbors too.')
 if(has('phone'))b='<div id="monitors"></div><div class="row">'+btn(reset,'tapped.clear();camsPaint()')+btn('OK',"send('cams',[...tapped].join(''))",'primary')+'</div>'
 break
 case 'ledger':p=L('Quatre soldes sont faux. Relève leurs références de haut en bas pour la mallette.','Four balances are false. Read those references from top to bottom for the briefcase.');b=ledger();break
 case 'case':
 if(!has(k)){p=L('Les quatre références falsifiées, dans l’ordre du livre.','Four forged references, in ledger order.');b=(seen.has('ledger')?ledger():'')+pad(k,4)}
 else{p=L('La bande montre les symboles à presser sur le lion du hall.','The tape shows the symbols to press on the lobby lion.');b='<output id="pulse">·</output>'+btn('▶ '+L('Relire','Replay'),'playTape()')+'<details><summary>'+L('Transcription','Transcript')+'</summary>'+strip(s.pulse.map(n=>glyph[n]).join(' '))+'</details>'}
 break
 case 'lion':
 p=has('case')?L('Répète les sept symboles de la bande.','Repeat the seven symbols from the tape.'):L('Une bande cachée dans la mallette du bureau commande le lion.','The office briefcase holds the tape that controls the lion.')
 if(has('case'))b='<output id="seq">'+(Array.from(seq,x=>glyph[x]).join(' ')||'—')+'</output><div class="row">'+glyph.map((v,i)=>btn(v,'pressSymbol('+i+')')).join('')+'</div><div class="row">'+btn(reset,"seq='';inspect('lion')")+btn('OK',"send('lion',seq)",'primary')+'</div>'
 break
 case 'art':
 if(has(k)){p=L('Négatif récupéré. Développe-le sous la lampe verte.','Film recovered. Develop it under the green lamp.');break}
 p=L('Dore les cases. Les nombres indiquent la longueur des groupes dorés dans chaque ligne et colonne. Sépare les groupes par au moins un vide. Touche à nouveau pour marquer un vide.','Tap tiles to gild them. Numbers show lengths of gold runs in each row and column. Leave at least one gap between runs. Tap again to mark a gap.')
 b=mosaic()+'<div class="row">'+btn(reset,"tiles.fill(0);inspect('art')")+btn('OK',"send('art',tiles.map(x=>+(x===1)).join(''))",'primary')+'</div>'
 break
 case 'lamp':p=has('art')?L('Sur le négatif, deux équations désignent le casier. L = ligne, C = colonne.','Two equations reveal the locker. R = row, C = column.'):L('Le négatif manque. Cherche derrière la mosaïque.','Film missing. Check behind the mosaic.')
 if(has('art')){let r=L('L','R');b=strip(r+' + C = '+s.total+'<br>'+r+' − C = '+s.diff)}
 break
 case 'boxes':
 p=has('art')?L('Choisis le casier désigné par la lampe du bureau. Lignes de haut en bas, colonnes de gauche à droite.','Select the locker indicated by the desk lamp. Rows run down, columns across.'):L('Seul un négatif peut identifier le bon casier.','Only the film can identify the correct locker.')
 if(has('art'))b='<div class="boxes">'+Array.from({length:25},(_,i)=>{let id=String(1+Math.floor(i/5))+(i%5+1);return btn(id,"send('boxes','"+id+"')")}).join('')+'</div>'
 break
 case 'panel':
 if(has(k))p=L('Porte accessible. Règle les trois disques.','Vault online. Adjust the three dials.')
 else if(!s.tries){p=L('Il faut trois jetons. Consulte le relais à la régie.','Three tokens required. Check the relay in security.');b=strip(s.dials.map(n=>n??'—').join('　'))}
 else{
 p=L('Quatre chiffres différents de 1 à 6. ◎ bien placés, ⇄ présents mais déplacés. Les derniers essais sont partagés.','Four distinct digits from 1 to 6. ◎ right position, ⇄ correct digit but misplaced. Recent attempts are shared.')
 b='<form class="row" onsubmit="event.preventDefault();checkEntry(event)"><input name="guess" required maxlength="4" inputmode="numeric" placeholder="1234"><button class="primary">OK</button></form><div id="guesses"></div>'
 }break
 case 'vault':
 if(has(k)){p=L('Registre saisi. Retrouve le pli portant ces trois marques dans le dossier rouge du hall.','Ledger secured. Match these three marks to an envelope in the lobby’s red folder.');b=strip(stamp(s.wanted))}
 else if(!has('panel'))p=L('Le clavier rouge bloque les disques.','The red keypad locks the dials.')
 else{
 p=L('Aligne chaque disque sur son jeton. I entraîne aussi II. II entraîne aussi III.','Match each dial to its token. I also moves II. II also moves III.')
 b='<div id="rings"></div><div class="row">'+btn(reset,'wheels.fill(0);spin(0,0)')+btn(L('Ouvrir','Open'),"send('vault',wheels.join(''))",'primary')+'</div>'
 }
 break
 case 'win':
 if(!has('vault')){p=L('Opération Atlas. Trois jetons sont cachés dans la banque. Les preuves sont dans le grand coffre. Rapporte le registre ici.','Operation Atlas. Three tokens are hidden in the bank. The evidence is inside the main vault. Return the ledger here.');b=btn(L('Mission','Brief'),'intro()')}
 else{p=L('Quel pli remettras-tu à la presse ? Vérifie les marques du registre.','Which envelope goes to the press? Check the ledger marks.');b='<div class="mail">'+s.envelopes.map((n,i)=>action(stamp(n),'win',i)).join('')+'</div>'}
 break
 }
 if(['cams','lion','boxes'].includes(k)&&has(k)){p=L('Jeton récupéré.','Token collected.');b=strip(label[k]+' · '+s.dials[['cams','lion','boxes'].indexOf(k)])}
 dialog(titles[k],'<p>'+p+'</p>'+b,['win','directory','clocks','lamp','desk','rack'].includes(k)?zoom:'')
 if($('pulse'))playTape()
 if($('rings'))spin(0,0)
 if($('guesses'))historyPanel()
 if($('monitors'))camsPaint()
}

